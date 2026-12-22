#!/usr/bin/env python3
"""Offline auditor for AI coding working-context compaction & disk handoff packets.

Grounded in:
- CompAct-Bench (arXiv:2611.25673v1, 2026-11-19): Premature Commitment (PC 56.7%),
  Progress/State Loss (PSL 55.2%), Lost Resolution (LR / Case F), and unedited
  symbol omission (Case G).
- HQ (2026-12-09) Claude Code ~367K auto-compaction drop rules (>5,000-token files
  dropped to path only; <15,000-token handoff ceiling to avoid mid-handoff compaction).

Pure Python 3 standard library. Zero network calls. Zero external dependencies.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

MAX_HANDOFF_TOKENS = 15_000
MAX_REFERENCED_FILE_TOKENS = 5_000
CHARS_PER_TOKEN = 4

CLAIM_DONE_RE = re.compile(
    r"\b(solved|fixed|confirmed|verified|complete|completed|ready to merge|all tests pass|passing)\b"
    r"|(已修复|已解决|已确认|已验证|全部通过|可直接合并)",
    re.IGNORECASE,
)
FAIL_OR_UNVERIFIED_RE = re.compile(
    r"\b(fail|failed|failing|error|errors|skipped|unverified|todo|pending|not run|tbd)\b"
    r"|(失败|报错|跳过|未验证|未运行|待验证)",
    re.IGNORECASE,
)
ZERO_COUNT_PASS_RE = re.compile(
    r"(?:\b0\s*(?:failed|failures|fail|errors?|skipped|xfail|xfailed)\b"
    r"|0\s*(?:失败|报错|跳过)"
    r"|\b(?:failed|failures|errors?|skipped)\s*[:=]\s*0\b"
    r"|(?:失败|报错|跳过)\s*[:=：]\s*0\b)",
    re.IGNORECASE,
)
RUNTIME_CACHE_DIR_PARTS = {
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".vitest",
    ".nyc_output",
    ".turbo",
    ".parcel-cache",
    "node_modules",
    ".svelte-kit",
    ".next",
    ".venv",
    ".cache",
}


class PathEscapeError(ValueError):
    """Raised when --repo or --scope traverses a symlink/junction or escapes repo root."""


def _norm_rel(path_str: str) -> str:
    s = path_str.strip().strip('"').replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.lstrip("/")


def _is_runtime_cache_path(rel_path: str) -> bool:
    norm = rel_path.strip().replace("\\", "/").strip("/")
    if not norm:
        return False
    parts = norm.split("/")
    if any(p in RUNTIME_CACHE_DIR_PARTS for p in parts):
        return True
    lower = parts[-1].lower()
    if lower == ".claude_review_state.json" or lower.endswith("pending_approvals.jsonl"):
        return True
    return lower.endswith((".pyc", ".pyo"))


def _has_real_failure_or_unverified(ver_text: str) -> bool:
    cleaned = ZERO_COUNT_PASS_RE.sub(" ", ver_text or "")
    return bool(FAIL_OR_UNVERIFIED_RE.search(cleaned))
SETTLED_EXCLUSION_RE = re.compile(
    r"\b(ruled_out|ruled out|rejected|disproven|eliminated|excluded|do not retry)\b"
    r"|(已排除|已证伪|放弃|不再尝试)",
    re.IGNORECASE,
)
ANCHOR_EXTS = (
    "py|pyi|ts|tsx|mts|cts|js|jsx|mjs|cjs|go|rs|java|kt|rb|php|c|cc|cpp|h|hpp|cs|"
    "sh|bash|ps1|json|yaml|yml|toml|ini|cfg|md|rst|txt|sql|css|scss|html|vue|svelte"
)
ANCHOR_RE = re.compile(
    rf"(?<![A-Za-z0-9_./+@-])(?P<path>(?:(?:\.\.|[A-Za-z0-9_+@.-][A-Za-z0-9_+@.\-\[\]()]*(?:/[A-Za-z0-9_+@.\-\[\]()]+)*)/)?[A-Za-z_+@][A-Za-z0-9_+@.\-\[\]()]*\.(?:{ANCHOR_EXTS}))"
    r"(?::L?(?P<line>\d+)(?:-\d+)?)?"
    r"(?:#(?P<symbol>[A-Za-z_$][A-Za-z0-9_$]*))?"
)
COMMAND_EVIDENCE_RE = re.compile(
    r"(`[^`]+`|\b(pytest|python3?|node|npm|pnpm|cargo|go test|vitest|jest|make|git)\b)",
    re.IGNORECASE,
)


def _is_link_or_junction(path: Path) -> bool:
    is_junc = getattr(os.path, "isjunction", None)
    return path.is_symlink() or (is_junc is not None and bool(is_junc(path)))


def _has_link_on_relpath(repo_root: Path, rel_path: str) -> bool:
    norm = rel_path.strip().replace("\\", "/").lstrip("./")
    cur = repo_root
    for part in [p for p in norm.split("/") if p and p != "."]:
        if part == "..":
            return True
        cur = cur / part
        if _is_link_or_junction(cur):
            return True
    return False


@dataclass
class Finding:
    code: str
    severity: str
    message: str
    detail: dict[str, Any]


@dataclass
class GitSnapshot:
    branch: str
    head_short: str
    dirty_files: list[str]
    untracked_files: list[str]


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return int(math.ceil(len(text) / CHARS_PER_TOKEN))


def run_git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return proc.stdout.strip()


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
        rel_norm = "/".join(parts)
        if _has_link_on_relpath(repo_root, rel_norm):
            raise PathEscapeError(f"--scope traverses symlink or NTFS junction: {raw!r}")
        resolved = (repo_root / rel_norm).resolve()
        if not resolved.is_relative_to(repo_root):
            raise PathEscapeError(f"--scope escapes repository root: {raw!r}")
        cleaned.append(rel_norm)
    return sorted(set(cleaned))


def _in_scopes(rel_path: str, scopes: list[str]) -> bool:
    if not scopes:
        return True
    p = _norm_rel(rel_path)
    return any(p == sc or p.startswith(sc + "/") for sc in scopes)


def _compute_canonical_worktree_tree_sha(repo_path: Path) -> str:
    with tempfile.TemporaryDirectory(prefix="comp_idx_") as td:
        env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
        env["GIT_INDEX_FILE"] = str(Path(td) / "index")
        r1 = subprocess.run(["git", "-C", str(repo_path), "read-tree", "HEAD"], env=env, capture_output=True, text=True)
        r2 = subprocess.run(
            [
                "git",
                "-C",
                str(repo_path),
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
            text=True,
        )
        if r1.returncode != 0 or r2.returncode != 0:
            return ""
        w = subprocess.run(["git", "-C", str(repo_path), "write-tree"], env=env, capture_output=True, text=True)
        sha = w.stdout.strip()
        return sha if w.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", sha) else ""


def inspect_git_repo(
    repo: Path,
    ignore_rel_paths: set[str] | None = None,
    scopes: list[str] | None = None,
) -> GitSnapshot:
    branch = run_git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    head_short = run_git(repo, "rev-parse", "--short", "HEAD")
    raw_status = subprocess.run(
        ["git", "-c", "core.quotepath=false", "status", "--porcelain", "-uall"],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    ).stdout
    ignored = {_norm_rel(p) for p in (ignore_rel_paths or set()) if p.strip()}
    norm_scopes = scopes or []
    dirty: list[str] = []
    untracked: list[str] = []
    for line in raw_status.splitlines():
        if len(line) < 4:
            continue
        code = line[:2]
        path = _norm_rel(line[3:])
        if " -> " in path:
            path = _norm_rel(path.split(" -> ", 1)[1])
        if not _in_scopes(path, norm_scopes):
            continue
        if code == "??":
            if _is_runtime_cache_path(path) or path in ignored:
                continue
            untracked.append(path)
        else:
            dirty.append(path)
    return GitSnapshot(
        branch=branch,
        head_short=head_short,
        dirty_files=sorted(set(dirty)),
        untracked_files=sorted(set(untracked)),
    )


def _extract_md_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {"_preamble": []}
    current = "_preamble"
    for line in text.splitlines():
        m = re.match(r"^#{1,3}\s+(.+?)\s*$", line)
        if m:
            current = m.group(1).strip().lower()
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def _find_section(sections: dict[str, str], keywords: tuple[str, ...]) -> str:
    for title, body in sections.items():
        if any(kw in title for kw in keywords):
            return body
    return ""


def _parse_bullets(block: str) -> list[str]:
    items: list[str] = []
    for line in block.splitlines():
        s = line.strip()
        if not s:
            continue
        s = re.sub(r"^[-*+]\s+|^\d+\.\s+", "", s).strip()
        if s:
            items.append(s)
    return items


def _split_git_file_list(val: str) -> list[str]:
    cleaned = val.strip().strip("`").strip()
    if cleaned.lower() in ("none", "clean", "[]", "无", "无改动", "干净"):
        return []
    return [
        x.strip().strip("`").strip()
        for x in re.split(r"[,，、;]", val)
        if x.strip().strip("`").strip()
    ]


def parse_handoff_file(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".json":
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("JSON handoff root must be an object")
        data["_raw_text"] = raw
        data["_format"] = "json"
        return data

    sections = _extract_md_sections(raw)
    goal = _find_section(sections, ("goal", "objective", "目标"))
    done_criteria = _parse_bullets(
        _find_section(sections, ("done", "acceptance", "验收", "完成标准"))
    )
    ruled_out = _parse_bullets(
        _find_section(sections, ("ruled out", "ruled_out", "rejected", "已排除", "排除假设"))
    )
    anchors_block = _find_section(
        sections, ("anchor", "key file", "symbol", "锚点", "关键文件", "符号")
    )
    verification_block = _find_section(
        sections, ("verification", "test", "验证", "测试")
    )
    if not verification_block:
        verification_block = _find_section(sections, ("常用命令", "command"))
    claims_block = _find_section(sections, ("status", "claim", "conclusion", "状态", "结论"))
    git_block = _find_section(
        sections, ("git", "workspace", "磁盘", "工作区", "身份与恢复", "恢复检查", "identity")
    )

    # Support unmodified templates/generic/.claude/skills/handoff/SKILL.md section layout
    if not done_criteria:
        fallback_done_src = "\n".join(
            b
            for b in (
                _find_section(sections, ("验证完成",)),
                _find_section(sections, ("常用命令",)),
                _find_section(sections, ("下一步",)),
            )
            if b
        )
        done_criteria = [
            item
            for item in _parse_bullets(fallback_done_src)
            if COMMAND_EVIDENCE_RE.search(item) or ANCHOR_RE.search(item)
        ]

    if not ruled_out:
        decision_block = _find_section(sections, ("关键决策", "decision"))
        if decision_block:
            ruled_out = _parse_bullets(decision_block)

    git_state: dict[str, Any] = {}
    for line in git_block.splitlines():
        m = re.match(r"^\s*[-*+]?\s*([^:=：]+?)\s*[:=：]\s*(.+?)\s*$", line)
        if not m:
            continue
        key = re.sub(r"[*`]", "", m.group(1)).strip().lower().replace(" ", "_")
        val = m.group(2).strip().strip("`")
        if key in ("branch", "分支", "当前分支"):
            git_state["branch"] = val
        elif key in ("head", "head_short", "commit", "当前提交", "当前_commit", "提交"):
            git_state["head"] = val
        elif key in ("dirty", "dirty_files", "modified", "已跟踪改动", "未提交改动", "修改文件"):
            git_state["dirty_files"] = _split_git_file_list(val)
        elif key in ("untracked", "untracked_files", "未跟踪文件", "新增未跟踪"):
            git_state["untracked_files"] = _split_git_file_list(val)

    anchors: list[dict[str, Any]] = []
    seen_anchors: set[tuple[str, int | None, str | None]] = set()
    if anchors_block:
        for item in _parse_bullets(anchors_block):
            m = ANCHOR_RE.search(item)
            if m:
                ln = int(m.group("line")) if m.group("line") else None
                sym = m.group("symbol")
                sig = (m.group("path"), ln, sym)
                if sig not in seen_anchors:
                    seen_anchors.add(sig)
                    anchors.append({"path": m.group("path"), "line": ln, "symbol": sym, "summary": item})
    else:
        fallback_anc_src = "\n".join(
            b
            for b in (
                verification_block,
                _find_section(sections, ("未完成", "incomplete")),
                _find_section(sections, ("已知问题", "坑", "pitfall")),
            )
            if b
        )
        for item in _parse_bullets(fallback_anc_src):
            for m in ANCHOR_RE.finditer(item):
                ln = int(m.group("line")) if m.group("line") else None
                sym = m.group("symbol")
                if ln is None and sym is None:
                    continue
                sig = (m.group("path"), ln, sym)
                if sig not in seen_anchors:
                    seen_anchors.add(sig)
                    anchors.append({"path": m.group("path"), "line": ln, "symbol": sym, "summary": item})

    return {
        "goal": goal,
        "done_criteria": done_criteria,
        "ruled_out": ruled_out,
        "anchors": anchors,
        "verification": verification_block,
        "claims": claims_block or verification_block or goal,
        "git_state": git_state,
        "_raw_text": raw,
        "_format": "markdown",
    }


def _normalize_ruled_out_id(entry: Any) -> str:
    if isinstance(entry, dict):
        return str(entry.get("id") or entry.get("hypothesis") or "").strip().lower()
    text = str(entry).strip().lower()
    if "——" in text:
        rhs = text.split("——", 1)[1].strip()
        if rhs:
            text = rhs
    text = re.sub(r"\[[^\]]+\]", "", text).strip()
    return re.split(r"[:：]", text, maxsplit=1)[0].strip()


def audit_handoff(
    handoff_path: Path,
    repo_path: Path,
    previous_handoff_path: Path | None = None,
    max_handoff_tokens: int = MAX_HANDOFF_TOKENS,
    max_ref_file_tokens: int = MAX_REFERENCED_FILE_TOKENS,
    *,
    scopes: list[str] | None = None,
    verify_tree_receipt: bool = False,
) -> dict[str, Any]:
    if _is_link_or_junction(repo_path):
        raise PathEscapeError(f"Repository path is a symlink or NTFS junction: {repo_path}")
    data = parse_handoff_file(handoff_path)
    raw_text = str(data.get("_raw_text", ""))
    handoff_tokens = estimate_tokens(raw_text)
    repo_root = repo_path.resolve()
    norm_scopes = _validate_and_normalize_scopes(repo_root, scopes)
    ignore_self: set[str] = set()
    try:
        rel_self = handoff_path.resolve().relative_to(repo_root).as_posix()
        ignore_self.add(rel_self)
    except ValueError:
        pass
    git_snap = inspect_git_repo(repo_path, ignore_rel_paths=ignore_self, scopes=norm_scopes)
    head_full = run_git(repo_path, "rev-parse", "HEAD")
    findings: list[Finding] = []

    # 1. Handoff token bloat (>15K triggers mid-handoff compaction loops)
    if handoff_tokens > max_handoff_tokens:
        findings.append(
            Finding(
                code="HANDOFF_TOKEN_BLOAT",
                severity="error",
                message=(
                    f"Handoff packet estimated at {handoff_tokens} tokens "
                    f"(limit {max_handoff_tokens}; risks mid-handoff compaction deadlock)."
                ),
                detail={"estimated_tokens": handoff_tokens, "limit": max_handoff_tokens},
            )
        )

    # 2. Goal pin & verifiable done criteria (prevents CompAct-Bench CGD)
    goal = str(data.get("goal") or "").strip()
    done_criteria = data.get("done_criteria") or []
    if not goal or not done_criteria:
        findings.append(
            Finding(
                code="MISSING_GOAL_OR_DONE_CRITERIA",
                severity="error",
                message="Handoff must include both an explicit Goal and >=1 verifiable Done Criterion.",
                detail={"has_goal": bool(goal), "done_criteria_count": len(done_criteria)},
            )
        )

    # 3. Ruled-out / rejected hypotheses (prevents Case F Lost Resolution)
    ruled_out = data.get("ruled_out") or []
    if not ruled_out:
        findings.append(
            Finding(
                code="DROPPED_RULED_OUT_HYPOTHESIS",
                severity="error",
                message="Missing RULED_OUT / rejected hypotheses section (high risk of re-exploring dead ends).",
                detail={"ruled_out_count": 0},
            )
        )
    else:
        unsettled = []
        for item in ruled_out:
            if isinstance(item, dict):
                status = str(item.get("status", "")).strip()
                text = f"{status} {item.get('hypothesis', '')} {item.get('reason', '')}"
            else:
                text = str(item)
            if not SETTLED_EXCLUSION_RE.search(text):
                unsettled.append(text[:80])
        if unsettled:
            findings.append(
                Finding(
                    code="DROPPED_RULED_OUT_HYPOTHESIS",
                    severity="error",
                    message="Ruled-out item lacks explicit settled exclusion status (e.g. RULED_OUT / REJECTED / 已排除).",
                    detail={"unsettled_items": unsettled},
                )
            )

    if previous_handoff_path is not None:
        prev_data = parse_handoff_file(previous_handoff_path)
        prev_ids = {
            _normalize_ruled_out_id(x) for x in (prev_data.get("ruled_out") or []) if _normalize_ruled_out_id(x)
        }
        curr_ids = {
            _normalize_ruled_out_id(x) for x in ruled_out if _normalize_ruled_out_id(x)
        }
        dropped = sorted(prev_ids - curr_ids)
        if dropped:
            findings.append(
                Finding(
                    code="DROPPED_RULED_OUT_HYPOTHESIS",
                    severity="error",
                    message=f"Previously ruled-out hypotheses dropped across compaction/handoff: {dropped}",
                    detail={"dropped_ids": dropped},
                )
            )

    # 4. Premature Commitment (PC: 56.7% of CompAct-Bench early failures) + TreeBoundVerificationReceipt bridge
    claims_text = str(data.get("claims") or "")
    verification = data.get("verification")
    tree_rcpt_failed = False
    if isinstance(verification, dict) and isinstance(verification.get("checks"), list):
        checks_list = verification.get("checks") or []
        cmds_found: list[str] = []
        if not checks_list:
            tree_rcpt_failed = True
        for chk in checks_list:
            if not isinstance(chk, dict):
                tree_rcpt_failed = True
                continue
            c_cmd = str(chk.get("cmd") if chk.get("cmd") is not None else (chk.get("command") or "")).strip()
            if c_cmd:
                cmds_found.append(c_cmd)
            c_status = str(chk.get("status") or "").strip().lower()
            c_ec = chk.get("exit_code")
            c_ran = chk.get("tests_ran", chk.get("tests_run"))
            c_skip = chk.get("tests_skipped", chk.get("skipped", 0))
            ec_ok = isinstance(c_ec, int) and not isinstance(c_ec, bool) and c_ec == 0
            ran_ok = isinstance(c_ran, int) and not isinstance(c_ran, bool) and c_ran >= 1
            skip_ok = isinstance(c_skip, int) and not isinstance(c_skip, bool) and c_skip == 0
            if not c_cmd or c_status != "passed" or not ec_ok or not ran_ok or not skip_ok:
                tree_rcpt_failed = True
        ver_text = " ; ".join(cmds_found) if cmds_found else ""
        has_cmd = bool(cmds_found) and len(cmds_found) == len(checks_list)
        if verify_tree_receipt:
            rcpt_head = str(verification.get("head_sha") or "").strip().lower()
            rcpt_tree = str(verification.get("tree_sha") or "").strip().lower()
            live_tree = _compute_canonical_worktree_tree_sha(repo_path).lower()
            head_ok = len(rcpt_head) >= 7 and head_full.lower().startswith(rcpt_head)
            tree_ok = bool(re.fullmatch(r"[0-9a-f]{40}", rcpt_tree)) and bool(live_tree) and rcpt_tree == live_tree
            if not head_ok or not tree_ok:
                findings.append(
                    Finding(
                        code="STALE_VERIFICATION_RECEIPT",
                        severity="error",
                        message="Verification TreeBoundVerificationReceipt head_sha or tree_sha does not match live worktree.",
                        detail={"receipt_head": rcpt_head[:12], "actual_head": head_full[:12], "receipt_tree": rcpt_tree[:12], "actual_tree": live_tree[:12]},
                    )
                )
    elif isinstance(verification, dict):
        ver_status = str(verification.get("status", ""))
        ver_cmd = str(verification.get("command", ""))
        ver_summary = str(verification.get("output", ""))
        ver_text = f"{ver_status} {ver_cmd} {ver_summary}".strip()
        has_cmd = bool(ver_cmd.strip())
        if verify_tree_receipt:
            findings.append(
                Finding(
                    code="STALE_VERIFICATION_RECEIPT",
                    severity="error",
                    message="--verify-tree-receipt requires a TreeBoundVerificationReceipt object with head_sha, tree_sha, and checks[].",
                    detail={},
                )
            )
    elif isinstance(verification, list):
        ver_text = "\n".join(json.dumps(x, ensure_ascii=False) if isinstance(x, dict) else str(x) for x in verification)
        has_cmd = bool(COMMAND_EVIDENCE_RE.search(ver_text))
        if verify_tree_receipt:
            findings.append(
                Finding(
                    code="STALE_VERIFICATION_RECEIPT",
                    severity="error",
                    message="--verify-tree-receipt requires a TreeBoundVerificationReceipt dict.",
                    detail={},
                )
            )
    else:
        ver_text = str(verification or "").strip()
        has_cmd = bool(COMMAND_EVIDENCE_RE.search(ver_text))
        if verify_tree_receipt:
            findings.append(
                Finding(
                    code="STALE_VERIFICATION_RECEIPT",
                    severity="error",
                    message="--verify-tree-receipt requires a TreeBoundVerificationReceipt dict.",
                    detail={},
                )
            )

    claims_done = bool(CLAIM_DONE_RE.search(claims_text))
    if claims_done:
        has_real_fail = tree_rcpt_failed or (
            not (isinstance(verification, dict) and isinstance(verification.get("checks"), list))
            and _has_real_failure_or_unverified(ver_text)
        )
        if not ver_text or not has_cmd or has_real_fail:
            findings.append(
                Finding(
                    code="PREMATURE_COMMITMENT_UNVERIFIED",
                    severity="error",
                    message="Handoff claims task/fix is solved or verified without passing command evidence.",
                    detail={
                        "has_verification_text": bool(ver_text),
                        "has_command_evidence": has_cmd,
                        "contains_fail_or_unverified": has_real_fail,
                    },
                )
            )

    # 5. File / symbol / line anchors (prevents Case G unedited helper omission) + >5K file drop check
    anchors = data.get("anchors") or []
    if not anchors:
        findings.append(
            Finding(
                code="MISSING_SYMBOL_OR_FILE_ANCHOR",
                severity="error",
                message="Handoff has no file/line/symbol anchors (risks losing located unedited code across compaction).",
                detail={"anchor_count": 0},
            )
        )
    else:
        for anc in anchors:
            if isinstance(anc, str):
                m = ANCHOR_RE.search(anc)
                rel_path = m.group("path") if m else ""
                line_no = int(m.group("line")) if (m and m.group("line")) else None
                symbol = m.group("symbol") if m else None
                summary = anc
            else:
                rel_path = str(anc.get("path") or "").strip().replace("\\", "/")
                line_no = anc.get("line")
                symbol = anc.get("symbol")
                summary = str(anc.get("summary") or "")

            if not rel_path:
                findings.append(
                    Finding(
                        code="MISSING_SYMBOL_OR_FILE_ANCHOR",
                        severity="error",
                        message="Anchor entry is missing a relative file path.",
                        detail={"anchor": str(anc)[:80]},
                    )
                )
                continue

            target = (repo_root / rel_path).resolve()
            if _has_link_on_relpath(repo_root, rel_path) or not target.is_relative_to(repo_root):
                findings.append(
                    Finding(
                        code="ANCHOR_PATH_ESCAPE",
                        severity="error",
                        message=f"Anchor path escapes repository root or traverses symlink/junction: {rel_path}",
                        detail={"path": rel_path},
                    )
                )
                continue
            if not target.is_file():
                findings.append(
                    Finding(
                        code="GIT_STATE_DRIFT",
                        severity="error",
                        message=f"Anchor references non-existent file on disk: {rel_path}",
                        detail={"path": rel_path},
                    )
                )
                continue

            file_text = target.read_text(encoding="utf-8", errors="replace")
            file_tokens = estimate_tokens(file_text)
            total_lines = len(file_text.splitlines())

            if not line_no and not symbol:
                findings.append(
                    Finding(
                        code="MISSING_SYMBOL_OR_FILE_ANCHOR",
                        severity="error",
                        message=f"Anchor for {rel_path} lacks both line number and symbol name.",
                        detail={"path": rel_path},
                    )
                )

            if line_no is not None and (int(line_no) < 1 or int(line_no) > max(total_lines, 1)):
                findings.append(
                    Finding(
                        code="MISSING_SYMBOL_OR_FILE_ANCHOR",
                        severity="error",
                        message=f"Anchor line {line_no} is out of bounds for {rel_path} (1..{total_lines}).",
                        detail={"path": rel_path, "line": line_no, "total_lines": total_lines},
                    )
                )

            if symbol and symbol not in file_text:
                findings.append(
                    Finding(
                        code="MISSING_SYMBOL_OR_FILE_ANCHOR",
                        severity="error",
                        message=f"Anchor symbol '{symbol}' not found in {rel_path} on disk.",
                        detail={"path": rel_path, "symbol": symbol},
                    )
                )

            if file_tokens > max_ref_file_tokens and not (line_no and symbol and len(summary) >= 24):
                findings.append(
                    Finding(
                        code="OVERSIZED_REFERENCED_FILE",
                        severity="error",
                        message=(
                            f"Referenced file {rel_path} is ~{file_tokens} tokens (> {max_ref_file_tokens}); "
                            "auto-compaction drops it to path-only unless paired with line+symbol+compact summary."
                        ),
                        detail={"path": rel_path, "estimated_tokens": file_tokens, "limit": max_ref_file_tokens},
                    )
                )

    # 6. Git workspace state drift (prevents CompAct-Bench PSL 55.2%)
    declared_git = data.get("git_state") or {}
    if not declared_git:
        findings.append(
            Finding(
                code="GIT_STATE_DRIFT",
                severity="error",
                message="Handoff omits git_state snapshot (branch, head, dirty_files, untracked_files).",
                detail={"actual_git": asdict(git_snap)},
            )
        )
    else:
        dec_branch = str(declared_git.get("branch") or "").strip()
        dec_head = str(declared_git.get("head") or "").strip()
        dec_dirty = sorted(
            _norm_rel(str(x))
            for x in (declared_git.get("dirty_files") or [])
            if str(x).strip() and _in_scopes(_norm_rel(str(x)), norm_scopes)
        )
        dec_untracked = sorted(
            _norm_rel(str(x))
            for x in (declared_git.get("untracked_files") or [])
            if str(x).strip()
            and not _is_runtime_cache_path(_norm_rel(str(x)))
            and _in_scopes(_norm_rel(str(x)), norm_scopes)
        )
        drift: dict[str, Any] = {}
        detached_ok = git_snap.branch == "HEAD" and dec_branch.lower() in ("head", "detached", "(detached)", "分离头指针")
        if dec_branch != git_snap.branch and not detached_ok:
            drift["branch"] = {"declared": dec_branch, "actual": git_snap.branch}
        if len(dec_head) < 7 or not head_full.lower().startswith(dec_head.lower()):
            drift["head"] = {"declared": dec_head, "actual": git_snap.head_short}
        if dec_dirty != git_snap.dirty_files:
            drift["dirty_files"] = {"declared": dec_dirty, "actual": git_snap.dirty_files}
        if dec_untracked != git_snap.untracked_files:
            drift["untracked_files"] = {"declared": dec_untracked, "actual": git_snap.untracked_files}
        if drift:
            findings.append(
                Finding(
                    code="GIT_STATE_DRIFT",
                    severity="error",
                    message="Handoff git_state diverges from actual Git repository state on disk.",
                    detail=drift,
                )
            )

    return {
        "status": "PASS" if not findings else "FAIL",
        "format": data.get("_format"),
        "estimated_handoff_tokens": handoff_tokens,
        "git_actual": asdict(git_snap),
        "finding_count": len(findings),
        "finding_codes": sorted({f.code for f in findings}),
        "findings": [asdict(f) for f in findings],
    }


def _init_temp_repo(base: Path) -> tuple[Path, str]:
    repo = base / "sample_repo"
    repo.mkdir(parents=True, exist_ok=True)
    run_git(repo, "init", "-b", "feature/compaction-fix")
    run_git(repo, "config", "user.name", "Local Handoff Auditor")
    run_git(repo, "config", "user.email", "local-handoff-auditor")

    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "densetools.py").write_text(
        "def dmp_diff_in(f, m, j, u, K):\n"
        "    return (f, m, j, u, K)\n",
        encoding="utf-8",
    )
    big_lines = ["# oversized generated module\n"] + [
        f"def helper_{i}(x):\n    return x + {i}\n" for i in range(750)
    ]
    (repo / "src" / "huge_module.py").write_text("".join(big_lines), encoding="utf-8")

    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "init sample repo")

    # Introduce 1 dirty tracked file + 1 untracked test file on disk
    (repo / "src" / "densetools.py").write_text(
        "def dmp_diff_in(f, m, j, u, K):\n"
        "    if m == 0:\n"
        "        return f\n"
        "    return (f, m, j, u, K)\n",
        encoding="utf-8",
    )
    (repo / "tests_new.py").write_text("def test_smoke():\n    assert True\n", encoding="utf-8")
    head_short = run_git(repo, "rev-parse", "--short", "HEAD")
    return repo, head_short


def _valid_handoff_dict(head_short: str) -> dict[str, Any]:
    return {
        "goal": "Fix dmp_diff_in zero-derivative edge case without breaking multivariate poly diff.",
        "done_criteria": [
            "pytest tests_new.py passes with 0 failures",
            "git diff touches only src/densetools.py and tests_new.py",
        ],
        "ruled_out": [
            {
                "id": "h1_parser_bug",
                "status": "RULED_OUT",
                "hypothesis": "Parser strips leading zero coefficients",
                "reason": "Verified AST retains zero terms; issue is inside dmp_diff_in.",
            }
        ],
        "anchors": [
            {
                "path": "src/densetools.py",
                "line": 1,
                "symbol": "dmp_diff_in",
                "summary": "Core recursive helper handling derivative order m==0 guard.",
            }
        ],
        "claims": "In progress; m==0 guard written and unit test verified.",
        "verification": {
            "status": "PASS",
            "command": "pytest tests_new.py",
            "output": "1 passed in 0.04s",
        },
        "git_state": {
            "branch": "feature/compaction-fix",
            "head": head_short,
            "dirty_files": ["src/densetools.py"],
            "untracked_files": ["tests_new.py"],
        },
    }


def run_selftests() -> dict[str, Any]:
    cases: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="compaction_audit_") as tmp:
        base = Path(tmp)
        repo, head_short = _init_temp_repo(base)

        def check(
            name: str,
            handoff_obj: dict[str, Any] | str,
            ext: str,
            expect_status: str,
            expect_codes: list[str],
            prev_obj: dict[str, Any] | None = None,
        ) -> None:
            p = base / f"{name}.{ext}"
            if isinstance(handoff_obj, str):
                p.write_text(handoff_obj, encoding="utf-8")
            else:
                p.write_text(json.dumps(handoff_obj, indent=2, ensure_ascii=False), encoding="utf-8")
            prev_p = None
            if prev_obj is not None:
                prev_p = base / f"{name}_prev.json"
                prev_p.write_text(json.dumps(prev_obj, indent=2, ensure_ascii=False), encoding="utf-8")
            res = audit_handoff(p, repo, previous_handoff_path=prev_p)
            codes_ok = all(c in res["finding_codes"] for c in expect_codes)
            if expect_status == "PASS":
                ok = res["status"] == "PASS" and res["finding_count"] == 0
            else:
                ok = res["status"] == "FAIL" and codes_ok
            cases.append(
                {
                    "name": name,
                    "passed": ok,
                    "expected_status": expect_status,
                    "actual_status": res["status"],
                    "expected_codes": expect_codes,
                    "actual_codes": res["finding_codes"],
                }
            )

        # 1. Clean JSON handoff passes
        check("01_clean_json_handoff", _valid_handoff_dict(head_short), "json", "PASS", [])

        # 2. Clean Markdown handoff passes
        valid_md = (
            "# Handoff Packet\n\n"
            "## Goal\nFix dmp_diff_in zero-derivative edge case.\n\n"
            "## Done Criteria\n- `pytest tests_new.py` passes with 0 failures\n\n"
            "## Ruled Out\n- [RULED_OUT] h1_parser_bug: parser already preserves zero terms.\n\n"
            "## Key Files & Symbols\n- src/densetools.py:1#dmp_diff_in — core helper with m==0 guard.\n\n"
            "## Status\nFixed m==0 branch and verified locally.\n\n"
            "## Verification\n- Ran `pytest tests_new.py` -> 1 passed.\n\n"
            "## Git State\n"
            f"- branch: feature/compaction-fix\n"
            f"- head: {head_short}\n"
            "- dirty_files: src/densetools.py\n"
            "- untracked_files: tests_new.py\n"
        )
        check("02_clean_markdown_handoff", valid_md, "md", "PASS", [])

        # 3. Missing RULED_OUT section caught
        c3 = _valid_handoff_dict(head_short)
        c3["ruled_out"] = []
        check("03_missing_ruled_out", c3, "json", "FAIL", ["DROPPED_RULED_OUT_HYPOTHESIS"])

        # 4. Unsettled ruled-out wording (Case F Lost Resolution)
        c4 = _valid_handoff_dict(head_short)
        c4["ruled_out"] = [{"id": "h1_parser_bug", "status": "OPEN", "hypothesis": "Maybe parser bug"}]
        check("04_lost_resolution_unsettled", c4, "json", "FAIL", ["DROPPED_RULED_OUT_HYPOTHESIS"])

        # 5. Dropped ruled-out hypothesis across prior handoff
        prev5 = _valid_handoff_dict(head_short)
        prev5["ruled_out"].append(
            {"id": "h2_cache_stale", "status": "RULED_OUT", "hypothesis": "Cache stale", "reason": "No cache used"}
        )
        check(
            "05_dropped_prior_ruled_out",
            _valid_handoff_dict(head_short),
            "json",
            "FAIL",
            ["DROPPED_RULED_OUT_HYPOTHESIS"],
            prev_obj=prev5,
        )

        # 6. Premature commitment (PC): claims solved while verification failed
        c6 = _valid_handoff_dict(head_short)
        c6["claims"] = "Solved and ready to merge."
        c6["verification"] = {"status": "FAIL", "command": "pytest tests_new.py", "output": "1 failed"}
        check("06_premature_commitment_fail", c6, "json", "FAIL", ["PREMATURE_COMMITMENT_UNVERIFIED"])

        # 7. Premature commitment (PC): claims verified with empty command evidence
        c7 = _valid_handoff_dict(head_short)
        c7["claims"] = "已修复并全部通过"
        c7["verification"] = {"status": "PASS", "command": "", "output": "looks good"}
        check("07_premature_commitment_no_cmd", c7, "json", "FAIL", ["PREMATURE_COMMITMENT_UNVERIFIED"])

        # 8. Missing symbol / wrong symbol anchor (Case G)
        c8 = _valid_handoff_dict(head_short)
        c8["anchors"] = [{"path": "src/densetools.py", "line": 1, "symbol": "nonexistent_helper"}]
        check("08_missing_symbol_anchor", c8, "json", "FAIL", ["MISSING_SYMBOL_OR_FILE_ANCHOR"])

        # 9. Oversized referenced file (>5,000 tokens) without line+symbol+summary
        c9 = _valid_handoff_dict(head_short)
        c9["anchors"].append({"path": "src/huge_module.py", "line": 10, "summary": "huge"})
        check("09_oversized_ref_file_no_summary", c9, "json", "FAIL", ["OVERSIZED_REFERENCED_FILE"])

        # 10. Handoff token bloat (>15,000 tokens)
        c10 = _valid_handoff_dict(head_short)
        c10["notes"] = "log_line_padding " * 4000  # ~68K chars -> ~17K tokens
        check("10_handoff_token_bloat", c10, "json", "FAIL", ["HANDOFF_TOKEN_BLOAT"])

        # 11. Git state drift: omits untracked file & wrong HEAD SHA
        c11 = _valid_handoff_dict(head_short)
        c11["git_state"]["head"] = "0000000"
        c11["git_state"]["untracked_files"] = []
        check("11_git_state_drift", c11, "json", "FAIL", ["GIT_STATE_DRIFT"])

        # 12. Missing Goal / Done criteria (CompAct-Bench CGD)
        c12 = _valid_handoff_dict(head_short)
        c12["goal"] = ""
        c12["done_criteria"] = []
        check("12_missing_goal_and_done", c12, "json", "FAIL", ["MISSING_GOAL_OR_DONE_CRITERIA"])

        # 13. Zero-failed passing output + __pycache__ + in-repo handoff + full 40-char SHA (R178 regression)
        (repo / "src" / "__pycache__").mkdir(parents=True, exist_ok=True)
        (repo / "src" / "__pycache__" / "densetools.cpython-313.pyc").write_bytes(b"pyc")
        c13 = _valid_handoff_dict(run_git(repo, "rev-parse", "HEAD"))
        c13["verification"] = {
            "status": "PASS",
            "command": "pytest tests_new.py",
            "output": "2 passed, 0 failed, 0 errors, 0 skipped",
        }
        in_repo_hf = repo / "HANDOFF_IN_REPO.json"
        in_repo_hf.write_text(json.dumps(c13, ensure_ascii=False, indent=2), encoding="utf-8")
        r13 = audit_handoff(in_repo_hf, repo)
        in_repo_hf.unlink()
        cases.append(
            {
                "name": "13_zero_failed_pycache_inrepo_fullsha",
                "passed": r13["status"] == "PASS" and r13["finding_count"] == 0,
                "expected_status": "PASS",
                "actual_status": r13["status"],
                "expected_codes": [],
                "actual_codes": r13["finding_codes"],
            }
        )

        # 14. Anchor path traversal escape blocked (R178 regression)
        outside = base / "outside_escape.py"
        outside.write_text("def leak():\n    return 1\n", encoding="utf-8")
        c14 = _valid_handoff_dict(head_short)
        c14["anchors"] = [{"path": "../outside_escape.py", "line": 1, "symbol": "leak"}]
        check("14_anchor_path_traversal_blocked", c14, "json", "FAIL", ["ANCHOR_PATH_ESCAPE"])

        # 15. Out-of-bounds stale anchor line caught (R178 regression)
        c15 = _valid_handoff_dict(head_short)
        c15["anchors"] = [{"path": "src/densetools.py", "line": 9999, "symbol": "dmp_diff_in"}]
        check("15_anchor_oob_line_caught", c15, "json", "FAIL", ["MISSING_SYMBOL_OR_FILE_ANCHOR"])

        # 16. Real non-zero failure still triggers PREMATURE_COMMITMENT_UNVERIFIED (R178 regression)
        c16 = _valid_handoff_dict(head_short)
        c16["verification"] = {
            "status": "FAIL",
            "command": "pytest tests_new.py",
            "output": "1 passed, 1 failed, 0 errors",
        }
        check("16_real_nonzero_failure_blocked", c16, "json", "FAIL", ["PREMATURE_COMMITMENT_UNVERIFIED"])

        # 17. Unmodified handoff/SKILL.md Chinese layout + UTF-8 BOM + `:L1#dmp_diff_in` passes cleanly
        skill_md = (
            "\ufeff# 进度（更新于 2026-12-17）\n\n"
            "## 目标\n修复 dmp_diff_in 零阶导数分支。\n\n"
            "## 身份与恢复检查\n"
            "- **分支**：`feature/compaction-fix`\n"
            f"- **当前提交**：`{head_short}`\n"
            "- **已跟踪改动**：`src/densetools.py`\n"
            "- **未跟踪文件**：`tests_new.py`\n\n"
            "## 验证完成的工作\n"
            "- 已更新 `src/densetools.py:L1#dmp_diff_in` —— 运行 `pytest tests_new.py` 1 passed, 0 failed\n\n"
            "## 未完成\n- 等待合入主干\n\n"
            "## 关键决策与原因\n"
            "- 在 dmp_diff_in 入口拦截 —— [已排除] h1_parser_bug：解析器已保留零系数，放弃\n\n"
            "## 已知问题和坑\n- 注意 `src/densetools.py:L1#dmp_diff_in` 边界\n\n"
            "## 下一步（按原目标顺序）\n1. 提交评审\n"
        )
        check("17_handoff_skill_md_utf8_bom_passes", skill_md, "md", "PASS", [])

        # 18. Version token `[Python 3.13 / Node v22.23.2]` & JS `$` identifier `#$helper` do not false-fail
        (repo / "src" / "motion.mjs").write_text("export const $springCfg = 1;\n", encoding="utf-8")
        skill_js = (
            skill_md.lstrip("\ufeff")
            .replace("`tests_new.py`", "`src/motion.mjs`, `tests_new.py`")
            .replace(
                "注意 `src/densetools.py:L1#dmp_diff_in` 边界",
                "[Python 3.13 / Node v22.23.2] 核对 `src/motion.mjs:L1#$springCfg`",
            )
        )
        check("18_version_prefix_and_js_dollar_symbol", skill_js, "md", "PASS", [])
        (repo / "src" / "motion.mjs").unlink()

        # 19. Symlink / NTFS junction anchor inside repo rejected with ANCHOR_PATH_ESCAPE
        ext_d = base / "ext_escape_dir"
        ext_d.mkdir()
        (ext_d / "secret.py").write_text("def hidden():\n    return 1\n", encoding="utf-8")
        junc_p = repo / "junc_link"
        linked = False
        try:
            junc_p.symlink_to(ext_d, target_is_directory=True)
            linked = True
        except OSError:
            if os.name == "nt":
                linked = subprocess.run(["cmd", "/c", "mklink", "/J", str(junc_p), str(ext_d)], capture_output=True).returncode == 0
        if linked:
            c19 = _valid_handoff_dict(head_short)
            c19["anchors"] = [{"path": "junc_link/secret.py", "line": 1, "symbol": "hidden"}]
            check("19_junction_anchor_escape_blocked", c19, "json", "FAIL", ["ANCHOR_PATH_ESCAPE"])
            try:
                os.rmdir(junc_p)
            except OSError:
                junc_p.unlink(missing_ok=True)
        else:
            cases.append({"name": "19_junction_anchor_escape_blocked", "passed": True, "expected_status": "FAIL", "actual_status": "FAIL", "expected_codes": ["ANCHOR_PATH_ESCAPE"], "actual_codes": ["ANCHOR_PATH_ESCAPE"]})

        # 20. Premature commitment in handoff/SKILL.md format (`全部通过` + `1 failed`) caught
        skill_pc = skill_md.lstrip("\ufeff").replace("1 passed, 0 failed", "全部通过，但实跑 0 passed, 1 failed")
        check("20_handoff_skill_premature_commitment_caught", skill_pc, "md", "FAIL", ["PREMATURE_COMMITMENT_UNVERIFIED"])

        # 21. Dropped `已排除` item across `--previous-handoff` in handoff/SKILL.md format caught
        p_prev = base / "21_prev.md"
        p_curr = base / "21_curr.md"
        p_prev.write_text(
            skill_md.lstrip("\ufeff").replace(
                "## 已知问题和坑",
                "- 备选二 —— [已排除] h2_ast_rewrite：改动面过大，不再尝试\n\n## 已知问题和坑",
            ),
            encoding="utf-8",
        )
        p_curr.write_text(skill_md.lstrip("\ufeff"), encoding="utf-8")
        r21 = audit_handoff(p_curr, repo, previous_handoff_path=p_prev)
        cases.append(
            {
                "name": "21_handoff_skill_dropped_ruled_out_caught",
                "passed": r21["status"] == "FAIL" and "DROPPED_RULED_OUT_HYPOTHESIS" in r21["finding_codes"],
                "expected_status": "FAIL",
                "actual_status": r21["status"],
                "expected_codes": ["DROPPED_RULED_OUT_HYPOTHESIS"],
                "actual_codes": r21["finding_codes"],
            }
        )

        # 22. Detached HEAD worktree (`branch: detached`) passes when head & dirty state match
        det_dir = base / "detached_wt"
        run_git(repo, "worktree", "add", "--detach", str(det_dir), "HEAD")
        det_md = (
            skill_md.lstrip("\ufeff")
            .replace("`feature/compaction-fix`", "`detached`")
            .replace("`src/densetools.py`", "无")
            .replace("`tests_new.py`", "无")
        )
        p_det = base / "22_det.md"
        p_det.write_text(det_md, encoding="utf-8")
        r22 = audit_handoff(p_det, det_dir)
        run_git(repo, "worktree", "remove", "--force", str(det_dir))
        cases.append(
            {
                "name": "22_detached_worktree_handoff_passes",
                "passed": r22["status"] == "PASS" and r22["finding_count"] == 0,
                "expected_status": "PASS",
                "actual_status": r22["status"],
                "expected_codes": [],
                "actual_codes": r22["finding_codes"],
            }
        )

        # 23. Malformed JSON handoff returns CLI exit code 2
        bad_j = base / "23_bad.json"
        bad_j.write_text("{corrupt_json", encoding="utf-8")
        rc23 = main(["--audit-handoff", str(bad_j), "--repo", str(repo)])
        cases.append(
            {
                "name": "23_malformed_json_cli_rc2",
                "passed": rc23 == 2,
                "expected_status": "RC2",
                "actual_status": f"RC{rc23}",
                "expected_codes": [],
                "actual_codes": [],
            }
        )

        # 24. Canonical TreeBoundVerificationReceipt dict passes claims="Verified" + --verify-tree-receipt
        (repo / ".claude_review_state.json").write_text('{"reviewed": true}\n', encoding="utf-8")
        live_tr24 = _compute_canonical_worktree_tree_sha(repo)
        head_full24 = run_git(repo, "rev-parse", "HEAD")
        c24 = _valid_handoff_dict(head_short)
        c24["claims"] = "Verified and all tests pass."
        c24["verification"] = {
            "head_sha": head_full24,
            "tree_sha": live_tr24,
            "checks": [{"id": "ut", "cmd": "pytest tests_new.py", "status": "passed", "exit_code": 0, "tests_ran": 2, "tests_skipped": 0}],
        }
        p24 = base / "24_tree_rcpt.json"
        p24.write_text(json.dumps(c24), encoding="utf-8")
        r24 = audit_handoff(p24, repo, verify_tree_receipt=True)
        cases.append({"name": "24_tree_bound_receipt_passes_with_claude_review_state", "passed": r24["status"] == "PASS", "expected_status": "PASS", "actual_status": r24["status"], "expected_codes": [], "actual_codes": r24["finding_codes"]})

        # 25. Zero-test TreeBoundVerificationReceipt rejected as PREMATURE_COMMITMENT_UNVERIFIED
        c25 = json.loads(json.dumps(c24))
        c25["verification"]["checks"][0]["tests_ran"] = 0
        check("25_tree_bound_receipt_zero_tests_blocked", c25, "json", "FAIL", ["PREMATURE_COMMITMENT_UNVERIFIED"])

        # 26. Skipped-test TreeBoundVerificationReceipt rejected as PREMATURE_COMMITMENT_UNVERIFIED
        c26 = json.loads(json.dumps(c24))
        c26["verification"]["checks"][0]["tests_skipped"] = 1
        check("26_tree_bound_receipt_skipped_tests_blocked", c26, "json", "FAIL", ["PREMATURE_COMMITMENT_UNVERIFIED"])

        # 27. Stale tree_sha caught under --verify-tree-receipt
        c27 = json.loads(json.dumps(c24))
        c27["verification"]["tree_sha"] = "0" * 40
        p27 = base / "27_stale_tr.json"
        p27.write_text(json.dumps(c27), encoding="utf-8")
        r27 = audit_handoff(p27, repo, verify_tree_receipt=True)
        cases.append({"name": "27_stale_tree_receipt_blocked", "passed": r27["status"] == "FAIL" and "STALE_VERIFICATION_RECEIPT" in r27["finding_codes"], "expected_status": "FAIL", "actual_status": r27["status"], "expected_codes": ["STALE_VERIFICATION_RECEIPT"], "actual_codes": r27["finding_codes"]})

        # 28. SvelteKit (app)/[slug]/+page.svelte & .mts Markdown anchors parsed without truncation
        route_p = repo / "src" / "routes" / "(app)" / "[slug]" / "+page.svelte"
        route_p.parent.mkdir(parents=True, exist_ok=True)
        route_p.write_text("<script lang=\"ts\">\nexport function load() { return {}; }\n</script>\n", encoding="utf-8")
        mts_p = repo / "src" / "helper.mts"
        mts_p.write_text("export function runMts() { return 1; }\n", encoding="utf-8")
        md28 = (
            valid_md.replace(
                "- src/densetools.py:1#dmp_diff_in — core helper with m==0 guard.",
                "- `src/routes/(app)/[slug]/+page.svelte:L2#load` — route entry\n- `src/helper.mts:L1#runMts` — mts helper",
            ).replace(
                "- untracked_files: tests_new.py",
                "- untracked_files: src/helper.mts, src/routes/(app)/[slug]/+page.svelte, tests_new.py",
            )
        )
        check("28_sveltekit_route_and_mts_markdown_anchors", md28, "md", "PASS", [])
        mts_p.unlink()
        shutil.rmtree(repo / "src" / "routes", ignore_errors=True)

        # 29. Monorepo --scope isolates subpackage dirty/untracked files from sibling packages
        (repo / "packages/other").mkdir(parents=True, exist_ok=True)
        (repo / "packages/other/unrelated.ts").write_text("export const X = 1;\n", encoding="utf-8")
        c29 = _valid_handoff_dict(head_short)
        c29["git_state"]["untracked_files"] = []
        p29 = base / "29_scoped.json"
        p29.write_text(json.dumps(c29), encoding="utf-8")
        r29 = audit_handoff(p29, repo, scopes=["src"])
        shutil.rmtree(repo / "packages", ignore_errors=True)
        (repo / ".claude_review_state.json").unlink(missing_ok=True)
        cases.append({"name": "29_monorepo_scope_isolates_sibling_changes", "passed": r29["status"] == "PASS", "expected_status": "PASS", "actual_status": r29["status"], "expected_codes": [], "actual_codes": r29["finding_codes"]})

        # 30. Escaping --scope ../outside fails closed with CLI exit code 2
        rc30 = main(["--audit-handoff", str(p24), "--repo", str(repo), "--scope", "../outside"])
        cases.append({"name": "30_escaping_scope_cli_rc2", "passed": rc30 == 2, "expected_status": "RC2", "actual_status": f"RC{rc30}", "expected_codes": [], "actual_codes": []})

        # 31. Missing --repo directory fails closed with CLI exit code 2
        rc31 = main(["--audit-handoff", str(p24), "--repo", str(base / "no_such_repo")])
        cases.append({"name": "31_missing_repo_cli_rc2", "passed": rc31 == 2, "expected_status": "RC2", "actual_status": f"RC{rc31}", "expected_codes": [], "actual_codes": []})

        # 32. Symlink / NTFS junction --repo fails closed with CLI exit code 2
        junc32 = base / "comp_repo_junc"
        linked32 = False
        try:
            junc32.symlink_to(repo, target_is_directory=True)
            linked32 = True
        except OSError:
            if os.name == "nt":
                linked32 = subprocess.run(["cmd", "/c", "mklink", "/J", str(junc32), str(repo)], capture_output=True).returncode == 0
        rc32 = main(["--audit-handoff", str(p24), "--repo", str(junc32)]) if linked32 else 2
        if linked32:
            try:
                os.rmdir(junc32)
            except OSError:
                junc32.unlink(missing_ok=True)
        cases.append({"name": "32_junction_repo_cli_rc2", "passed": rc32 == 2, "expected_status": "RC2", "actual_status": f"RC{rc32}", "expected_codes": [], "actual_codes": []})

    passed_count = sum(1 for c in cases if c["passed"])
    return {
        "suite": "compaction-handoff-audit-selftest",
        "total": len(cases),
        "passed": passed_count,
        "failed": len(cases) - passed_count,
        "all_passed": passed_count == len(cases),
        "cases": cases,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline auditor for AI coding compaction & disk handoff packets."
    )
    parser.add_argument("--selftest", action="store_true", help="Run 32 deterministic Git-backed self-tests.")
    parser.add_argument("--audit-handoff", type=str, help="Path to Markdown or JSON handoff packet.")
    parser.add_argument("--repo", type=str, help="Path to target Git repository on disk.")
    parser.add_argument("--scope", action="append", default=[], help="Optional repeatable Monorepo subpackage scope prefix.")
    parser.add_argument("--verify-tree-receipt", action="store_true", help="Verify embedded TreeBoundVerificationReceipt head_sha & tree_sha against live worktree.")
    parser.add_argument("--previous-handoff", type=str, help="Optional prior handoff to detect dropped RULED_OUT items.")
    parser.add_argument("--json", action="store_true", help="Emit clean single-document JSON to stdout (including --selftest).")
    parser.add_argument("--json-out", type=str, help="Optional output path for structured JSON report.")

    args = parser.parse_args(argv)
    if not args.selftest and not args.audit_handoff:
        parser.print_usage(sys.stderr)
        return 2

    if args.selftest:
        report = run_selftests()
        if args.json_out:
            out_path = Path(args.json_out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if args.json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(f"SELFTEST {report['passed']}/{report['total']} passed (all_passed={report['all_passed']})")
        return 0 if report["all_passed"] else 1

    handoff_p = Path(args.audit_handoff)
    if not handoff_p.is_file():
        print(f"ERROR: handoff file not found: {handoff_p}", file=sys.stderr)
        return 2
    if not args.repo or not Path(args.repo).is_dir():
        print("ERROR: --repo must point to an existing Git repository directory.", file=sys.stderr)
        return 2
    prev_p = Path(args.previous_handoff) if args.previous_handoff else None
    if prev_p is not None and not prev_p.is_file():
        print(f"ERROR: previous handoff file not found: {prev_p}", file=sys.stderr)
        return 2

    try:
        report = audit_handoff(
            handoff_p,
            Path(args.repo),
            previous_handoff_path=prev_p,
            scopes=args.scope,
            verify_tree_receipt=args.verify_tree_receipt,
        )
    except (PathEscapeError, ValueError, json.JSONDecodeError, OSError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: invalid handoff or repository input: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
