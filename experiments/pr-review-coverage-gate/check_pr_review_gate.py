#!/usr/bin/env python3
"""
PR Diff Coverage & Review Evidence Gate (Pure Python 3 Stdlib)

Reconciles full Git changes (staged + unstaged + untracked, or BASE...HEAD)
against a structured review receipt JSON, detects >32 KiB silent truncation,
and rejects hollow LGTM sign-offs lacking file coverage, caller impact checks,
human ownership, or passing verification command evidence.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

DEFAULT_MAX_PACKET_BYTES = 32768
PASSING_VERDICTS = {"LGTM", "PASS", "PASSED", "APPROVE", "APPROVED"}
NON_PASSING_VERDICTS = {
    "FAIL",
    "FAILED",
    "REJECT",
    "REJECTED",
    "REQUEST_CHANGES",
    "CHANGES_REQUESTED",
    "BLOCK",
    "BLOCKED",
}
AGENT_AUTHOR_TYPES = {"agent", "ai", "bot", "copilot", "automation"}
BOT_IDENTITY_RE = re.compile(
    r"(\[bot\]$|\b(?:github-actions|dependabot|renovate|copilot-swe-agent|claude-code|codex-agent|gemini-cli|openhands-agent)\b)",
    re.I,
)


TRANSIENT_RUNTIME_DIR_PARTS = {
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".vitest",
    ".nyc_output",
    ".turbo",
    ".parcel-cache",
    "node_modules",
    ".venv",
    ".cache",
    ".next",
    ".svelte-kit",
}


class PathEscapeError(ValueError):
    """Raised when --audit-repo or --scope traverses a symlink/junction or escapes repo root."""


def _is_link_or_junction(path: Path) -> bool:
    try:
        is_junc = getattr(os.path, "isjunction", None)
        return path.is_symlink() or (is_junc is not None and bool(is_junc(str(path))))
    except OSError:
        return False


def _validate_and_normalize_scopes(repo_root: Path, scopes: list[str] | None) -> list[str]:
    if not scopes:
        return []
    cleaned: list[str] = []
    for raw in scopes:
        s = raw.strip().replace("\\", "/").strip("/")
        if not s or Path(raw).is_absolute():
            raise PathEscapeError(f"Invalid --scope path: {raw!r}")
        parts = [p for p in s.split("/") if p and p != "."]
        if not parts or any(p == ".." for p in parts):
            raise PathEscapeError(f"--scope escapes repository root: {raw!r}")
        cur = repo_root
        for part in parts:
            cur = cur / part
            if _is_link_or_junction(cur):
                raise PathEscapeError(f"--scope traverses symlink or NTFS junction: {raw!r}")
        if not cur.resolve().is_relative_to(repo_root):
            raise PathEscapeError(f"--scope escapes repository root: {raw!r}")
        cleaned.append("/".join(parts))
    return sorted(set(cleaned))


def _filter_changes_by_scopes(changes: dict[str, Any], scopes: list[str]) -> dict[str, Any]:
    if not scopes:
        return changes

    def keep(p: str) -> bool:
        norm = _normalize_rel_path(p).strip("/")
        return any(norm == sc or norm.startswith(sc + "/") for sc in scopes)

    staged = [p for p in changes.get("staged_files", []) if keep(p)]
    unstaged = [p for p in changes.get("unstaged_files", []) if keep(p)]
    untracked = [p for p in changes.get("untracked_files", []) if keep(p)]
    all_changed = sorted(set(staged) | set(unstaged) | set(untracked))
    sizes = {k: int(changes.get("file_sizes_bytes", {}).get(k, 0)) for k in all_changed}
    return {
        "mode": changes.get("mode", "working-tree"),
        "scopes": scopes,
        "staged_files": staged,
        "unstaged_files": unstaged,
        "untracked_files": untracked,
        "all_changed_files": all_changed,
        "file_sizes_bytes": sizes,
        "total_packet_bytes": sum(sizes.values()),
    }


def _is_transient_runtime_artifact(norm_p: str) -> bool:
    clean = norm_p.strip("/")
    if not clean:
        return False
    parts = clean.split("/")
    leaf = parts[-1].lower()
    return (
        any(p in TRANSIENT_RUNTIME_DIR_PARTS for p in parts)
        or leaf.endswith((".pyc", ".pyo"))
        or leaf == ".claude_review_state.json"
        or leaf.endswith("pending_approvals.jsonl")
    )


def _compute_worktree_tree_sha(repo_root: Path) -> str | None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="pr_rev_idx_"))
    try:
        env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
        env["GIT_INDEX_FILE"] = str(tmp_dir / "index")
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        subprocess.run(["git", "-C", str(repo_root), "read-tree", "HEAD"], env=env, capture_output=True)
        add_p = subprocess.run(
            [
                "git",
                "-C",
                str(repo_root),
                "add",
                "-A",
                "--",
                ".",
                ":(glob,exclude)**/.claude_review_state.json",
                ":(glob,exclude)**/*pending_approvals.jsonl",
                ":(glob,exclude)**/__pycache__/**",
                ":(glob,exclude)**/*.pyc",
                ":(glob,exclude)**/*.pyo",
                ":(glob,exclude)**/node_modules/**",
                ":(glob,exclude)**/.venv/**",
                ":(glob,exclude)**/.turbo/**",
                ":(glob,exclude)**/.cache/**",
                ":(glob,exclude)**/.next/**",
                ":(glob,exclude)**/.svelte-kit/**",
            ],
            env=env,
            capture_output=True,
        )
        if add_p.returncode != 0:
            return None
        wt_p = subprocess.run(["git", "-C", str(repo_root), "write-tree"], env=env, capture_output=True, text=True)
        sha = wt_p.stdout.strip()
        return sha if wt_p.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", sha) else None
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
CODE_EXTENSIONS = {
    ".py",
    ".ts",
    ".tsx",
    ".mts",
    ".cts",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".svelte",
    ".vue",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".c",
    ".cc",
    ".cpp",
    ".h",
    ".hpp",
    ".cs",
    ".rb",
    ".php",
    ".sh",
    ".ps1",
}


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def _normalize_rel_path(path_str: str) -> str:
    cleaned = path_str.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def _run_git(repo_root: Path, args: list[str]) -> tuple[int, bytes, str]:
    proc = subprocess.run(
        ["git", "-c", "core.quotepath=false", "-C", str(repo_root), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    stderr_text = proc.stderr.decode("utf-8", errors="replace").strip()
    return proc.returncode, proc.stdout, stderr_text


def _unquote_git_path(raw_path: str) -> str:
    text = raw_path.strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        inner = text[1:-1]
        buf = bytearray()
        i = 0
        n = len(inner)
        while i < n:
            ch = inner[i]
            if ch == "\\" and i + 1 < n:
                nxt = inner[i + 1]
                if nxt in "01234567" and i + 3 < n and all(c in "01234567" for c in inner[i + 1 : i + 4]):
                    buf.append(int(inner[i + 1 : i + 4], 8))
                    i += 4
                    continue
                esc_map = {"n": 10, "r": 13, "t": 9, "\\": 92, '"': 34}
                if nxt in esc_map:
                    buf.append(esc_map[nxt])
                    i += 2
                    continue
            buf.extend(ch.encode("utf-8"))
            i += 1
        text = buf.decode("utf-8", errors="replace")
    return text


def _strip_diff_prefix(path_str: str, prefix: str) -> str:
    unquoted = _unquote_git_path(path_str)
    if unquoted.startswith(prefix):
        unquoted = unquoted[len(prefix) :]
    return _normalize_rel_path(unquoted)


def _extract_section_path(section_lines: list[bytes]) -> str:
    rename_to = ""
    plus_path = ""
    minus_path = ""
    header_b = ""

    for raw_line in section_lines:
        line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
        if line.startswith("rename to "):
            rename_to = _normalize_rel_path(_unquote_git_path(line[10:]))
        elif line.startswith("+++ ") and not plus_path:
            target = line[4:].split("\t", 1)[0].strip()
            if target != "/dev/null":
                plus_path = _strip_diff_prefix(target, "b/")
        elif line.startswith("--- ") and not minus_path:
            src = line[4:].split("\t", 1)[0].strip()
            if src != "/dev/null":
                minus_path = _strip_diff_prefix(src, "a/")
        elif line.startswith("diff --git ") and not header_b:
            rest = line[11:]
            marker = " b/"
            pos = rest.rfind(marker)
            if pos != -1:
                header_b = _normalize_rel_path(_unquote_git_path(rest[pos + len(marker) :]))
            else:
                marker_q = ' "b/'
                pos_q = rest.rfind(marker_q)
                if pos_q != -1:
                    header_b = _strip_diff_prefix(rest[pos_q + 1 :], "b/")

    return rename_to or plus_path or minus_path or header_b


def parse_unified_diff_bytes(raw: bytes) -> dict[str, int]:
    """Parse a single unified git diff or multi-commit .patch into per-file byte sizes."""
    if not raw:
        return {}
    file_sizes: dict[str, int] = {}
    current_lines: list[bytes] = []

    def flush() -> None:
        if not current_lines:
            return
        path = _extract_section_path(current_lines)
        if path:
            file_sizes[path] = file_sizes.get(path, 0) + sum(len(x) for x in current_lines)

    for line in raw.splitlines(keepends=True):
        if line.startswith(b"diff --git "):
            flush()
            current_lines = [line]
        elif current_lines:
            current_lines.append(line)
    flush()
    return file_sizes


def collect_patch_changes(patch_path: Path) -> dict[str, Any]:
    """Collect changed files and exact per-file diff byte sizes from a unified .patch/.diff file."""
    if not patch_path.exists() or not patch_path.is_file():
        raise FileNotFoundError(f"Patch file does not exist: {patch_path.name}")
    raw = patch_path.read_bytes()
    file_sizes = parse_unified_diff_bytes(raw)
    if not file_sizes:
        raise ValueError(f"No valid 'diff --git' sections found in patch file: {patch_path.name}")
    all_changed = sorted(file_sizes.keys())
    return {
        "mode": f"patch:{patch_path.name}",
        "staged_files": all_changed,
        "unstaged_files": [],
        "untracked_files": [],
        "all_changed_files": all_changed,
        "file_sizes_bytes": {k: file_sizes[k] for k in all_changed},
        "total_packet_bytes": sum(file_sizes.values()),
    }


def collect_git_changes(repo_root: Path, base_ref: str = "") -> dict[str, Any]:
    """Collect staged, unstaged, and untracked files (or BASE...HEAD range) with exact byte sizes."""
    if not repo_root.exists() or not repo_root.is_dir():
        raise FileNotFoundError(f"Repository directory does not exist: {repo_root.name}")

    rc, _, err = _run_git(repo_root, ["rev-parse", "--is-inside-work-tree"])
    if rc != 0:
        raise RuntimeError(f"Not a valid Git working tree ({err or 'git rev-parse failed'})")

    staged: list[str] = []
    unstaged: list[str] = []
    untracked: list[str] = []
    file_sizes: dict[str, int] = {}

    if base_ref:
        rc, raw, err = _run_git(repo_root, ["diff", "-M", "--name-status", "-z", f"{base_ref}...HEAD"])
        if rc != 0:
            raise RuntimeError(f"Failed to diff range {base_ref}...HEAD: {err}")
        rc_d, diff_raw, err_d = _run_git(repo_root, ["diff", "-M", f"{base_ref}...HEAD"])
        if rc_d != 0:
            raise RuntimeError(f"Failed to read unified diff for {base_ref}...HEAD: {err_d}")
        diff_sizes = parse_unified_diff_bytes(diff_raw)

        tokens = [t.decode("utf-8", errors="replace") for t in raw.split(b"\x00") if t]
        idx = 0
        while idx < len(tokens):
            status = tokens[idx]
            idx += 1
            if status.startswith(("R", "C")) and idx + 1 < len(tokens):
                _old_path = tokens[idx]
                new_path = _normalize_rel_path(tokens[idx + 1])
                idx += 2
                staged.append(new_path)
                file_sizes[new_path] = diff_sizes.get(new_path, 0)
            elif idx < len(tokens):
                rel_path = _normalize_rel_path(tokens[idx])
                idx += 1
                staged.append(rel_path)
                file_sizes[rel_path] = diff_sizes.get(rel_path, 0)
    else:
        rc, raw, err = _run_git(repo_root, ["status", "--porcelain=v1", "-z", "-uall"])
        if rc != 0:
            raise RuntimeError(f"Failed to read git status: {err}")
        entries = raw.split(b"\x00")
        idx = 0
        while idx < len(entries):
            entry = entries[idx]
            idx += 1
            if not entry or len(entry) < 4:
                continue
            x = chr(entry[0])
            y = chr(entry[1])
            path_part = entry[3:].decode("utf-8", errors="replace")
            if x in ("R", "C") or y in ("R", "C"):
                # In porcelain -z, rename/copy emits destination then source
                if idx < len(entries):
                    idx += 1
            rel_path = _normalize_rel_path(path_part)
            if _is_transient_runtime_artifact(rel_path):
                continue
            if x == "?" and y == "?":
                untracked.append(rel_path)
                abs_path = repo_root / rel_path
                try:
                    file_sizes[rel_path] = abs_path.stat().st_size if abs_path.is_file() else 0
                except OSError:
                    file_sizes[rel_path] = 0
            else:
                if x not in (" ", "?"):
                    staged.append(rel_path)
                if y not in (" ", "?"):
                    unstaged.append(rel_path)

        staged_sizes: dict[str, int] = {}
        unstaged_sizes: dict[str, int] = {}
        if staged:
            rc_s, raw_s, _ = _run_git(repo_root, ["diff", "--cached", "-M"])
            if rc_s == 0:
                staged_sizes = parse_unified_diff_bytes(raw_s)
        if unstaged:
            rc_u, raw_u, _ = _run_git(repo_root, ["diff", "-M"])
            if rc_u == 0:
                unstaged_sizes = parse_unified_diff_bytes(raw_u)

        for rel_path in set(staged) | set(unstaged):
            file_sizes[rel_path] = staged_sizes.get(rel_path, 0) + unstaged_sizes.get(rel_path, 0)

    all_changed = sorted(set(staged) | set(unstaged) | set(untracked))
    return {
        "mode": f"range:{base_ref}...HEAD" if base_ref else "working-tree",
        "staged_files": sorted(set(staged)),
        "unstaged_files": sorted(set(unstaged)),
        "untracked_files": sorted(set(untracked)),
        "all_changed_files": all_changed,
        "file_sizes_bytes": {k: file_sizes.get(k, 0) for k in all_changed},
        "total_packet_bytes": sum(file_sizes.get(k, 0) for k in all_changed),
    }


def plan_truncation_and_shards(
    file_sizes: dict[str, int], max_packet_bytes: int = DEFAULT_MAX_PACKET_BYTES
) -> dict[str, Any]:
    """Detect >max_packet_bytes truncation risk and build deterministic review shards."""
    if max_packet_bytes <= 0:
        raise ValueError("max_packet_bytes must be a positive integer")

    ordered = sorted(file_sizes.items(), key=lambda kv: kv[0])
    total_bytes = sum(max(0, sz) for _, sz in ordered)
    truncated = total_bytes > max_packet_bytes

    included_before_cap: list[str] = []
    omitted_after_cap: list[str] = []
    running = 0
    for path, sz in ordered:
        sz = max(0, sz)
        if running + sz <= max_packet_bytes and not omitted_after_cap:
            included_before_cap.append(path)
            running += sz
        else:
            omitted_after_cap.append(path)

    shards: list[dict[str, Any]] = []
    cur_files: list[str] = []
    cur_bytes = 0
    oversized_single_files: list[str] = []
    for path, sz in ordered:
        sz = max(0, sz)
        if sz > max_packet_bytes:
            oversized_single_files.append(path)
            if cur_files:
                shards.append({"files": cur_files, "bytes": cur_bytes})
                cur_files, cur_bytes = [], 0
            shards.append({"files": [path], "bytes": sz, "requires_hunk_split": True})
            continue
        if cur_files and cur_bytes + sz > max_packet_bytes:
            shards.append({"files": cur_files, "bytes": cur_bytes})
            cur_files, cur_bytes = [], 0
        cur_files.append(path)
        cur_bytes += sz
    if cur_files:
        shards.append({"files": cur_files, "bytes": cur_bytes})

    return {
        "max_packet_bytes": max_packet_bytes,
        "total_packet_bytes": total_bytes,
        "exceeds_single_packet": truncated,
        "included_before_cap_count": len(included_before_cap),
        "omitted_after_cap_files": omitted_after_cap if truncated else [],
        "oversized_single_files": oversized_single_files,
        "recommended_shard_count": len(shards),
        "recommended_shards": shards,
    }


def audit_review_receipt(
    changes: dict[str, Any],
    receipt: Any,
    max_packet_bytes: int = DEFAULT_MAX_PACKET_BYTES,
    *,
    tree_receipt: dict[str, Any] | None = None,
    live_tree_sha: str | None = None,
) -> dict[str, Any]:
    """Validate a review receipt against actual git changes and truncation/evidence rules."""
    findings: list[dict[str, Any]] = []

    def add_finding(code: str, severity: str, message: str, details: Any = None) -> None:
        item: dict[str, Any] = {"code": code, "severity": severity, "message": message}
        if details is not None:
            item["details"] = details
        findings.append(item)

    truncation = plan_truncation_and_shards(changes.get("file_sizes_bytes", {}), max_packet_bytes)

    if not isinstance(receipt, dict):
        add_finding("MALFORMED_RECEIPT", "HIGH", "Review receipt must be a JSON object.")
        return {"passed": False, "findings": findings, "truncation": truncation}

    raw_reviewed = receipt.get("reviewed_files")
    if not isinstance(raw_reviewed, list) or not all(isinstance(x, str) for x in raw_reviewed):
        add_finding("MALFORMED_RECEIPT", "HIGH", "reviewed_files must be a list of relative file path strings.")
        reviewed_set: set[str] = set()
    else:
        reviewed_set = {_normalize_rel_path(x) for x in raw_reviewed if x.strip()}

    excluded_set: set[str] = set()
    raw_excluded = receipt.get("explicitly_excluded", [])
    if not isinstance(raw_excluded, list):
        add_finding("MALFORMED_RECEIPT", "HIGH", "explicitly_excluded must be a list of {path, reason} objects.")
    else:
        for entry in raw_excluded:
            if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                add_finding("MALFORMED_RECEIPT", "HIGH", "Each explicitly_excluded item must have a string path.")
                continue
            reason = entry.get("reason")
            if not isinstance(reason, str) or not reason.strip():
                add_finding(
                    "EXCLUSION_WITHOUT_REASON",
                    "HIGH",
                    "Excluded file is missing a non-empty justification reason.",
                    {"path": _normalize_rel_path(entry["path"])},
                )
                continue
            excluded_set.add(_normalize_rel_path(entry["path"]))

    covered = reviewed_set | excluded_set
    all_changed = [_normalize_rel_path(p) for p in changes.get("all_changed_files", [])]
    untracked_set = {_normalize_rel_path(p) for p in changes.get("untracked_files", [])}

    missing_untracked = sorted(p for p in all_changed if p in untracked_set and p not in covered)
    missing_tracked = sorted(p for p in all_changed if p not in untracked_set and p not in covered)

    if missing_untracked:
        add_finding(
            "UNTRACKED_FILES_OMITTED",
            "HIGH",
            "Untracked files were omitted from review coverage (likely relied on git diff HEAD alone).",
            {"files": missing_untracked},
        )
    if missing_tracked:
        add_finding(
            "UNCOVERED_CHANGED_FILES",
            "HIGH",
            "Tracked staged/unstaged files were omitted from review coverage.",
            {"files": missing_tracked},
        )

    if truncation["exceeds_single_packet"]:
        sharded_ack = receipt.get("sharded_review") is True
        shards_reviewed = receipt.get("shards_reviewed")
        valid_shards_count = (
            isinstance(shards_reviewed, int)
            and not isinstance(shards_reviewed, bool)
            and shards_reviewed >= truncation["recommended_shard_count"]
        )
        if not (sharded_ack and valid_shards_count):
            add_finding(
                "TRUNCATION_UNACKNOWLEDGED",
                "HIGH",
                (
                    f"Review packet ({truncation['total_packet_bytes']} B) exceeds "
                    f"{max_packet_bytes} B limit without acknowledged sharded review."
                ),
                {
                    "recommended_shard_count": truncation["recommended_shard_count"],
                    "omitted_after_cap_count": len(truncation["omitted_after_cap_files"]),
                },
            )

    if truncation["oversized_single_files"] and receipt.get("hunk_split_reviewed") is not True:
        add_finding(
            "OVERSIZED_FILE_NOT_HUNK_SPLIT",
            "HIGH",
            "One or more changed files exceed the single-packet byte cap without hunk_split_reviewed: true.",
            {"oversized_files": truncation["oversized_single_files"]},
        )

    verdict = str(receipt.get("verdict", "")).strip().upper()
    if not verdict:
        add_finding(
            "MALFORMED_RECEIPT",
            "HIGH",
            "verdict must be a non-empty review decision (e.g., PASS/APPROVED or FAIL/REQUEST_CHANGES).",
        )
    elif verdict in NON_PASSING_VERDICTS:
        add_finding(
            "REVIEW_VERDICT_NOT_PASSING",
            "HIGH",
            f"Review receipt recorded a non-passing verdict ({verdict}) and cannot clear the merge gate.",
            {"verdict": verdict},
        )
    elif verdict not in PASSING_VERDICTS:
        add_finding(
            "INVALID_VERDICT",
            "HIGH",
            f"Unrecognized review verdict ({verdict}); expected a passing verdict or explicit rejection.",
            {"verdict": verdict},
        )
    commands = receipt.get("verification_commands")
    if not isinstance(commands, list):
        add_finding("MALFORMED_RECEIPT", "HIGH", "verification_commands must be a list of executed command records.")
        commands = []

    passing_cmds = []
    failing_cmds = []
    for cmd in commands:
        if not isinstance(cmd, dict):
            add_finding("MALFORMED_RECEIPT", "HIGH", "Each verification_commands entry must be an object.")
            continue
        cmd_raw = cmd.get("command") if isinstance(cmd.get("command"), str) else cmd.get("cmd")
        if not isinstance(cmd_raw, str) or not cmd_raw.strip():
            add_finding("MALFORMED_RECEIPT", "HIGH", "Each verification_commands entry must include a non-empty command (or cmd).")
            continue
        cmd_str = cmd_raw.strip()
        exit_code = cmd.get("exit_code")
        if not isinstance(exit_code, int) or isinstance(exit_code, bool):
            add_finding(
                "MALFORMED_RECEIPT",
                "HIGH",
                "Each verification_commands entry must include an integer exit_code.",
                {"command": cmd_str},
            )
            continue
        tests_ran = cmd.get("tests_ran", cmd.get("tests_run"))
        if tests_ran is not None:
            if isinstance(tests_ran, bool) or not isinstance(tests_ran, int) or tests_ran < 0:
                add_finding("MALFORMED_RECEIPT", "HIGH", "tests_ran / tests_run must be a non-negative integer.", {"command": cmd_str})
                continue
            if verdict in PASSING_VERDICTS and exit_code == 0 and tests_ran == 0:
                add_finding(
                    "ZERO_TESTS_EXECUTED",
                    "HIGH",
                    "Verification command reported 0 executed tests (fake green rejected).",
                    {"command": cmd_str},
                )
        tests_skipped = cmd.get("tests_skipped", cmd.get("skipped"))
        if tests_skipped is not None:
            if isinstance(tests_skipped, bool) or not isinstance(tests_skipped, int) or tests_skipped < 0:
                add_finding("MALFORMED_RECEIPT", "HIGH", "tests_skipped must be a non-negative integer.", {"command": cmd_str})
                continue
            if verdict in PASSING_VERDICTS and tests_skipped > 0 and not str(cmd.get("allow_skipped_reason", "")).strip():
                add_finding(
                    "SKIPPED_TESTS_UNJUSTIFIED",
                    "HIGH",
                    "Verification command reported skipped tests without allow_skipped_reason.",
                    {"command": cmd_str, "tests_skipped": tests_skipped},
                )
        if exit_code == 0:
            passing_cmds.append(cmd_str)
        else:
            failing_cmds.append({"command": cmd_str, "exit_code": exit_code})

    if verdict in PASSING_VERDICTS:
        if not passing_cmds:
            add_finding(
                "HOLLOW_LGTM_NO_EVIDENCE",
                "HIGH",
                "Passing verdict submitted without any executed verification command with exit_code == 0.",
            )
        if failing_cmds:
            add_finding(
                "FAILED_VERIFICATION_IGNORED",
                "HIGH",
                "Passing verdict submitted despite non-zero verification command exit codes.",
                {"failed": failing_cmds},
            )

    if tree_receipt is not None:
        rcpt_tree_sha = str(tree_receipt.get("tree_sha", "")).strip()
        if not re.fullmatch(r"[0-9a-f]{40}", rcpt_tree_sha):
            add_finding("MALFORMED_TREE_RECEIPT", "HIGH", "Tree receipt is missing a valid 40-hex tree_sha.")
        elif live_tree_sha is not None and live_tree_sha != rcpt_tree_sha:
            add_finding(
                "STALE_TREE_RECEIPT",
                "HIGH",
                f"Tree receipt tree_sha ({rcpt_tree_sha[:12]}) does not match live worktree ({live_tree_sha[:12]}).",
            )

    code_changed = [p for p in all_changed if Path(p).suffix.lower() in CODE_EXTENSIONS]
    if code_changed and receipt.get("caller_impact_checked") is not True:
        add_finding(
            "CALLER_IMPACT_UNCHECKED",
            "MEDIUM",
            "Code files changed but caller_impact_checked is not true.",
            {"code_files": code_changed},
        )

    author_type = str(receipt.get("author_type", "")).strip().lower()
    author_name = str(receipt.get("author", "")).strip()
    is_agent_pr = (author_type in AGENT_AUTHOR_TYPES) or (receipt.get("ai_assisted") is True)
    human_owner = receipt.get("human_owner")
    if is_agent_pr:
        if not isinstance(human_owner, str) or not human_owner.strip():
            add_finding(
                "MISSING_HUMAN_OWNER",
                "MEDIUM",
                "Agent/AI-assisted PR receipt is missing a named human_owner.",
            )
        else:
            owner_clean = human_owner.strip()
            if (
                owner_clean.lower() in AGENT_AUTHOR_TYPES
                or BOT_IDENTITY_RE.search(owner_clean)
                or (author_name and owner_clean.lower() == author_name.lower())
            ):
                add_finding(
                    "BOT_OR_SELF_HUMAN_OWNER",
                    "HIGH",
                    f"Agent PR human_owner ('{owner_clean}') cannot be a bot identity or identical to the automated author.",
                )

    high_count = sum(1 for f in findings if f["severity"] == "HIGH")
    medium_count = sum(1 for f in findings if f["severity"] == "MEDIUM")
    return {
        "passed": len(findings) == 0,
        "high_findings": high_count,
        "medium_findings": medium_count,
        "findings": findings,
        "truncation": truncation,
    }


def run_selftest() -> dict[str, Any]:
    """Run 12 deterministic positive, negative, boundary, and malformed-input regression tests."""
    cases: list[dict[str, Any]] = []

    def record(name: str, ok: bool, detail: str = "") -> None:
        cases.append({"name": name, "passed": ok, "detail": detail})

    base_changes = {
        "mode": "working-tree",
        "staged_files": ["src/app.py"],
        "unstaged_files": [],
        "untracked_files": ["tests/test_app.py"],
        "all_changed_files": ["src/app.py", "tests/test_app.py"],
        "file_sizes_bytes": {"src/app.py": 2400, "tests/test_app.py": 1800},
        "total_packet_bytes": 4200,
    }

    # 1. Clean full-coverage pass
    r1 = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "author_type": "agent",
            "human_owner": "maintainer-a",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest tests/test_app.py", "exit_code": 0}],
        },
    )
    record("01_clean_full_coverage_pass", r1["passed"] is True, f"findings={len(r1['findings'])}")

    # 2. Untracked test file omitted (classic git diff HEAD blind spot)
    r2 = audit_review_receipt(
        base_changes,
        {
            "verdict": "LGTM",
            "author_type": "agent",
            "human_owner": "maintainer-a",
            "reviewed_files": ["src/app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0}],
        },
    )
    codes2 = {f["code"] for f in r2["findings"]}
    record("02_untracked_test_file_omitted", (not r2["passed"]) and ("UNTRACKED_FILES_OMITTED" in codes2), str(sorted(codes2)))

    # 3. Tracked modified file omitted
    r3 = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "reviewed_files": ["tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0}],
        },
    )
    codes3 = {f["code"] for f in r3["findings"]}
    record("03_tracked_file_omitted", (not r3["passed"]) and ("UNCOVERED_CHANGED_FILES" in codes3), str(sorted(codes3)))

    # 4. >32 KiB silent truncation unacknowledged
    large_changes = {
        "mode": "working-tree",
        "staged_files": ["a.py", "b.py", "c.py"],
        "unstaged_files": [],
        "untracked_files": [],
        "all_changed_files": ["a.py", "b.py", "c.py"],
        "file_sizes_bytes": {"a.py": 18000, "b.py": 18000, "c.py": 6000},
        "total_packet_bytes": 42000,
    }
    r4 = audit_review_receipt(
        large_changes,
        {
            "verdict": "PASS",
            "reviewed_files": ["a.py", "b.py", "c.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0}],
        },
    )
    codes4 = {f["code"] for f in r4["findings"]}
    record(
        "04_truncation_over_32kib_unacknowledged",
        (not r4["passed"])
        and ("TRUNCATION_UNACKNOWLEDGED" in codes4)
        and (r4["truncation"]["omitted_after_cap_files"] == ["b.py", "c.py"]),
        str(sorted(codes4)),
    )

    # 5. >32 KiB sharded review properly acknowledged passes
    r5 = audit_review_receipt(
        large_changes,
        {
            "verdict": "PASS",
            "reviewed_files": ["a.py", "b.py", "c.py"],
            "sharded_review": True,
            "shards_reviewed": 2,
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0}],
        },
    )
    record("05_sharded_large_diff_acknowledged_pass", r5["passed"] is True, f"shards={r5['truncation']['recommended_shard_count']}")

    # 6. Hollow LGTM without verification command evidence
    r6 = audit_review_receipt(
        base_changes,
        {
            "verdict": "LGTM",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [],
        },
    )
    codes6 = {f["code"] for f in r6["findings"]}
    record("06_hollow_lgtm_no_evidence", (not r6["passed"]) and ("HOLLOW_LGTM_NO_EVIDENCE" in codes6), str(sorted(codes6)))

    # 7. Passing verdict ignoring failed verification command
    r7 = audit_review_receipt(
        base_changes,
        {
            "verdict": "APPROVED",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [
                {"command": "ruff check .", "exit_code": 0},
                {"command": "pytest", "exit_code": 1},
            ],
        },
    )
    codes7 = {f["code"] for f in r7["findings"]}
    record("07_failed_verification_ignored", (not r7["passed"]) and ("FAILED_VERIFICATION_IGNORED" in codes7), str(sorted(codes7)))

    # 8. Caller impact unchecked on code edit
    r8 = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": False,
            "verification_commands": [{"command": "pytest", "exit_code": 0}],
        },
    )
    codes8 = {f["code"] for f in r8["findings"]}
    record("08_caller_impact_unchecked", (not r8["passed"]) and ("CALLER_IMPACT_UNCHECKED" in codes8), str(sorted(codes8)))

    # 9. Agent PR missing human_owner
    r9 = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "author_type": "agent",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0}],
        },
    )
    codes9 = {f["code"] for f in r9["findings"]}
    record("09_agent_pr_missing_human_owner", (not r9["passed"]) and ("MISSING_HUMAN_OWNER" in codes9), str(sorted(codes9)))

    # 10. Explicit exclusion with valid reason passes vs empty reason fails
    r10_ok = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "reviewed_files": ["src/app.py"],
            "explicitly_excluded": [{"path": "tests/test_app.py", "reason": "generated fixture verified by pytest"}],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0}],
        },
    )
    r10_bad = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "reviewed_files": ["src/app.py"],
            "explicitly_excluded": [{"path": "tests/test_app.py", "reason": "   "}],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0}],
        },
    )
    codes10_bad = {f["code"] for f in r10_bad["findings"]}
    record(
        "10_explicit_exclusion_reason_guard",
        r10_ok["passed"] and (not r10_bad["passed"]) and ("EXCLUSION_WITHOUT_REASON" in codes10_bad),
        str(sorted(codes10_bad)),
    )

    # 11. Malformed non-object receipt rejected cleanly
    r11 = audit_review_receipt(base_changes, ["not", "an", "object"])
    codes11 = {f["code"] for f in r11["findings"]}
    record("11_malformed_receipt_rejected", (not r11["passed"]) and ("MALFORMED_RECEIPT" in codes11), str(sorted(codes11)))

    # 12. Invalid max_packet_bytes <= 0 rejected with ValueError
    raised_val_err = False
    try:
        plan_truncation_and_shards({"a.py": 10}, max_packet_bytes=0)
    except ValueError:
        raised_val_err = True
    record("12_invalid_max_packet_bytes_rejected", raised_val_err, "ValueError raised")

    # 13. Empty, FAIL, and unknown verdicts must not silently pass the gate
    r13_empty = audit_review_receipt(
        base_changes,
        {
            "verdict": "",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [],
        },
    )
    r13_fail = audit_review_receipt(
        base_changes,
        {
            "verdict": "FAIL",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 1}],
        },
    )
    r13_unknown = audit_review_receipt(
        base_changes,
        {
            "verdict": "MAYBE",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0}],
        },
    )
    codes13 = (
        {f["code"] for f in r13_empty["findings"]}
        | {f["code"] for f in r13_fail["findings"]}
        | {f["code"] for f in r13_unknown["findings"]}
    )
    record(
        "13_non_passing_and_invalid_verdicts_blocked",
        (not r13_empty["passed"])
        and (not r13_fail["passed"])
        and (not r13_unknown["passed"])
        and {"MALFORMED_RECEIPT", "REVIEW_VERDICT_NOT_PASSING", "INVALID_VERDICT"}.issubset(codes13),
        str(sorted(codes13)),
    )

    # 14. Case-insensitive agent author_type ("Agent", "AI") requires human_owner
    r14 = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "author_type": "Agent",
            "human_owner": "   ",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0}],
        },
    )
    codes14 = {f["code"] for f in r14["findings"]}
    record(
        "14_case_insensitive_agent_owner_required",
        (not r14["passed"]) and ("MISSING_HUMAN_OWNER" in codes14),
        str(sorted(codes14)),
    )

    # 15. Oversized single file (>32 KiB) requires hunk_split_reviewed: true
    oversized_changes = {
        "mode": "working-tree",
        "staged_files": ["src/huge.py"],
        "unstaged_files": [],
        "untracked_files": [],
        "all_changed_files": ["src/huge.py"],
        "file_sizes_bytes": {"src/huge.py": 45000},
        "total_packet_bytes": 45000,
    }
    r15_bad = audit_review_receipt(
        oversized_changes,
        {
            "verdict": "PASS",
            "reviewed_files": ["src/huge.py"],
            "sharded_review": True,
            "shards_reviewed": 1,
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0}],
        },
    )
    r15_ok = audit_review_receipt(
        oversized_changes,
        {
            "verdict": "PASS",
            "reviewed_files": ["src/huge.py"],
            "sharded_review": True,
            "shards_reviewed": 1,
            "hunk_split_reviewed": True,
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0}],
        },
    )
    codes15 = {f["code"] for f in r15_bad["findings"]}
    record(
        "15_oversized_single_file_hunk_split_guard",
        (not r15_bad["passed"]) and ("OVERSIZED_FILE_NOT_HUNK_SPLIT" in codes15) and r15_ok["passed"],
        str(sorted(codes15)),
    )

    # 16. Unified diff parser handles rename, deletion, multi-commit accumulation, and quoted UTF-8 paths
    sample_patch = (
        b"diff --git a/src/old.py b/src/new.py\n"
        b"similarity index 96%\n"
        b"rename from src/old.py\n"
        b"rename to src/new.py\n"
        b"--- a/src/old.py\n"
        b"+++ b/src/new.py\n"
        b"@@ -1 +1,2 @@\n"
        b" x = 1\n"
        b"+y = 2\n"
        b"diff --git a/docs/obsolete.md b/docs/obsolete.md\n"
        b"deleted file mode 100644\n"
        b"--- a/docs/obsolete.md\n"
        b"+++ /dev/null\n"
        b"@@ -1 +0,0 @@\n"
        b"-bye\n"
        b'diff --git "a/docs/\\344\\270\\255\\346\\226\\207.md" "b/docs/\\344\\270\\255\\346\\226\\207.md"\n'
        b'--- /dev/null\n'
        b'+++ "b/docs/\\344\\270\\255\\346\\226\\207.md"\n'
        b"@@ -0,0 +1 @@\n"
        b"+hello\n"
    )
    parsed16 = parse_unified_diff_bytes(sample_patch)
    record(
        "16_unified_diff_rename_delete_utf8_parse",
        set(parsed16.keys()) == {"src/new.py", "docs/obsolete.md", "docs/中文.md"}
        and all(v > 0 for v in parsed16.values()),
        str(sorted(parsed16.keys())),
    )

    # 17. Malformed verification_commands (blank command or boolean exit_code) rejected
    r17 = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [
                {"command": "   ", "exit_code": 0},
                {"command": "pytest", "exit_code": False},
            ],
        },
    )
    codes17 = {f["code"] for f in r17["findings"]}
    record(
        "17_malformed_verification_commands_rejected",
        (not r17["passed"]) and ("MALFORMED_RECEIPT" in codes17) and ("HOLLOW_LGTM_NO_EVIDENCE" in codes17),
        str(sorted(codes17)),
    )

    # 18. Missing patch file rejected cleanly with FileNotFoundError
    raised_fnf = False
    try:
        collect_patch_changes(Path("__nonexistent_pr_review_gate_test__.patch"))
    except FileNotFoundError:
        raised_fnf = True
    record("18_missing_patch_file_rejected", raised_fnf, "FileNotFoundError raised")

    # 19. TreeBoundVerificationReceipt `cmd` & `tests_ran` accepted directly in verification_commands
    r19 = audit_review_receipt(
        base_changes,
        {
            "verdict": "APPROVED",
            "author_type": "agent",
            "human_owner": "maintainer-a",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"id": "ut", "cmd": "pytest", "status": "passed", "exit_code": 0, "tests_ran": 12, "tests_skipped": 0}],
        },
    )
    record("19_tree_receipt_cmd_and_tests_ran_accepted", r19["passed"] is True, str(r19["findings"]))

    # 20. Zero-test (`tests_ran: 0`) fake-green rejected under passing verdict
    r20 = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0, "tests_ran": 0}],
        },
    )
    record("20_zero_tests_fake_green_rejected", (not r20["passed"]) and any(f["code"] == "ZERO_TESTS_EXECUTED" for f in r20["findings"]), str(r20["findings"]))

    # 21. Unjustified skipped tests (`tests_skipped: 2`) rejected unless allow_skipped_reason is given
    r21_bad = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0, "tests_ran": 8, "tests_skipped": 2}],
        },
    )
    r21_ok = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0, "tests_ran": 8, "tests_skipped": 2, "allow_skipped_reason": "Windows POSIX-only test"}],
        },
    )
    record(
        "21_skipped_tests_require_justification",
        (not r21_bad["passed"]) and any(f["code"] == "SKIPPED_TESTS_UNJUSTIFIED" for f in r21_bad["findings"]) and r21_ok["passed"],
        str(r21_bad["findings"]),
    )

    # 22. Bot or self identity as `human_owner` rejected
    r22_bot = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "author_type": "agent",
            "human_owner": "github-actions[bot]",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0, "tests_ran": 5}],
        },
    )
    r22_self = audit_review_receipt(
        base_changes,
        {
            "verdict": "PASS",
            "author_type": "agent",
            "author": "codex-worker",
            "human_owner": "codex-worker",
            "reviewed_files": ["src/app.py", "tests/test_app.py"],
            "caller_impact_checked": True,
            "verification_commands": [{"command": "pytest", "exit_code": 0, "tests_ran": 5}],
        },
    )
    record(
        "22_bot_or_self_human_owner_rejected",
        (not r22_bot["passed"])
        and any(f["code"] == "BOT_OR_SELF_HUMAN_OWNER" for f in r22_bot["findings"])
        and (not r22_self["passed"])
        and any(f["code"] == "BOT_OR_SELF_HUMAN_OWNER" for f in r22_self["findings"]),
        str(r22_bot["findings"]),
    )

    # 23. Tree receipt SHA match passes vs post-test tree_sha drift blocked as STALE_TREE_RECEIPT
    sha_a = "a" * 40
    sha_b = "b" * 40
    clean_rcpt = {
        "verdict": "PASS",
        "reviewed_files": ["src/app.py", "tests/test_app.py"],
        "caller_impact_checked": True,
        "verification_commands": [{"command": "pytest", "exit_code": 0, "tests_ran": 5}],
    }
    r23_ok = audit_review_receipt(base_changes, clean_rcpt, tree_receipt={"tree_sha": sha_a}, live_tree_sha=sha_a)
    r23_stale = audit_review_receipt(base_changes, clean_rcpt, tree_receipt={"tree_sha": sha_a}, live_tree_sha=sha_b)
    record(
        "23_tree_receipt_match_vs_stale_drift_blocked",
        r23_ok["passed"] and (not r23_stale["passed"]) and any(f["code"] == "STALE_TREE_RECEIPT" for f in r23_stale["findings"]),
        str(r23_stale["findings"]),
    )

    # 24. Transient __pycache__/*.pyc, .claude_review_state.json, .svelte-kit & pending_approvals.jsonl ignored cleanly
    record(
        "24_transient_pycache_and_approvals_filtered",
        _is_transient_runtime_artifact("pkg/__pycache__/mod.cpython-313.pyc")
        and _is_transient_runtime_artifact(".claude/pending_approvals.jsonl")
        and _is_transient_runtime_artifact(".claude_review_state.json")
        and _is_transient_runtime_artifact(".svelte-kit/tsconfig.json")
        and not _is_transient_runtime_artifact("src/app.py"),
        "transient filter mismatch",
    )

    # 25. .svelte / .vue / .mts / .cts diffs enforce CALLER_IMPACT_UNCHECKED
    sfc_changes = {
        "mode": "patch:sfc.patch",
        "staged_files": ["src/Flow.svelte", "src/App.vue", "src/util.mts"],
        "unstaged_files": [],
        "untracked_files": [],
        "all_changed_files": ["src/App.vue", "src/Flow.svelte", "src/util.mts"],
        "file_sizes_bytes": {"src/App.vue": 120, "src/Flow.svelte": 150, "src/util.mts": 90},
        "total_packet_bytes": 360,
    }
    r25_bad = audit_review_receipt(
        sfc_changes,
        {"verdict": "PASS", "reviewed_files": ["src/App.vue", "src/Flow.svelte", "src/util.mts"], "caller_impact_checked": False, "verification_commands": [{"cmd": "npx vitest run", "exit_code": 0, "tests_ran": 4}]},
    )
    r25_ok = audit_review_receipt(
        sfc_changes,
        {"verdict": "PASS", "reviewed_files": ["src/App.vue", "src/Flow.svelte", "src/util.mts"], "caller_impact_checked": True, "verification_commands": [{"cmd": "npx vitest run", "exit_code": 0, "tests_ran": 4}]},
    )
    record("25_sfc_svelte_vue_mts_caller_impact_enforced", (not r25_bad["passed"]) and any(f["code"] == "CALLER_IMPACT_UNCHECKED" for f in r25_bad["findings"]) and r25_ok["passed"], str(r25_bad["findings"]))

    # 26. Monorepo _filter_changes_by_scopes isolates subpackage changes accurately
    mono_changes = {
        "mode": "working-tree",
        "staged_files": ["packages/system/src/a.ts", "packages/vue/src/b.ts"],
        "unstaged_files": [],
        "untracked_files": ["packages/system/src/c.ts", "packages/react/src/d.ts"],
        "all_changed_files": ["packages/react/src/d.ts", "packages/system/src/a.ts", "packages/system/src/c.ts", "packages/vue/src/b.ts"],
        "file_sizes_bytes": {"packages/system/src/a.ts": 100, "packages/system/src/c.ts": 50, "packages/vue/src/b.ts": 40000, "packages/react/src/d.ts": 200},
        "total_packet_bytes": 40350,
    }
    scoped26 = _filter_changes_by_scopes(mono_changes, ["packages/system"])
    record("26_monorepo_scope_filter_isolates_subpackage", scoped26["all_changed_files"] == ["packages/system/src/a.ts", "packages/system/src/c.ts"] and scoped26["total_packet_bytes"] == 150, str(scoped26))

    # 27..32. Live Git repo tests: .claude_review_state.json + canonical tree_sha, escaping --scope rc=2, missing repo rc=2, junction --audit-repo rc=2, --json clean output
    with tempfile.TemporaryDirectory(prefix="pr_rev_st_") as td:
        td_p = Path(td)
        g_repo = td_p / "git_repo"
        g_repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=g_repo, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=g_repo, check=True)
        subprocess.run(["git", "config", "user.email", "42+test@users.noreply.github.com"], cwd=g_repo, check=True)
        (g_repo / "packages/core").mkdir(parents=True)
        (g_repo / "packages/core/mod.ts").write_text("export const A = 1;\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=g_repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=g_repo, check=True)
        (g_repo / "packages/core/mod.ts").write_text("export const A = 2;\n", encoding="utf-8")
        (g_repo / ".claude_review_state.json").write_text('{"reviewed": true}\n', encoding="utf-8")
        (g_repo / ".svelte-kit").mkdir()
        (g_repo / ".svelte-kit/gen.ts").write_text("export const G = 1;\n", encoding="utf-8")
        tr_sha = _compute_worktree_tree_sha(g_repo) or ""
        tr_p = td_p / "tr.json"
        tr_p.write_text(json.dumps({"tree_sha": tr_sha}), encoding="utf-8")
        rv_p = td_p / "rv.json"
        rv_p.write_text(json.dumps({"verdict": "PASS", "reviewed_files": ["packages/core/mod.ts"], "caller_impact_checked": True, "verification_commands": [{"cmd": "npx vitest run", "exit_code": 0, "tests_ran": 3}]}), encoding="utf-8")
        ch27 = collect_git_changes(g_repo)
        r27 = audit_review_receipt(ch27, json.loads(rv_p.read_text(encoding="utf-8")), tree_receipt={"tree_sha": tr_sha}, live_tree_sha=tr_sha)
        record("27_live_worktree_claude_review_state_and_tree_sha_pass", ch27["all_changed_files"] == ["packages/core/mod.ts"] and r27["passed"], str(ch27))

        # 28. Real untracked .ts file alongside .claude_review_state.json is STILL caught
        (g_repo / "packages/core/unreviewed.ts").write_text("export const U = 1;\n", encoding="utf-8")
        ch28 = collect_git_changes(g_repo)
        tr_sha28 = _compute_worktree_tree_sha(g_repo) or ""
        r28 = audit_review_receipt(ch28, json.loads(rv_p.read_text(encoding="utf-8")), tree_receipt={"tree_sha": tr_sha}, live_tree_sha=tr_sha28)
        codes28 = {f["code"] for f in r28["findings"]}
        (g_repo / "packages/core/unreviewed.ts").unlink()
        record("28_real_untracked_ts_and_stale_tree_caught", {"UNTRACKED_FILES_OMITTED", "STALE_TREE_RECEIPT"}.issubset(codes28), str(sorted(codes28)))

        # 29. Escaping --scope ../outside rejected with PathEscapeError
        esc29 = False
        try:
            _validate_and_normalize_scopes(g_repo.resolve(), ["../outside"])
        except PathEscapeError:
            esc29 = True
        record("29_escaping_scope_raises_path_escape", esc29, "PathEscapeError expected")

        # 30. Missing --audit-repo directory returns CLI exit code 2
        rc30 = main(["--audit-repo", str(td_p / "missing_repo"), "--json"])
        record("30_missing_audit_repo_cli_rc2", rc30 == 2, f"rc={rc30}")

        # 31. Missing --patch file returns CLI exit code 2
        rc31 = main(["--patch", str(td_p / "missing.patch"), "--json"])
        record("31_missing_patch_cli_rc2", rc31 == 2, f"rc={rc31}")

        # 32. Symlink / NTFS junction --audit-repo fails closed with CLI exit code 2
        junc32 = td_p / "pr_junc"
        linked32 = False
        try:
            junc32.symlink_to(g_repo, target_is_directory=True)
            linked32 = True
        except OSError:
            if os.name == "nt":
                linked32 = subprocess.run(["cmd", "/c", "mklink", "/J", str(junc32), str(g_repo)], capture_output=True).returncode == 0
        rc32 = main(["--audit-repo", str(junc32), "--json"]) if linked32 else 2
        if linked32:
            try:
                os.rmdir(junc32)
            except OSError:
                junc32.unlink(missing_ok=True)
        record("32_junction_audit_repo_cli_rc2", rc32 == 2, f"rc={rc32}")

    passed_count = sum(1 for c in cases if c["passed"])
    return {
        "total": len(cases),
        "passed": passed_count,
        "all_passed": passed_count == len(cases),
        "cases": cases,
    }


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="PR Diff Coverage & Review Evidence Gate (stdlib only)")
    parser.add_argument("--selftest", action="store_true", help="Run 32 deterministic regression self-tests")
    parser.add_argument("--audit-repo", type=str, default="", help="Path to local Git repo for read-only change & truncation audit")
    parser.add_argument("--scope", action="append", default=[], help="Optional repeatable Monorepo subpackage scope prefix")
    parser.add_argument("--patch", type=str, default="", help="Path to a unified .patch/.diff file for offline PR coverage & truncation audit")
    parser.add_argument("--base-ref", type=str, default="", help="Optional base git ref for BASE...HEAD range audit")
    parser.add_argument("--receipt", type=str, default="", help="Optional review receipt JSON file to validate against --audit-repo or --patch")
    parser.add_argument("--tree-receipt", type=str, default="", help="Optional TreeBoundVerificationReceipt JSON to verify live worktree tree_sha")
    parser.add_argument("--max-packet-bytes", type=int, default=DEFAULT_MAX_PACKET_BYTES, help="Single review packet byte cap (default 32768)")
    parser.add_argument("--json", action="store_true", help="Emit clean single-document JSON report to stdout")
    parser.add_argument("--json-out", type=str, default="", help="Optional path to write sanitized JSON report")
    args = parser.parse_args(argv)

    if args.max_packet_bytes <= 0:
        print("ERROR: --max-packet-bytes must be a positive integer.", file=sys.stderr)
        return 2

    if args.audit_repo and args.patch:
        print("ERROR: Provide either --audit-repo or --patch, not both.", file=sys.stderr)
        return 2

    if not args.selftest and not args.audit_repo and not args.patch:
        print("ERROR: Provide --selftest, --audit-repo, and/or --patch.", file=sys.stderr)
        return 2

    report: dict[str, Any] = {"max_packet_bytes": args.max_packet_bytes}
    exit_code = 0

    if args.selftest:
        st = run_selftest()
        report["selftest"] = st
        if not args.json:
            print(f"[selftest] {st['passed']}/{st['total']} passed")
        if not st["all_passed"]:
            exit_code = 1

    target_changes: dict[str, Any] | None = None
    repo_resolved_for_tree: Path | None = None
    if args.audit_repo:
        raw_repo = Path(args.audit_repo)
        if _is_link_or_junction(raw_repo) or not raw_repo.exists() or not raw_repo.is_dir():
            print(f"ERROR: Invalid or symlink/junction repository directory: {raw_repo.name}", file=sys.stderr)
            return 2
        repo_path = raw_repo.resolve()
        repo_resolved_for_tree = repo_path
        try:
            norm_scopes = _validate_and_normalize_scopes(repo_path, args.scope)
            target_changes = _filter_changes_by_scopes(collect_git_changes(repo_path, base_ref=args.base_ref), norm_scopes)
        except PathEscapeError as exc:
            print(f"ERROR: PATH_ESCAPE: {exc}", file=sys.stderr)
            return 2
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

        truncation = plan_truncation_and_shards(target_changes["file_sizes_bytes"], args.max_packet_bytes)
        repo_summary = {
            "repo_name": repo_path.name,
            "mode": target_changes["mode"],
            "staged_count": len(target_changes["staged_files"]),
            "unstaged_count": len(target_changes["unstaged_files"]),
            "untracked_count": len(target_changes["untracked_files"]),
            "total_changed_files": len(target_changes["all_changed_files"]),
            "total_packet_bytes": target_changes["total_packet_bytes"],
            "truncation": truncation,
            "changed_files": target_changes["all_changed_files"],
            "untracked_files": target_changes["untracked_files"],
        }
        report["repo_audit"] = repo_summary
        if not args.json:
            print(
                f"[repo-audit] repo={repo_path.name} mode={target_changes['mode']} "
                f"files={len(target_changes['all_changed_files'])} "
                f"(staged={len(target_changes['staged_files'])}, unstaged={len(target_changes['unstaged_files'])}, "
                f"untracked={len(target_changes['untracked_files'])}) "
                f"bytes={target_changes['total_packet_bytes']} "
                f"exceeds_cap={truncation['exceeds_single_packet']} "
                f"shards={truncation['recommended_shard_count']}"
            )
    elif args.patch:
        raw_patch = Path(args.patch)
        if _is_link_or_junction(raw_patch) or not raw_patch.is_file():
            print(f"ERROR: Invalid or missing patch file: {raw_patch.name}", file=sys.stderr)
            return 2
        patch_path = raw_patch.resolve()
        try:
            norm_scopes = [s.strip().replace("\\", "/").strip("/") for s in (args.scope or []) if s.strip()]
            if any(".." in s.split("/") or Path(s).is_absolute() for s in norm_scopes):
                raise PathEscapeError("Invalid --scope with --patch")
            target_changes = _filter_changes_by_scopes(collect_patch_changes(patch_path), norm_scopes)
        except PathEscapeError as exc:
            print(f"ERROR: PATH_ESCAPE: {exc}", file=sys.stderr)
            return 2
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

        truncation = plan_truncation_and_shards(target_changes["file_sizes_bytes"], args.max_packet_bytes)
        patch_summary = {
            "patch_name": patch_path.name,
            "mode": target_changes["mode"],
            "total_changed_files": len(target_changes["all_changed_files"]),
            "total_packet_bytes": target_changes["total_packet_bytes"],
            "truncation": truncation,
            "changed_files": target_changes["all_changed_files"],
        }
        report["patch_audit"] = patch_summary
        if not args.json:
            print(
                f"[patch-audit] patch={patch_path.name} files={len(target_changes['all_changed_files'])} "
                f"bytes={target_changes['total_packet_bytes']} "
                f"exceeds_cap={truncation['exceeds_single_packet']} "
                f"shards={truncation['recommended_shard_count']}"
            )

    if target_changes is not None and args.receipt:
        receipt_path = Path(args.receipt)
        if _is_link_or_junction(receipt_path) or not receipt_path.is_file():
            print(f"ERROR: Receipt file not found: {receipt_path.name}", file=sys.stderr)
            return 2
        try:
            receipt_data = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            print(f"ERROR: Failed to parse receipt JSON ({exc})", file=sys.stderr)
            return 2
        tree_rcpt_data: dict[str, Any] | None = None
        live_tree: str | None = None
        if args.tree_receipt:
            tr_p = Path(args.tree_receipt)
            if _is_link_or_junction(tr_p) or not tr_p.is_file():
                print(f"ERROR: Tree receipt file not found: {tr_p.name}", file=sys.stderr)
                return 2
            try:
                raw_tr = json.loads(tr_p.read_text(encoding="utf-8-sig"))
                tree_rcpt_data = raw_tr if isinstance(raw_tr, dict) else {"tree_sha": ""}
            except Exception as exc:
                print(f"ERROR: Failed to parse tree receipt JSON ({exc})", file=sys.stderr)
                return 2
            if repo_resolved_for_tree is not None and not args.base_ref:
                live_tree = _compute_worktree_tree_sha(repo_resolved_for_tree)
        audit = audit_review_receipt(
            target_changes,
            receipt_data,
            max_packet_bytes=args.max_packet_bytes,
            tree_receipt=tree_rcpt_data,
            live_tree_sha=live_tree,
        )
        report["receipt_audit"] = audit
        if not args.json:
            print(
                f"[receipt-audit] passed={audit['passed']} "
                f"high={audit['high_findings']} medium={audit['medium_findings']}"
            )
        if not audit["passed"]:
            exit_code = 1

    rendered_json = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered_json + "\n", encoding="utf-8", newline="\n")
    if args.json:
        print(rendered_json)

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
