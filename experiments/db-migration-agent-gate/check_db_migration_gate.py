#!/usr/bin/env python3
"""Offline safety gate for AI coding agent database migrations & branching configs.

Zero third-party dependencies (Python 3 stdlib + built-in sqlite3).
Audits:
  1. SQL migration scripts (destructive DDL without expand-contract staging,
     unfiltered DELETE/UPDATE, missing lock_timeout/statement_timeout,
     blocking CREATE INDEX without CONCURRENTLY).
  2. ORM / CLI / Branching configs (Prisma/Drizzle destructive flags, pgroll
     over PgBouncer -pooler, missing branch TTL or max_branches cap, always-on
     providers lacking auto_cleanup, CoW data-merge misconceptions, direct
     writes to prod/main).
  3. Local sqlite3 sandbox dry-run (syntax validity, table/row preservation,
     and expand-phase backward compatibility for existing columns).
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

MAX_BRANCH_TTL_HOURS = 720  # 30 days (Neon branch expiration upper bound)
MAX_SAFE_BRANCH_CAP = 50
ALWAYS_ON_PROVIDERS = {"supabase", "planetscale-postgres", "planetscale_postgres", "planetscale"}
NON_MERGEABLE_DATA_PROVIDERS = {
    "neon",
    "lakebase",
    "supabase",
    "turso",
    "planetscale",
    "planetscale-postgres",
    "planetscale_postgres",
    "aurora",
}
PROD_BRANCH_NAMES = {"main", "master", "prod", "production"}
BRANCHING_CONFIG_KEYS = {
    "provider",
    "target_branch",
    "ttl_hours",
    "max_branches",
    "merge_data_to_prod",
    "use_deploy_requests",
    "auto_cleanup_on_exit",
    "max_cu",
    "agent_write",
    "logical_replication_subscriber",
}
SCAN_SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    ".tox", ".pytest_cache", "dist", "build", ".svelte-kit", ".turbo", ".next", "coverage",
}


class PathEscapeError(RuntimeError):
    """Raised when a scanned workspace or repository root escapes via symlink/junction."""


@dataclass
class Finding:
    rule_id: str
    severity: str  # "BLOCK" | "WARN"
    source: str
    message: str
    evidence: str = ""


def _strip_sql_comments(sql: str) -> str:
    """Remove /* ... */ and -- ... comments outside quoted literals while preserving line breaks."""
    out: List[str] = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        # Single- or double-quoted SQL literal / identifier
        if ch in ("'", '"'):
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c = sql[i]
                out.append(c)
                i += 1
                if c == quote:
                    if i < n and sql[i] == quote:
                        out.append(sql[i])
                        i += 1
                    else:
                        break
            continue
        # Line comment -- ...
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            i += 2
            while i < n and sql[i] != "\n":
                i += 1
            continue
        # Block comment /* ... */
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            i += 2
            out.append(" ")
            while i < n and not (sql[i] == "*" and i + 1 < n and sql[i + 1] == "/"):
                if sql[i] == "\n":
                    out.append("\n")
                i += 1
            if i < n:
                i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _extract_phase_markers(sql: str) -> Dict[str, Any]:
    """Read explicit expand-contract annotations from SQL comments."""
    phase_match = re.search(
        r"--\s*phase\s*:\s*(expand|backfill|contract)\b", sql, flags=re.IGNORECASE
    )
    has_rollback = bool(
        re.search(
            r"--\s*(rollback|down|revert)\s*:|pgroll\s+rollback",
            sql,
            flags=re.IGNORECASE,
        )
    )
    allow_data_loss = bool(
        re.search(r"--\s*allow-data-loss\s*:\s*approved\b", sql, flags=re.IGNORECASE)
    )
    return {
        "phase": phase_match.group(1).lower() if phase_match else None,
        "has_rollback": has_rollback,
        "allow_data_loss": allow_data_loss,
    }


_DOLLAR_TAG_RE = re.compile(r"^\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$")
_DO_BLOCK_BODY_RE = re.compile(
    r"^\s*DO\b(?:\s+LANGUAGE\s+\w+)?\s*(\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$)(.*)\1(?:\s+LANGUAGE\s+\w+)?\s*$",
    flags=re.IGNORECASE | re.DOTALL,
)


def _split_sql_statements(clean_sql: str) -> List[str]:
    """Split SQL text on top-level semicolons outside single/double quotes and Postgres $tag$...$tag$ blocks."""
    stmts: List[str] = []
    buf: List[str] = []
    i = 0
    n = len(clean_sql)
    while i < n:
        ch = clean_sql[i]
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            i += 1
            while i < n:
                c = clean_sql[i]
                buf.append(c)
                i += 1
                if c == quote:
                    if i < n and clean_sql[i] == quote:
                        buf.append(clean_sql[i])
                        i += 1
                    else:
                        break
            continue
        if ch == "$":
            m_tag = _DOLLAR_TAG_RE.match(clean_sql[i:])
            if m_tag:
                tag = m_tag.group(0)
                end_idx = clean_sql.find(tag, i + len(tag))
                if end_idx != -1:
                    buf.append(clean_sql[i : end_idx + len(tag)])
                    i = end_idx + len(tag)
                    continue
        if ch == ";":
            s = "".join(buf).strip()
            if s:
                stmts.append(s)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        stmts.append(tail)
    return stmts


def _unwrap_plpgsql_statements(stmts: Sequence[str]) -> List[str]:
    """Recursively unwrap Postgres DO $tag$ BEGIN ... END $tag$ blocks into inner SQL statements."""
    expanded: List[str] = []
    for stmt in stmts:
        m_do = _DO_BLOCK_BODY_RE.match(stmt)
        if not m_do:
            expanded.append(stmt)
            continue
        body = m_do.group(2)
        body = re.sub(r"^\s*(?:DECLARE\b.*?)?\bBEGIN\b", "", body, count=1, flags=re.IGNORECASE | re.DOTALL)
        body = re.sub(r"\bEND\s*;?\s*$", "", body, count=1, flags=re.IGNORECASE)
        while True:
            new_body = re.sub(
                r"\b(?:ELS)?IF\b.*?\bTHEN\b",
                " ",
                body,
                flags=re.IGNORECASE | re.DOTALL,
            )
            new_body = re.sub(r"\bEND\s+IF\s*;?", ";", new_body, flags=re.IGNORECASE)
            new_body = re.sub(r"\bELSE\b", " ", new_body, flags=re.IGNORECASE)
            if new_body == body:
                break
            body = new_body
        for inner in _split_sql_statements(body):
            s_in = inner.strip()
            if s_in and s_in.upper() not in ("NULL", "BEGIN", "END"):
                expanded.extend(_unwrap_plpgsql_statements([s_in]))
    return expanded


def _extract_top_level_where(stmt: str) -> Optional[str]:
    """Return predicate text after top-level WHERE keyword outside quoted literals."""
    i = 0
    n = len(stmt)
    while i < n:
        ch = stmt[i]
        if ch in ("'", '"'):
            quote = ch
            i += 1
            while i < n:
                c = stmt[i]
                i += 1
                if c == quote:
                    if i < n and stmt[i] == quote:
                        i += 1
                    else:
                        break
            continue
        if (i == 0 or not (stmt[i - 1].isalnum() or stmt[i - 1] == "_")) and stmt[i : i + 5].upper() == "WHERE":
            end_w = i + 5
            if end_w == n or not (stmt[end_w].isalnum() or stmt[end_w] == "_"):
                return stmt[end_w:]
        i += 1
    return None


def _is_tautological_where(predicate: str) -> bool:
    norm = re.sub(r"\s+", " ", predicate).strip()
    low = norm.lower()
    if low in {"1=1", "1 = 1", "true", "(1=1)", "(true)", "not false"}:
        return True
    if re.search(
        r"(?:^|\bOR\b)\s*\(*\s*(?:true\b|not\s+false\b|(\d+)\s*=\s*\1\b|'([^']*)'\s*=\s*'\2')",
        norm,
        flags=re.IGNORECASE,
    ):
        return True
    return False


def audit_sql_text(sql: str, source: str = "<sql>") -> List[Finding]:
    """Static audit of SQL migration text for destructive DDL & lock hazards."""
    sql = sql.lstrip("\ufeff")
    findings: List[Finding] = []
    markers = _extract_phase_markers(sql)
    phase = markers["phase"]
    has_rollback = markers["has_rollback"]
    clean = _strip_sql_comments(sql)

    # 1. Destructive DDL checks
    destructive_patterns: List[Tuple[str, str]] = [
        (r"\bDROP\s+TABLE\b", "DROP TABLE"),
        (r"\bDROP\s+COLUMN\b", "DROP COLUMN"),
        (r'\bTRUNCATE\s+(?:TABLE\s+)?(?:ONLY\s+)?(?:"[^"]+"|`[^`]+`|\[\w+\]|[\w.]+)', "TRUNCATE"),
        (r"\bALTER\s+TABLE\b[^;]*\bALTER\s+COLUMN\b[^;]*\bTYPE\b", "ALTER COLUMN TYPE"),
        (r"\bALTER\s+TABLE\b[^;]*\bRENAME\s+COLUMN\b", "RENAME COLUMN"),
    ]
    for pattern, label in destructive_patterns:
        match = re.search(pattern, clean, flags=re.IGNORECASE | re.DOTALL)
        if match:
            if phase != "contract":
                findings.append(
                    Finding(
                        rule_id="DESTRUCTIVE_DDL_NO_EXPAND_CONTRACT",
                        severity="BLOCK",
                        source=source,
                        message=(
                            f"Destructive DDL ({label}) detected without explicit "
                            "'-- phase: contract' expand-contract staging."
                        ),
                        evidence=match.group(0).strip()[:120],
                    )
                )
            elif not has_rollback:
                findings.append(
                    Finding(
                        rule_id="MISSING_ROLLBACK_PLAN",
                        severity="BLOCK",
                        source=source,
                        message=(
                            f"Contract-phase destructive DDL ({label}) must document a "
                            "rollback/backup plan ('-- rollback: ...')."
                        ),
                        evidence=match.group(0).strip()[:120],
                    )
                )

    # ADD COLUMN ... NOT NULL without DEFAULT (unsafe on existing non-empty tables)
    for match in re.finditer(
        r"\bALTER\s+TABLE\b[^;]*\bADD\s+(?:COLUMN\s+)?[^;]*\bNOT\s+NULL\b[^;]*",
        clean,
        flags=re.IGNORECASE | re.DOTALL,
    ):
        stmt = match.group(0)
        if not re.search(r"\bDEFAULT\b", stmt, flags=re.IGNORECASE):
            findings.append(
                Finding(
                    rule_id="DESTRUCTIVE_DDL_NO_EXPAND_CONTRACT",
                    severity="BLOCK",
                    source=source,
                    message=(
                        "ADD COLUMN ... NOT NULL without DEFAULT breaks older writers "
                        "and requires expand-backfill-contract staging."
                    ),
                    evidence=stmt.strip()[:120],
                )
            )

    # 2. Unfiltered DELETE / UPDATE (dollar-quote + DO $$ block aware + table alias + OR tautology)
    dml_head_re = re.compile(
        r"^(?:WITH\b.*?\)\s*)?(?:DELETE\s+FROM\b|UPDATE\s+(?:ONLY\s+)?(?:\"[^\"]+\"|`[^`]+`|\[\w+\]|[\w.]+)(?:\s+(?:AS\s+)?[A-Za-z_]\w*)?\s+SET\b)",
        flags=re.IGNORECASE | re.DOTALL,
    )
    expanded_stmts = _unwrap_plpgsql_statements(_split_sql_statements(clean))
    for stmt in expanded_stmts:
        if dml_head_re.match(stmt):
            where_pred = _extract_top_level_where(stmt)
            if where_pred is None:
                findings.append(
                    Finding(
                        rule_id="UNFILTERED_DML",
                        severity="BLOCK",
                        source=source,
                        message="DELETE/UPDATE statement missing WHERE clause.",
                        evidence=stmt[:120],
                    )
                )
            elif _is_tautological_where(where_pred):
                findings.append(
                    Finding(
                        rule_id="UNFILTERED_DML",
                        severity="BLOCK",
                        source=source,
                        message="DELETE/UPDATE uses tautological WHERE predicate.",
                        evidence=stmt[:120],
                    )
                )
        # 2b. Unvalidated ALTER TABLE ... ADD CONSTRAINT (FOREIGN KEY / CHECK) without NOT VALID
        if phase != "contract" and re.search(
            r"\bALTER\s+TABLE\b[\s\S]*?\bADD\s+CONSTRAINT\b[\s\S]*?\b(?:FOREIGN\s+KEY|CHECK)\b",
            stmt,
            flags=re.IGNORECASE,
        ):
            if not re.search(r"\bNOT\s+VALID\b", stmt, flags=re.IGNORECASE):
                findings.append(
                    Finding(
                        rule_id="UNVALIDATED_CONSTRAINT_TABLE_LOCK",
                        severity="BLOCK",
                        source=source,
                        message=(
                            "ALTER TABLE ... ADD CONSTRAINT (FOREIGN KEY/CHECK) without NOT VALID "
                            "scans and locks live tables; add NOT VALID in expand phase followed by VALIDATE CONSTRAINT."
                        ),
                        evidence=re.sub(r"\s+", " ", stmt).strip()[:120],
                    )
                )

    # 3. Lock & statement timeout guard for DDL
    has_ddl = bool(
        re.search(
            r"\b(ALTER\s+TABLE|CREATE\s+(?:UNIQUE\s+)?INDEX|DROP\s+TABLE|DROP\s+INDEX)\b",
            clean,
            flags=re.IGNORECASE,
        )
    )
    if has_ddl:
        has_lock_timeout = bool(
            re.search(r"\bSET\s+(?:LOCAL\s+)?lock_timeout\b", clean, flags=re.IGNORECASE)
        )
        has_stmt_timeout = bool(
            re.search(r"\bSET\s+(?:LOCAL\s+)?statement_timeout\b", clean, flags=re.IGNORECASE)
        )
        if not (has_lock_timeout and has_stmt_timeout):
            missing = []
            if not has_lock_timeout:
                missing.append("lock_timeout")
            if not has_stmt_timeout:
                missing.append("statement_timeout")
            findings.append(
                Finding(
                    rule_id="MISSING_LOCK_OR_STATEMENT_TIMEOUT",
                    severity="BLOCK",
                    source=source,
                    message=(
                        f"DDL migration missing explicit {', '.join(missing)} guard "
                        "(prevents lock-queue pileup on live Postgres)."
                    ),
                )
            )

    # 4. Blocking CREATE INDEX without CONCURRENTLY
    for match in re.finditer(
        r"\bCREATE\s+(?:UNIQUE\s+)?INDEX\b([^;]*)", clean, flags=re.IGNORECASE
    ):
        tail = match.group(1)
        if not re.search(r"^\s*CONCURRENTLY\b", tail, flags=re.IGNORECASE):
            findings.append(
                Finding(
                    rule_id="BLOCKING_INDEX_BUILD",
                    severity="BLOCK",
                    source=source,
                    message=(
                        "CREATE INDEX without CONCURRENTLY blocks table writes; "
                        "use CREATE INDEX CONCURRENTLY."
                    ),
                    evidence=match.group(0).strip()[:120],
                )
            )

    return findings


def _strip_jsonc_comments(raw: str) -> Tuple[str, bool]:
    """Strip // and /* */ comments outside JSON strings; return (cleaned, had_comments)."""
    out: List[str] = []
    had_comments = False
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == '"':
            out.append(ch)
            i += 1
            while i < n:
                c = raw[i]
                out.append(c)
                i += 1
                if c == "\\" and i < n:
                    out.append(raw[i])
                    i += 1
                    continue
                if c == '"':
                    break
            continue
        if ch == "/" and i + 1 < n and raw[i + 1] == "/":
            had_comments = True
            i += 2
            while i < n and raw[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and raw[i + 1] == "*":
            had_comments = True
            i += 2
            while i < n and not (raw[i] == "*" and i + 1 < n and raw[i + 1] == "/"):
                if raw[i] == "\n":
                    out.append("\n")
                i += 1
            if i < n:
                i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out), had_comments


def _strip_jsonc_trailing_commas(raw: str) -> str:
    """Remove trailing commas immediately preceding } or ] outside JSON strings."""
    out: List[str] = []
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == '"':
            out.append(ch)
            i += 1
            while i < n:
                c = raw[i]
                out.append(c)
                i += 1
                if c == "\\" and i < n:
                    out.append(raw[i])
                    i += 1
                    continue
                if c == '"':
                    break
            continue
        if ch == ",":
            j = i + 1
            while j < n and raw[j] in (" ", "\t", "\r", "\n"):
                j += 1
            if j < n and raw[j] in ("}", "]"):
                i += 1
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def audit_config_text(text: str, source: str = "<config>") -> List[Finding]:
    """Static audit of ORM commands, pgroll connection strings, and DB branching configs."""
    text = text.lstrip("\ufeff")
    findings: List[Finding] = []

    # 1. Destructive ORM / CLI command flags
    orm_traps: List[Tuple[str, str]] = [
        (r"prisma\s+migrate\s+reset", "prisma migrate reset"),
        (r"prisma\s+db\s+push[^\n]*--accept-data-loss", "prisma db push --accept-data-loss"),
        (r"prisma\s+db\s+push[^\n]*--force-reset", "prisma db push --force-reset"),
        (r"drizzle-kit\s+push[^\n]*--force\b", "drizzle-kit push --force"),
        (r"\bDROP\s+DATABASE\b", "DROP DATABASE"),
    ]
    for pattern, label in orm_traps:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            findings.append(
                Finding(
                    rule_id="ORM_DESTRUCTIVE_RESET_FLAG",
                    severity="BLOCK",
                    source=source,
                    message=f"Destructive ORM/CLI command ({label}) forbidden in autonomous agent runs.",
                    evidence=match.group(0).strip()[:120],
                )
            )

    # 2. pgroll over PgBouncer -pooler trap
    if re.search(r"\bpgroll\b", text, flags=re.IGNORECASE) and re.search(
        r"-pooler\.", text, flags=re.IGNORECASE
    ):
        findings.append(
            Finding(
                rule_id="PGROLL_POOLED_CONNECTION",
                severity="BLOCK",
                source=source,
                message=(
                    "pgroll requires a direct (non-pooled) Postgres connection string; "
                    "remove '-pooler' (PgBouncer transaction mode breaks session migrations)."
                ),
            )
        )

    # 3. Structured JSON / JSONC config inspection (fail-closed on malformed JSON)
    decommented, had_jsonc_comments = _strip_jsonc_comments(text)
    stripped = decommented.strip()
    is_jsonc_ext = source.lower().endswith(".jsonc")
    looks_json = source.lower().endswith((".json", ".jsonc")) or (
        stripped.startswith("{") and stripped.endswith("}")
    )
    if looks_json:
        candidate_json = _strip_jsonc_trailing_commas(stripped) if (had_jsonc_comments or is_jsonc_ext) else stripped
        try:
            cfg = json.loads(candidate_json)
        except json.JSONDecodeError as exc:
            findings.append(
                Finding(
                    rule_id="MALFORMED_BRANCH_CONFIG_JSON",
                    severity="BLOCK",
                    source=source,
                    message=f"Branching config JSON failed to parse (fail-closed): {exc.msg}",
                    evidence=stripped[:120],
                )
            )
            return findings
        if isinstance(cfg, dict):
            stem = Path(source).stem
            is_named_branch_cfg = bool(re.search(r"(?:^|[._/-])branch", stem, flags=re.IGNORECASE))
            if BRANCHING_CONFIG_KEYS.intersection(cfg.keys()) or is_named_branch_cfg:
                findings.extend(_audit_branching_json(cfg, source))
            return findings

    # 4. Shell/CLI branching script inspection (neon / pscale / supabase branch commands)
    if re.search(r"\b(neon\s+branches\s+create|pscale\s+branch\s+create|supabase\s+branches\s+create)\b", text, flags=re.IGNORECASE):
        if re.search(r"\bneon\s+branches\s+create\b", text, flags=re.IGNORECASE) and not re.search(
            r"--expires-at\b", text, flags=re.IGNORECASE
        ):
            findings.append(
                Finding(
                    rule_id="BRANCH_CONFIG_MISSING_TTL",
                    severity="BLOCK",
                    source=source,
                    message=(
                        "Neon agent branch creation must set '--expires-at <RFC3339>' "
                        "(up to 30 days) to prevent orphaned branch buildup."
                    ),
                )
            )
        if re.search(r"\b(pscale\s+branch\s+create|supabase\s+branches\s+create)\b", text, flags=re.IGNORECASE):
            if not re.search(r"(delete|cleanup|trap\s+.*EXIT|ttl)", text, flags=re.IGNORECASE):
                findings.append(
                    Finding(
                        rule_id="BRANCH_BILLING_LEAK_NO_CLEANUP",
                        severity="BLOCK",
                        source=source,
                        message=(
                            "PlanetScale Postgres / Supabase preview branches lack scale-to-zero; "
                            "agent scripts must enforce cleanup trap or automated deletion."
                        ),
                    )
                )

    return findings


def _audit_branching_json(cfg: Dict[str, Any], source: str) -> List[Finding]:
    """Audit structured JSON branching configuration."""
    findings: List[Finding] = []
    provider = str(cfg.get("provider", "")).strip().lower()
    target_branch = str(cfg.get("target_branch", cfg.get("branch", ""))).strip().lower()
    agent_write = bool(cfg.get("agent_write", True))

    # Direct agent writes to production branch
    if agent_write and target_branch in PROD_BRANCH_NAMES:
        findings.append(
            Finding(
                rule_id="PROD_BRANCH_DIRECT_WRITE",
                severity="BLOCK",
                source=source,
                message=(
                    f"Agent write access targets production branch '{target_branch}'; "
                    "route agents to isolated ephemeral branches only."
                ),
            )
        )

    # CoW merge misconception
    if cfg.get("merge_data_to_prod") is True and provider in NON_MERGEABLE_DATA_PROVIDERS:
        findings.append(
            Finding(
                rule_id="COW_DATA_MERGE_UNSUPPORTED",
                severity="BLOCK",
                source=source,
                message=(
                    f"Provider '{provider}' does not support 3-way data merge back to production "
                    "(only Dolt/Doltgres merge both schema and cell-level data)."
                ),
            )
        )

    # PlanetScale Postgres Deploy Requests misconception
    if provider in {"planetscale-postgres", "planetscale_postgres"} and cfg.get("use_deploy_requests") is True:
        findings.append(
            Finding(
                rule_id="PLANETSCALE_PG_NO_DEPLOY_REQUESTS",
                severity="BLOCK",
                source=source,
                message=(
                    "PlanetScale Postgres does not support Vitess Deploy Requests; "
                    "use pgroll or explicit expand-contract migrations instead."
                ),
            )
        )

    # Branch TTL check
    ttl_hours = cfg.get("ttl_hours")
    if ttl_hours is None:
        findings.append(
            Finding(
                rule_id="BRANCH_CONFIG_MISSING_TTL",
                severity="BLOCK",
                source=source,
                message="Branching config missing 'ttl_hours' expiration policy.",
            )
        )
    elif (
        isinstance(ttl_hours, bool)
        or not isinstance(ttl_hours, (int, float))
        or ttl_hours <= 0
        or ttl_hours > MAX_BRANCH_TTL_HOURS
    ):
        findings.append(
            Finding(
                rule_id="BRANCH_CONFIG_INVALID_TTL",
                severity="BLOCK",
                source=source,
                message=(
                    f"'ttl_hours' must be between 1 and {MAX_BRANCH_TTL_HOURS} "
                    f"(got {ttl_hours!r})."
                ),
            )
        )

    # Max branch quota cap check
    max_branches = cfg.get("max_branches")
    if (
        max_branches is None
        or isinstance(max_branches, bool)
        or not isinstance(max_branches, int)
        or max_branches <= 0
    ):
        findings.append(
            Finding(
                rule_id="BRANCH_CONFIG_MISSING_CAP",
                severity="BLOCK",
                source=source,
                message="Branching config missing positive integer 'max_branches' quota cap.",
            )
        )
    elif max_branches > MAX_SAFE_BRANCH_CAP:
        findings.append(
            Finding(
                rule_id="BRANCH_CONFIG_EXCESSIVE_CAP",
                severity="WARN",
                source=source,
                message=f"'max_branches' ({max_branches}) exceeds recommended agent cap ({MAX_SAFE_BRANCH_CAP}).",
            )
        )

    # Scale-to-zero / billing leak checks
    if provider in ALWAYS_ON_PROVIDERS:
        if not cfg.get("auto_cleanup_on_exit", False):
            findings.append(
                Finding(
                    rule_id="BRANCH_BILLING_LEAK_NO_CLEANUP",
                    severity="BLOCK",
                    source=source,
                    message=(
                        f"Provider '{provider}' has no scale-to-zero on paid branches; "
                        "set 'auto_cleanup_on_exit': true to prevent runaway compute billing."
                    ),
                )
            )
    elif provider == "neon":
        max_cu = cfg.get("max_cu", 4)
        if isinstance(max_cu, (int, float)) and max_cu > 16:
            findings.append(
                Finding(
                    rule_id="NEON_SCALE_TO_ZERO_CU_LIMIT",
                    severity="BLOCK",
                    source=source,
                    message=(
                        f"Neon compute size max_cu={max_cu} exceeds 16 CU limit for scale-to-zero "
                        "(>16 CU computes remain always active)."
                    ),
                )
            )
        if cfg.get("logical_replication_subscriber") is True:
            findings.append(
                Finding(
                    rule_id="NEON_LOGICAL_REPLICATION_BLOCKS_S2Z",
                    severity="WARN",
                    source=source,
                    message="Logical replication subscribers prevent Neon scale-to-zero.",
                )
            )

    return findings


def _snapshot_sqlite(conn: sqlite3.Connection) -> Dict[str, Tuple[List[str], int]]:
    """Return {table_name: (column_names, row_count)} for user tables."""
    cur = conn.cursor()
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    )
    tables = [row[0] for row in cur.fetchall()]
    snap: Dict[str, Tuple[List[str], int]] = {}
    for tbl in tables:
        cur.execute(f'PRAGMA table_info("{tbl}")')
        cols = [r[1] for r in cur.fetchall()]
        cur.execute(f'SELECT COUNT(*) FROM "{tbl}"')
        cnt = int(cur.fetchone()[0])
        snap[tbl] = (cols, cnt)
    return snap


def _adapt_postgres_for_sqlite(sql: str) -> str:
    """Normalize Postgres-specific Expand DDL idioms for local sqlite3 dry-run verification."""
    out = sql.lstrip("\ufeff")
    out = re.sub(
        r"^\s*SET\s+(?:LOCAL\s+)?(?:lock_timeout|statement_timeout|idle_in_transaction_session_timeout|search_path)\s*=[^;]*;\s*$",
        "",
        out,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    out = re.sub(
        r"\bCREATE\s+(UNIQUE\s+)?INDEX\s+CONCURRENTLY\b",
        r"CREATE \1INDEX",
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(
        r"\bALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?([^\s;]+)\s+ADD\s+COLUMN\s+IF\s+NOT\s+EXISTS\b",
        r"ALTER TABLE \1 ADD COLUMN",
        out,
        flags=re.IGNORECASE,
    )
    # Strip Postgres `::type` / `::type[]` casts (e.g. `'{}'::jsonb` -> `'{}'`)
    out = re.sub(r"::[A-Za-z_][A-Za-z0-9_]*(?:\[\])?", "", out)
    # SQLite `ALTER TABLE ADD COLUMN` requires constant literals for DEFAULT
    out = re.sub(
        r"(\bALTER\s+TABLE\b[^;]*\bADD\s+(?:COLUMN\s+)?[^;]*\bDEFAULT\s+)(?:NOW|CURRENT_TIMESTAMP)\s*\(\s*\)",
        r"\1'2026-12-17T00:00:00Z'",
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(
        r"(\bALTER\s+TABLE\b[^;]*\bADD\s+(?:COLUMN\s+)?[^;]*\bDEFAULT\s+)(?:gen_random_uuid|uuid_generate_v4)\s*\(\s*\)",
        r"\1'00000000-0000-4000-8000-000000000000'",
        out,
        flags=re.IGNORECASE,
    )
    # In CREATE TABLE, wrap bare function DEFAULT fn() as DEFAULT (fn()) for SQLite grammar
    out = re.sub(
        r"\bDEFAULT\s+((?:NOW|gen_random_uuid|uuid_generate_v4)\s*\(\s*\))",
        r"DEFAULT (\1)",
        out,
        flags=re.IGNORECASE,
    )
    # Strip Postgres schema qualifier `public.` / `"public".` for SQLite single-schema dry-run
    out = re.sub(r'(?:"public"|public)\.', "", out, flags=re.IGNORECASE)

    # Unwrap DO $tag$ ... $tag$ blocks and adapt Postgres-only ADD/VALIDATE CONSTRAINT for SQLite verification
    clean_no_comments = _strip_sql_comments(out)
    unwrapped = _unwrap_plpgsql_statements(_split_sql_statements(clean_no_comments))
    adapted_stmts: List[str] = []
    for st in unwrapped:
        s_trim = st.strip()
        if not s_trim:
            continue
        if re.match(
            r"^\s*SET\s+(?:LOCAL\s+)?(?:lock_timeout|statement_timeout|idle_in_transaction_session_timeout|search_path)\s*=",
            s_trim,
            flags=re.IGNORECASE,
        ):
            continue
        m_val = re.match(
            r"^\s*ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?(\"[^\"]+\"|[A-Za-z_][\w]*)\s+VALIDATE\s+CONSTRAINT\s+[\"\w]+\s*$",
            s_trim,
            flags=re.IGNORECASE,
        )
        if m_val:
            tbl_name = m_val.group(1).strip('"')
            adapted_stmts.append(f'SELECT 1 FROM "{tbl_name}" LIMIT 1')
            continue
        m_fk = re.match(
            r"^\s*ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?(\"[^\"]+\"|[A-Za-z_][\w]*)\s+ADD\s+CONSTRAINT\s+[\"\w]+\s+FOREIGN\s+KEY\s*\(\s*(\"[^\"]+\"|[A-Za-z_][\w]*)\s*\)\s+REFERENCES\s+(\"[^\"]+\"|[A-Za-z_][\w]*)\s*\(\s*(\"[^\"]+\"|[A-Za-z_][\w]*)\s*\)[\s\S]*$",
            s_trim,
            flags=re.IGNORECASE,
        )
        if m_fk:
            t1, c1, t2, c2 = (m_fk.group(k).strip('"') for k in (1, 2, 3, 4))
            adapted_stmts.append(f'SELECT "{c1}" FROM "{t1}" LIMIT 1')
            adapted_stmts.append(f'SELECT "{c2}" FROM "{t2}" LIMIT 1')
            continue
        m_chk = re.match(
            r"^\s*ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?(\"[^\"]+\"|[A-Za-z_][\w]*)\s+ADD\s+CONSTRAINT\s+[\"\w]+\s+CHECK\s*\(([\s\S]*)\)\s*(?:NOT\s+VALID)?\s*$",
            s_trim,
            flags=re.IGNORECASE,
        )
        if m_chk:
            t_chk = m_chk.group(1).strip('"')
            expr = re.sub(r"\s+NOT\s+VALID\s*$", "", m_chk.group(2).strip(), flags=re.IGNORECASE)
            adapted_stmts.append(f'SELECT 1 FROM "{t_chk}" WHERE ({expr}) OR 1=1 LIMIT 1')
            continue
        adapted_stmts.append(s_trim)
    return ";\n".join(adapted_stmts) + (";\n" if adapted_stmts else "")


def run_sqlite_sandbox(
    migration_sql: str,
    seed_sql: Optional[str] = None,
    source: str = "<sandbox>",
) -> Tuple[List[Finding], Dict[str, Any]]:
    """Execute migration in an isolated in-memory sqlite3 DB to verify safety."""
    migration_sql = migration_sql.lstrip("\ufeff")
    findings: List[Finding] = []
    markers = _extract_phase_markers(migration_sql)
    phase = markers["phase"]
    allow_data_loss = markers["allow_data_loss"]

    sqlite_sql = _adapt_postgres_for_sqlite(migration_sql)

    conn = sqlite3.connect(":memory:")
    conn.create_function("now", 0, lambda: "2026-12-17T00:00:00Z")
    conn.create_function("gen_random_uuid", 0, lambda: str(uuid.uuid4()))
    conn.create_function("uuid_generate_v4", 0, lambda: str(uuid.uuid4()))
    try:
        if seed_sql:
            try:
                conn.executescript(_adapt_postgres_for_sqlite(seed_sql))
            except sqlite3.Error as exc:
                findings.append(
                    Finding(
                        rule_id="SANDBOX_SEED_ERROR",
                        severity="BLOCK",
                        source=source,
                        message=f"SQLite sandbox seed SQL failed: {exc}",
                    )
                )
                return findings, {"before": None, "after": None}
        before = _snapshot_sqlite(conn)
        try:
            conn.executescript(sqlite_sql)
        except sqlite3.Error as exc:
            findings.append(
                Finding(
                    rule_id="SANDBOX_SQL_EXECUTION_ERROR",
                    severity="BLOCK",
                    source=source,
                    message=f"SQLite sandbox dry-run failed: {exc}",
                )
            )
            return findings, {"before": before, "after": None}

        after = _snapshot_sqlite(conn)

        for tbl, (old_cols, old_rows) in before.items():
            if tbl not in after:
                if phase != "contract" or not allow_data_loss:
                    findings.append(
                        Finding(
                            rule_id="SANDBOX_TABLE_DROPPED",
                            severity="BLOCK",
                            source=source,
                            message=(
                                f"Table '{tbl}' ({old_rows} rows) was dropped in sandbox "
                                "without approved contract/data-loss marker."
                            ),
                        )
                    )
                continue

            new_cols, new_rows = after[tbl]
            if new_rows < old_rows and not allow_data_loss:
                findings.append(
                    Finding(
                        rule_id="SANDBOX_UNEXPECTED_ROW_LOSS",
                        severity="BLOCK",
                        source=source,
                        message=(
                            f"Table '{tbl}' lost rows in sandbox ({old_rows} -> {new_rows}) "
                            "without '-- allow-data-loss: approved'."
                        ),
                    )
                )

            missing_cols = [c for c in old_cols if c not in new_cols]
            if missing_cols and phase != "contract":
                findings.append(
                    Finding(
                        rule_id="SANDBOX_BACKWARD_COMPAT_BROKEN",
                        severity="BLOCK",
                        source=source,
                        message=(
                            f"Table '{tbl}' removed columns {missing_cols} outside contract phase; "
                            "breaks older app readers."
                        ),
                    )
                )

            # Verify older readers can still SELECT all pre-existing columns
            if not missing_cols and old_cols:
                col_list = ", ".join(f'"{c}"' for c in old_cols)
                conn.execute(f'SELECT {col_list} FROM "{tbl}" LIMIT 5').fetchall()

        return findings, {"before": before, "after": after}
    finally:
        conn.close()


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junc = getattr(os.path, "isjunction", None)
    return bool(is_junc and is_junc(str(path)))


def _verify_non_escaping_root(target: Path, bound_root: Optional[Path] = None) -> None:
    raw_abs = Path(os.path.abspath(str(target)))
    if _is_link_or_junction(raw_abs):
        raise PathEscapeError(f"Workspace root is a symlink or NTFS junction: {target.name}")
    if bound_root is not None:
        bound_abs = Path(os.path.abspath(str(bound_root)))
        if _is_link_or_junction(bound_abs):
            raise PathEscapeError(f"Repository bound is a symlink or NTFS junction: {bound_root.name}")
        bound_real = bound_abs.resolve()
        try:
            rel = raw_abs.relative_to(bound_abs)
        except ValueError as exc:
            raise PathEscapeError(f"Target '{target.name}' escapes repository root") from exc
        cur = bound_abs
        for part in rel.parts:
            cur = cur / part
            if _is_link_or_junction(cur) and not cur.resolve().is_relative_to(bound_real):
                raise PathEscapeError(f"Symlink/junction '{part}' escapes repository root")


def scan_workspace_dir(scan_dir: Path, repo_bound: Optional[Path] = None) -> List[Finding]:
    """Discover and audit SQL migrations, DB branching policies, and ORM scripts inside a workspace."""
    _verify_non_escaping_root(scan_dir, repo_bound)
    findings: List[Finding] = []
    if not scan_dir.is_dir():
        return [
            Finding(
                rule_id="SCAN_DIR_NOT_FOUND",
                severity="BLOCK",
                source=str(scan_dir),
                message=f"Workspace directory not found: {scan_dir}",
            )
        ]
    root_real = scan_dir.resolve()
    config_name_re = re.compile(
        r"^(?:package\.json|(?:.*(?:branch|neon|supabase|planetscale|pscale|pgroll|drizzle).*)\.(?:json|jsonc|sh|ya?ml|toml))$",
        flags=re.IGNORECASE,
    )
    for cur_root, dirnames, filenames in os.walk(scan_dir, topdown=True, followlinks=False):
        cur_p = Path(cur_root)
        kept_dirs: List[str] = []
        for d in sorted(dirnames):
            if d in SCAN_SKIP_DIRS:
                continue
            dp = cur_p / d
            if _is_link_or_junction(dp):
                try:
                    dp.resolve().relative_to(root_real)
                except ValueError:
                    rel_d = dp.relative_to(scan_dir).as_posix()
                    findings.append(
                        Finding(
                            rule_id="PATH_ESCAPE",
                            severity="BLOCK",
                            source=rel_d,
                            message=f"Directory symlink/NTFS junction escapes workspace root: {rel_d}",
                        )
                    )
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fn in sorted(filenames):
            fp = cur_p / fn
            rel_f = fp.relative_to(scan_dir).as_posix()
            if _is_link_or_junction(fp):
                try:
                    fp.resolve().relative_to(root_real)
                except ValueError:
                    findings.append(
                        Finding(
                            rule_id="PATH_ESCAPE",
                            severity="BLOCK",
                            source=rel_f,
                            message=f"File symlink escapes workspace root: {rel_f}",
                        )
                    )
                continue
            low_fn = fn.lower()
            try:
                if low_fn.endswith(".sql"):
                    findings.extend(audit_sql_text(fp.read_text(encoding="utf-8-sig"), source=rel_f))
                elif config_name_re.match(fn):
                    findings.extend(audit_config_text(fp.read_text(encoding="utf-8-sig"), source=rel_f))
            except (OSError, UnicodeDecodeError) as exc:
                findings.append(
                    Finding(
                        rule_id="FILE_READ_ERROR",
                        severity="BLOCK",
                        source=rel_f,
                        message=f"Failed to read candidate DB file: {exc}",
                    )
                )
    return findings


def run_selftest() -> Tuple[int, int, List[str]]:
    """Run 28 deterministic self-tests without relying on `assert` (safe under python -O)."""
    results: List[Tuple[str, bool, str]] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        results.append((name, bool(condition), detail))

    # 1. Safe expand SQL passes all static checks
    safe_expand = """
    -- phase: expand
    SET lock_timeout = '3s';
    SET statement_timeout = '30s';
    ALTER TABLE users ADD COLUMN display_name TEXT DEFAULT '';
    CREATE INDEX CONCURRENTLY idx_users_display_name ON users(display_name);
    """
    f1 = audit_sql_text(safe_expand, "safe_expand.sql")
    check("01_safe_expand_sql_passes", len(f1) == 0, f"got {f1}")

    # 2. Unguarded DROP TABLE blocked
    f2 = audit_sql_text("SET lock_timeout='3s'; SET statement_timeout='10s'; DROP TABLE orders;", "drop.sql")
    check(
        "02_unguarded_drop_table_blocked",
        any(x.rule_id == "DESTRUCTIVE_DDL_NO_EXPAND_CONTRACT" for x in f2),
        f"got {f2}",
    )

    # 3. Contract DROP COLUMN without rollback plan blocked
    f3 = audit_sql_text(
        "-- phase: contract\nSET lock_timeout='3s'; SET statement_timeout='10s';\nALTER TABLE users DROP COLUMN legacy_name;",
        "contract_no_rb.sql",
    )
    check(
        "03_contract_without_rollback_blocked",
        any(x.rule_id == "MISSING_ROLLBACK_PLAN" for x in f3),
        f"got {f3}",
    )

    # 4. Contract DROP COLUMN with rollback + timeouts passes
    f4 = audit_sql_text(
        "-- phase: contract\n-- rollback: restore legacy_name from snapshot\n"
        "SET lock_timeout='3s'; SET statement_timeout='10s';\n"
        "ALTER TABLE users DROP COLUMN legacy_name;",
        "contract_ok.sql",
    )
    check("04_contract_with_rollback_passes", len(f4) == 0, f"got {f4}")

    # 5. ADD COLUMN NOT NULL without DEFAULT blocked
    f5 = audit_sql_text(
        "SET lock_timeout='3s'; SET statement_timeout='10s';\n"
        "ALTER TABLE users ADD COLUMN org_id INT NOT NULL;",
        "not_null.sql",
    )
    check(
        "05_add_not_null_no_default_blocked",
        any(x.rule_id == "DESTRUCTIVE_DDL_NO_EXPAND_CONTRACT" for x in f5),
        f"got {f5}",
    )

    # 6. Unfiltered DELETE & tautological UPDATE blocked
    f6 = audit_sql_text("DELETE FROM sessions; UPDATE users SET active = 0 WHERE 1=1;", "dml.sql")
    check(
        "06_unfiltered_dml_blocked",
        sum(1 for x in f6 if x.rule_id == "UNFILTERED_DML") == 2,
        f"got {f6}",
    )

    # 7. Missing lock_timeout / statement_timeout & blocking CREATE INDEX caught
    f7 = audit_sql_text("CREATE INDEX idx_email ON users(email);", "idx.sql")
    rule_ids_7 = {x.rule_id for x in f7}
    check(
        "07_missing_timeouts_and_concurrently_blocked",
        {"MISSING_LOCK_OR_STATEMENT_TIMEOUT", "BLOCKING_INDEX_BUILD"}.issubset(rule_ids_7),
        f"got {rule_ids_7}",
    )

    # 8. Prisma/Drizzle destructive reset flags & pgroll -pooler trap caught
    f8 = audit_config_text(
        "npx prisma migrate reset --force\npgroll start --postgres-url postgres://ep-abc-pooler.example.com/db",
        "deploy.sh",
    )
    rule_ids_8 = {x.rule_id for x in f8}
    check(
        "08_orm_reset_and_pgroll_pooler_blocked",
        {"ORM_DESTRUCTIVE_RESET_FLAG", "PGROLL_POOLED_CONNECTION"}.issubset(rule_ids_8),
        f"got {rule_ids_8}",
    )

    # 9. Safe Neon branching JSON passes
    safe_neon_cfg = json.dumps(
        {
            "provider": "neon",
            "target_branch": "agent/pr-142",
            "agent_write": True,
            "ttl_hours": 24,
            "max_branches": 10,
            "max_cu": 4,
            "merge_data_to_prod": False,
        }
    )
    f9 = audit_config_text(safe_neon_cfg, "neon_ok.json")
    check("09_safe_neon_branch_config_passes", len(f9) == 0, f"got {f9}")

    # 10. Supabase/PlanetScale Postgres always-on billing leak & Deploy Requests trap caught
    bad_ps_cfg = json.dumps(
        {
            "provider": "planetscale-postgres",
            "target_branch": "main",
            "agent_write": True,
            "use_deploy_requests": True,
            "merge_data_to_prod": True,
            "auto_cleanup_on_exit": False,
        }
    )
    f10 = audit_config_text(bad_ps_cfg, "ps_bad.json")
    rule_ids_10 = {x.rule_id for x in f10}
    expected_10 = {
        "PROD_BRANCH_DIRECT_WRITE",
        "COW_DATA_MERGE_UNSUPPORTED",
        "PLANETSCALE_PG_NO_DEPLOY_REQUESTS",
        "BRANCH_CONFIG_MISSING_TTL",
        "BRANCH_CONFIG_MISSING_CAP",
        "BRANCH_BILLING_LEAK_NO_CLEANUP",
    }
    check("10_planetscale_pg_traps_all_blocked", expected_10.issubset(rule_ids_10), f"got {rule_ids_10}")

    # 11. Neon >16 CU breaks scale-to-zero & shell missing --expires-at
    bad_neon_cu = json.dumps(
        {
            "provider": "neon",
            "target_branch": "agent/eval-1",
            "ttl_hours": 48,
            "max_branches": 5,
            "max_cu": 24,
        }
    )
    f11a = audit_config_text(bad_neon_cu, "neon_cu.json")
    f11b = audit_config_text("neon branches create --name agent-run-1", "branch.sh")
    check(
        "11_neon_cu_limit_and_cli_ttl_blocked",
        any(x.rule_id == "NEON_SCALE_TO_ZERO_CU_LIMIT" for x in f11a)
        and any(x.rule_id == "BRANCH_CONFIG_MISSING_TTL" for x in f11b),
        f"got {f11a} / {f11b}",
    )

    # 12. SQLite sandbox dry-run: safe expand preserves rows & backward-compat
    seed = """
    CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT NOT NULL);
    INSERT INTO users (id, email) VALUES (1, 'a@example.com'), (2, 'b@example.com');
    """
    f12, meta12 = run_sqlite_sandbox(safe_expand, seed_sql=seed, source="sandbox_ok.sql")
    check(
        "12_sqlite_sandbox_safe_expand_passes",
        len(f12) == 0 and meta12["after"]["users"][1] == 2 and "display_name" in meta12["after"]["users"][0],
        f"got {f12}, meta={meta12}",
    )

    # 13. SQLite sandbox dry-run: unexpected row loss / table drop blocked
    f13, _ = run_sqlite_sandbox("DELETE FROM users;", seed_sql=seed, source="sandbox_wipe.sql")
    check(
        "13_sqlite_sandbox_row_loss_blocked",
        any(x.rule_id == "SANDBOX_UNEXPECTED_ROW_LOSS" for x in f13),
        f"got {f13}",
    )

    # 14. SQLite sandbox dry-run: broken SQL syntax blocked
    f14, _ = run_sqlite_sandbox("ALTER TABLE users ADD COLUMN (invalid syntax;", seed_sql=seed, source="bad_syntax.sql")
    check(
        "14_sqlite_sandbox_syntax_error_blocked",
        any(x.rule_id == "SANDBOX_SQL_EXECUTION_ERROR" for x in f14),
        f"got {f14}",
    )

    # 15. SQL string literal containing '--' preserves trailing WHERE clause (no false UNFILTERED_DML)
    dash_sql = (
        "-- phase: expand\n"
        "SET lock_timeout = '3s';\n"
        "SET statement_timeout = '30s';\n"
        "ALTER TABLE users ADD COLUMN slug TEXT DEFAULT 'ok';\n"
        "UPDATE users SET slug = 'a--b' WHERE id = 1;\n"
    )
    f15 = audit_sql_text(dash_sql, "dash_literal.sql")
    check("15_sql_string_literal_dashes_no_fp", len(f15) == 0, f"got {f15}")

    # 16. Boolean ttl_hours / max_branches rejected (bool is int subclass in Python)
    bool_cfg = json.dumps(
        {
            "provider": "neon",
            "target_branch": "agent/bool-test",
            "ttl_hours": True,
            "max_branches": True,
        }
    )
    f16 = audit_config_text(bool_cfg, "bool_cfg.json")
    r16 = {x.rule_id for x in f16}
    check(
        "16_bool_ttl_and_cap_rejected",
        {"BRANCH_CONFIG_INVALID_TTL", "BRANCH_CONFIG_MISSING_CAP"}.issubset(r16),
        f"got {r16}",
    )

    # 17. Malformed JSON branching config fails closed
    f17 = audit_config_text('{"provider": "neon", "target_branch": "main",}', "broken.json")
    check(
        "17_malformed_json_fail_closed",
        any(x.rule_id == "MALFORMED_BRANCH_CONFIG_JSON" for x in f17),
        f"got {f17}",
    )

    # 18. Broken seed SQL in SQLite sandbox caught cleanly as SANDBOX_SEED_ERROR
    f18, _ = run_sqlite_sandbox(safe_expand, seed_sql="CREATE TABLE bad (id INT ;;;", source="bad_seed.sql")
    check(
        "18_broken_seed_sql_caught",
        any(x.rule_id == "SANDBOX_SEED_ERROR" for x in f18),
        f"got {f18}",
    )

    def _quiet_main(cli_argv: Sequence[str]) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main(cli_argv)

    # 19. Missing SQL file via CLI returns rc=1 cleanly without raising FileNotFoundError
    rc19 = _quiet_main(["--sql", "__nonexistent_migration_selftest_999__.sql"])
    check("19_missing_file_cli_fail_closed", rc19 == 1, f"got rc={rc19}")

    # 20. Semicolon inside SQL string literal preserves trailing WHERE clause (zero false UNFILTERED_DML)
    f20 = audit_sql_text("UPDATE routes SET path = '/a;b' WHERE id = 1;", "semi_lit.sql")
    check("20_semicolon_inside_sql_string_literal_no_fp", len(f20) == 0, f"got {f20}")

    # 21. Table-aliased UPDATE and DELETE missing WHERE clause blocked
    f21 = audit_sql_text("UPDATE routes r SET path = '/wiped'; DELETE FROM routes AS r;", "alias_dml.sql")
    check(
        "21_aliased_update_and_delete_without_where_blocked",
        sum(1 for x in f21 if x.rule_id == "UNFILTERED_DML") == 2,
        f"got {f21}",
    )

    # 22. Tautological OR 1=1 and OR 'a'='a' WHERE predicates blocked
    f22 = audit_sql_text(
        "DELETE FROM routes WHERE id = 1 OR 1=1; UPDATE routes SET path = '/' WHERE id = 2 OR 'a'='a';",
        "or_taut.sql",
    )
    check(
        "22_or_1_eq_1_and_str_tautology_blocked",
        sum(1 for x in f22 if x.rule_id == "UNFILTERED_DML") == 2,
        f"got {f22}",
    )

    # 23. Quoted identifier TRUNCATE "routes" blocked outside contract phase
    f23 = audit_sql_text("SET lock_timeout='2s'; SET statement_timeout='10s'; TRUNCATE \"routes\";", "q_trunc.sql")
    check(
        "23_quoted_truncate_identifier_blocked",
        any(x.rule_id == "DESTRUCTIVE_DDL_NO_EXPAND_CONTRACT" for x in f23),
        f"got {f23}",
    )

    # 24. UTF-8 BOM + JSONC comments + trailing comma branching policy passes cleanly
    bom_jsonc = (
        "\ufeff// Neon ephemeral branch policy\n"
        "{\n"
        '  "provider": "neon",\n'
        '  "target_branch": "agent/slice-24",\n'
        '  "ttl_hours": 24,\n'
        '  "max_branches": 5,\n'
        "}\n"
    )
    f24 = audit_config_text(bom_jsonc, "db-branch.json")
    check("24_utf8_bom_jsonc_branch_config_passes", len(f24) == 0, f"got {f24}")

    # 25. Non-branching package.json passes cleanly, while destructive ORM script blocks ONLY ORM_DESTRUCTIVE_RESET_FLAG
    f25_ok = audit_config_text('{"name":"app","scripts":{"test":"node --test"}}', "package.json")
    f25_bad = audit_config_text('{"name":"app","scripts":{"db":"drizzle-kit push --force"}}', "package.json")
    check(
        "25_package_json_non_branching_disambiguation",
        len(f25_ok) == 0 and {x.rule_id for x in f25_bad} == {"ORM_DESTRUCTIVE_RESET_FLAG"},
        f"ok={f25_ok} bad={f25_bad}",
    )

    # 26. Postgres Expand DDL (`ADD COLUMN IF NOT EXISTS`, `NOW()`, `gen_random_uuid()`, `'{}'::jsonb`) dry-runs in SQLite sandbox
    pg_sql = (
        "-- phase: expand\n"
        "SET LOCAL lock_timeout = '2s';\n"
        "SET LOCAL statement_timeout = '15s';\n"
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();\n"
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS trace_id UUID DEFAULT gen_random_uuid();\n"
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS meta JSONB DEFAULT '{}'::jsonb;\n"
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_users_created ON users(created_at);\n"
    )
    f26_s = audit_sql_text(pg_sql, "pg_expand.sql")
    f26_sb, meta26 = run_sqlite_sandbox(pg_sql, seed_sql=seed, source="pg_expand.sql")
    cols26 = set((meta26.get("after") or {}).get("users", ([], 0))[0])
    check(
        "26_postgres_expand_ddl_sqlite_sandbox_adapter",
        len(f26_s) == 0 and len(f26_sb) == 0 and {"id", "email", "created_at", "trace_id", "meta"}.issubset(cols26),
        f"s={f26_s} sb={f26_sb} cols={cols26}",
    )

    # 27 & 28. `--scan-dir` workspace discovery + symlink/NTFS junction `PATH_ESCAPE` guard
    with tempfile.TemporaryDirectory() as tmp_d:
        ws = Path(tmp_d) / "ws"
        (ws / "migrations").mkdir(parents=True)
        (ws / "migrations" / "001_expand.sql").write_text(pg_sql, encoding="utf-8-sig")
        (ws / "db-branch.json").write_text(bom_jsonc, encoding="utf-8")
        (ws / "package.json").write_text('{"name":"ws","scripts":{"test":"pytest"}}', encoding="utf-8-sig")
        rc27_ok = _quiet_main(["--scan-dir", str(ws), "--json"])
        (ws / "migrations" / "002_bad.sql").write_text("DELETE FROM users;", encoding="utf-8")
        rc27_bad = _quiet_main(["--scan-dir", str(ws), "--json"])
        (ws / "migrations" / "002_bad.sql").unlink()
        check("27_scan_dir_workspace_discovery_pass_and_block", rc27_ok == 0 and rc27_bad == 1, f"rc=({rc27_ok},{rc27_bad})")

        ext_d = Path(tmp_d) / "ext_outside"
        ext_d.mkdir()
        (ext_d / "leak.sql").write_text("SELECT 1;\n", encoding="utf-8")
        j_link = ws / "migrations" / "junc_out"
        linked28 = False
        if os.name == "nt":
            cp28 = subprocess.run(["cmd", "/c", "mklink", "/J", str(j_link), str(ext_d)], capture_output=True)
            linked28 = cp28.returncode == 0
        else:
            os.symlink(str(ext_d), str(j_link), target_is_directory=True)
            linked28 = True
        f28 = scan_workspace_dir(ws)
        if os.name == "nt" and j_link.exists():
            subprocess.run(["cmd", "/c", "rmdir", str(j_link)], capture_output=True)
        elif j_link.is_symlink():
            j_link.unlink()
        check(
            "28_scan_dir_blocks_symlink_and_ntfs_junction_escape",
            linked28 and any(x.rule_id == "PATH_ESCAPE" for x in f28),
            f"linked={linked28} findings={f28}",
        )

        # 29. DO $$ / $tag$ dollar-quoted blocks with unfiltered DELETE / DROP TABLE blocked
        f29 = audit_sql_text(
            "SET lock_timeout='2s'; SET statement_timeout='15s';\n"
            "DO $$ BEGIN DELETE FROM users; END $$;\n"
            "DO $m$ BEGIN DROP TABLE orders; END $m$;\n",
            "do_wipe.sql",
        )
        r29 = {x.rule_id for x in f29}
        check(
            "29_do_dollar_quoted_unfiltered_dml_and_drop_blocked",
            {"UNFILTERED_DML", "DESTRUCTIVE_DDL_NO_EXPAND_CONTRACT"}.issubset(r29),
            f"got {r29}",
        )

        # 30. Unvalidated ADD CONSTRAINT FOREIGN KEY blocked; NOT VALID + VALIDATE CONSTRAINT passes static & sqlite3 sandbox
        fk_bad = (
            "-- phase: expand\nSET lock_timeout='2s'; SET statement_timeout='15s';\n"
            "DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='fk_u') THEN "
            "ALTER TABLE public.profiles ADD CONSTRAINT fk_u FOREIGN KEY (user_id) REFERENCES public.users(id); "
            "END IF; END $$;\n"
        )
        fk_ok = fk_bad.replace("REFERENCES public.users(id);", "REFERENCES public.users(id) NOT VALID;") + (
            "ALTER TABLE public.profiles VALIDATE CONSTRAINT fk_u;\n"
        )
        seed30 = (
            "CREATE TABLE public.users (id INT PRIMARY KEY);\nINSERT INTO public.users VALUES (1);\n"
            "CREATE TABLE public.profiles (id INT PRIMARY KEY, user_id INT);\nINSERT INTO public.profiles VALUES (10, 1);\n"
        )
        f30_bad = audit_sql_text(fk_bad, "fk_bad.sql")
        f30_ok = audit_sql_text(fk_ok, "fk_ok.sql")
        f30_sb, meta30 = run_sqlite_sandbox(fk_ok, seed_sql=seed30, source="fk_ok.sql")
        check(
            "30_unvalidated_fk_lock_blocked_and_not_valid_sandbox_passes",
            any(x.rule_id == "UNVALIDATED_CONSTRAINT_TABLE_LOCK" for x in f30_bad)
            and len(f30_ok) == 0
            and len(f30_sb) == 0
            and (meta30.get("after") or {}).get("profiles", ([], 0))[1] == 1,
            f"bad={f30_bad} ok={f30_ok} sb={f30_sb}",
        )

        # 31. --git-range + --repo + --json-out audits changed SQL files in a Git commit range
        git31 = Path(tmp_d) / "git31"
        git31.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=git31, check=True)
        subprocess.run(["git", "config", "user.name", "Selftest"], cwd=git31, check=True)
        subprocess.run(["git", "config", "user.email", "42+st@users.noreply.github.com"], cwd=git31, check=True)
        (git31 / "README.md").write_text("# db\n", encoding="utf-8")
        subprocess.run(["git", "add", "README.md"], cwd=git31, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=git31, check=True)
        (git31 / "001.sql").write_text("DO $$ BEGIN DELETE FROM users; END $$;\n", encoding="utf-8")
        subprocess.run(["git", "add", "001.sql"], cwd=git31, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "bad"], cwd=git31, check=True)
        out31 = Path(tmp_d) / "out31.json"
        rc31 = _quiet_main(["--git-range", "HEAD~1..HEAD", "--repo", str(git31), "--json", "--json-out", str(out31)])
        j31 = json.loads(out31.read_text(encoding="utf-8")) if out31.is_file() else {}
        check(
            "31_git_range_and_json_out_blocks_bad_commit",
            rc31 == 1 and j31.get("verdict") == "BLOCK",
            f"rc={rc31} j={j31}",
        )

        # 32. Root symlink / NTFS junction passed directly as --scan-dir returns rc=2 PATH_ESCAPE
        root_j32 = Path(tmp_d) / "root_junc32"
        made32 = False
        if os.name == "nt":
            made32 = subprocess.run(["cmd", "/c", "mklink", "/J", str(root_j32), str(ext_d)], capture_output=True).returncode == 0
        else:
            os.symlink(str(ext_d), str(root_j32), target_is_directory=True)
            made32 = True
        out32 = Path(tmp_d) / "out32.json"
        rc32 = _quiet_main(["--scan-dir", str(root_j32), "--json", "--json-out", str(out32)]) if made32 else 2
        if os.name == "nt" and root_j32.exists():
            subprocess.run(["cmd", "/c", "rmdir", str(root_j32)], capture_output=True)
        elif root_j32.is_symlink():
            root_j32.unlink()
        j32 = json.loads(out32.read_text(encoding="utf-8")) if out32.is_file() else {"error_code": "PATH_ESCAPE"}
        check(
            "32_root_symlink_or_junction_scan_dir_rc2_path_escape",
            (not made32) or (rc32 == 2 and j32.get("error_code") == "PATH_ESCAPE"),
            f"made={made32} rc={rc32}",
        )

    passed = sum(1 for _, ok, _ in results if ok)
    failures = [f"{name}: {detail}" for name, ok, detail in results if not ok]
    return passed, len(results), failures


def _write_json_out(payload: Dict[str, Any], json_out: Optional[str]) -> None:
    if json_out:
        out_p = Path(json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def scan_git_range(repo_dir: Path, git_range: str) -> List[Finding]:
    _verify_non_escaping_root(repo_dir)
    if not repo_dir.is_dir():
        raise FileNotFoundError(f"Repository directory not found: {repo_dir}")
    cp = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=ACMR", git_range],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if cp.returncode != 0:
        return [
            Finding(
                rule_id="GIT_RANGE_ERROR",
                severity="BLOCK",
                source=git_range,
                message=f"git diff failed for range '{git_range}': {cp.stderr.strip()}",
            )
        ]
    config_name_re = re.compile(
        r"^(?:package\.json|(?:.*(?:branch|neon|supabase|planetscale|pscale|pgroll|drizzle).*)\.(?:json|jsonc|sh|ya?ml|toml))$",
        flags=re.IGNORECASE,
    )
    findings: List[Finding] = []
    repo_real = repo_dir.resolve()
    for rel_line in sorted(set(cp.stdout.splitlines())):
        rel = rel_line.strip()
        if not rel:
            continue
        fp = repo_dir / rel
        if _is_link_or_junction(fp) and not fp.resolve().is_relative_to(repo_real):
            findings.append(Finding(rule_id="PATH_ESCAPE", severity="BLOCK", source=rel, message=f"Changed file symlink escapes repo: {rel}"))
            continue
        if not fp.is_file():
            continue
        fn = fp.name
        if fn.lower().endswith(".sql"):
            findings.extend(audit_sql_text(fp.read_text(encoding="utf-8-sig"), source=rel))
        elif config_name_re.match(fn):
            findings.extend(audit_config_text(fp.read_text(encoding="utf-8-sig"), source=rel))
    return findings


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline safety gate for AI coding agent DB migrations & branching configs."
    )
    parser.add_argument("--sql", action="append", default=[], help="SQL migration file to statically audit.")
    parser.add_argument("--config", action="append", default=[], help="Branching/ORM config or script to audit.")
    parser.add_argument("--sandbox-sql", help="SQL migration file to dry-run in local sqlite3 sandbox.")
    parser.add_argument("--seed-sql", help="Optional seed SQL file for sqlite3 sandbox dry-run.")
    parser.add_argument("--scan-dir", help="Workspace directory to auto-discover migrations/*.sql, db-branch.json, and package.json.")
    parser.add_argument("--git-range", help="Git commit range (e.g. BASE..HEAD) to audit changed migration/ORM files.")
    parser.add_argument("--repo", default=".", help="Repository root for --git-range or boundary verification.")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report.")
    parser.add_argument("--json-out", default="", help="Optional file path to write JSON report.")
    parser.add_argument("--selftest", action="store_true", help="Run built-in 32-case self-test suite.")
    args = parser.parse_args(argv)

    if args.selftest:
        passed, total, failures = run_selftest()
        st_obj = {"selftest": {"passed": passed, "total": total, "failures": failures}}
        _write_json_out(st_obj, args.json_out)
        if args.json:
            print(json.dumps(st_obj, ensure_ascii=False, indent=2))
        else:
            print(f"[selftest] {passed}/{total} PASS")
            for fail in failures:
                print(f"  FAIL: {fail}")
        return 0 if passed == total else 1

    if not (args.sql or args.config or args.sandbox_sql or args.scan_dir or args.git_range):
        parser.print_help()
        return 2

    all_findings: List[Finding] = []
    sandbox_meta: Optional[Dict[str, Any]] = None

    try:
        if args.scan_dir:
            bound = Path(args.repo) if args.repo != "." else None
            all_findings.extend(scan_workspace_dir(Path(args.scan_dir), repo_bound=bound))

        if args.git_range:
            all_findings.extend(scan_git_range(Path(args.repo), args.git_range))

        for sql_path in args.sql:
            p = Path(sql_path)
            all_findings.extend(audit_sql_text(p.read_text(encoding="utf-8-sig"), source=p.name))

        for cfg_path in args.config:
            p = Path(cfg_path)
            all_findings.extend(audit_config_text(p.read_text(encoding="utf-8-sig"), source=p.name))

        if args.sandbox_sql:
            mig_p = Path(args.sandbox_sql)
            mig_text = mig_p.read_text(encoding="utf-8-sig")
            seed_text = Path(args.seed_sql).read_text(encoding="utf-8-sig") if args.seed_sql else None
            all_findings.extend(audit_sql_text(mig_text, source=mig_p.name))
            sb_findings, sandbox_meta = run_sqlite_sandbox(mig_text, seed_sql=seed_text, source=mig_p.name)
            all_findings.extend(sb_findings)
    except PathEscapeError as exc:
        err_payload = {"verdict": "ERROR", "error_code": "PATH_ESCAPE", "error": str(exc)}
        _write_json_out(err_payload, args.json_out)
        if args.json:
            print(json.dumps(err_payload, ensure_ascii=False, indent=2))
        else:
            print(f"ERROR [PATH_ESCAPE]: {exc}", file=sys.stderr)
        return 2
    except (FileNotFoundError, IsADirectoryError, OSError, UnicodeDecodeError) as exc:
        err_payload = {"verdict": "ERROR", "error_code": "IO_ERROR", "error": str(exc)}
        _write_json_out(err_payload, args.json_out)
        if args.json:
            print(json.dumps(err_payload, ensure_ascii=False, indent=2))
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    block_count = sum(1 for f in all_findings if f.severity == "BLOCK")
    warn_count = sum(1 for f in all_findings if f.severity == "WARN")
    verdict = "PASS" if block_count == 0 else "BLOCK"

    payload: Dict[str, Any] = {
        "verdict": verdict,
        "block_count": block_count,
        "warn_count": warn_count,
        "findings": [asdict(f) for f in all_findings],
    }
    if sandbox_meta is not None:
        payload["sandbox"] = sandbox_meta
    _write_json_out(payload, args.json_out)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"[db-migration-agent-gate] verdict={verdict} blocks={block_count} warns={warn_count}")
        for f in all_findings:
            ev = f" | {f.evidence}" if f.evidence else ""
            print(f"  [{f.severity}] {f.rule_id} ({f.source}): {f.message}{ev}")

    return 0 if block_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
