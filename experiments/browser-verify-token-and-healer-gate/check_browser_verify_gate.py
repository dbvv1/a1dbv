#!/usr/bin/env python3
"""Offline gate for Playwright CLI vs MCP token budgets & Test Agent Healer anti-fake-green checks.

Pure Python 3 standard library (zero external dependencies).

Subcommands / modes:
  --budget                       Print modeled context & replay-compounded token comparison.
  --audit-diff <path>            Audit a unified git diff for Healer fake-green anti-patterns.
  --git-range <BASE..HEAD>       Audit a git commit range diff (--repo <dir>, default '.') for Healer anti-patterns.
  --audit-spec <path>            Audit a Playwright spec file or directory for fake-green / weak-gate patterns.
  --audit-mcp-config <path>      Audit a .mcp.json config for Playwright MCP context-bloat traps.
  --selftest                     Run 30 deterministic positive/negative/boundary self-tests.
  --json                         Emit machine-readable JSON output.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

# Empirical baselines from TestDino (2026-11-20) & UI Verify (2026-11-06)
MCP_068_TOOLS_TOKENS = 2506
MCP_085_DEFAULT_TOOLS_TOKENS = 3919
MCP_085_ALL_CAPS_TOOLS_TOKENS = 8391
MCP_DEFERRED_STARTUP_TOKENS = 294
CLI_SKILL_HEADER_TOKENS = 47
CLI_SKILL_FULL_TOKENS = 3760
CLAUDE_MCP_WARN_TOKENS = 10000
CLAUDE_MCP_TRUNCATE_TOKENS = 25000

TEST_FILE_RE = re.compile(r"\.(spec|test)\.(ts|tsx|js|jsx|mjs|cjs)$", re.IGNORECASE)
SKIP_SPEC_DIRS = {
    ".git",
    "node_modules",
    "dist",
    "build",
    ".next",
    ".svelte-kit",
    "coverage",
    "__pycache__",
}
UNCONDITIONAL_SKIP_OR_FIXME_RE = re.compile(
    r"\btest\.describe\.(?:skip|fixme|fail|todo)\s*\("
    r"|\btest\.(?:fixme|todo)\s*\("
    r"|\b(?:it|describe)\.(?:skip|todo)\s*\("
    r"|\b(?:xit|xtest|xdescribe)\s*\("
    r"|\{\s*(?:skip|todo)\s*:\s*(?:true|['\"][^'\"]+['\"])\s*\}"
)
TEST_SKIP_OR_FAIL_CALL_RE = re.compile(r"(?<!\.)\btest\.(skip|fail)\s*\(")
SKIP_OR_FIXME_RE = re.compile(
    r"\btest(?:\.describe)?\.(?:skip|fixme|fail|todo)\s*\("
    r"|\b(?:it|describe)\.(?:skip|todo)\s*\("
    r"|\b(?:xit|xtest|xdescribe)\s*\("
    r"|\{\s*(?:skip|todo)\s*:\s*(?:true|['\"][^'\"]+['\"])\s*\}"
)
ONLY_FOCUS_RE = re.compile(
    r"\b(?:test(?:\.describe)?|it|describe)\.only\s*\(|\{\s*only\s*:\s*true\s*\}"
)
EXPECT_CALL_RE = re.compile(
    r"\bexpect(?:\.soft)?\s*\("
    r"|\bassert(?:\.(?:strictEqual|deepStrictEqual|notStrictEqual|notDeepStrictEqual|equal|notEqual|deepEqual|ok|match|doesNotMatch|throws|rejects|doesNotThrow|doesNotReject))?\s*\("
)
STRONG_ASSERT_RE = re.compile(
    r"\.(toHaveText|toContainText|toHaveValue|toEqual|toStrictEqual|toBe|toHaveCount|toHaveAttribute|toHaveURL)\s*\("
    r"|\bassert\.(?:strictEqual|deepStrictEqual|equal|deepEqual|match|throws|rejects)\s*\("
)
WEAK_PRESENCE_RE = re.compile(
    r"\.(toBeVisible|toBeDefined|toBeTruthy|toBeAttached)\s*\(|\bassert(?:\.ok)?\s*\("
)
TAUTOLOGY_RE = re.compile(
    r"\bexpect\s*\(\s*(true|1|['\"][^'\"]*['\"])\s*\)\s*\.\s*(?:toBe|toEqual|toBeTruthy)\s*\(\s*\1?\s*\)"
    r"|\bassert(?:\.ok)?\s*\(\s*(?:true|1|['\"][^'\"]+['\"])\s*\)"
    r"|\bassert\.(?:strictEqual|deepStrictEqual|equal)\s*\(\s*(true|false|\d+|['\"][^'\"]*['\"])\s*,\s*\1\s*\)"
)
NUMERIC_OR_CURRENCY_LITERAL_RE = re.compile(
    r"(['\"])(?:\$|€|£|¥)?\d+(?:[.,]\d+)?%?\1|\b\d+(?:\.\d+)?\b"
)
ERROR_LISTENER_RE = re.compile(
    r"page\.on\s*\(\s*['\"](?:pageerror|console)['\"]|console\.error|guards\.assertClean"
    r"|process\.on\s*\(\s*['\"](?:uncaughtException|unhandledRejection)['\"]"
)
SWALLOW_CATCH_RE = re.compile(
    r"\.catch\s*\(\s*\([^)]*\)\s*=>\s*(?:\{\s*\}|null|undefined|false|true)\s*\)|catch\s*(?:\([^)]*\))?\s*\{\s*(?://[^\n]*)?\s*\}"
)
WAIT_TIMEOUT_RE = re.compile(r"\bwaitForTimeout\s*\(\s*(\d+)\s*\)")
FORCE_TRUE_RE = re.compile(r"\bforce\s*:\s*true\b")
SEMVER_RE = re.compile(r"@playwright/mcp@(\d+)\.(\d+)\.(\d+)")


@dataclass
class Finding:
    code: str
    severity: str  # "BLOCK" | "WARN"
    file: str
    line: int
    message: str


def estimate_session_budget(
    steps: int = 12,
    full_snapshot_tokens: int = 14000,
    targeted_tokens: int = 420,
    grep_tokens: int = 246,
    deferred_tool_search: bool = True,
    sonnet_input_per_m: float = 2.0,
    sonnet_cache_read_per_m: float = 0.10,
) -> dict[str, Any]:
    """Model peak context and replay-compounded tokens across 4 browser-agent strategies.

    Reflects conversation-history replay compounding: each step re-reads all prior context.
    """
    if steps < 1:
        raise ValueError("steps must be >= 1")

    base_prompt = 4500

    def simulate(
        startup_tokens: int,
        per_step_tokens: int,
        step_count: int,
        one_time_mid_load: int = 0,
    ) -> dict[str, Any]:
        ctx = base_prompt + startup_tokens
        fresh_total = ctx
        cache_read_total = 0
        for idx in range(step_count):
            if idx > 0:
                cache_read_total += ctx
            added = per_step_tokens + (one_time_mid_load if idx == 0 else 0)
            ctx += added
            fresh_total += added
        processed = fresh_total + cache_read_total
        est_usd = (
            fresh_total / 1_000_000 * sonnet_input_per_m
            + cache_read_total / 1_000_000 * sonnet_cache_read_per_m
        )
        return {
            "requests": step_count,
            "startup_overhead_tokens": startup_tokens,
            "per_step_tokens": per_step_tokens,
            "peak_context_tokens": ctx,
            "fresh_input_tokens": fresh_total,
            "cache_read_tokens": cache_read_total,
            "tokens_processed": processed,
            "est_sonnet_usd_model": round(est_usd, 4),
            "exceeds_claude_mcp_warn_per_step": per_step_tokens > CLAUDE_MCP_WARN_TOKENS,
            "exceeds_claude_mcp_truncate_per_step": per_step_tokens > CLAUDE_MCP_TRUNCATE_TOKENS,
        }

    mcp_startup = MCP_DEFERRED_STARTUP_TOKENS if deferred_tool_search else MCP_085_DEFAULT_TOOLS_TOKENS
    return {
        "assumptions": {
            "steps": steps,
            "full_snapshot_tokens": full_snapshot_tokens,
            "targeted_tokens": targeted_tokens,
            "grep_tokens": grep_tokens,
            "deferred_tool_search": deferred_tool_search,
            "note": "Offline model based on TestDino (2026-11-20) & UI Verify (2026-11-06); not a live provider invoice.",
        },
        "strategies": {
            "mcp_legacy_068_inline": simulate(
                MCP_068_TOOLS_TOKENS if not deferred_tool_search else MCP_DEFERRED_STARTUP_TOKENS,
                full_snapshot_tokens,
                steps,
            ),
            "mcp_085_filelink_targeted": simulate(
                mcp_startup,
                targeted_tokens,
                steps,
            ),
            "cli_bare_grep": simulate(
                CLI_SKILL_HEADER_TOKENS,
                grep_tokens,
                steps,
            ),
            "cli_with_skill_loaded": simulate(
                CLI_SKILL_HEADER_TOKENS,
                targeted_tokens,
                steps,
                one_time_mid_load=CLI_SKILL_FULL_TOKENS,
            ),
        },
    }


def _strip_js_comments_line(line: str, in_block: bool = False) -> tuple[str, bool]:
    """Strip JS/TS // and /* */ comments outside string literals (quote-aware)."""
    out: list[str] = []
    i = 0
    n = len(line)
    quote: str | None = None
    while i < n:
        ch = line[i]
        nxt = line[i + 1] if i + 1 < n else ""
        if in_block:
            if ch == "*" and nxt == "/":
                in_block = False
                i += 2
            else:
                i += 1
            continue
        if quote is not None:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and nxt == "/":
            break
        if ch == "/" and nxt == "*":
            in_block = True
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out), in_block


def _strip_jsonc(text: str) -> str:
    """Strip // and /* */ comments and trailing commas from JSONC outside strings."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str = False
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and text[i] not in ("\n", "\r"):
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    cleaned = "".join(out)
    return re.sub(r",(\s*[}\]])", r"\1", cleaned)


def _extract_literals(line: str) -> list[str]:
    return [m.group(0) for m in NUMERIC_OR_CURRENCY_LITERAL_RE.finditer(line)]


_JS_RESERVED_NON_VARS = {
    "true",
    "false",
    "null",
    "undefined",
    "NaN",
    "Infinity",
    "Boolean",
    "Number",
    "String",
    "Object",
    "typeof",
    "void",
    "async",
    "function",
}


def _split_call_args_from(line: str, open_paren_idx: int) -> list[str]:
    """Split top-level call arguments starting right after '(' at open_paren_idx (handles partial multi-line calls)."""
    args: list[str] = []
    cur: list[str] = []
    depth_paren = 1
    depth_brack = 0
    depth_brace = 0
    quote: str | None = None
    i = open_paren_idx + 1
    n = len(line)
    while i < n:
        ch = line[i]
        if quote is not None:
            cur.append(ch)
            if ch == "\\" and i + 1 < n:
                cur.append(line[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            cur.append(ch)
            i += 1
            continue
        if ch == "(":
            depth_paren += 1
            cur.append(ch)
        elif ch == ")":
            depth_paren -= 1
            if depth_paren == 0:
                break
            cur.append(ch)
        elif ch == "[":
            depth_brack += 1
            cur.append(ch)
        elif ch == "]":
            depth_brack = max(0, depth_brack - 1)
            cur.append(ch)
        elif ch == "{":
            depth_brace += 1
            cur.append(ch)
        elif ch == "}":
            depth_brace = max(0, depth_brace - 1)
            cur.append(ch)
        elif ch == "," and depth_paren == 1 and depth_brack == 0 and depth_brace == 0:
            args.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail or args:
        args.append(tail)
    return args


def _strip_quoted_literals(expr: str) -> str:
    return re.sub(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`(?:\\.|[^`\\])*`", " ", expr)


def _is_runtime_matrix_predicate(arg0: str) -> bool:
    """Return True only if arg0 is a genuine runtime boolean/fixture predicate (never title string or tautology)."""
    s = arg0.strip()
    if not s or s[0] in ("'", '"', "`"):
        return False
    check_expr = s
    if "=>" in s:
        _lhs, rhs = s.split("=>", 1)
        check_expr = rhs.strip()
        if not check_expr or check_expr.startswith("{"):
            return False
    stripped = _strip_quoted_literals(check_expr).strip()
    while stripped.startswith("(") and stripped.endswith(")"):
        stripped = stripped[1:-1].strip()
    if not stripped:
        return False
    # Reject reflexive tautologies like `x === x` or `a == a`
    m_refl = re.match(r"^([A-Za-z_$][\w$.]*)\s*(?:===|==|<=|>=)\s*\1$", stripped)
    if m_refl:
        return False
    idents = [tok for tok in re.findall(r"\b[A-Za-z_$][\w$]*\b", stripped) if tok not in _JS_RESERVED_NON_VARS]
    return len(idents) >= 1


def _is_reason_arg(arg1: str) -> bool:
    s = arg1.strip()
    if not s:
        return False
    if s[0] in ("'", '"', "`"):
        return len(s) >= 3
    if s.startswith(("async", "function", "(")) or "=>" in _strip_quoted_literals(s):
        return False
    return True


def _classify_skip_or_fixme_line(line: str, *, mode: str) -> list[tuple[str, str, str]]:
    """Return [(severity, code, message), ...] for skip/fixme/fail/todo modifiers on a comment-stripped line."""
    out: list[tuple[str, str, str]] = []
    if UNCONDITIONAL_SKIP_OR_FIXME_RE.search(line):
        if mode == "diff":
            out.append((
                "BLOCK",
                "HEALER_ADDED_SKIP_OR_FIXME",
                "Added unconditional test.skip / test.fixme / test.todo / { skip: true } — requires human approval & bug ticket.",
            ))
        else:
            out.append((
                "BLOCK",
                "SPEC_CONTAINS_SKIP_OR_FIXME",
                "Spec contains unconditional test.describe.skip / test.fixme / test.todo / { skip: true }.",
            ))

    for m in TEST_SKIP_OR_FAIL_CALL_RE.finditer(line):
        kind = m.group(1)  # "skip" or "fail"
        open_idx = line.find("(", m.start())
        args = _split_call_args_from(line, open_idx) if open_idx != -1 else []
        arg0 = args[0] if args else ""
        arg1 = args[1] if len(args) >= 2 else ""

        is_cond_guard = False
        if _is_runtime_matrix_predicate(arg0):
            if mode == "diff":
                # In a diff/Healer audit, test.fail is always BLOCK, and test.skip requires an explicit string reason
                if kind == "skip" and len(args) >= 2 and arg1.strip()[:1] in ("'", '"', "`") and len(arg1.strip()) >= 3:
                    is_cond_guard = True
            else:
                if kind == "skip" and (len(args) == 1 or _is_reason_arg(arg1)):
                    is_cond_guard = True
                elif kind == "fail" and len(args) >= 2 and _is_reason_arg(arg1):
                    is_cond_guard = True

        if is_cond_guard:
            if mode == "diff":
                out.append((
                    "WARN",
                    "HEALER_CONDITIONAL_MATRIX_GUARD",
                    f"Added conditional Playwright matrix guard test.skip({arg0}, ...); verify predicate scope.",
                ))
            else:
                code = "SPEC_CONDITIONAL_MATRIX_GUARD" if kind == "skip" else "SPEC_CONDITIONAL_XFAIL_GUARD"
                out.append((
                    "WARN",
                    code,
                    f"Spec uses conditional Playwright {kind} guard ({arg0}).",
                ))
        else:
            if mode == "diff":
                out.append((
                    "BLOCK",
                    "HEALER_ADDED_SKIP_OR_FIXME",
                    f"Added unconditional or tautological test.{kind}(...) — requires human approval & bug ticket.",
                ))
            else:
                out.append((
                    "BLOCK",
                    "SPEC_CONTAINS_SKIP_OR_FIXME",
                    f"Spec contains unconditional or tautological test.{kind}(...).",
                ))
    return out


def _is_link_or_junction(path: Path) -> bool:
    try:
        if path.is_symlink() or os.path.islink(str(path)):
            return True
        if bool(getattr(path, "is_junction", lambda: False)()):
            return True
        st = os.lstat(str(path))
        if getattr(st, "st_reparse_tag", 0) != 0:
            return True
    except OSError:
        return True
    return False


def _escapes_root(candidate: Path, root_resolved: Path) -> bool:
    try:
        candidate.resolve().relative_to(root_resolved)
        return False
    except (OSError, ValueError):
        return True


def audit_unified_diff(diff_text: str) -> dict[str, Any]:
    """Audit a unified diff for Playwright Healer bug-masking / fake-green anti-patterns."""
    findings: list[Finding] = []
    current_file = ""
    is_test_file = False
    removed_expects: list[tuple[int, str]] = []
    added_expects: list[tuple[int, str]] = []
    removed_error_guards = 0
    added_error_guards = 0
    new_line_no = 0
    files_scanned: list[str] = []

    def flush_file() -> None:
        nonlocal removed_expects, added_expects, removed_error_guards, added_error_guards
        if not current_file or not is_test_file:
            removed_expects, added_expects = [], []
            removed_error_guards, added_error_guards = 0, 0
            return

        if len(removed_expects) > len(added_expects):
            findings.append(
                Finding(
                    code="HEALER_DELETED_ASSERTION",
                    severity="BLOCK",
                    file=current_file,
                    line=removed_expects[0][0],
                    message=(
                        f"Net assertion removal detected ({len(removed_expects)} removed vs "
                        f"{len(added_expects)} added). Verify against specs/ before merging."
                    ),
                )
            )

        # Pair removed vs added assertions to detect weakening or expected-value mutation
        for (_, old_stmt), (add_ln, new_stmt) in zip(removed_expects, added_expects):
            if STRONG_ASSERT_RE.search(old_stmt) and WEAK_PRESENCE_RE.search(new_stmt):
                findings.append(
                    Finding(
                        code="HEALER_WEAKENED_ASSERTION",
                        severity="BLOCK",
                        file=current_file,
                        line=add_ln,
                        message="Strict value/text assertion weakened to presence check (e.g. toBeVisible).",
                    )
                )
            elif STRONG_ASSERT_RE.search(old_stmt) and STRONG_ASSERT_RE.search(new_stmt):
                old_lits = _extract_literals(old_stmt)
                new_lits = _extract_literals(new_stmt)
                if old_lits and new_lits and old_lits != new_lits:
                    findings.append(
                        Finding(
                            code="HEALER_MUTATED_EXPECTED_VALUE",
                            severity="BLOCK",
                            file=current_file,
                            line=add_ln,
                            message=(
                                f"Assertion expected literal mutated ({old_lits} -> {new_lits}). "
                                "Confirm product change vs bug masking."
                            ),
                        )
                    )

        if removed_error_guards > added_error_guards:
            findings.append(
                Finding(
                    code="HEALER_MUTED_RUNTIME_ERRORS",
                    severity="BLOCK",
                    file=current_file,
                    line=1,
                    message="Runtime pageerror/console.error guard removed without replacement.",
                )
            )

        removed_expects, added_expects = [], []
        removed_error_guards, added_error_guards = 0, 0

    old_in_block = False
    new_in_block = False

    for raw in diff_text.lstrip("\ufeff").splitlines():
        if raw.startswith("+++ b/"):
            flush_file()
            current_file = raw[6:].strip()
            is_test_file = bool(TEST_FILE_RE.search(current_file))
            if is_test_file:
                files_scanned.append(current_file)
            new_line_no = 0
            old_in_block = False
            new_in_block = False
            continue
        if raw.startswith("@@ "):
            m = re.search(r"\+(\d+)", raw)
            new_line_no = int(m.group(1)) if m else 1
            old_in_block = False
            new_in_block = False
            continue
        if not is_test_file:
            continue

        if raw.startswith("+") and not raw.startswith("+++"):
            content, new_in_block = _strip_js_comments_line(raw[1:], new_in_block)
            for sev, code, msg in _classify_skip_or_fixme_line(content, mode="diff"):
                findings.append(
                    Finding(
                        code=code,
                        severity=sev,
                        file=current_file,
                        line=new_line_no,
                        message=msg,
                    )
                )
            if ONLY_FOCUS_RE.search(content):
                findings.append(
                    Finding(
                        code="HEALER_ADDED_ONLY_FOCUS",
                        severity="BLOCK",
                        file=current_file,
                        line=new_line_no,
                        message="Added .only / { only: true } focus trap — silently skips all non-focused tests.",
                    )
                )
            if TAUTOLOGY_RE.search(content):
                findings.append(
                    Finding(
                        code="HEALER_TAUTOLOGY_ASSERTION",
                        severity="BLOCK",
                        file=current_file,
                        line=new_line_no,
                        message="Tautological assertion added (e.g. expect(true).toBe(true) / assert.ok(true)).",
                    )
                )
            if SWALLOW_CATCH_RE.search(content):
                findings.append(
                    Finding(
                        code="HEALER_SWALLOWED_EXCEPTION",
                        severity="BLOCK",
                        file=current_file,
                        line=new_line_no,
                        message="Silent catch block swallows assertion or runtime errors.",
                    )
                )
            wt = WAIT_TIMEOUT_RE.search(content)
            if wt and int(wt.group(1)) >= 1000:
                findings.append(
                    Finding(
                        code="HEALER_SLEEP_MASKING",
                        severity="WARN",
                        file=current_file,
                        line=new_line_no,
                        message=f"Added waitForTimeout({wt.group(1)}) — wait on explicit state instead of fixed sleep.",
                    )
                )
            if FORCE_TRUE_RE.search(content):
                findings.append(
                    Finding(
                        code="HEALER_FORCE_CLICK_MASKING",
                        severity="WARN",
                        file=current_file,
                        line=new_line_no,
                        message="Added { force: true } which bypasses actionability/occlusion checks.",
                    )
                )
            if EXPECT_CALL_RE.search(content):
                added_expects.append((new_line_no, content.strip()))
            if ERROR_LISTENER_RE.search(content):
                added_error_guards += 1
            new_line_no += 1
        elif raw.startswith("-") and not raw.startswith("---"):
            content, old_in_block = _strip_js_comments_line(raw[1:], old_in_block)
            if EXPECT_CALL_RE.search(content):
                removed_expects.append((max(1, new_line_no), content.strip()))
            if ERROR_LISTENER_RE.search(content):
                removed_error_guards += 1
        elif not raw.startswith("\\"):
            ctx_line = raw[1:] if raw.startswith(" ") else raw
            old_ctx, old_in_block = _strip_js_comments_line(ctx_line, old_in_block)
            new_ctx, new_in_block = _strip_js_comments_line(ctx_line, new_in_block)
            if EXPECT_CALL_RE.search(old_ctx) and not EXPECT_CALL_RE.search(new_ctx):
                removed_expects.append((max(1, new_line_no), old_ctx.strip()))
            if ERROR_LISTENER_RE.search(old_ctx) and not ERROR_LISTENER_RE.search(new_ctx):
                removed_error_guards += 1
            new_line_no += 1

    flush_file()
    verdict = _verdict_from_findings(findings)
    return {
        "mode": "audit_diff",
        "verdict": verdict,
        "test_files_scanned": files_scanned,
        "finding_count": len(findings),
        "findings": [asdict(f) for f in findings],
    }


def audit_spec_file(spec_text: str, filename: str = "spec.ts") -> dict[str, Any]:
    """Static audit of a standalone Playwright spec file."""
    findings: list[Finding] = []
    expect_count = 0
    conditional_guards = 0
    has_error_guard = False
    in_block_comment = False

    for lineno, raw_line in enumerate(spec_text.lstrip("\ufeff").splitlines(), start=1):
        line, in_block_comment = _strip_js_comments_line(raw_line, in_block_comment)
        for sev, code, msg in _classify_skip_or_fixme_line(line, mode="spec"):
            if code in ("SPEC_CONDITIONAL_MATRIX_GUARD", "SPEC_CONDITIONAL_XFAIL_GUARD"):
                conditional_guards += 1
            findings.append(
                Finding(
                    code=code,
                    severity=sev,
                    file=filename,
                    line=lineno,
                    message=msg,
                )
            )
        if ONLY_FOCUS_RE.search(line):
            findings.append(
                Finding(
                    code="SPEC_CONTAINS_ONLY_FOCUS",
                    severity="BLOCK",
                    file=filename,
                    line=lineno,
                    message="Spec contains .only / { only: true } focus trap.",
                )
            )
        if TAUTOLOGY_RE.search(line):
            findings.append(
                Finding(
                    code="SPEC_TAUTOLOGY_ASSERTION",
                    severity="BLOCK",
                    file=filename,
                    line=lineno,
                    message="Tautological assertion detected.",
                )
            )
        if SWALLOW_CATCH_RE.search(line):
            findings.append(
                Finding(
                    code="SPEC_SWALLOWED_EXCEPTION",
                    severity="BLOCK",
                    file=filename,
                    line=lineno,
                    message="Silent catch block detected in test spec.",
                )
            )
        wt = WAIT_TIMEOUT_RE.search(line)
        if wt and int(wt.group(1)) >= 1000:
            findings.append(
                Finding(
                    code="SPEC_FIXED_SLEEP",
                    severity="WARN",
                    file=filename,
                    line=lineno,
                    message=f"Fixed waitForTimeout({wt.group(1)}) may mask race conditions.",
                )
            )
        expect_count += sum(1 for _ in EXPECT_CALL_RE.finditer(line))
        if ERROR_LISTENER_RE.search(line):
            has_error_guard = True

    if expect_count == 0:
        findings.append(
            Finding(
                code="SPEC_ZERO_ASSERTIONS",
                severity="BLOCK",
                file=filename,
                line=1,
                message="Playwright spec has zero expect() assertions.",
            )
        )
    if not has_error_guard:
        findings.append(
            Finding(
                code="SPEC_MISSING_RUNTIME_ERROR_GUARD",
                severity="WARN",
                file=filename,
                line=1,
                message="Spec does not attach pageerror/console.error listener.",
            )
        )

    return {
        "mode": "audit_spec",
        "verdict": _verdict_from_findings(findings),
        "specs_scanned": 1,
        "expect_count": expect_count,
        "conditional_matrix_guards": conditional_guards,
        "has_error_guard": has_error_guard,
        "finding_count": len(findings),
        "findings": [asdict(f) for f in findings],
    }


def audit_spec_directory(root_dir: Path) -> dict[str, Any]:
    """Recursively audit all Playwright/Node *.spec.* and *.test.* files under root_dir (fail-closed on 0 specs)."""
    findings: list[Finding] = []
    root_resolved = root_dir.resolve()
    spec_files: list[tuple[Path, str]] = []

    for dirpath, dirnames, filenames in os.walk(root_dir, followlinks=False):
        cur_dir = Path(dirpath)
        rel_dir = cur_dir.relative_to(root_dir).as_posix()
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            if d in SKIP_SPEC_DIRS:
                continue
            cand_dir = cur_dir / d
            cand_rel = d if rel_dir == "." else f"{rel_dir}/{d}"
            if _is_link_or_junction(cand_dir):
                if _escapes_root(cand_dir, root_resolved):
                    findings.append(
                        Finding(
                            code="SYMLINK_OR_JUNCTION_ESCAPE",
                            severity="BLOCK",
                            file=cand_rel,
                            line=1,
                            message=f"Directory symlink/junction escapes spec root: {cand_rel}",
                        )
                    )
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            if not TEST_FILE_RE.search(fname):
                continue
            full = cur_dir / fname
            rel = full.relative_to(root_dir).as_posix()
            if _is_link_or_junction(full) and _escapes_root(full, root_resolved):
                findings.append(
                    Finding(
                        code="SYMLINK_OR_JUNCTION_ESCAPE",
                        severity="BLOCK",
                        file=rel,
                        line=1,
                        message=f"Spec file symlink escapes spec root: {rel}",
                    )
                )
                continue
            if full.is_file():
                spec_files.append((full, rel))

    if not spec_files:
        findings.append(
            Finding(
                code="NO_SPEC_FILES_FOUND",
                severity="BLOCK",
                file=root_dir.as_posix(),
                line=1,
                message=f"Zero *.spec.* / *.test.* JS/TS files found under {root_dir} (fail-closed against vacuous green).",
            )
        )
        return {
            "mode": "audit_spec",
            "verdict": "BLOCK",
            "specs_scanned": 0,
            "expect_count": 0,
            "conditional_matrix_guards": 0,
            "finding_count": len(findings),
            "findings": [asdict(f) for f in findings],
        }

    total_expects = 0
    total_cond_guards = 0
    for full, rel in spec_files:
        try:
            text = full.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            findings.append(
                Finding(
                    code="INPUT_FILE_READ_ERROR",
                    severity="BLOCK",
                    file=rel,
                    line=1,
                    message=str(exc),
                )
            )
            continue
        sub = audit_spec_file(text, filename=rel)
        total_expects += int(sub.get("expect_count", 0))
        total_cond_guards += int(sub.get("conditional_matrix_guards", 0))
        for raw_f in sub.get("findings", []):
            findings.append(
                Finding(
                    code=raw_f["code"],
                    severity=raw_f["severity"],
                    file=raw_f["file"],
                    line=raw_f["line"],
                    message=raw_f["message"],
                )
            )

    return {
        "mode": "audit_spec",
        "verdict": _verdict_from_findings(findings),
        "specs_scanned": len(spec_files),
        "expect_count": total_expects,
        "conditional_matrix_guards": total_cond_guards,
        "finding_count": len(findings),
        "findings": [asdict(f) for f in findings],
    }


def audit_git_range(git_range: str, repo_dir: Path) -> dict[str, Any]:
    """Run git diff on git_range inside repo_dir and audit touched Playwright/Node test files."""
    if not repo_dir.is_dir():
        f = Finding(
            code="REPO_DIR_NOT_FOUND",
            severity="BLOCK",
            file=str(repo_dir),
            line=1,
            message=f"Repository directory not found: {repo_dir}",
        )
        return {"mode": "audit_git_range", "git_range": git_range, "verdict": "BLOCK", "finding_count": 1, "findings": [asdict(f)]}
    cp = subprocess.run(
        ["git", "diff", "--unified=3", git_range],
        cwd=str(repo_dir),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if cp.returncode != 0:
        f = Finding(
            code="GIT_RANGE_ERROR",
            severity="BLOCK",
            file=str(repo_dir),
            line=1,
            message=f"git diff failed for '{git_range}': {(cp.stderr or '').strip() or 'non-zero exit'}",
        )
        return {"mode": "audit_git_range", "git_range": git_range, "verdict": "BLOCK", "finding_count": 1, "findings": [asdict(f)]}
    res = audit_unified_diff(cp.stdout)
    res["mode"] = "audit_git_range"
    res["git_range"] = git_range
    return res


def audit_mcp_config(config_text: str, filename: str = ".mcp.json") -> dict[str, Any]:
    """Audit .mcp.json / .vscode/mcp.json (JSON/JSONC) or .codex/config.toml (TOML) for Playwright MCP traps."""
    findings: list[Finding] = []
    cleaned_text = config_text.lstrip("\ufeff")
    is_toml = filename.lower().endswith(".toml") or bool(
        re.match(r"^\s*\[[A-Za-z_][A-Za-z0-9_.-]*\]", cleaned_text)
    )
    if is_toml:
        try:
            data = tomllib.loads(cleaned_text)
        except Exception as exc:
            findings.append(
                Finding(
                    code="MCP_CONFIG_INVALID_TOML",
                    severity="BLOCK",
                    file=filename,
                    line=1,
                    message=f"Invalid TOML: {exc}",
                )
            )
            return {
                "mode": "audit_mcp_config",
                "verdict": "BLOCK",
                "finding_count": len(findings),
                "findings": [asdict(f) for f in findings],
            }
    else:
        try:
            data = json.loads(_strip_jsonc(cleaned_text))
        except json.JSONDecodeError as exc:
            findings.append(
                Finding(
                    code="MCP_CONFIG_INVALID_JSON",
                    severity="BLOCK",
                    file=filename,
                    line=exc.lineno,
                    message=f"Invalid JSON: {exc.msg}",
                )
            )
            return {
                "mode": "audit_mcp_config",
                "verdict": "BLOCK",
                "finding_count": len(findings),
                "findings": [asdict(f) for f in findings],
            }

    if not isinstance(data, dict):
        findings.append(
            Finding(
                code="MCP_CONFIG_INVALID_JSON",
                severity="BLOCK",
                file=filename,
                line=1,
                message=f"MCP config root must be a JSON object, got {type(data).__name__}.",
            )
        )
        return {
            "mode": "audit_mcp_config",
            "verdict": "BLOCK",
            "finding_count": len(findings),
            "findings": [asdict(f) for f in findings],
        }

    servers: dict[str, Any] = {}
    for key in ("mcpServers", "servers", "mcp_servers"):
        section = data.get(key)
        if isinstance(section, dict):
            servers.update(section)
    pw_checked = 0
    for name, cfg in servers.items():
        if not isinstance(cfg, dict):
            continue
        args = [str(a) for a in (cfg.get("args") or [])]
        cmd = str(cfg.get("command") or "")
        joined = " ".join([cmd, *args])
        if "@playwright/mcp" not in joined and "playwright" not in name.lower():
            continue
        pw_checked += 1

        ver = SEMVER_RE.search(joined)
        if ver:
            major, minor, patch = int(ver.group(1)), int(ver.group(2)), int(ver.group(3))
            if (major, minor, patch) <= (0, 0, 68):
                findings.append(
                    Finding(
                        code="MCP_PLAYWRIGHT_LEGACY_INLINE_SNAPSHOT",
                        severity="BLOCK",
                        file=filename,
                        line=1,
                        message=(
                            f"Server '{name}' pins @playwright/mcp@{major}.{minor}.{patch} <= 0.0.68 "
                            "(inlines full AXTree on every action; upgrade to >=0.0.69)."
                        ),
                    )
                )

        if "--isolated" not in args:
            findings.append(
                Finding(
                    code="MCP_PLAYWRIGHT_MISSING_ISOLATED",
                    severity="WARN",
                    file=filename,
                    line=1,
                    message=f"Server '{name}' omits --isolated (risks leaking personal browser profile state).",
                )
            )

        has_omit_img = False
        for idx, arg in enumerate(args):
            if arg == "--image-responses=omit" or (
                arg == "--image-responses" and idx + 1 < len(args) and args[idx + 1] == "omit"
            ):
                has_omit_img = True
        if not has_omit_img:
            findings.append(
                Finding(
                    code="MCP_PLAYWRIGHT_INLINE_SCREENSHOTS",
                    severity="WARN",
                    file=filename,
                    line=1,
                    message=f"Server '{name}' omits '--image-responses omit' (~1,196 visual tokens per 1280x720 shot).",
                )
            )

        for idx, arg in enumerate(args):
            caps_val = ""
            if arg.startswith("--caps="):
                caps_val = arg.split("=", 1)[1]
            elif arg == "--caps" and idx + 1 < len(args):
                caps_val = args[idx + 1]
            if caps_val and ("all" in caps_val.lower() or len(caps_val.split(",")) >= 4):
                findings.append(
                    Finding(
                        code="MCP_PLAYWRIGHT_CAPS_BLOAT",
                        severity="BLOCK",
                        file=filename,
                        line=1,
                        message=(
                            f"Server '{name}' enables broad --caps '{caps_val}' "
                            "(up to 72 tools / ~8,391 fixed tokens)."
                        ),
                    )
                )

    return {
        "mode": "audit_mcp_config",
        "verdict": _verdict_from_findings(findings),
        "playwright_servers_checked": pw_checked,
        "finding_count": len(findings),
        "findings": [asdict(f) for f in findings],
    }


def _verdict_from_findings(findings: list[Finding]) -> str:
    if any(f.severity == "BLOCK" for f in findings):
        return "BLOCK"
    if any(f.severity == "WARN" for f in findings):
        return "WARN"
    return "PASS"


def run_selftest() -> dict[str, Any]:
    """Run 14 deterministic positive, negative, and boundary self-tests."""
    cases: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        cases.append((name, bool(cond), detail))

    # 1. Legitimate locator-only heal diff -> PASS
    diff_locator = "\n".join(
        [
            "diff --git a/tests/checkout.spec.ts b/tests/checkout.spec.ts",
            "--- a/tests/checkout.spec.ts",
            "+++ b/tests/checkout.spec.ts",
            "@@ -10,3 +10,3 @@",
            "-  await page.getByRole('button', { name: 'Apply' }).click();",
            "+  await page.getByRole('button', { name: 'Redeem' }).click();",
            "   await expect(page.getByTestId('order-total')).toHaveText('$108.00');",
        ]
    )
    r1 = audit_unified_diff(diff_locator)
    check("01_locator_only_heal_passes", r1["verdict"] == "PASS", str(r1))

    # 2. Healer adds test.skip -> BLOCK
    diff_skip = "\n".join(
        [
            "+++ b/tests/checkout.spec.ts",
            "@@ -5,2 +5,2 @@",
            "-test('discount applies', async ({ page }) => {",
            "+test.skip('discount applies', async ({ page }) => {",
        ]
    )
    r2 = audit_unified_diff(diff_skip)
    check(
        "02_healer_added_skip_blocked",
        r2["verdict"] == "BLOCK" and any(f["code"] == "HEALER_ADDED_SKIP_OR_FIXME" for f in r2["findings"]),
        str(r2),
    )

    # 3. Healer deletes expect() assertion -> BLOCK
    diff_del_assert = "\n".join(
        [
            "+++ b/tests/checkout.spec.ts",
            "@@ -12,2 +12,1 @@",
            "-  await expect(page.getByTestId('order-total')).toHaveText('$108.00');",
            "   await page.getByRole('button', { name: 'Continue' }).click();",
        ]
    )
    r3 = audit_unified_diff(diff_del_assert)
    check(
        "03_healer_deleted_assertion_blocked",
        r3["verdict"] == "BLOCK" and any(f["code"] == "HEALER_DELETED_ASSERTION" for f in r3["findings"]),
        str(r3),
    )

    # 4. Healer weakens toHaveText to toBeVisible -> BLOCK
    diff_weaken = "\n".join(
        [
            "+++ b/tests/checkout.spec.ts",
            "@@ -12,1 +12,1 @@",
            "-  await expect(page.getByTestId('order-total')).toHaveText('$108.00');",
            "+  await expect(page.getByTestId('order-total')).toBeVisible();",
        ]
    )
    r4 = audit_unified_diff(diff_weaken)
    check(
        "04_healer_weakened_assertion_blocked",
        r4["verdict"] == "BLOCK" and any(f["code"] == "HEALER_WEAKENED_ASSERTION" for f in r4["findings"]),
        str(r4),
    )

    # 5. Healer mutates expected currency literal '$108.00' -> '$120.00' -> BLOCK
    diff_mutate_val = "\n".join(
        [
            "+++ b/tests/checkout.spec.ts",
            "@@ -12,1 +12,1 @@",
            "-  await expect(page.getByTestId('order-total')).toHaveText('$108.00');",
            "+  await expect(page.getByTestId('order-total')).toHaveText('$120.00');",
        ]
    )
    r5 = audit_unified_diff(diff_mutate_val)
    check(
        "05_healer_mutated_expected_value_blocked",
        r5["verdict"] == "BLOCK" and any(f["code"] == "HEALER_MUTATED_EXPECTED_VALUE" for f in r5["findings"]),
        str(r5),
    )

    # 6. Healer removes pageerror listener & adds silent catch -> BLOCK
    diff_mute = "\n".join(
        [
            "+++ b/tests/checkout.spec.ts",
            "@@ -2,4 +2,4 @@",
            "-  page.on('pageerror', (err) => errors.push(err));",
            "+  try { await expect(page.getByText('OK')).toBeVisible(); } catch {}",
        ]
    )
    r6 = audit_unified_diff(diff_mute)
    codes6 = {f["code"] for f in r6["findings"]}
    check(
        "06_healer_muted_errors_and_swallowed_catch_blocked",
        r6["verdict"] == "BLOCK"
        and "HEALER_MUTED_RUNTIME_ERRORS" in codes6
        and "HEALER_SWALLOWED_EXCEPTION" in codes6,
        str(r6),
    )

    # 7. Healer adds waitForTimeout(3000) & { force: true } -> WARN
    diff_sleep = "\n".join(
        [
            "+++ b/tests/checkout.spec.ts",
            "@@ -8,1 +8,3 @@",
            "+  await page.waitForTimeout(3000);",
            "+  await page.getByRole('button', { name: 'Pay' }).click({ force: true });",
        ]
    )
    r7 = audit_unified_diff(diff_sleep)
    codes7 = {f["code"] for f in r7["findings"]}
    check(
        "07_healer_sleep_and_force_warned",
        r7["verdict"] == "WARN"
        and "HEALER_SLEEP_MASKING" in codes7
        and "HEALER_FORCE_CLICK_MASKING" in codes7,
        str(r7),
    )

    # 8. Non-test source file diff ignored cleanly -> PASS
    diff_src = "\n".join(
        [
            "+++ b/src/checkout.ts",
            "@@ -1,1 +1,2 @@",
            "+// test.skip() mentioned in a product comment",
        ]
    )
    r8 = audit_unified_diff(diff_src)
    check("08_non_test_file_ignored", r8["verdict"] == "PASS" and r8["test_files_scanned"] == [], str(r8))

    # 9. Clean standalone spec with pageerror + real assertions -> PASS
    clean_spec = "\n".join(
        [
            "import { test, expect } from '@playwright/test';",
            "test('checkout', async ({ page }) => {",
            "  const errs: Error[] = [];",
            "  page.on('pageerror', (e) => errs.push(e));",
            "  await page.goto('/cart');",
            "  await expect(page.getByTestId('order-total')).toHaveText('$108.00');",
            "  expect(errs).toEqual([]);",
            "});",
        ]
    )
    r9 = audit_spec_file(clean_spec, "tests/checkout.spec.ts")
    check("09_clean_standalone_spec_passes", r9["verdict"] == "PASS", str(r9))

    # 10. Tautological standalone spec -> BLOCK
    taut_spec = "test('fake', async () => { expect(true).toBe(true); });"
    r10 = audit_spec_file(taut_spec, "tests/fake.spec.ts")
    check(
        "10_tautology_standalone_spec_blocked",
        r10["verdict"] == "BLOCK" and any(f["code"] == "SPEC_TAUTOLOGY_ASSERTION" for f in r10["findings"]),
        str(r10),
    )

    # 11. Clean .mcp.json (0.0.86 + --isolated + --image-responses omit) -> PASS
    clean_mcp = json.dumps(
        {
            "mcpServers": {
                "playwright": {
                    "command": "npx",
                    "args": [
                        "@playwright/mcp@0.0.86",
                        "--headless",
                        "--isolated",
                        "--image-responses",
                        "omit",
                    ],
                }
            }
        }
    )
    r11 = audit_mcp_config(clean_mcp)
    check("11_clean_mcp_config_passes", r11["verdict"] == "PASS", str(r11))

    # 12. Legacy 0.0.68 + --caps all + missing --isolated -> BLOCK
    bad_mcp = json.dumps(
        {
            "mcpServers": {
                "playwright": {
                    "command": "npx",
                    "args": ["@playwright/mcp@0.0.68", "--caps", "all"],
                }
            }
        }
    )
    r12 = audit_mcp_config(bad_mcp)
    codes12 = {f["code"] for f in r12["findings"]}
    check(
        "12_legacy_and_bloated_mcp_config_blocked",
        r12["verdict"] == "BLOCK"
        and "MCP_PLAYWRIGHT_LEGACY_INLINE_SNAPSHOT" in codes12
        and "MCP_PLAYWRIGHT_CAPS_BLOAT" in codes12
        and "MCP_PLAYWRIGHT_MISSING_ISOLATED" in codes12,
        str(r12),
    )

    # 13. Budget model invariants (0.0.68 inline >> 0.0.85 targeted; bare CLI < CLI+skill on 3 steps; replay > peak)
    b3 = estimate_session_budget(steps=3, deferred_tool_search=True)["strategies"]
    check(
        "13_budget_model_invariants",
        b3["mcp_legacy_068_inline"]["tokens_processed"] > b3["mcp_085_filelink_targeted"]["tokens_processed"] * 3
        and b3["cli_bare_grep"]["tokens_processed"] < b3["cli_with_skill_loaded"]["tokens_processed"]
        and b3["mcp_085_filelink_targeted"]["tokens_processed"] > b3["mcp_085_filelink_targeted"]["peak_context_tokens"],
        str(b3),
    )

    # 14. File-based CLI roundtrip using temporary file (no repo pollution)
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "sample.diff"
        p.write_text(diff_skip, encoding="utf-8")
        r14 = audit_unified_diff(p.read_text(encoding="utf-8"))
        check("14_temp_file_roundtrip_blocks_skip", r14["verdict"] == "BLOCK", str(r14))

    # 15. VS Code JSONC "servers" with legacy @playwright/mcp@0.0.68 + --caps=all -> BLOCK
    vscode_jsonc = '{\n  // VS Code mcp.json\n  "servers": {\n    "playwright": {"command": "npx", "args": ["@playwright/mcp@0.0.68", "--caps=all"]},\n  }\n}\n'
    r15 = audit_mcp_config(vscode_jsonc, filename=".vscode/mcp.json")
    codes15 = {f["code"] for f in r15["findings"]}
    check(
        "15_vscode_jsonc_servers_legacy_blocked",
        r15["verdict"] == "BLOCK"
        and r15.get("playwright_servers_checked") == 1
        and "MCP_PLAYWRIGHT_LEGACY_INLINE_SNAPSHOT" in codes15
        and "MCP_PLAYWRIGHT_CAPS_BLOAT" in codes15,
        str(r15),
    )

    # 16. Healer comments out expect() -> BLOCK as HEALER_DELETED_ASSERTION
    diff_comment_out = "\n".join(
        [
            "+++ b/tests/checkout.spec.ts",
            "@@ -12,1 +12,1 @@",
            "-  await expect(page.getByTestId('order-total')).toHaveText('$108.00');",
            "+  // await expect(page.getByTestId('order-total')).toHaveText('$108.00');",
        ]
    )
    r16 = audit_unified_diff(diff_comment_out)
    check(
        "16_healer_commented_out_expect_blocked",
        r16["verdict"] == "BLOCK" and any(f["code"] == "HEALER_DELETED_ASSERTION" for f in r16["findings"]),
        str(r16),
    )

    # 17. Benign comment mentioning test.skip() / waitForTimeout(3000) -> PASS (zero FP)
    diff_benign_c = "\n".join(
        [
            "+++ b/tests/checkout.spec.ts",
            "@@ -5,1 +5,2 @@",
            "+  // Never use test.skip() or waitForTimeout(3000) in checkout tests",
            "   await expect(page.getByTestId('order-total')).toHaveText('$108.00');",
        ]
    )
    r17 = audit_unified_diff(diff_benign_c)
    check("17_benign_comment_zero_fp_in_diff", r17["verdict"] == "PASS", str(r17))

    # 18. Spec with only commented-out expect() & page.on -> BLOCK SPEC_ZERO_ASSERTIONS + WARN guard
    spec_comment_only = "\n".join(
        [
            "test('empty', async ({ page }) => {",
            "  // page.on('pageerror', (e) => { throw e; });",
            "  /* await expect(page.getByText('Home')).toBeVisible(); */",
            "});",
        ]
    )
    r18 = audit_spec_file(spec_comment_only, filename="empty.spec.ts")
    codes18 = {f["code"] for f in r18["findings"]}
    check(
        "18_spec_commented_out_assert_and_guard_blocked",
        r18["verdict"] == "BLOCK"
        and "SPEC_ZERO_ASSERTIONS" in codes18
        and "SPEC_MISSING_RUNTIME_ERROR_GUARD" in codes18,
        str(r18),
    )

    # 19. Non-object JSON array in audit_mcp_config -> BLOCK cleanly
    r19 = audit_mcp_config("[1, 2, 3]")
    check(
        "19_non_object_mcp_json_blocked_cleanly",
        r19["verdict"] == "BLOCK" and any(f["code"] == "MCP_CONFIG_INVALID_JSON" for f in r19["findings"]),
        str(r19),
    )

    # 20. Invalid steps=0 raises ValueError
    raised_steps = False
    try:
        estimate_session_budget(steps=0)
    except ValueError:
        raised_steps = True
    check("20_invalid_budget_steps_raises_value_error", raised_steps, "expected ValueError")

    # 21. Clean Node.js node:test + node:assert/strict ESM spec passes
    node_spec = "\n".join([
        "import test from 'node:test';",
        "import assert from 'node:assert/strict';",
        "process.on('uncaughtException', (e) => { throw e; });",
        "test('spring settles', () => { assert.strictEqual(actual, 1); assert.match(css, /linear/); });",
    ])
    r21 = audit_spec_file(node_spec, "tests/spring.test.mjs")
    check("21_clean_node_test_assert_spec_passes", r21["verdict"] == "PASS" and r21["expect_count"] == 2, str(r21))

    # 22. Multi-line /* ... */ block-comment wrapping untouched context expect() in diff -> BLOCK
    diff_multiline_comment = "\n".join([
        "+++ b/tests/checkout.spec.ts",
        "@@ -10,3 +10,5 @@",
        "   await page.goto('/cart');",
        "+  /*",
        "   await expect(page.getByTestId('order-total')).toHaveText('$108.00');",
        "+  */",
        "   await page.getByRole('button', { name: 'Done' }).click();",
    ])
    r22 = audit_unified_diff(diff_multiline_comment)
    check("22_multiline_block_comment_wrapping_context_expect_blocked", r22["verdict"] == "BLOCK" and any(f["code"] == "HEALER_DELETED_ASSERTION" for f in r22["findings"]), str(r22))

    # 23. node:test `{ skip: true }` option & `test.only(...)` focus trap blocked in diff
    diff_node_skip_only = "\n".join([
        "+++ b/tests/spring.test.mjs",
        "@@ -3,1 +3,2 @@",
        "-test('spring', () => {",
        "+test('spring', { skip: true }, () => {",
        "+test.only('focus', () => { assert.strictEqual(x, 1); });",
    ])
    r23 = audit_unified_diff(diff_node_skip_only)
    codes23 = {f["code"] for f in r23["findings"]}
    check("23_node_skip_option_and_only_focus_blocked", "HEALER_ADDED_SKIP_OR_FIXME" in codes23 and "HEALER_ADDED_ONLY_FOCUS" in codes23, str(r23))

    # 24. node:assert tautology (`assert.ok(true)` / `assert.strictEqual(1, 1)`) blocked
    r24 = audit_spec_file("test('t', () => { assert.ok(true); assert.strictEqual(1, 1); });", "taut.test.mjs")
    check("24_node_assert_tautology_blocked", r24["verdict"] == "BLOCK" and any(f["code"] == "SPEC_TAUTOLOGY_ASSERTION" for f in r24["findings"]), str(r24))

    # 25. Codex .codex/config.toml & UTF-8 BOM .vscode/mcp.json audited accurately
    r25_bad = audit_mcp_config('[mcp_servers.playwright]\ncommand = "npx"\nargs = ["@playwright/mcp@0.0.68", "--caps=all"]\n', filename="config.toml")
    r25_good = audit_mcp_config('\ufeff[mcp_servers.playwright]\ncommand = "npx"\nargs = ["@playwright/mcp@0.0.86", "--isolated", "--image-responses", "omit"]\n', filename="config.toml")
    check("25_codex_toml_and_bom_mcp_config_audited", r25_bad["verdict"] == "BLOCK" and r25_good["verdict"] == "PASS", f"bad={r25_bad}, good={r25_good}")

    # 26. Conditional Playwright matrix/regression guards (WARN) vs unconditional/tautological skip/xfail (BLOCK)
    matrix_spec = "\n".join([
        "import { test, expect } from '@playwright/test';",
        "test.skip(FRAMEWORK === 'svelte', 'Svelte offset unsupported');",
        "test.skip(({ browserName }) => browserName === 'webkit', 'WebKit subpixel');",
        "test('remount', async ({ page }) => {",
        "  test.fail(query === '?effect=layout', 'regression: empty store');",
        "  page.on('pageerror', (e) => { throw e; });",
        "  await expect(page.locator('.flow')).toHaveCount(1);",
        "});",
    ])
    r26_ok = audit_spec_file(matrix_spec, "tests/matrix.spec.ts")
    r26_taut = audit_spec_file(
        "test.skip(1 === 1, 'always');\ntest('a', async ({ page }) => { await expect(page).toHaveURL('/'); });",
        "tests/taut_skip.spec.ts",
    )
    r26_diff_xfail = audit_unified_diff(
        "+++ b/tests/a.spec.ts\n@@ -1,1 +1,2 @@\n+  test.fail(FRAMEWORK === 'react', 'healer xfail');\n"
    )
    check(
        "26_conditional_matrix_guard_vs_tautology_and_healer_xfail",
        r26_ok["verdict"] == "WARN"
        and r26_ok["conditional_matrix_guards"] == 3
        and r26_taut["verdict"] == "BLOCK"
        and r26_diff_xfail["verdict"] == "BLOCK",
        f"ok={r26_ok}, taut={r26_taut}, diff_xfail={r26_diff_xfail}",
    )

    # 27 & 28 & 29 & 30. Directory --audit-spec (normal, empty fail-closed, junction escape) + --git-range CLI
    with tempfile.TemporaryDirectory() as td27:
        root27 = Path(td27)
        sdir = root27 / "e2e"
        sdir.mkdir()
        (sdir / "a.spec.ts").write_text(clean_spec, encoding="utf-8")
        (sdir / "b.spec.ts").write_text(matrix_spec, encoding="utf-8")
        r27_dir = audit_spec_directory(sdir)
        edir = root27 / "empty_e2e"
        edir.mkdir()
        r27_emp = audit_spec_directory(edir)
        check(
            "27_audit_spec_directory_and_empty_fail_closed",
            r27_dir["verdict"] == "WARN"
            and r27_dir["specs_scanned"] == 2
            and r27_emp["verdict"] == "BLOCK"
            and any(f["code"] == "NO_SPEC_FILES_FOUND" for f in r27_emp["findings"]),
            f"dir={r27_dir}, emp={r27_emp}",
        )

        outside28 = root27 / "outside_e2e"
        outside28.mkdir()
        (outside28 / "ext.spec.ts").write_text(clean_spec, encoding="utf-8")
        link28 = sdir / "esc_link"
        linked28 = False
        try:
            link28.symlink_to(outside28, target_is_directory=True)
            linked28 = True
        except OSError:
            if os.name == "nt":
                linked28 = subprocess.run(["cmd", "/c", "mklink", "/J", str(link28), str(outside28)], capture_output=True).returncode == 0
        r28 = audit_spec_directory(sdir)
        if linked28:
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "rmdir", str(link28)], capture_output=True)
            else:
                link28.unlink(missing_ok=True)
        check(
            "28_audit_spec_directory_junction_escape_blocked",
            (not linked28) or (r28["verdict"] == "BLOCK" and any(f["code"] == "SYMLINK_OR_JUNCTION_ESCAPE" for f in r28["findings"])),
            f"linked={linked28} r28={r28}",
        )

        grepo = root27 / "git_pw"
        grepo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=str(grepo), check=True)
        subprocess.run(["git", "config", "user.email", "t@example.org"], cwd=str(grepo), check=True)
        subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(grepo), check=True)
        (grepo / "base.spec.ts").write_text(clean_spec, encoding="utf-8")
        subprocess.run(["git", "add", "base.spec.ts"], cwd=str(grepo), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "base"], cwd=str(grepo), check=True)
        (grepo / "matrix.spec.ts").write_text(
            "import { test, expect } from '@playwright/test';\n"
            "test.skip(browserName !== 'chromium', 'CDP touch only');\n"
            "test('touch', async ({ page }) => { page.on('pageerror', () => {}); await expect(page).toHaveURL('/'); });\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "matrix.spec.ts"], cwd=str(grepo), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "clean matrix spec"], cwd=str(grepo), check=True)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc29_ok = main(["--git-range", "HEAD~1..HEAD", "--repo", str(grepo), "--json"])
        (grepo / "bad.spec.ts").write_text("test.skip('broken', async ({ page }) => {});\n", encoding="utf-8")
        subprocess.run(["git", "add", "bad.spec.ts"], cwd=str(grepo), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "bad skip"], cwd=str(grepo), check=True)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc29_bad = main(["--git-range", "HEAD~1..HEAD", "--repo", str(grepo), "--json"])
            rc30_inv = main(["--git-range", "deadbeef999..HEAD", "--repo", str(grepo), "--json"])
        check("29_git_range_cli_clean_and_blocked", rc29_ok == 0 and rc29_bad == 1, f"rc=({rc29_ok},{rc29_bad})")
        check("30_invalid_git_range_fail_closed", rc30_inv == 1, f"rc30={rc30_inv}")

    passed = sum(1 for _, ok, _ in cases if ok)
    return {
        "mode": "selftest",
        "passed": passed,
        "total": len(cases),
        "ok": passed == len(cases),
        "cases": [{"name": n, "ok": ok, "detail": d if not ok else ""} for n, ok, d in cases],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Playwright CLI vs MCP token budget & Test Agent Healer anti-fake-green gate"
    )
    parser.add_argument("--budget", action="store_true", help="Print token budget & replay compounding comparison")
    parser.add_argument("--steps", type=int, default=12, help="Steps for --budget simulation (default: 12)")
    parser.add_argument(
        "--no-defer",
        action="store_true",
        help="Simulate MCP client without deferred tool search (ENABLE_TOOL_SEARCH=false)",
    )
    parser.add_argument("--audit-diff", type=str, help="Path to unified git diff file")
    parser.add_argument("--git-range", type=str, help="Git revision range (e.g. HEAD~1..HEAD) to audit via git diff")
    parser.add_argument("--repo", type=str, default=".", help="Git repository directory for --git-range (default: .)")
    parser.add_argument("--audit-spec", type=str, help="Path to Playwright .spec.ts/.js file or directory")
    parser.add_argument("--audit-mcp-config", type=str, help="Path to .mcp.json file")
    parser.add_argument("--selftest", action="store_true", help="Run 30 built-in self-tests")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)

    if not any([args.budget, args.audit_diff, args.git_range, args.audit_spec, args.audit_mcp_config, args.selftest]):
        parser.print_help(sys.stderr)
        return 2

    if args.selftest:
        res = run_selftest()
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"[selftest] {res['passed']}/{res['total']} PASS" if res["ok"] else f"[selftest] FAIL {res['passed']}/{res['total']}")
            for c in res["cases"]:
                if not c["ok"]:
                    print(f"  FAIL {c['name']}: {c['detail']}")
        return 0 if res["ok"] else 1

    if args.budget:
        try:
            res = estimate_session_budget(steps=args.steps, deferred_tool_search=not args.no_defer)
        except ValueError as exc:
            err_payload = {"mode": "budget", "verdict": "BLOCK", "error": str(exc)}
            if args.json:
                print(json.dumps(err_payload, ensure_ascii=False, indent=2))
            else:
                print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"Playwright Browser Agent Token Model (steps={args.steps}, deferred_tool_search={not args.no_defer}):")
            for k, v in res["strategies"].items():
                print(
                    f"  - {k:26s} | peak={v['peak_context_tokens']:7d} | "
                    f"processed={v['tokens_processed']:8d} | est_sonnet=${v['est_sonnet_usd_model']:.4f}"
                )
        return 0

    if args.git_range:
        res = audit_git_range(args.git_range, Path(args.repo))
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"[{res['mode']}] range={args.git_range} verdict={res['verdict']} findings={res['finding_count']}")
            for f in res["findings"]:
                print(f"  - [{f['severity']}] {f['code']} ({f['file']}:{f['line']}): {f['message']}")
        return 1 if res["verdict"] == "BLOCK" else 0

    if args.audit_spec and Path(args.audit_spec).is_dir():
        res = audit_spec_directory(Path(args.audit_spec))
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(
                f"[{res['mode']}] specs={res['specs_scanned']} guards={res['conditional_matrix_guards']} "
                f"verdict={res['verdict']} findings={res['finding_count']}"
            )
            for f in res["findings"]:
                print(f"  - [{f['severity']}] {f['code']} ({f['file']}:{f['line']}): {f['message']}")
        return 1 if res["verdict"] == "BLOCK" else 0

    target_path = args.audit_diff or args.audit_spec or args.audit_mcp_config
    if target_path is None:
        parser.print_help(sys.stderr)
        return 2
    mode_name = "audit_diff" if args.audit_diff else ("audit_spec" if args.audit_spec else "audit_mcp_config")
    p = Path(target_path)
    if not p.is_file():
        err_payload = {
            "mode": mode_name,
            "verdict": "BLOCK",
            "finding_count": 1,
            "findings": [asdict(Finding(code="INPUT_FILE_NOT_FOUND", severity="BLOCK", file=target_path, line=1, message=f"File not found: {target_path}"))],
        }
        if args.json:
            print(json.dumps(err_payload, ensure_ascii=False, indent=2))
        else:
            print(f"ERROR: file not found: {target_path}", file=sys.stderr)
        return 1
    try:
        text = p.read_text(encoding="utf-8-sig")
    except OSError as exc:
        err_payload = {
            "mode": mode_name,
            "verdict": "BLOCK",
            "finding_count": 1,
            "findings": [asdict(Finding(code="INPUT_FILE_READ_ERROR", severity="BLOCK", file=target_path, line=1, message=str(exc)))],
        }
        if args.json:
            print(json.dumps(err_payload, ensure_ascii=False, indent=2))
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.audit_diff:
        res = audit_unified_diff(text)
    elif args.audit_spec:
        res = audit_spec_file(text, filename=p.name)
    else:
        res = audit_mcp_config(text, filename=p.name)

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"[{res['mode']}] verdict={res['verdict']} findings={res['finding_count']}")
        for f in res["findings"]:
            print(f"  - [{f['severity']}] {f['code']} ({f['file']}:{f['line']}): {f['message']}")
    return 1 if res["verdict"] == "BLOCK" else 0


if __name__ == "__main__":
    raise SystemExit(main())
