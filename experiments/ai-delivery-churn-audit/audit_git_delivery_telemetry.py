#!/usr/bin/env python3
"""Zero-dependency offline Git delivery telemetry & churn auditor.

Computes anti-vanity delivery health signals directly from read-only `git log`
history:
  1. 14-day code churn rate (lines rewritten/deleted in files touched within N days)
  2. Explicit revert rate (Revert subjects / commit messages)
  3. Oversized change concentration (commits exceeding line or file thresholds)
  4. Single-author concentration & authorship-collapse risk (arXiv:2606.20882v1)

Standard library only. Never modifies the target Git repository.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


RECORD_SEP = "\x1e"
FIELD_SEP = "\x1f"

REVERT_SUBJECT_RE = re.compile(
    r'^(?:revert\b|revert\s*"|revert\([^)]+\):|backout\b)', re.IGNORECASE
)
REVERT_BODY_RE = re.compile(r"this reverts commit [0-9a-f]{7,40}", re.IGNORECASE)
AI_TRAILER_RE = re.compile(
    r"(?:co-authored-by|generated-by|assisted-by)\s*:\s*[^\n]*(?:claude|codex|copilot|cursor|devin|gemini|openai|anthropic|aider|sweep|openhands|\[bot\]|agent)",
    re.IGNORECASE,
)
BOT_AUTHOR_NAME_RE = re.compile(
    r"(?:\[bot\]|\b(?:dependabot|renovate|github-actions|claude[\s_-]+code|codex[\s_-]+agent|copilot(?:[\s_-]+swe[\s_-]+agent)?|openhands(?:[\s_-]+agent)?|devin[\s_-]+(?:ai|bot)|aider[\s_-]+(?:bot|agent)|bot[\s_-]+runner)\b)",
    re.IGNORECASE,
)
BOT_AUTHOR_EMAIL_RE = re.compile(
    r"(?:\[bot\]|(?:^|[+<._-])(?:dependabot|renovate|github-actions|copilot|codex|openhands)(?:@|[+._-])|noreply@(?:anthropic|openai|cursor)\.com)",
    re.IGNORECASE,
)


@dataclass
class CommitRecord:
    sha: str
    timestamp: int
    author_name: str
    author_email: str
    subject: str
    body: str
    file_stats: list[tuple[str, int, int, bool]] = field(default_factory=list)

    @property
    def total_added(self) -> int:
        return sum(a for _, a, _, is_bin in self.file_stats if not is_bin)

    @property
    def total_deleted(self) -> int:
        return sum(d for _, _, d, is_bin in self.file_stats if not is_bin)

    @property
    def total_changed(self) -> int:
        return self.total_added + self.total_deleted

    @property
    def file_count(self) -> int:
        return len(self.file_stats)

    @property
    def is_revert(self) -> bool:
        return bool(
            REVERT_SUBJECT_RE.search(self.subject.strip())
            or REVERT_BODY_RE.search(self.body)
        )

    @property
    def is_ai_coauthored(self) -> bool:
        if AI_TRAILER_RE.search(self.body):
            return True
        if BOT_AUTHOR_NAME_RE.search(self.author_name) or BOT_AUTHOR_EMAIL_RE.search(
            self.author_email
        ):
            return True
        return False


def _run_git(repo: Path, args: list[str], env: dict[str, str] | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _is_link_or_junction(path: Path) -> bool:
    try:
        if path.is_symlink() or os.path.islink(str(path)):
            return True
        st = os.lstat(str(path))
        if getattr(st, "st_reparse_tag", 0) != 0:
            return True
    except OSError:
        return True
    return False


def _validate_repo_no_link_escape(repo: Path) -> str | None:
    raw = Path(repo)
    if not raw.exists():
        return None
    if _is_link_or_junction(raw):
        return f"PATH_ESCAPE: --repo '{repo}' cannot be a symlink or NTFS junction."
    return None


def _normalize_and_validate_scopes(repo: Path, scopes: list[str] | None) -> tuple[list[str], str | None]:
    if not scopes:
        return [], None
    root_resolved = repo.resolve()
    cleaned: list[str] = []
    for raw_sc in scopes:
        s = raw_sc.replace("\\", "/").strip()
        while s.startswith("./"):
            s = s[2:]
        s = s.strip("/")
        if not s or s.startswith("-") or os.path.isabs(raw_sc):
            return [], f"PATH_ESCAPE: Invalid --scope {raw_sc!r}; must be a clean repo-relative path."
        parts = [seg for seg in s.split("/") if seg]
        if any(seg in {".", ".."} for seg in parts):
            return [], f"PATH_ESCAPE: --scope {raw_sc!r} must not contain '..' traversal."
        norm_rel = "/".join(parts)
        cur = repo
        for seg in parts:
            cur = cur / seg
            if cur.exists() or cur.is_symlink():
                if _is_link_or_junction(cur):
                    return [], f"PATH_ESCAPE: --scope '{norm_rel}' traverses symlink or NTFS junction '{cur}'."
                try:
                    cur.resolve().relative_to(root_resolved)
                except (OSError, ValueError):
                    return [], f"PATH_ESCAPE: --scope '{norm_rel}' resolves outside repository root."
        if norm_rel not in cleaned:
            cleaned.append(norm_rel)
    return cleaned, None


def _path_matches_scopes(rel_path: str, scopes: list[str]) -> bool:
    if not scopes:
        return True
    norm = rel_path.replace("\\", "/").lstrip("/")
    return any(norm == sc or norm.startswith(sc + "/") for sc in scopes)


def is_git_repo(repo: Path) -> bool:
    if not repo.exists() or not repo.is_dir():
        return False
    rc, out, _ = _run_git(repo, ["rev-parse", "--is-inside-work-tree"])
    return rc == 0 and out.strip().lower() == "true"


def get_shallow_info(repo: Path) -> tuple[bool, set[str]]:
    rc, out, _ = _run_git(repo, ["rev-parse", "--is-shallow-repository"])
    is_shallow = rc == 0 and out.strip().lower() == "true"
    shallow_shas: set[str] = set()
    if is_shallow:
        rc_cd, cd_out, _ = _run_git(repo, ["rev-parse", "--git-common-dir"])
        if rc_cd == 0 and cd_out.strip():
            cd_path = Path(cd_out.strip())
            if not cd_path.is_absolute():
                cd_path = (repo / cd_path).resolve()
            shallow_file = cd_path / "shallow"
            if shallow_file.is_file():
                for line in shallow_file.read_text(encoding="utf-8", errors="replace").splitlines():
                    sha = line.strip()
                    if sha:
                        shallow_shas.add(sha)
    return is_shallow, shallow_shas


def count_uncommitted_files(repo: Path, scopes: list[str] | None = None) -> int:
    cmd = ["-c", "core.quotepath=false", "status", "--porcelain"]
    if scopes:
        cmd.extend(["--", *scopes])
    rc, out, _ = _run_git(repo, cmd)
    if rc != 0:
        return 0
    return sum(1 for ln in out.splitlines() if ln.strip())


def _parse_numstat_rename(path_s: str) -> tuple[str | None, str]:
    """Parse git --numstat rename formats ('a => b' or 'dir/{a => b}/c')."""
    if " => " not in path_s:
        return None, path_s
    if "{" in path_s and "}" in path_s:
        m = re.match(r"^(.*)\{([^{}]*?) => ([^{}]*?)\}(.*)$", path_s)
        if m:
            prefix, old_mid, new_mid, suffix = m.groups()
            old_p = re.sub(r"/+", "/", f"{prefix}{old_mid}{suffix}").lstrip("/")
            new_p = re.sub(r"/+", "/", f"{prefix}{new_mid}{suffix}").lstrip("/")
            return old_p, new_p
    old_p, new_p = path_s.split(" => ", 1)
    return old_p.strip(), new_p.strip()


def _validate_positive_int(name: str, val: int) -> str | None:
    if isinstance(val, bool) or not isinstance(val, int) or val < 1:
        return f"Invalid parameter --{name.replace('_', '-')}: must be an integer >= 1 (got {val!r})."
    return None


def _validate_pct(name: str, val: float) -> str | None:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not (0.0 <= float(val) <= 100.0):
        return f"Invalid parameter --{name.replace('_', '-')}: must be within [0, 100] (got {val!r})."
    return None


def parse_git_log(
    repo: Path,
    max_commits: int = 500,
    since: str | None = None,
    rev_range: str | None = None,
    scopes: list[str] | None = None,
) -> list[CommitRecord]:
    if rev_range is not None:
        if not rev_range.strip() or rev_range.strip().startswith("-"):
            raise RuntimeError(f"Invalid --rev-range {rev_range!r}")
    fmt = f"{RECORD_SEP}%H{FIELD_SEP}%ct{FIELD_SEP}%an{FIELD_SEP}%ae{FIELD_SEP}%s{FIELD_SEP}%b{FIELD_SEP}"
    cmd = [
        "-c",
        "core.quotepath=false",
        "log",
        f"--max-count={max_commits}",
        "--no-merges",
        f"--format={fmt}",
        "--numstat",
    ]
    if since:
        cmd.append(f"--since={since}")
    if rev_range:
        cmd.append(rev_range.strip())
    if scopes:
        cmd.extend(["--", *scopes])
    rc, out, err = _run_git(repo, cmd)
    if rc != 0:
        if "does not have any commits yet" in err.lower():
            return []
        raise RuntimeError(f"git log failed (rc={rc}): {err.strip()}")

    commits: list[CommitRecord] = []
    for raw_rec in out.split(RECORD_SEP):
        if not raw_rec.strip():
            continue
        parts = raw_rec.split(FIELD_SEP)
        if len(parts) < 7:
            continue
        sha = parts[0].strip()
        try:
            ts = int(parts[1].strip())
        except ValueError:
            ts = 0
        author_name = parts[2].strip()
        author_email = parts[3].strip()
        subject = parts[4].strip()
        body = parts[5].strip()
        numstat_block = parts[6]

        file_stats: list[tuple[str, int, int, bool]] = []
        for line in numstat_block.splitlines():
            line = line.strip()
            if not line or "\t" not in line:
                continue
            cols = line.split("\t", 2)
            if len(cols) != 3:
                continue
            add_s, del_s, path_s = cols
            if scopes:
                old_cand, new_cand = _parse_numstat_rename(path_s)
                if not (_path_matches_scopes(new_cand, scopes) or (old_cand and _path_matches_scopes(old_cand, scopes))):
                    continue
            if add_s == "-" or del_s == "-":
                file_stats.append((path_s, 0, 0, True))
            else:
                try:
                    file_stats.append((path_s, int(add_s), int(del_s), False))
                except ValueError:
                    continue

        if scopes and not file_stats:
            continue

        commits.append(
            CommitRecord(
                sha=sha,
                timestamp=ts,
                author_name=author_name,
                author_email=author_email,
                subject=subject,
                body=body,
                file_stats=file_stats,
            )
        )
    return commits


def analyze_repo(
    repo: Path,
    *,
    window_days: int = 14,
    max_commits: int = 500,
    since: str | None = None,
    rev_range: str | None = None,
    scopes: list[str] | None = None,
    enforce_gate: bool = False,
    require_clean: bool = False,
    oversized_lines: int = 400,
    oversized_files: int = 15,
    churn_warn_pct: float = 15.0,
    revert_warn_pct: float = 8.0,
    concentration_warn_pct: float = 70.0,
    ai_collapse_warn_pct: float = 25.0,
) -> dict[str, Any]:
    for err in (
        _validate_positive_int("window_days", window_days),
        _validate_positive_int("max_commits", max_commits),
        _validate_positive_int("oversized_lines", oversized_lines),
        _validate_positive_int("oversized_files", oversized_files),
        _validate_pct("churn_warn_pct", churn_warn_pct),
        _validate_pct("revert_warn_pct", revert_warn_pct),
        _validate_pct("concentration_warn_pct", concentration_warn_pct),
        _validate_pct("ai_collapse_warn_pct", ai_collapse_warn_pct),
    ):
        if err:
            return {"ok": False, "error": err, "status": "ERROR"}

    link_err = _validate_repo_no_link_escape(repo)
    if link_err:
        return {"ok": False, "error": link_err, "status": "ERROR"}

    if not is_git_repo(repo):
        return {
            "ok": False,
            "error": "Target path is not a valid Git repository.",
            "status": "ERROR",
        }

    norm_scopes, scope_err = _normalize_and_validate_scopes(repo, scopes)
    if scope_err:
        return {"ok": False, "error": scope_err, "status": "ERROR"}

    is_shallow, shallow_shas = get_shallow_info(repo)
    uncommitted_cnt = count_uncommitted_files(repo, scopes=norm_scopes or None)

    try:
        commits = parse_git_log(repo, max_commits=max_commits, since=since, rev_range=rev_range, scopes=norm_scopes or None)
    except RuntimeError as exc:
        return {"ok": False, "error": str(exc), "status": "ERROR"}

    shallow_excluded = 0
    if is_shallow and rev_range is None and shallow_shas:
        kept_commits = [c for c in commits if c.sha not in shallow_shas]
        shallow_excluded = len(commits) - len(kept_commits)
        commits = kept_commits

    dirty_findings: list[dict[str, Any]] = []
    if require_clean and uncommitted_cnt > 0:
        dirty_findings.append(
            {
                "rule_id": "DIRTY_WORKING_TREE",
                "severity": "WARN",
                "message": (
                    f"Working tree has {uncommitted_cnt} uncommitted path(s); "
                    "commit or clean before delivery certification."
                ),
            }
        )

    total_commits = len(commits)
    if total_commits == 0:
        zero_findings = list(dirty_findings)
        zero_status = "WARN" if dirty_findings else "PASS"
        if enforce_gate:
            zero_status = "FAIL"
            if is_shallow and rev_range is None:
                zero_findings.append(
                    {
                        "rule_id": "SHALLOW_HISTORY_INSUFFICIENT",
                        "severity": "ERROR",
                        "message": (
                            "Shallow Git clone left 0 non-grafted commits to analyze; "
                            "fetch >=14d history or pass --rev-range BASE..HEAD."
                        ),
                    }
                )
            else:
                zero_findings.append(
                    {
                        "rule_id": "NO_COMMITS_ANALYZED",
                        "severity": "ERROR",
                        "message": "0 non-merge commits matched the selected window/rev-range/scope; telemetry gate fails closed.",
                    }
                )
        return {
            "ok": True,
            "status": zero_status,
            "empty_window_unverified": True,
            "scopes": norm_scopes,
            "shallow_repository": is_shallow,
            "shallow_grafted_commits_excluded": shallow_excluded,
            "commits_analyzed": 0,
            "metrics": {
                "churn_window_days": window_days,
                "churn_14d_pct": 0.0,
                "churn_lines": 0,
                "total_added_lines": 0,
                "total_changed_lines": 0,
                "revert_commits": 0,
                "revert_rate_pct": 0.0,
                "oversized_commits": 0,
                "oversized_commit_pct": 0.0,
                "oversized_lines_share_pct": 0.0,
                "unique_authors": 0,
                "top_author_commit_share_pct": 0.0,
                "top_author_lines_share_pct": 0.0,
                "ai_coauthored_commits": 0,
                "ai_coauthored_commit_pct": 0.0,
                "uncommitted_files": uncommitted_cnt,
            },
            "findings": zero_findings,
            "hot_churn_files": [],
            "boundary_note": "Read-only Git commit telemetry; does not establish organizational causality or measure human comprehension directly.",
        }

    # Process chronologically (oldest -> newest) for 14-day churn attribution
    chrono = sorted(commits, key=lambda c: (c.timestamp, c.sha))
    window_sec = window_days * 86400

    # Per-file FIFO queue of [timestamp, remaining_unchurned_added_lines]
    file_history: dict[str, list[list[int]]] = defaultdict(list)
    file_churn_lines: dict[str, int] = defaultdict(int)
    total_added = 0
    total_changed = 0
    total_churn_lines = 0

    revert_commits = 0
    oversized_commits = 0
    oversized_changed_lines = 0
    ai_coauthored_commits = 0

    author_commits: dict[str, int] = defaultdict(int)
    author_lines: dict[str, int] = defaultdict(int)

    for c in chrono:
        c_added = c.total_added
        c_changed = c.total_changed
        total_added += c_added
        total_changed += c_changed

        if c.is_revert:
            revert_commits += 1
        if c_changed >= oversized_lines or c.file_count >= oversized_files:
            oversized_commits += 1
            oversized_changed_lines += c_changed
        if c.is_ai_coauthored:
            ai_coauthored_commits += 1

        author_key = (c.author_email or c.author_name or "unknown").lower()
        author_commits[author_key] += 1
        author_lines[author_key] += c_changed

        for raw_fpath, add_n, del_n, is_bin in c.file_stats:
            old_path, fpath = _parse_numstat_rename(raw_fpath)
            if old_path and old_path != fpath:
                if old_path in file_history:
                    file_history[fpath].extend(file_history.pop(old_path))
                if old_path in file_churn_lines:
                    file_churn_lines[fpath] += file_churn_lines.pop(old_path)
            if is_bin:
                continue
            prev_entries = file_history[fpath]
            if del_n > 0 and prev_entries:
                # Consume unchurned recent additions FIFO within window_days so
                # total_churn_lines <= total_added (churn_14d_pct bounded in [0, 100])
                # and pure additive appends (del_n == 0) do not register false churn.
                to_consume = del_n
                churned = 0
                for entry in prev_entries:
                    if to_consume <= 0:
                        break
                    prev_ts, rem_add = entry
                    if rem_add > 0 and 0 <= (c.timestamp - prev_ts) <= window_sec:
                        take = min(rem_add, to_consume)
                        entry[1] -= take
                        to_consume -= take
                        churned += take
                if churned > 0:
                    total_churn_lines += churned
                    file_churn_lines[fpath] += churned
            if add_n > 0:
                prev_entries.append([c.timestamp, add_n])

    churn_pct = round((total_churn_lines / total_added) * 100.0, 2) if total_added > 0 else 0.0
    revert_pct = round((revert_commits / total_commits) * 100.0, 2)
    oversized_commit_pct = round((oversized_commits / total_commits) * 100.0, 2)
    oversized_lines_share_pct = (
        round((oversized_changed_lines / total_changed) * 100.0, 2)
        if total_changed > 0
        else 0.0
    )
    ai_coauthored_pct = round((ai_coauthored_commits / total_commits) * 100.0, 2)

    unique_authors = len(author_commits)
    top_author_commits = max(author_commits.values()) if author_commits else 0
    top_author_lines = max(author_lines.values()) if author_lines else 0
    top_author_commit_share_pct = round((top_author_commits / total_commits) * 100.0, 2)
    top_author_lines_share_pct = (
        round((top_author_lines / total_changed) * 100.0, 2)
        if total_changed > 0
        else 0.0
    )

    findings: list[dict[str, Any]] = list(dirty_findings)

    if churn_pct >= churn_warn_pct:
        findings.append(
            {
                "rule_id": "HIGH_14D_CHURN",
                "severity": "WARN",
                "message": (
                    f"{window_days}-day code churn is {churn_pct:.2f}% "
                    f"(>= {churn_warn_pct:.1f}% threshold; {total_churn_lines}/{total_added} lines)."
                ),
            }
        )

    if revert_pct >= revert_warn_pct:
        findings.append(
            {
                "rule_id": "HIGH_REVERT_RATE",
                "severity": "WARN",
                "message": (
                    f"Revert rate is {revert_pct:.2f}% "
                    f"({revert_commits}/{total_commits} commits >= {revert_warn_pct:.1f}% threshold)."
                ),
            }
        )

    if oversized_commits > 0 and (oversized_commit_pct >= 15.0 or oversized_lines_share_pct >= 50.0):
        findings.append(
            {
                "rule_id": "OVERSIZED_CHANGE_CONCENTRATION",
                "severity": "WARN",
                "message": (
                    f"{oversized_commits}/{total_commits} commits ({oversized_commit_pct:.1f}%) "
                    f"exceed {oversized_lines} lines or {oversized_files} files, "
                    f"accounting for {oversized_lines_share_pct:.1f}% of changed lines."
                ),
            }
        )

    if total_commits >= 4 and (
        top_author_commit_share_pct >= concentration_warn_pct
        or top_author_lines_share_pct >= concentration_warn_pct
    ):
        findings.append(
            {
                "rule_id": "SINGLE_AUTHOR_CONCENTRATION",
                "severity": "WARN",
                "message": (
                    f"Top author accounts for {top_author_commit_share_pct:.1f}% of commits and "
                    f"{top_author_lines_share_pct:.1f}% of changed lines across {unique_authors} unique author(s) "
                    f"(review/bus-factor bottleneck risk)."
                ),
            }
        )

    if ai_coauthored_pct >= ai_collapse_warn_pct or (
        ai_coauthored_commits > 0 and oversized_lines_share_pct >= 50.0
    ):
        findings.append(
            {
                "rule_id": "AUTHORSHIP_COLLAPSE_RISK",
                "severity": "WARN",
                "message": (
                    f"{ai_coauthored_commits}/{total_commits} commits ({ai_coauthored_pct:.1f}%) carry AI/bot "
                    f"co-author or bot-author signals; traditional git-blame bus factor is unreliable "
                    f"(arXiv:2606.20882v1) and requires comprehension-based handover verification."
                ),
            }
        )

    hot_churn_files = [
        {"path": fp, "churn_lines": cnt}
        for fp, cnt in sorted(
            file_churn_lines.items(), key=lambda kv: (-kv[1], kv[0])
        )[:10]
    ]

    return {
        "ok": True,
        "status": "WARN" if findings else "PASS",
        "empty_window_unverified": False,
        "scopes": norm_scopes,
        "shallow_repository": is_shallow,
        "shallow_grafted_commits_excluded": shallow_excluded,
        "commits_analyzed": total_commits,
        "metrics": {
            "churn_window_days": window_days,
            "churn_14d_pct": churn_pct,
            "churn_lines": total_churn_lines,
            "total_added_lines": total_added,
            "total_changed_lines": total_changed,
            "revert_commits": revert_commits,
            "revert_rate_pct": revert_pct,
            "oversized_commits": oversized_commits,
            "oversized_commit_pct": oversized_commit_pct,
            "oversized_lines_share_pct": oversized_lines_share_pct,
            "unique_authors": unique_authors,
            "top_author_commit_share_pct": top_author_commit_share_pct,
            "top_author_lines_share_pct": top_author_lines_share_pct,
            "ai_coauthored_commits": ai_coauthored_commits,
            "ai_coauthored_commit_pct": ai_coauthored_pct,
            "uncommitted_files": uncommitted_cnt,
        },
        "findings": findings,
        "hot_churn_files": hot_churn_files,
        "boundary_note": (
            "Read-only Git commit telemetry; does not establish organizational causality, "
            "PR review wait time, or direct human comprehension."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    if not report.get("ok"):
        return f"# Git Delivery Telemetry Audit — ERROR\n\n- Error: {report.get('error')}\n"
    m = report["metrics"]
    lines = [
        f"# Git Delivery Telemetry Audit — {report['status']}",
        "",
        f"- Commits analyzed (non-merge): `{report['commits_analyzed']}`",
        f"- Unique authors: `{m['unique_authors']}`",
        "",
        "## Core Delivery Health Signals (Anti-Vanity)",
        "",
        "| Signal | Value | What It Guards Against |",
        "|---|---:|---|",
        f"| {m['churn_window_days']}-day Code Churn | `{m['churn_14d_pct']:.2f}%` (`{m['churn_lines']}/{m['total_added_lines']}` lines) | Short-horizon AI slop & rework hidden by rising LoC |",
        f"| Explicit Revert Rate | `{m['revert_rate_pct']:.2f}%` (`{m['revert_commits']}` commits) | Post-merge stability regression |",
        f"| Oversized Commits | `{m['oversized_commit_pct']:.2f}%` (`{m['oversized_commits']}` commits, `{m['oversized_lines_share_pct']:.1f}%` of lines) | PR/diff bloat overwhelming human review capacity |",
        f"| Top-1 Author Share | `{m['top_author_commit_share_pct']:.1f}%` commits / `{m['top_author_lines_share_pct']:.1f}%` lines | Review & ownership concentration bottleneck |",
        f"| AI/Bot Co-Authored Share | `{m['ai_coauthored_commit_pct']:.2f}%` (`{m['ai_coauthored_commits']}` commits) | Authorship-collapse illusion in `git blame` (arXiv:2606.20882v1) |",
        "",
    ]
    if report["findings"]:
        lines.append("## Findings")
        lines.append("")
        for f in report["findings"]:
            lines.append(f"- **[{f['severity']}] `{f['rule_id']}`**: {f['message']}")
        lines.append("")
    else:
        lines.append("## Findings\n\n- None (all delivery telemetry thresholds within bounds).\n")

    if report["hot_churn_files"]:
        lines.append("## Top Short-Horizon Churn Files")
        lines.append("")
        for item in report["hot_churn_files"][:5]:
            lines.append(f"- `{item['path']}`: `{item['churn_lines']}` churned lines")
        lines.append("")

    lines.append(f"> Boundary: {report['boundary_note']}")
    return "\n".join(lines) + "\n"


def _init_temp_repo(root: Path) -> None:
    rc, _, err = _run_git(root, ["init", "-q"])
    if rc != 0:
        raise RuntimeError(f"git init failed: {err}")
    cfg_p = root / ".git" / "config"
    with cfg_p.open("a", encoding="utf-8") as fh:
        fh.write("\n[user]\n\tname = Alice\n\temail = alice@example.com\n")


def _commit_files(
    root: Path,
    files: dict[str, str | bytes],
    message: str,
    timestamp: int,
    author_name: str = "Alice",
    author_email: str = "alice@example.com",
) -> None:
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            p.write_bytes(content)
        else:
            p.write_text(content, encoding="utf-8")
    _run_git(root, ["add", "-A"])
    env = os.environ.copy()
    env["GIT_AUTHOR_NAME"] = author_name
    env["GIT_AUTHOR_EMAIL"] = author_email
    env["GIT_COMMITTER_NAME"] = author_name
    env["GIT_COMMITTER_EMAIL"] = author_email
    env["GIT_AUTHOR_DATE"] = f"{timestamp} +0000"
    env["GIT_COMMITTER_DATE"] = f"{timestamp} +0000"
    rc, _, err = _run_git(root, ["commit", "-q", "-m", message], env=env)
    if rc != 0:
        raise RuntimeError(f"git commit failed: {err}")


def run_demo_synthetic(fmt: str = "markdown") -> dict[str, Any]:
    base_ts = 1765000000
    with tempfile.TemporaryDirectory(prefix="ai_churn_demo_") as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        # Commit 1: initial feature
        _commit_files(
            repo,
            {"src/billing.py": "\n".join(f"line_{i} = {i}" for i in range(60)) + "\n"},
            "feat(billing): add invoice engine\n\nCo-authored-by: Claude Code <noreply@anthropic.com>",
            base_ts,
            "Alice",
            "alice@example.com",
        )
        # Commit 2: rapid 2-day churn rewriting 45 lines
        _commit_files(
            repo,
            {"src/billing.py": "\n".join(f"v2_line_{i} = {i * 2}" for i in range(60)) + "\n"},
            "fix(billing): rewrite tax calculation\n\nCo-authored-by: Claude Code <noreply@anthropic.com>",
            base_ts + 2 * 86400,
            "Alice",
            "alice@example.com",
        )
        # Commit 3: oversized 450-line AI-assisted dump
        _commit_files(
            repo,
            {"src/bulk_gen.py": "\n".join(f"def fn_{i}(): return {i}" for i in range(450)) + "\n"},
            "feat(api): scaffold endpoints\n\nCo-authored-by: Codex Agent <codex@example.com>",
            base_ts + 4 * 86400,
            "Alice",
            "alice@example.com",
        )
        # Commit 4: explicit revert
        _commit_files(
            repo,
            {"src/billing.py": "\n".join(f"line_{i} = {i}" for i in range(60)) + "\n"},
            'Revert "fix(billing): rewrite tax calculation"\n\nThis reverts commit 1234567.',
            base_ts + 5 * 86400,
            "Bob",
            "bob@example.com",
        )
        report = analyze_repo(repo)
    if fmt == "markdown":
        print(render_markdown(report))
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return report


def run_selftest() -> int:
    """Run 31 deterministic tests without `assert` (safe under `python -O`)."""
    failures: list[str] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        if not cond:
            failures.append(f"{name}: {detail}")

    base_ts = 1765000000

    # Test 1: Healthy multi-author repo -> PASS, 0 findings
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"a.py": "a = 1\nb = 2\n"}, "feat: add a", base_ts, "Alice", "a@example.com")
        _commit_files(repo, {"b.py": "c = 3\nd = 4\n"}, "feat: add b", base_ts + 20 * 86400, "Bob", "b@example.com")
        _commit_files(repo, {"c.py": "e = 5\nf = 6\n"}, "feat: add c", base_ts + 40 * 86400, "Carol", "c@example.com")
        _commit_files(repo, {"d.py": "g = 7\nh = 8\n"}, "feat: add d", base_ts + 60 * 86400, "Dave", "d@example.com")
        r = analyze_repo(repo)
        check("T01_healthy_pass", r["ok"] and r["status"] == "PASS" and len(r["findings"]) == 0, str(r))

    # Test 2: Rapid 14-day churn flagged
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"app.py": "\n".join(f"x{i}=1" for i in range(40)) + "\n"}, "feat: init", base_ts, "Alice", "a@example.com")
        _commit_files(repo, {"app.py": "\n".join(f"y{i}=2" for i in range(40)) + "\n"}, "fix: rewrite", base_ts + 3 * 86400, "Bob", "b@example.com")
        r = analyze_repo(repo)
        rule_ids = {f["rule_id"] for f in r["findings"]}
        check("T02_rapid_14d_churn", "HIGH_14D_CHURN" in rule_ids and r["metrics"]["churn_14d_pct"] >= 40.0, str(r))

    # Test 3: Edits outside 14-day window (30 days later) NOT counted as 14d churn
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"app.py": "\n".join(f"x{i}=1" for i in range(40)) + "\n"}, "feat: init", base_ts, "Alice", "a@example.com")
        _commit_files(repo, {"app.py": "\n".join(f"y{i}=2" for i in range(40)) + "\n"}, "refactor: later", base_ts + 30 * 86400, "Bob", "b@example.com")
        r = analyze_repo(repo)
        check("T03_outside_14d_window_zero_churn", r["metrics"]["churn_14d_pct"] == 0.0, str(r["metrics"]))

    # Test 4: Explicit Revert subject flagged
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"x.py": "x = 1\n"}, "feat: add x", base_ts, "Alice", "a@example.com")
        _commit_files(repo, {"x.py": "x = 0\n"}, 'Revert "feat: add x"', base_ts + 86400, "Bob", "b@example.com")
        r = analyze_repo(repo)
        rule_ids = {f["rule_id"] for f in r["findings"]}
        check("T04_explicit_revert_subject", "HIGH_REVERT_RATE" in rule_ids and r["metrics"]["revert_commits"] == 1, str(r))

    # Test 5: Revert detected via commit body ("This reverts commit ...")
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"x.py": "x = 1\n"}, "feat: add x", base_ts, "Alice", "a@example.com")
        _commit_files(repo, {"x.py": "x = 0\n"}, "chore: undo broken change\n\nThis reverts commit deadbeef1234.", base_ts + 86400, "Bob", "b@example.com")
        r = analyze_repo(repo)
        check("T05_revert_body_detection", r["metrics"]["revert_commits"] == 1 and r["metrics"]["revert_rate_pct"] == 50.0, str(r["metrics"]))

    # Test 6: Oversized commit by line count (>400 lines)
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"big.py": "\n".join(f"v{i} = {i}" for i in range(420)) + "\n"}, "feat: huge dump", base_ts, "Alice", "a@example.com")
        _commit_files(repo, {"small.py": "ok = True\n"}, "feat: tiny", base_ts + 86400, "Bob", "b@example.com")
        r = analyze_repo(repo)
        rule_ids = {f["rule_id"] for f in r["findings"]}
        check("T06_oversized_lines", "OVERSIZED_CHANGE_CONCENTRATION" in rule_ids and r["metrics"]["oversized_commits"] == 1, str(r))

    # Test 7: Oversized commit by file count (>=15 files)
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        many_files = {f"mod/f_{i}.py": f"v = {i}\n" for i in range(16)}
        _commit_files(repo, many_files, "feat: touch 16 files", base_ts, "Alice", "a@example.com")
        _commit_files(repo, {"one.py": "v = 1\n"}, "feat: one", base_ts + 86400, "Bob", "b@example.com")
        r = analyze_repo(repo)
        rule_ids = {f["rule_id"] for f in r["findings"]}
        check("T07_oversized_file_count", "OVERSIZED_CHANGE_CONCENTRATION" in rule_ids and r["metrics"]["oversized_commits"] == 1, str(r))

    # Test 8: Single-author concentration (>=70% over >=4 commits)
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        for i in range(4):
            _commit_files(repo, {f"f{i}.py": f"x = {i}\n"}, f"feat: {i}", base_ts + i * 20 * 86400, "Alice", "a@example.com")
        _commit_files(repo, {"f4.py": "x = 4\n"}, "feat: 4", base_ts + 80 * 86400, "Bob", "b@example.com")
        r = analyze_repo(repo)
        rule_ids = {f["rule_id"] for f in r["findings"]}
        check("T08_single_author_concentration", "SINGLE_AUTHOR_CONCENTRATION" in rule_ids and r["metrics"]["top_author_commit_share_pct"] == 80.0, str(r))

    # Test 9: AI co-authored trailer triggers AUTHORSHIP_COLLAPSE_RISK
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(
            repo,
            {"svc.py": "def run(): return 1\n"},
            "feat: gen service\n\nCo-authored-by: Claude Code <noreply@anthropic.com>",
            base_ts,
            "Alice",
            "a@example.com",
        )
        _commit_files(repo, {"util.py": "def h(): return 2\n"}, "feat: helper", base_ts + 20 * 86400, "Bob", "b@example.com")
        r = analyze_repo(repo)
        rule_ids = {f["rule_id"] for f in r["findings"]}
        check("T09_authorship_collapse_risk", "AUTHORSHIP_COLLAPSE_RISK" in rule_ids and r["metrics"]["ai_coauthored_commits"] == 1, str(r))

    # Test 10: Binary file handling in numstat (no crash)
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"logo.bin": b"\x00\x01\x02\x03\xff\xfe", "code.py": "x = 1\n"}, "feat: add bin", base_ts, "Alice", "a@example.com")
        r = analyze_repo(repo)
        check("T10_binary_numstat_safe", r["ok"] and r["metrics"]["total_added_lines"] == 1, str(r))

    # Test 11: Empty Git repo (0 commits) handled gracefully
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        r = analyze_repo(repo)
        check("T11_empty_repo_graceful", r["ok"] and r["commits_analyzed"] == 0 and r["status"] == "PASS", str(r))

    # Test 12: Non-Git directory returns ok=False / ERROR
    with tempfile.TemporaryDirectory() as tmp:
        r = analyze_repo(Path(tmp))
        check("T12_non_git_error", (not r["ok"]) and r["status"] == "ERROR", str(r))

    # Test 13: Markdown report contains anti-vanity table and boundary note
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"m.py": "a = 1\n"}, "feat: m", base_ts, "Alice", "a@example.com")
        md = render_markdown(analyze_repo(repo))
        check(
            "T13_markdown_rendering",
            "Anti-Vanity" in md and "14-day Code Churn" in md and "Boundary:" in md,
            md[:200],
        )

    # Test 14: CLI exit-code contract under --fail-on-warn (0 healthy, 1 warn, 2 non-git)
    with tempfile.TemporaryDirectory() as tmp:
        bad_dir = Path(tmp) / "not_a_repo"
        bad_dir.mkdir()
        rc_bad = main(["--repo", str(bad_dir), "--format", "json"])
        healthy_dir = Path(tmp) / "healthy"
        healthy_dir.mkdir()
        _init_temp_repo(healthy_dir)
        _commit_files(healthy_dir, {"h.py": "x = 1\n"}, "feat: ok", base_ts, "Alice", "a@example.com")
        rc_ok = main(["--repo", str(healthy_dir), "--format", "json", "--fail-on-warn"])
        warn_dir = Path(tmp) / "warn"
        warn_dir.mkdir()
        _init_temp_repo(warn_dir)
        _commit_files(warn_dir, {"w.py": "x = 1\n"}, "feat: w", base_ts, "Alice", "a@example.com")
        _commit_files(warn_dir, {"w.py": "x = 0\n"}, 'Revert "feat: w"', base_ts + 100, "Bob", "b@example.com")
        rc_warn = main(["--repo", str(warn_dir), "--format", "json", "--fail-on-warn"])
        check(
            "T14_cli_exit_codes",
            rc_bad == 2 and rc_ok == 0 and rc_warn == 1,
            f"rc_bad={rc_bad}, rc_ok={rc_ok}, rc_warn={rc_warn}",
        )

    # Test 15: Multi-commit rapid churn bounded <= 100% (FIFO consumption invariant)
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"app.py": "\n".join(f"x_{i} = {i}" for i in range(100)) + "\n"}, "feat: init", base_ts, "Alice", "a@example.com")
        for k in range(1, 5):
            mod = [f"x_{i} = {i + k * 1000}" if i < 80 else f"x_{i} = {i}" for i in range(100)]
            _commit_files(repo, {"app.py": "\n".join(mod) + "\n"}, f"refactor: r{k}", base_ts + k * 86400, "Bob", "b@example.com")
        r = analyze_repo(repo)
        pct = r["metrics"]["churn_14d_pct"]
        check(
            "T15_multi_commit_churn_bounded",
            r["ok"] and 0.0 < pct <= 100.0 and r["metrics"]["churn_lines"] <= r["metrics"]["total_added_lines"],
            str(r["metrics"]),
        )

    # Test 16: Rename continuity (git mv + edit) preserves churn and normalizes path
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"src/a.py": "\n".join(f"v_{i} = {i}" for i in range(100)) + "\n"}, "feat: add a", base_ts, "Alice", "a@example.com")
        _run_git(repo, ["mv", "src/a.py", "src/b.py"])
        mod1 = [f"v_{i} = {i + 500}" if i < 20 else f"v_{i} = {i}" for i in range(100)]
        _commit_files(repo, {"src/b.py": "\n".join(mod1) + "\n"}, "refactor: mv a to b", base_ts + 2 * 86400, "Bob", "b@example.com")
        mod2 = [f"v_{i} = {i + 900}" if i < 40 else f"v_{i} = {i}" for i in range(100)]
        _commit_files(repo, {"src/b.py": "\n".join(mod2) + "\n"}, "fix: edit b", base_ts + 4 * 86400, "Bob", "b@example.com")
        r = analyze_repo(repo)
        hot = r["hot_churn_files"]
        paths = [h["path"] for h in hot]
        check(
            "T16_rename_continuity_churn",
            r["ok"] and r["metrics"]["churn_lines"] == 60 and "src/b.py" in paths and all(" => " not in p for p in paths),
            f"metrics={r['metrics']}, hot={hot}",
        )

    # Test 17: UTF-8 non-ASCII path decoded cleanly without octal escapes
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"docs/中文指南.md": "\n".join(f"行 {i}" for i in range(60)) + "\n"}, "docs: init", base_ts, "Alice", "a@example.com")
        mod = [f"改 {i}" if i < 30 else f"行 {i}" for i in range(60)]
        _commit_files(repo, {"docs/中文指南.md": "\n".join(mod) + "\n"}, "docs: update", base_ts + 3 * 86400, "Bob", "b@example.com")
        r = analyze_repo(repo)
        paths = [h["path"] for h in r["hot_churn_files"]]
        check(
            "T17_utf8_path_decoded",
            r["ok"] and "docs/中文指南.md" in paths and all(not p.startswith('"') for p in paths),
            str(r["hot_churn_files"]),
        )

    # Test 18: Pure additive append within 14d (del_n == 0) does NOT register false churn
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        base_lines = [f"fn_{i} = {i}" for i in range(40)]
        _commit_files(repo, {"lib.py": "\n".join(base_lines) + "\n"}, "feat: base", base_ts, "Alice", "a@example.com")
        ext_lines = base_lines + [f"fn_{i} = {i}" for i in range(40, 80)]
        _commit_files(repo, {"lib.py": "\n".join(ext_lines) + "\n"}, "feat: append", base_ts + 2 * 86400, "Bob", "b@example.com")
        r = analyze_repo(repo)
        check("T18_pure_append_zero_churn", r["ok"] and r["metrics"]["churn_14d_pct"] == 0.0, str(r["metrics"]))

    # Test 19: Invalid parameters fail-closed in analyze_repo
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        r_w = analyze_repo(repo, window_days=0)
        r_m = analyze_repo(repo, max_commits=0)
        r_o = analyze_repo(repo, oversized_lines=-5)
        r_p = analyze_repo(repo, churn_warn_pct=150.0)
        check(
            "T19_invalid_params_fail_closed",
            all((not x["ok"]) and x["status"] == "ERROR" for x in (r_w, r_m, r_o, r_p)),
            f"{r_w}, {r_m}, {r_o}, {r_p}",
        )

    # Test 20: CLI returns exit code 2 on invalid numeric args without traceback
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        rc_w = main(["--repo", str(repo), "--window-days", "0", "--format", "json"])
        rc_m = main(["--repo", str(repo), "--max-commits", "0", "--format", "json"])
        rc_o = main(["--repo", str(repo), "--oversized-lines", "-10", "--format", "json"])
        check(
            "T20_cli_invalid_args_exit_2",
            rc_w == 2 and rc_m == 2 and rc_o == 2,
            f"rc_w={rc_w}, rc_m={rc_m}, rc_o={rc_o}",
        )

    # Test 21: Shallow clone grafted boundary commit excluded from false OVERSIZED_CHANGE_CONCENTRATION
    with tempfile.TemporaryDirectory() as tmp:
        src_r = Path(tmp) / "src"
        sh_r = Path(tmp) / "shallow"
        src_r.mkdir()
        _init_temp_repo(src_r)
        _commit_files(src_r, {"init.py": "\n".join(f"a_{i}={i}" for i in range(500)) + "\n"}, "feat: big import", base_ts, "Alice", "a@example.com")
        _commit_files(src_r, {"step.py": "\n".join(f"b_{i}={i}" for i in range(500)) + "\n"}, "feat: snapshot", base_ts + 86400, "Alice", "a@example.com")
        subprocess.run(["git", "clone", "-q", "--depth", "1", src_r.as_uri(), str(sh_r)], check=True, capture_output=True)
        r_sh = analyze_repo(sh_r)
        check(
            "T21_shallow_clone_graft_boundary_excluded",
            r_sh["ok"] and r_sh["shallow_repository"] is True and r_sh["status"] == "PASS" and r_sh["shallow_grafted_commits_excluded"] == 1,
            str(r_sh),
        )

    # Test 22: --rev-range scopes strictly to branch delivery commits
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"base.py": "\n".join(f"k{i}={i}" for i in range(500)) + "\n"}, "feat: huge base", base_ts, "Alice", "a@example.com")
        _, b_sha, _ = _run_git(repo, ["rev-parse", "HEAD"])
        _commit_files(repo, {"s1.py": "x = 1\n"}, "feat: s1", base_ts + 3600, "Alice", "a@example.com")
        _commit_files(repo, {"s2.py": "y = 2\n"}, "feat: s2", base_ts + 7200, "Bob", "b@example.com")
        r_rng = analyze_repo(repo, rev_range=f"{b_sha.strip()}..HEAD")
        check(
            "T22_rev_range_branch_scoping",
            r_rng["ok"] and r_rng["commits_analyzed"] == 2 and r_rng["status"] == "PASS",
            str(r_rng),
        )

    # Test 23: Invalid --rev-range fails closed with exit code 2
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"a.py": "x = 1\n"}, "feat: a", base_ts, "Alice", "a@example.com")
        rc_bad_rng = main(["--repo", str(repo), "--rev-range", "deadbeef999..HEAD", "--format", "json"])
        rc_flag_inj = main(["--repo", str(repo), "--rev-range=--all", "--format", "json"])
        check("T23_invalid_rev_range_exit_2", rc_bad_rng == 2 and rc_flag_inj == 2, f"rc=({rc_bad_rng},{rc_flag_inj})")

    # Test 24: Human contributors named "Claude Developer" or "Devin Smith" NOT false-flagged as AI/bot
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"a.py": "a = 1\n"}, "feat: a", base_ts, "Claude Developer", "claude@example.net")
        _commit_files(repo, {"b.py": "b = 2\n"}, "feat: b", base_ts + 86400, "Devin Smith", "devin@example.org")
        r_hum = analyze_repo(repo)
        check(
            "T24_human_claude_and_devin_not_false_bot",
            r_hum["ok"] and r_hum["metrics"]["ai_coauthored_commits"] == 0 and r_hum["status"] == "PASS",
            str(r_hum),
        )

    # Test 25: Real bots (`[bot]`, `Claude Code <noreply@anthropic.com>`) still detected
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"a.py": "a = 1\n"}, "chore: bump", base_ts, "dependabot[bot]", "dependabot[bot]@users.noreply.github.com")
        _commit_files(repo, {"b.py": "b = 2\n"}, "feat: gen", base_ts + 86400, "Claude Code", "noreply@anthropic.com")
        r_bot = analyze_repo(repo)
        check(
            "T25_real_bot_and_ai_noreply_detected",
            r_bot["ok"] and r_bot["metrics"]["ai_coauthored_commits"] == 2 and r_bot["status"] == "WARN",
            str(r_bot),
        )

    # Test 26: --require-clean flags uncommitted dirty files (`DIRTY_WORKING_TREE`)
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"a.py": "a = 1\n"}, "feat: a", base_ts, "Alice", "a@example.com")
        (repo / "dirty.py").write_text("d = 1\n", encoding="utf-8")
        r_dirty = analyze_repo(repo, require_clean=True)
        (repo / "dirty.py").unlink()
        r_clean = analyze_repo(repo, require_clean=True)
        check(
            "T26_require_clean_dirty_worktree",
            r_dirty["status"] == "WARN"
            and any(f["rule_id"] == "DIRTY_WORKING_TREE" for f in r_dirty["findings"])
            and r_clean["status"] == "PASS",
            f"dirty={r_dirty}, clean={r_clean}",
        )

    # Test 27: CLI --ai-collapse-warn-pct works on valid % and returns exit code 2 on out-of-range %
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"a.py": "a = 1\n"}, "feat: a", base_ts, "Alice", "a@example.com")
        rc_ok_ai = main(["--repo", str(repo), "--ai-collapse-warn-pct", "35", "--format", "json"])
        rc_bad_ai = main(["--repo", str(repo), "--ai-collapse-warn-pct", "150", "--format", "json"])
        check("T27_cli_ai_collapse_warn_pct", rc_ok_ai == 0 and rc_bad_ai == 2, f"rc=({rc_ok_ai},{rc_bad_ai})")

    # Test 28: --enforce-gate blocks 0-commit shallow clone false-green (`SHALLOW_HISTORY_INSUFFICIENT`, rc=1)
    with tempfile.TemporaryDirectory() as tmp:
        src_r = Path(tmp) / "src28"
        sh_r = Path(tmp) / "sh28"
        src_r.mkdir()
        _init_temp_repo(src_r)
        _commit_files(src_r, {"a.ts": "export const a = 1;\n"}, "feat: init", base_ts, "Alice", "a@example.com")
        subprocess.run(["git", "clone", "-q", "--depth", "1", src_r.as_uri(), str(sh_r)], check=True, capture_output=True)
        r_sh_gate = analyze_repo(sh_r, enforce_gate=True)
        rc_sh_gate = main(["--repo", str(sh_r), "--enforce-gate", "--format", "json"])
        check(
            "T28_enforce_gate_blocks_shallow_zero_commit",
            r_sh_gate["status"] == "FAIL"
            and any(f["rule_id"] == "SHALLOW_HISTORY_INSUFFICIENT" for f in r_sh_gate["findings"])
            and rc_sh_gate == 1,
            f"r={r_sh_gate}, rc={rc_sh_gate}",
        )

    # Test 29: --enforce-gate blocks empty --rev-range (`NO_COMMITS_ANALYZED`, rc=1)
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _init_temp_repo(repo)
        _commit_files(repo, {"a.ts": "export const a = 1;\n"}, "feat: init", base_ts, "Alice", "a@example.com")
        r_emp_gate = analyze_repo(repo, rev_range="HEAD..HEAD", enforce_gate=True)
        rc_emp_gate = main(["--repo", str(repo), "--rev-range", "HEAD..HEAD", "--enforce-gate", "--format", "json"])
        check(
            "T29_enforce_gate_blocks_empty_rev_range",
            r_emp_gate["status"] == "FAIL"
            and any(f["rule_id"] == "NO_COMMITS_ANALYZED" for f in r_emp_gate["findings"])
            and rc_emp_gate == 1,
            f"r={r_emp_gate}, rc={rc_emp_gate}",
        )

    # Test 30: Monorepo --scope isolates package slice from noisy sibling package churn + writes --json-out
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "mono"
        repo.mkdir()
        _init_temp_repo(repo)
        _commit_files(repo, {"packages/system/a.ts": "export const a = 1;\n"}, "feat(system): base", base_ts, "Alice", "a@example.com")
        _, b_sha, _ = _run_git(repo, ["rev-parse", "HEAD"])
        _commit_files(repo, {"packages/system/b.ts": "export const b = 2;\n"}, "feat(system): clean add", base_ts + 3600, "Bob", "b@example.com")
        _commit_files(
            repo,
            {"packages/react/noisy.ts": "\n".join(f"export const x_{i} = {i};" for i in range(450)) + "\n"},
            "feat(react): oversized drop",
            base_ts + 7200,
            "Alice",
            "a@example.com",
        )
        out_json = Path(tmp) / "scoped_rcpt.json"
        rc_sc = main(
            [
                "--repo",
                str(repo),
                "--rev-range",
                f"{b_sha.strip()}..HEAD",
                "--scope",
                "packages/system",
                "--enforce-gate",
                "--fail-on-warn",
                "--format",
                "json",
                "--json-out",
                str(out_json),
            ]
        )
        rc_unsc = main(["--repo", str(repo), "--rev-range", f"{b_sha.strip()}..HEAD", "--enforce-gate", "--fail-on-warn", "--format", "json"])
        sc_data = json.loads(out_json.read_text(encoding="utf-8")) if out_json.is_file() else {}
        check(
            "T30_monorepo_scope_and_json_out",
            rc_sc == 0 and sc_data.get("commits_analyzed") == 1 and sc_data.get("status") == "PASS" and rc_unsc == 1,
            f"rc_sc={rc_sc}, rc_unsc={rc_unsc}, sc_data={sc_data}",
        )

    # Test 31: --scope traversal & symlink/junction --repo fail closed with exit code 2
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "real_repo"
        repo.mkdir()
        _init_temp_repo(repo)
        _commit_files(repo, {"a.py": "x = 1\n"}, "feat: a", base_ts, "Alice", "a@example.com")
        rc_trav = main(["--repo", str(repo), "--scope", "../outside", "--format", "json"])
        link_p = Path(tmp) / "junc_repo"
        linked = False
        try:
            link_p.symlink_to(repo, target_is_directory=True)
            linked = True
        except OSError:
            if os.name == "nt":
                linked = subprocess.run(["cmd", "/c", "mklink", "/J", str(link_p), str(repo)], capture_output=True).returncode == 0
        rc_junc = 2
        if linked:
            rc_junc = main(["--repo", str(link_p), "--format", "json"])
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "rmdir", str(link_p)], capture_output=True)
            else:
                link_p.unlink(missing_ok=True)
        check("T31_scope_traversal_and_repo_junction_exit_2", rc_trav == 2 and rc_junc == 2, f"rc_trav={rc_trav}, rc_junc={rc_junc}")

    total = 31
    passed = total - len(failures)
    print(f"SELFTEST: {passed}/{total} PASSED")
    if failures:
        for item in failures:
            print(f"  FAIL: {item}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only Git delivery telemetry & churn auditor (anti-vanity metrics)."
    )
    parser.add_argument("--repo", type=str, help="Path to target Git repository (read-only).")
    parser.add_argument("--window-days", type=int, default=14, help="Short-horizon churn window in days (default: 14).")
    parser.add_argument("--max-commits", type=int, default=500, help="Max non-merge commits to inspect (default: 500).")
    parser.add_argument("--since", type=str, default=None, help="Optional git log --since filter (e.g. '90 days ago').")
    parser.add_argument("--rev-range", type=str, default=None, help="Optional git revision range (e.g. 'BASE..HEAD') for branch/slice delivery audit.")
    parser.add_argument("--scope", action="append", default=[], help="Repeatable repo-relative path scope for Monorepo package slices.")
    parser.add_argument(
        "--enforce-gate",
        "--require-commits",
        dest="enforce_gate",
        action="store_true",
        help="Fail closed (exit code 1) when 0 non-grafted commits are analyzed (blocks shallow-clone / empty-window false green).",
    )
    parser.add_argument("--require-clean", action="store_true", help="Emit DIRTY_WORKING_TREE WARN when uncommitted files exist.")
    parser.add_argument("--oversized-lines", type=int, default=400, help="Line threshold for oversized commit (default: 400).")
    parser.add_argument("--oversized-files", type=int, default=15, help="File-count threshold for oversized commit (default: 15).")
    parser.add_argument("--churn-warn-pct", type=float, default=15.0, help="Warn threshold for 14-day churn %% (default: 15.0).")
    parser.add_argument("--revert-warn-pct", type=float, default=8.0, help="Warn threshold for revert rate %% (default: 8.0).")
    parser.add_argument("--concentration-warn-pct", type=float, default=70.0, help="Warn threshold for top-author share %% (default: 70.0).")
    parser.add_argument("--ai-collapse-warn-pct", type=float, default=25.0, help="Warn threshold for AI/bot co-authored commit %% (default: 25.0).")
    parser.add_argument("--format", choices=["json", "markdown"], default="markdown", help="Output format.")
    parser.add_argument("--json-out", type=str, default=None, help="Optional path to persist structured JSON report.")
    parser.add_argument("--fail-on-warn", action="store_true", help="Exit with code 1 when any WARN finding is triggered.")
    parser.add_argument("--demo-synthetic", action="store_true", help="Run demo against an isolated temporary synthetic Git repo.")
    parser.add_argument("--selftest", action="store_true", help="Run 31 built-in self-tests (safe under python -O).")

    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest()
    if args.demo_synthetic:
        report = run_demo_synthetic(fmt=args.format)
        return 1 if (args.fail_on_warn and report["status"] == "WARN") else 0
    if not args.repo:
        parser.print_help(sys.stderr)
        return 2

    report = analyze_repo(
        Path(args.repo),
        window_days=args.window_days,
        max_commits=args.max_commits,
        since=args.since,
        rev_range=args.rev_range,
        scopes=args.scope or None,
        enforce_gate=args.enforce_gate,
        require_clean=args.require_clean,
        oversized_lines=args.oversized_lines,
        oversized_files=args.oversized_files,
        churn_warn_pct=args.churn_warn_pct,
        revert_warn_pct=args.revert_warn_pct,
        concentration_warn_pct=args.concentration_warn_pct,
        ai_collapse_warn_pct=args.ai_collapse_warn_pct,
    )
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if not report.get("ok"):
        if args.format == "json":
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(render_markdown(report), file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(render_markdown(report))

    if report["status"] == "FAIL":
        return 1
    if args.fail_on_warn and report["status"] == "WARN":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
