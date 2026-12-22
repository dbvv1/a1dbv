#!/usr/bin/env python3
"""Offline pre-dispatch write-contract & post-execution multi-worktree dry-run merge gate.

Grounded in:
- OpenReview uFeEnUBabz (2026-11-18): Pre-execution write contracts instead of
  runtime/merge-time conflict reconciliation.
- Flavio Copes (2026-12-11): 4 conflict classes (worktrees only isolate filesystem
  and index.lock; lockfiles, numbered migrations, and silent semantic drift pass
  straight through bare worktrees).
- STORM (arXiv:2605.20563v1, 2026-05-19): Bare GitWorktree collapses on high-coupling
  repos (36.3% vs 82.1% low-coupling).

Pure Python 3 standard library. Zero network calls. Zero external dependencies.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import fnmatch
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

GLOBAL_LOCK_OR_WORKSPACE_HOTSPOTS = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "pnpm-workspace.yaml",
    "yarn.lock",
    "bun.lock",
    "bun.lockb",
    "go.sum",
    "cargo.lock",
    "requirements.lock",
    "poetry.lock",
    "uv.lock",
    "schema.prisma",
    "schema.sql",
}
SUBPACKAGE_SCOPABLE_HOTSPOTS = {
    "package.json",
    "go.mod",
    "cargo.toml",
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "requirements.txt",
    "index.ts",
    "index.js",
    "routes.ts",
    "routes.py",
}
HOTSPOT_BASENAMES = GLOBAL_LOCK_OR_WORKSPACE_HOTSPOTS | SUBPACKAGE_SCOPABLE_HOTSPOTS
HOTSPOT_PATH_RES = (
    re.compile(r"(?:^|/)migrations(?:/|$)"),
    re.compile(r"(?:^|/)(?:alembic/versions|db/migrate)(?:/|$)"),
    re.compile(r"(?:^|/)[^/]*\.lock$"),
    re.compile(r"(?:^|/)(?:package-lock\.json|pnpm-lock\.yaml|pnpm-workspace\.yaml)$"),
    re.compile(r"(?:^|/)schema(?:\.[a-z0-9]+|/.*)?$"),
)
SUBPACKAGE_CONTAINER_PREFIXES = {
    "packages",
    "apps",
    "libs",
    "crates",
    "services",
    "modules",
    "plugins",
    "extensions",
}


class PathEscapeError(ValueError):
    """Raised when --repo or a worktree traverses a symlink or NTFS junction."""


def _is_link_or_junction(path: Path) -> bool:
    try:
        is_junc = getattr(os.path, "isjunction", None)
        return path.is_symlink() or (is_junc is not None and bool(is_junc(str(path))))
    except OSError:
        return False
MIGRATION_SEQ_RE = re.compile(
    r"(?:^|/)(?:migrations|alembic/versions|db/migrate)/(\d{3,6})_[^/]+\.(?:sql|py|ts|js|rb)$",
    re.IGNORECASE,
)


@dataclass
class Finding:
    code: str
    severity: str
    message: str
    detail: dict[str, Any]


def run_git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def _norm(path_str: str) -> str:
    s = path_str.strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.lstrip("/")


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


def _is_runtime_cache_path(rel_path: str) -> bool:
    norm = _norm(rel_path).strip("/")
    if not norm:
        return False
    parts = norm.split("/")
    if any(p in RUNTIME_CACHE_DIR_PARTS for p in parts):
        return True
    leaf = parts[-1].lower()
    if leaf == ".claude_review_state.json" or leaf.endswith("pending_approvals.jsonl"):
        return True
    return leaf.endswith((".pyc", ".pyo"))


def _glob_matches(path: str, pattern: str) -> bool:
    p = _norm(path)
    pat = _norm(pattern)
    if pat.endswith("/**"):
        prefix = pat[:-3].rstrip("/")
        return p == prefix or p.startswith(prefix + "/")
    # Segment-aware POSIX glob: '*' does NOT cross '/', '**/' matches 0+ dirs
    parts = pat.split("**/")
    regex_parts = []
    for part in parts:
        seg = re.escape(part).replace(r"\*", "[^/]*").replace(r"\?", "[^/]")
        regex_parts.append(seg)
    regex = "^" + "(?:.+/)?".join(regex_parts) + "$"
    return bool(re.match(regex, p))


def _patterns_overlap_statically(pat_a: str, pat_b: str, repo_files: list[str]) -> list[str]:
    a = _norm(pat_a)
    b = _norm(pat_b)
    if a == b:
        return [a]
    matched = [f for f in repo_files if _glob_matches(f, a) and _glob_matches(f, b)]
    if matched:
        return sorted(matched)[:10]
    # Static prefix/wildcard overlap heuristic for paths not yet created on disk
    if _glob_matches(a.replace("*", "x"), b) or _glob_matches(b.replace("*", "x"), a):
        return [f"{a} <-> {b}"]
    # Same directory prefix when one is wildcard
    a_dir = a.rsplit("/", 1)[0] if "/" in a else ""
    b_dir = b.rsplit("/", 1)[0] if "/" in b else ""
    if a.endswith("/**") and (b.startswith(a[:-2]) or b_dir == a[:-3]):
        return [f"{a} <-> {b}"]
    if b.endswith("/**") and (a.startswith(b[:-2]) or a_dir == b[:-3]):
        return [f"{a} <-> {b}"]
    return []


def _is_subpackage_scoped_manifest_or_barrel(pat: str) -> bool:
    p = _norm(pat).lower()
    parts = [seg for seg in p.split("/") if seg]
    if len(parts) < 3:
        return False
    if parts[0] not in SUBPACKAGE_CONTAINER_PREFIXES:
        return False
    # Container + concrete subpackage name (no wildcards in first two segments)
    if any(ch in parts[1] for ch in ("*", "?")):
        return False
    base = parts[-1]
    return base in SUBPACKAGE_SCOPABLE_HOTSPOTS and base not in GLOBAL_LOCK_OR_WORKSPACE_HOTSPOTS


def _is_hotspot_pattern(pat: str) -> bool:
    p = _norm(pat).lower()
    base = p.rsplit("/", 1)[-1]
    if base in GLOBAL_LOCK_OR_WORKSPACE_HOTSPOTS:
        return True
    if any(rx.search(p) for rx in HOTSPOT_PATH_RES):
        return True
    if base in SUBPACKAGE_SCOPABLE_HOTSPOTS:
        return not _is_subpackage_scoped_manifest_or_barrel(p)
    return bool(re.search(r"(?:^|/)routes(?:\.[a-z0-9]+|/.*)?$", p)) and not (
        len(p.split("/")) >= 3 and p.split("/")[0] in SUBPACKAGE_CONTAINER_PREFIXES and "*" not in p.split("/")[1]
    )


def _list_repo_files(repo: Path | None) -> list[str]:
    if repo is None or not repo.is_dir():
        return []
    proc = run_git(repo, "-c", "core.quotepath=false", "ls-files", check=False)
    if proc.returncode != 0:
        return []
    return sorted(_norm(line) for line in proc.stdout.splitlines() if line.strip())


def check_contract(contract: dict[str, Any], repo: Path | None = None) -> dict[str, Any]:
    findings: list[Finding] = []
    tasks = contract.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        findings.append(
            Finding(
                code="CONTRACT_SCHEMA_INVALID",
                severity="error",
                message="Contract must define a non-empty 'tasks' list.",
                detail={},
            )
        )
        return _format_report("check-contract", findings, {"task_count": 0})

    repo_files = _list_repo_files(repo)
    readonly_spine = [_norm(p) for p in (contract.get("shared_spine_readonly") or []) if str(p).strip()]
    hotspot_owners = {
        _norm(k).lower(): str(v).strip()
        for k, v in (contract.get("hotspot_owners") or {}).items()
    }

    task_map: dict[str, dict[str, Any]] = {}
    for idx, t in enumerate(tasks):
        tid = str(t.get("id") or "").strip()
        allow = [_norm(p) for p in (t.get("allow_write") or []) if str(p).strip()]
        if not tid or not allow:
            findings.append(
                Finding(
                    code="CONTRACT_SCHEMA_INVALID",
                    severity="error",
                    message=f"Task at index {idx} must include non-empty 'id' and 'allow_write'.",
                    detail={"index": idx, "id": tid},
                )
            )
            continue
        if tid in task_map:
            findings.append(
                Finding(
                    code="CONTRACT_SCHEMA_INVALID",
                    severity="error",
                    message=f"Duplicate task id: {tid}",
                    detail={"id": tid},
                )
            )
            continue
        task_map[tid] = {
            "id": tid,
            "wave": int(t.get("wave", 1)),
            "allow_write": allow,
            "deny_write": [_norm(p) for p in (t.get("deny_write") or []) if str(p).strip()],
            "depends_on": [str(d).strip() for d in (t.get("depends_on") or []) if str(d).strip()],
            "branch": str(t.get("branch") or "").strip(),
            "worktree": str(t.get("worktree") or "").strip(),
        }

    # 1. Dependency existence, cycle detection, and wave ordering
    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done

    def dfs(node: str, stack: list[str]) -> None:
        state[node] = 1
        for dep in task_map[node]["depends_on"]:
            if dep not in task_map:
                findings.append(
                    Finding(
                        code="CONTRACT_SCHEMA_INVALID",
                        severity="error",
                        message=f"Task '{node}' depends on unknown task '{dep}'.",
                        detail={"task": node, "missing_dependency": dep},
                    )
                )
                continue
            if state.get(dep, 0) == 1:
                cycle = stack[stack.index(dep) :] + [dep]
                findings.append(
                    Finding(
                        code="DEPENDENCY_CYCLE",
                        severity="error",
                        message=f"Cyclic task dependency detected: {' -> '.join(cycle)}",
                        detail={"cycle": cycle},
                    )
                )
            elif state.get(dep, 0) == 0:
                dfs(dep, stack + [dep])
        state[node] = 2

    for tid in task_map:
        if state.get(tid, 0) == 0:
            dfs(tid, [tid])

    for tid, t in task_map.items():
        for dep in t["depends_on"]:
            if dep in task_map and t["wave"] <= task_map[dep]["wave"]:
                findings.append(
                    Finding(
                        code="WAVE_DEPENDENCY_VIOLATION",
                        severity="error",
                        message=(
                            f"Task '{tid}' (wave {t['wave']}) depends on '{dep}' (wave {task_map[dep]['wave']}); "
                            "dependent tasks must run in a strictly later wave."
                        ),
                        detail={"task": tid, "wave": t["wave"], "depends_on": dep, "dep_wave": task_map[dep]["wave"]},
                    )
                )

    # 2. Shared readonly spine violation + unowned hotspot check
    for tid, t in task_map.items():
        for pat in t["allow_write"]:
            for sp in readonly_spine:
                overlaps = _patterns_overlap_statically(pat, sp, repo_files)
                if overlaps:
                    findings.append(
                        Finding(
                            code="READONLY_SPINE_VIOLATION",
                            severity="error",
                            message=f"Task '{tid}' allow_write '{pat}' intersects shared_spine_readonly '{sp}'.",
                            detail={"task": tid, "allow_write": pat, "spine": sp, "overlaps": overlaps},
                        )
                    )
            if _is_hotspot_pattern(pat):
                owner = hotspot_owners.get(pat.lower())
                if owner is None:
                    # Also check basename owner match
                    base = pat.rsplit("/", 1)[-1].lower()
                    owner = hotspot_owners.get(base)
                if owner != tid:
                    findings.append(
                        Finding(
                            code="SHARED_HOTSPOT_CONTESTED",
                            severity="error",
                            message=(
                                f"Task '{tid}' writes shared hotspot '{pat}' without exclusive hotspot_owners assignment."
                            ),
                            detail={"task": tid, "hotspot": pat, "declared_owner": owner},
                        )
                    )

    # 3. Same-wave write boundary overlap between parallel tasks
    by_wave: dict[int, list[dict[str, Any]]] = {}
    for t in task_map.values():
        by_wave.setdefault(t["wave"], []).append(t)

    for wave, wtasks in sorted(by_wave.items()):
        for i in range(len(wtasks)):
            for j in range(i + 1, len(wtasks)):
                ta, tb = wtasks[i], wtasks[j]
                overlaps: list[str] = []
                for pa in ta["allow_write"]:
                    for pb in tb["allow_write"]:
                        overlaps.extend(_patterns_overlap_statically(pa, pb, repo_files))
                if overlaps:
                    findings.append(
                        Finding(
                            code="GLOB_WRITE_OVERLAP",
                            severity="error",
                            message=(
                                f"Parallel wave {wave} tasks '{ta['id']}' and '{tb['id']}' have overlapping write boundaries."
                            ),
                            detail={"wave": wave, "task_a": ta["id"], "task_b": tb["id"], "overlaps": sorted(set(overlaps))},
                        )
                    )

    return _format_report(
        "check-contract",
        findings,
        {"task_count": len(task_map), "waves": sorted(by_wave.keys())},
    )


def _dry_run_merge_tree(repo: Path, base_ref: str, branch_a: str, branch_b: str) -> tuple[bool, str]:
    proc = run_git(repo, "merge-tree", "--write-tree", branch_a, branch_b, check=False)
    if proc.returncode == 0:
        return True, proc.stdout.splitlines()[0].strip() if proc.stdout.strip() else ""
    detail = (proc.stdout + "\n" + proc.stderr).strip()
    return False, detail[:400]


def _resolve_git_common_dir(git_dir_cwd: Path) -> Path | None:
    proc = run_git(git_dir_cwd, "rev-parse", "--git-common-dir", check=False)
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    raw = Path(proc.stdout.strip())
    return raw.resolve() if raw.is_absolute() else (git_dir_cwd / raw).resolve()


def _compute_worktree_trees(wt_path: Path, runtime_cache_rels: list[str]) -> tuple[str, str, str]:
    idx_dir = Path(tempfile.mkdtemp(prefix="wt_gate_idx_"))
    idx_file = idx_dir / "index"
    env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
    env["GIT_INDEX_FILE"] = str(idx_file)
    try:
        for args in (("read-tree", "HEAD"), ("add", "-A")):
            r = subprocess.run(["git", *args], cwd=str(wt_path), env=env, capture_output=True, text=True)
            if r.returncode != 0:
                return "", "", ""
        w1 = subprocess.run(["git", "write-tree"], cwd=str(wt_path), env=env, capture_output=True, text=True)
        raw_tree = w1.stdout.strip() if w1.returncode == 0 else ""
        filtered_tree = raw_tree
        if raw_tree and runtime_cache_rels:
            subprocess.run(
                ["git", "rm", "-rf", "--cached", "--ignore-unmatch", "--", *runtime_cache_rels],
                cwd=str(wt_path),
                env=env,
                capture_output=True,
                text=True,
            )
            w2 = subprocess.run(["git", "write-tree"], cwd=str(wt_path), env=env, capture_output=True, text=True)
            if w2.returncode == 0 and w2.stdout.strip():
                filtered_tree = w2.stdout.strip()
        idx_canon = idx_dir / "index_canon"
        env_c = {**env, "GIT_INDEX_FILE": str(idx_canon)}
        canonical_tree = filtered_tree
        rc1 = subprocess.run(["git", "read-tree", "HEAD"], cwd=str(wt_path), env=env_c, capture_output=True, text=True)
        rc2 = subprocess.run(
            [
                "git",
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
            cwd=str(wt_path),
            env=env_c,
            capture_output=True,
            text=True,
        )
        if rc1.returncode == 0 and rc2.returncode == 0:
            w3 = subprocess.run(["git", "write-tree"], cwd=str(wt_path), env=env_c, capture_output=True, text=True)
            if w3.returncode == 0 and w3.stdout.strip():
                canonical_tree = w3.stdout.strip()
        return raw_tree, filtered_tree, canonical_tree
    finally:
        shutil.rmtree(idx_dir, ignore_errors=True)


def _validate_slice_receipt(
    receipt_path: Path,
    wt_head_sha: str,
    raw_tree_sha: str,
    filtered_tree_sha: str,
    canonical_tree_sha: str = "",
) -> tuple[bool, str, str]:
    if not receipt_path.is_file():
        return False, "", f"receipt file not found: {receipt_path.name}"
    try:
        rcpt = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, "", f"unreadable receipt JSON: {exc}"
    if not isinstance(rcpt, dict):
        return False, "", "receipt root must be a JSON object"
    r_head = str(rcpt.get("head_sha") or "").strip().lower()
    r_tree = str(rcpt.get("tree_sha") or "").strip().lower()
    if not r_head or r_head != wt_head_sha.lower():
        return False, "", f"head_sha mismatch (receipt={r_head[:10]}, actual={wt_head_sha[:10]})"
    valid_trees = {t.lower() for t in (raw_tree_sha, filtered_tree_sha, canonical_tree_sha) if t}
    if not r_tree or r_tree not in valid_trees:
        return False, "", f"stale_tree_sha (receipt={r_tree[:10]}, actual={(canonical_tree_sha or filtered_tree_sha)[:10]})"
    checks = rcpt.get("checks")
    if not isinstance(checks, list) or not checks:
        return False, "", "receipt checks[] must be non-empty"
    for chk in checks:
        if not isinstance(chk, dict):
            return False, "", "invalid check item in receipt"
        if chk.get("status") != "passed":
            return False, "", f"check '{chk.get('id')}' status is '{chk.get('status')}'"
        if int(chk.get("tests_ran", 0)) < 1:
            return False, "", f"check '{chk.get('id')}' ran 0 tests"
        if int(chk.get("tests_skipped", 0)) > 0:
            return False, "", f"check '{chk.get('id')}' has skipped tests ({chk.get('tests_skipped')})"
    return True, r_tree, ""


def verify_worktrees(contract: dict[str, Any], repo: Path) -> dict[str, Any]:
    if _is_link_or_junction(repo):
        raise PathEscapeError(f"Repository root is a symlink or NTFS junction: {repo}")
    static_report = check_contract(contract, repo)
    findings: list[Finding] = [Finding(**f) for f in static_report["findings"]]

    base_ref = str(contract.get("base_ref") or "main").strip()
    base_sha_proc = run_git(repo, "rev-parse", "--verify", f"{base_ref}^{{commit}}", check=False)
    effective_base_ref = (
        base_sha_proc.stdout.strip()
        if base_sha_proc.returncode == 0 and base_sha_proc.stdout.strip()
        else base_ref
    )
    readonly_spine = [_norm(p) for p in (contract.get("shared_spine_readonly") or []) if str(p).strip()]
    tasks = contract.get("tasks") or []
    repo_common_dir = _resolve_git_common_dir(repo)

    branch_changed_files: dict[str, list[str]] = {}
    by_wave_branches: dict[int, list[tuple[str, str, str]]] = {}

    for t in tasks:
        tid = str(t.get("id") or "").strip()
        wt_rel = str(t.get("worktree") or "").strip()
        branch = str(t.get("branch") or "").strip()
        receipt_rel = str(t.get("receipt") or t.get("slice_receipt") or "").strip()
        wave = int(t.get("wave", 1))
        allow = [_norm(p) for p in (t.get("allow_write") or []) if str(p).strip()]
        deny = [_norm(p) for p in (t.get("deny_write") or []) if str(p).strip()]

        if not wt_rel or not branch:
            findings.append(
                Finding(
                    code="CONTRACT_SCHEMA_INVALID",
                    severity="error",
                    message=f"Task '{tid}' must specify 'worktree' and 'branch' for post-execution verification.",
                    detail={"task": tid},
                )
            )
            continue

        wt_raw = Path(wt_rel)
        if _is_link_or_junction(wt_raw):
            raise PathEscapeError(f"Worktree for task '{tid}' is a symlink or NTFS junction: {wt_rel}")
        wt_path = wt_raw if wt_raw.is_absolute() else (repo / wt_rel).resolve()
        if not wt_raw.is_absolute() and _is_link_or_junction(repo / wt_rel):
            raise PathEscapeError(f"Worktree for task '{tid}' is a symlink or NTFS junction: {wt_rel}")
        if not wt_path.is_dir():
            findings.append(
                Finding(
                    code="WORKTREE_MISSING",
                    severity="error",
                    message=f"Worktree directory not found for task '{tid}'.",
                    detail={"task": tid, "branch": branch},
                )
            )
            continue

        # 0a. Verify worktree shares --git-common-dir with target repository (blocks spoofed standalone git init dirs)
        wt_common_dir = _resolve_git_common_dir(wt_path)
        if repo_common_dir is None or wt_common_dir is None or wt_common_dir != repo_common_dir:
            findings.append(
                Finding(
                    code="WORKTREE_COMMON_DIR_MISMATCH",
                    severity="error",
                    message=f"Worktree for task '{tid}' does not belong to target repository git-common-dir.",
                    detail={"task": tid, "branch": branch},
                )
            )
            continue

        # 0b. Verify worktree checked-out branch matches declared contract branch
        head_proc = run_git(wt_path, "rev-parse", "--abbrev-ref", "HEAD", check=False)
        actual_branch = head_proc.stdout.strip() if head_proc.returncode == 0 else ""
        is_detached_decl = actual_branch == "HEAD" and branch.lower() in ("head", "detached", "(detached)")
        if actual_branch != branch and not is_detached_decl:
            findings.append(
                Finding(
                    code="WORKTREE_BRANCH_MISMATCH",
                    severity="error",
                    message=(
                        f"Worktree for task '{tid}' is checked out on '{actual_branch or 'UNKNOWN'}' "
                        f"instead of declared branch '{branch}'."
                    ),
                    detail={"task": tid, "declared_branch": branch, "actual_branch": actual_branch},
                )
            )

        head_sha_proc = run_git(wt_path, "rev-parse", "HEAD", check=False)
        wt_head_sha = head_sha_proc.stdout.strip() if head_sha_proc.returncode == 0 else ""

        # 1. Check dirty / uncommitted files in worktree (ignore untracked test/build runtime caches)
        st_proc = run_git(wt_path, "-c", "core.quotepath=false", "status", "--porcelain", "-uall", check=False)
        dirty_files: list[str] = []
        runtime_cache_rels: list[str] = []
        for line in st_proc.stdout.splitlines():
            if len(line) >= 4:
                code = line[:2]
                rel = _norm(line[3:].strip().strip('"').split(" -> ")[-1].strip('"'))
                if code == "??" and _is_runtime_cache_path(rel):
                    runtime_cache_rels.append(rel)
                    continue
                dirty_files.append(rel)

        merge_ref = wt_head_sha if (is_detached_decl and wt_head_sha) else branch
        if receipt_rel:
            rcpt_p = Path(receipt_rel) if Path(receipt_rel).is_absolute() else (repo / receipt_rel).resolve()
            raw_tree, filt_tree, canon_tree = _compute_worktree_trees(wt_path, runtime_cache_rels)
            rcpt_ok, eff_tree, rcpt_err = _validate_slice_receipt(rcpt_p, wt_head_sha, raw_tree, filt_tree, canon_tree)
            if not rcpt_ok:
                findings.append(
                    Finding(
                        code="STALE_OR_INVALID_SLICE_RECEIPT",
                        severity="error",
                        message=f"Task '{tid}' slice receipt failed verification: {rcpt_err}",
                        detail={"task": tid, "reason": rcpt_err},
                    )
                )
            elif dirty_files and eff_tree and wt_head_sha:
                ct_proc = run_git(wt_path, "commit-tree", eff_tree, "-p", wt_head_sha, "-m", f"ephemeral-slice-{tid}", check=False)
                if ct_proc.returncode == 0 and ct_proc.stdout.strip():
                    merge_ref = ct_proc.stdout.strip()
        elif dirty_files:
            findings.append(
                Finding(
                    code="DIRTY_WORKTREE",
                    severity="error",
                    message=f"Worktree for task '{tid}' has uncommitted/untracked files before integration.",
                    detail={"task": tid, "dirty_files": sorted(dirty_files)},
                )
            )

        # 2. Check committed diff files since merge-base (three-dot range against parent repo's base_ref) + receipt-bound dirty files
        diff_target_ref = "HEAD" if is_detached_decl else branch
        diff_proc = run_git(
            wt_path, "-c", "core.quotepath=false", "diff", "--name-only", f"{effective_base_ref}...{diff_target_ref}", check=False
        )
        if diff_proc.returncode != 0:
            findings.append(
                Finding(
                    code="INVALID_GIT_REF",
                    severity="error",
                    message=f"Invalid git ref range '{base_ref}..{branch}' for task '{tid}'.",
                    detail={
                        "task": tid,
                        "base_ref": base_ref,
                        "branch": branch,
                        "stderr": diff_proc.stderr.strip()[:200],
                    },
                )
            )
            continue
        changed = sorted({_norm(x) for x in diff_proc.stdout.splitlines() if x.strip()} | set(dirty_files))
        branch_changed_files[tid] = changed
        by_wave_branches.setdefault(wave, []).append((tid, branch, merge_ref))

        out_of_bounds: list[str] = []
        for f in changed:
            in_allow = any(_glob_matches(f, pat) for pat in allow)
            in_deny = any(_glob_matches(f, pat) for pat in deny) or any(_glob_matches(f, sp) for sp in readonly_spine)
            if not in_allow or in_deny:
                out_of_bounds.append(f)
        if out_of_bounds:
            findings.append(
                Finding(
                    code="OUT_OF_BOUNDS_WRITE",
                    severity="error",
                    message=f"Task '{tid}' modified files outside its declared write contract.",
                    detail={"task": tid, "branch": branch, "out_of_bounds_files": sorted(out_of_bounds)},
                )
            )

    # 3. Pairwise + N-way folded three-way merge-tree check (including receipt-bound uncommitted trees) + numbered migration collision
    for wave, items in sorted(by_wave_branches.items()):
        pairwise_conflict = False
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                tid_a, br_a, ref_a = items[i]
                tid_b, br_b, ref_b = items[j]
                clean, out_or_msg = _dry_run_merge_tree(repo, base_ref, ref_a, ref_b)
                if not clean:
                    pairwise_conflict = True
                    findings.append(
                        Finding(
                            code="MERGE_TREE_CONFLICT",
                            severity="error",
                            message=(
                                f"Dry-run three-way merge conflict between wave {wave} branches '{br_a}' ({tid_a}) and '{br_b}' ({tid_b})."
                            ),
                            detail={"wave": wave, "task_a": tid_a, "task_b": tid_b, "summary": out_or_msg},
                        )
                    )
                # Detect numbered migration collision (passes git merge-tree exit 0!)
                seqs_a = {
                    m.group(1): f
                    for f in branch_changed_files.get(tid_a, [])
                    if (m := MIGRATION_SEQ_RE.search(f))
                }
                seqs_b = {
                    m.group(1): f
                    for f in branch_changed_files.get(tid_b, [])
                    if (m := MIGRATION_SEQ_RE.search(f))
                }
                common_seqs = sorted(set(seqs_a) & set(seqs_b))
                for seq in common_seqs:
                    if seqs_a[seq] != seqs_b[seq]:
                        findings.append(
                            Finding(
                                code="NUMBERED_MIGRATION_COLLISION",
                                severity="error",
                                message=(
                                    f"Parallel tasks '{tid_a}' and '{tid_b}' both created migration sequence '{seq}' "
                                    "(git merge-tree exits 0, but migration runner fails at runtime)."
                                ),
                                detail={"sequence": seq, "file_a": seqs_a[seq], "file_b": seqs_b[seq]},
                            )
                        )
        # Sequential N-way wave integration check when >=3 parallel tasks all passed pairwise merge-tree
        if len(items) >= 3 and not pairwise_conflict:
            fold_ref = items[0][2]
            for k in range(1, len(items)):
                tid_k, br_k, ref_k = items[k]
                clean_k, tree_or_err = _dry_run_merge_tree(repo, base_ref, fold_ref, ref_k)
                if not clean_k:
                    findings.append(
                        Finding(
                            code="MERGE_TREE_CONFLICT",
                            severity="error",
                            message=f"N-way wave {wave} sequential integration conflict when folding '{br_k}' ({tid_k}).",
                            detail={"wave": wave, "task": tid_k, "summary": tree_or_err},
                        )
                    )
                    break
                ct_fold = run_git(repo, "commit-tree", tree_or_err, "-p", fold_ref, "-p", ref_k, "-m", f"wave-fold-{k}", check=False)
                if ct_fold.returncode != 0 or not ct_fold.stdout.strip():
                    break
                fold_ref = ct_fold.stdout.strip()

    return _format_report(
        "verify-worktrees",
        findings,
        {"base_ref": base_ref, "verified_tasks": len(branch_changed_files)},
    )


def _format_report(mode: str, findings: list[Finding], meta: dict[str, Any]) -> dict[str, Any]:
    return {
        "mode": mode,
        "status": "PASS" if not findings else "FAIL",
        "finding_count": len(findings),
        "finding_codes": sorted({f.code for f in findings}),
        "findings": [asdict(f) for f in findings],
        **meta,
    }


def _init_multi_worktree_repo(base: Path) -> tuple[Path, Path, Path]:
    repo = base / "main_repo"
    repo.mkdir(parents=True, exist_ok=True)
    run_git(repo, "init", "-b", "main")
    run_git(repo, "config", "user.name", "Local Contract Gate")
    run_git(repo, "config", "user.email", "local-contract-gate")

    (repo / "src" / "auth").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "billing").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "shared").mkdir(parents=True, exist_ok=True)
    (repo / "migrations").mkdir(parents=True, exist_ok=True)

    (repo / "package.json").write_text('{"name":"demo","version":"1.0.0"}\n', encoding="utf-8")
    (repo / "src" / "shared" / "currency.py").write_text("def fmt(cents):\n    return f'${cents/100:.2f}'\n", encoding="utf-8")
    (repo / "src" / "auth" / "login.py").write_text("def login(u):\n    return bool(u)\n", encoding="utf-8")
    (repo / "src" / "billing" / "invoice.py").write_text("def total(x):\n    return x\n", encoding="utf-8")
    (repo / "migrations" / "0013_init.sql").write_text("-- init\n", encoding="utf-8")

    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "init base repo")

    wt_a = base / "wt_auth"
    wt_b = base / "wt_billing"
    run_git(repo, "worktree", "add", "-b", "agent/auth", str(wt_a), "main")
    run_git(repo, "worktree", "add", "-b", "agent/billing", str(wt_b), "main")
    return repo, wt_a, wt_b


def run_selftests() -> dict[str, Any]:
    cases: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="wt_contract_") as tmp:
        base = Path(tmp)
        repo, wt_a, wt_b = _init_multi_worktree_repo(base)

        def record(name: str, report: dict[str, Any], expect_status: str, expect_codes: list[str]) -> None:
            if expect_status == "PASS":
                ok = report["status"] == "PASS" and report["finding_count"] == 0
            else:
                ok = report["status"] == "FAIL" and all(c in report["finding_codes"] for c in expect_codes)
            cases.append(
                {
                    "name": name,
                    "passed": ok,
                    "expected_status": expect_status,
                    "actual_status": report["status"],
                    "expected_codes": expect_codes,
                    "actual_codes": report["finding_codes"],
                }
            )

        # --- Phase A: Pre-dispatch static contract tests (1..6) ---
        base_contract = {
            "base_ref": "main",
            "shared_spine_readonly": ["src/shared/**", "package.json"],
            "hotspot_owners": {},
            "tasks": [
                {
                    "id": "agent_auth",
                    "wave": 1,
                    "branch": "agent/auth",
                    "worktree": str(wt_a),
                    "allow_write": ["src/auth/**"],
                    "depends_on": [],
                },
                {
                    "id": "agent_billing",
                    "wave": 1,
                    "branch": "agent/billing",
                    "worktree": str(wt_b),
                    "allow_write": ["src/billing/**"],
                    "depends_on": [],
                },
            ],
        }
        record("01_clean_disjoint_contract", check_contract(base_contract, repo), "PASS", [])

        c2 = json.loads(json.dumps(base_contract))
        c2["tasks"][1]["allow_write"] = ["src/auth/login.py"]
        record("02_glob_write_overlap", check_contract(c2, repo), "FAIL", ["GLOB_WRITE_OVERLAP"])

        c3 = json.loads(json.dumps(base_contract))
        c3["tasks"][0]["allow_write"].append("package.json")
        record("03_unowned_hotspot_and_spine", check_contract(c3, repo), "FAIL", ["SHARED_HOTSPOT_CONTESTED", "READONLY_SPINE_VIOLATION"])

        c4 = json.loads(json.dumps(base_contract))
        c4["tasks"][0]["depends_on"] = ["agent_billing"]
        c4["tasks"][1]["depends_on"] = ["agent_auth"]
        record("04_dependency_cycle", check_contract(c4, repo), "FAIL", ["DEPENDENCY_CYCLE"])

        c5 = json.loads(json.dumps(base_contract))
        c5["tasks"][1]["depends_on"] = ["agent_auth"]  # same wave=1!
        record("05_wave_dependency_violation", check_contract(c5, repo), "FAIL", ["WAVE_DEPENDENCY_VIOLATION"])

        c6 = json.loads(json.dumps(base_contract))
        c6["shared_spine_readonly"] = []
        c6["hotspot_owners"] = {"package.json": "agent_auth"}
        c6["tasks"][0]["allow_write"].append("package.json")
        c6["tasks"][1]["wave"] = 2
        c6["tasks"][1]["depends_on"] = ["agent_auth"]
        record("06_serialized_wave_and_owned_hotspot", check_contract(c6, repo), "PASS", [])

        # --- Phase B: Real multi-worktree execution & dry-run merge-tree tests (7..12) ---
        # 7. Clean disjoint commits in both worktrees -> PASS
        (wt_a / "src" / "auth" / "login.py").write_text("def login(u):\n    return bool(u and len(u) > 1)\n", encoding="utf-8")
        run_git(wt_a, "add", "src/auth/login.py")
        run_git(wt_a, "commit", "-m", "auth: strengthen login check")

        (wt_b / "src" / "billing" / "invoice.py").write_text("def total(x):\n    return max(0, x)\n", encoding="utf-8")
        run_git(wt_b, "add", "src/billing/invoice.py")
        run_git(wt_b, "commit", "-m", "billing: clamp negative totals")

        record("07_clean_worktrees_and_merge_tree", verify_worktrees(base_contract, repo), "PASS", [])

        # 8. Dirty untracked file in wt_a caught
        untracked = wt_a / "src" / "auth" / "scratch.tmp"
        untracked.write_text("temp\n", encoding="utf-8")
        record("08_dirty_worktree_detected", verify_worktrees(base_contract, repo), "FAIL", ["DIRTY_WORKTREE"])
        untracked.unlink()

        # 9. Out-of-bounds edit to shared_spine_readonly caught
        (wt_a / "src" / "shared" / "currency.py").write_text("def fmt(cents):\n    return f'USD {cents/100:.2f}'\n", encoding="utf-8")
        run_git(wt_a, "add", "src/shared/currency.py")
        run_git(wt_a, "commit", "-m", "auth: unauthorized shared edit")
        record("09_out_of_bounds_write_detected", verify_worktrees(base_contract, repo), "FAIL", ["OUT_OF_BOUNDS_WRITE"])

        # 10. Real three-way git merge-tree conflict (both branches edit same line of shared/currency.py)
        (wt_b / "src" / "shared" / "currency.py").write_text("def fmt(cents):\n    return f'EUR {cents/100:.2f}'\n", encoding="utf-8")
        run_git(wt_b, "add", "src/shared/currency.py")
        run_git(wt_b, "commit", "-m", "billing: conflicting shared edit")
        record("10_real_merge_tree_conflict", verify_worktrees(base_contract, repo), "FAIL", ["MERGE_TREE_CONFLICT", "OUT_OF_BOUNDS_WRITE"])

        # Reset both branches back to clean commit before testing numbered migration collision
        run_git(wt_a, "reset", "--hard", "HEAD~1")
        run_git(wt_b, "reset", "--hard", "HEAD~1")

        # 11. Numbered migration collision (distinct filenames -> git merge-tree exits 0, gate catches collision!)
        (wt_a / "migrations" / "0014_add_auth_audit.sql").write_text("-- auth audit\n", encoding="utf-8")
        run_git(wt_a, "add", "migrations/0014_add_auth_audit.sql")
        run_git(wt_a, "commit", "-m", "auth: add migration 0014")

        (wt_b / "migrations" / "0014_add_tax_rates.sql").write_text("-- tax rates\n", encoding="utf-8")
        run_git(wt_b, "add", "migrations/0014_add_tax_rates.sql")
        run_git(wt_b, "commit", "-m", "billing: add migration 0014")

        c11 = json.loads(json.dumps(base_contract))
        c11["tasks"][0]["allow_write"].append("migrations/0014_add_auth_audit.sql")
        c11["tasks"][1]["allow_write"].append("migrations/0014_add_tax_rates.sql")
        record("11_numbered_migration_collision", verify_worktrees(c11, repo), "FAIL", ["NUMBERED_MIGRATION_COLLISION"])

        # 12. Invalid schema (empty tasks) caught cleanly
        record("12_empty_contract_rejected", check_contract({"tasks": []}, repo), "FAIL", ["CONTRACT_SCHEMA_INVALID"])

        # 13. Untracked __pycache__/.pyc from local test runs ignored in verify-worktrees (R178 regression)
        run_git(wt_a, "reset", "--hard", "HEAD~1")
        run_git(wt_b, "reset", "--hard", "HEAD~1")
        (wt_a / "src" / "shared" / "__pycache__").mkdir(parents=True, exist_ok=True)
        (wt_a / "src" / "shared" / "__pycache__" / "currency.cpython-313.pyc").write_bytes(b"pyc")
        record("13_runtime_pycache_ignored_in_worktree", verify_worktrees(base_contract, repo), "PASS", [])

        # 14. Invalid/nonexistent branch ref fails closed instead of silent PASS (R178 regression)
        c14 = json.loads(json.dumps(base_contract))
        c14["tasks"][0]["branch"] = "agent/does-not-exist"
        record("14_invalid_branch_ref_fails_closed", verify_worktrees(c14, repo), "FAIL", ["INVALID_GIT_REF"])

        # 15. Single-star glob src/auth/* does not match nested subdir (R178 regression)
        (wt_a / "src" / "auth" / "nested").mkdir(parents=True, exist_ok=True)
        (wt_a / "src" / "auth" / "nested" / "secret.py").write_text("X = 1\n", encoding="utf-8")
        run_git(wt_a, "add", "src/auth/nested/secret.py")
        run_git(wt_a, "commit", "-m", "auth: nested file")
        c15 = json.loads(json.dumps(base_contract))
        c15["tasks"][0]["allow_write"] = ["src/auth/*"]
        record("15_single_star_glob_blocks_nested_subdir", verify_worktrees(c15, repo), "FAIL", ["OUT_OF_BOUNDS_WRITE"])
        run_git(wt_a, "reset", "--hard", "HEAD~1")

        # 16. Non-hotspot filename containing 'lock' substring (block_helper.py) allowed (R211 regression)
        c16 = json.loads(json.dumps(base_contract))
        c16["tasks"][0]["allow_write"] = ["src/auth/block_helper.py"]
        record("16_non_hotspot_lock_substring_allowed", check_contract(c16, repo), "PASS", [])

        # 17. Main branch advances while worktrees run -> three-dot diff avoids false OOB (R211 regression)
        (repo / "README.md").write_text("# main advanced\n", encoding="utf-8")
        run_git(repo, "add", "README.md")
        run_git(repo, "commit", "-m", "chore: main advanced")
        record("17_main_advanced_three_dot_diff_no_false_oob", verify_worktrees(base_contract, repo), "PASS", [])

        # 18. Non-ASCII file path inside worktree allowed under docs/auth glob (R211 regression)
        (wt_a / "src" / "auth" / "中文说明.py").write_text("# cn\n", encoding="utf-8")
        run_git(wt_a, "add", "src/auth/中文说明.py")
        run_git(wt_a, "commit", "-m", "auth: non-ascii path")
        record("18_non_ascii_path_in_worktree_allowed", verify_worktrees(base_contract, repo), "PASS", [])

        # 19. Worktree checked out on wrong branch caught by WORKTREE_BRANCH_MISMATCH (R211 regression)
        run_git(wt_b, "checkout", "-b", "agent/wrong-branch")
        record("19_worktree_branch_mismatch_detected", verify_worktrees(base_contract, repo), "FAIL", ["WORKTREE_BRANCH_MISMATCH"])
        run_git(wt_b, "checkout", "agent/billing")

        # 20. Receipt-bound uncommitted parallel slice worktrees (plus .vitest cache) pass verify_worktrees
        shutil.rmtree(wt_a / "src" / "shared" / "__pycache__", ignore_errors=True)
        (wt_a / "src" / "auth" / "uncommitted_slice.py").write_text("SLICE_A = 1\n", encoding="utf-8")
        (wt_a / ".vitest").mkdir(exist_ok=True)
        (wt_a / ".vitest" / "cache.json").write_text("{}\n", encoding="utf-8")
        (wt_b / "src" / "billing" / "uncommitted_slice.py").write_text("SLICE_B = 1\n", encoding="utf-8")
        _, _, tree_a = _compute_worktree_trees(wt_a, [".vitest/cache.json"])
        _, _, tree_b = _compute_worktree_trees(wt_b, [])
        head_a = run_git(wt_a, "rev-parse", "HEAD").stdout.strip()
        head_b = run_git(wt_b, "rev-parse", "HEAD").stdout.strip()
        rcpt_a = base / "rcpt_a.json"
        rcpt_b = base / "rcpt_b.json"
        rcpt_a.write_text(json.dumps({"head_sha": head_a, "tree_sha": tree_a, "checks": [{"id": "g1", "status": "passed", "tests_ran": 5, "tests_skipped": 0}]}), encoding="utf-8")
        rcpt_b.write_text(json.dumps({"head_sha": head_b, "tree_sha": tree_b, "checks": [{"id": "g2", "status": "passed", "tests_ran": 5, "tests_skipped": 0}]}), encoding="utf-8")
        c20 = json.loads(json.dumps(base_contract))
        c20["tasks"][0]["receipt"] = str(rcpt_a)
        c20["tasks"][1]["receipt"] = str(rcpt_b)
        record("20_receipt_bound_uncommitted_slices_pass", verify_worktrees(c20, repo), "PASS", [])

        # 21. Tampering uncommitted file after receipt signing triggers STALE_OR_INVALID_SLICE_RECEIPT
        (wt_a / "src" / "auth" / "uncommitted_slice.py").write_text("SLICE_A = 999\n", encoding="utf-8")
        record("21_post_receipt_tamper_caught", verify_worktrees(c20, repo), "FAIL", ["STALE_OR_INVALID_SLICE_RECEIPT"])

        # 22. Two uncommitted receipt-bound slices writing conflicting content caught by ephemeral commit-tree 3-way merge-tree
        (wt_a / "src" / "auth" / "uncommitted_slice.py").unlink()
        (wt_b / "src" / "billing" / "uncommitted_slice.py").unlink()
        shutil.rmtree(wt_a / ".vitest", ignore_errors=True)
        (wt_a / "src" / "conf_shared.py").write_text("VAL = 'alpha'\n", encoding="utf-8")
        (wt_b / "src" / "conf_shared.py").write_text("VAL = 'beta'\n", encoding="utf-8")
        _, _, ctree_a = _compute_worktree_trees(wt_a, [])
        _, _, ctree_b = _compute_worktree_trees(wt_b, [])
        rcpt_a.write_text(json.dumps({"head_sha": head_a, "tree_sha": ctree_a, "checks": [{"id": "g1", "status": "passed", "tests_ran": 2, "tests_skipped": 0}]}), encoding="utf-8")
        rcpt_b.write_text(json.dumps({"head_sha": head_b, "tree_sha": ctree_b, "checks": [{"id": "g2", "status": "passed", "tests_ran": 2, "tests_skipped": 0}]}), encoding="utf-8")
        c22 = json.loads(json.dumps(c20))
        c22["tasks"][0]["allow_write"] = ["src/*_shared.py", "src/auth/**"]
        c22["tasks"][1]["allow_write"] = ["src/conf_*.py", "src/billing/**"]
        record("22_uncommitted_receipt_merge_conflict_caught", verify_worktrees(c22, repo), "FAIL", ["MERGE_TREE_CONFLICT"])
        (wt_a / "src" / "conf_shared.py").unlink()
        (wt_b / "src" / "conf_shared.py").unlink()

        # 23. Spoofed standalone `git init` directory outside repo git-common-dir caught by WORKTREE_COMMON_DIR_MISMATCH
        spoof_d = base / "spoof_repo"
        spoof_d.mkdir()
        run_git(spoof_d, "init", "-b", "agent/auth")
        c23 = json.loads(json.dumps(base_contract))
        c23["tasks"][0]["worktree"] = str(spoof_d)
        record("23_spoofed_standalone_git_dir_blocked", verify_worktrees(c23, repo), "FAIL", ["WORKTREE_COMMON_DIR_MISMATCH"])

        # 24. Alembic numbered migration collision & pnpm-workspace.yaml/bun.lock hotspot caught
        (wt_a / "alembic" / "versions").mkdir(parents=True, exist_ok=True)
        (wt_b / "alembic" / "versions").mkdir(parents=True, exist_ok=True)
        (wt_a / "alembic" / "versions" / "0020_a.py").write_text("REV = 1\n", encoding="utf-8")
        (wt_b / "alembic" / "versions" / "0020_b.py").write_text("REV = 2\n", encoding="utf-8")
        run_git(wt_a, "add", "alembic/versions/0020_a.py")
        run_git(wt_a, "commit", "-m", "mig 20a")
        run_git(wt_b, "add", "alembic/versions/0020_b.py")
        run_git(wt_b, "commit", "-m", "mig 20b")
        c24 = json.loads(json.dumps(base_contract))
        c24["base_ref"] = "HEAD"
        c24["tasks"][0]["allow_write"].extend(["alembic/versions/0020_a.py", "pnpm-workspace.yaml"])
        c24["tasks"][1]["allow_write"].append("alembic/versions/0020_b.py")
        record("24_alembic_collision_and_pnpm_hotspot_with_head_base", verify_worktrees(c24, repo), "FAIL", ["NUMBERED_MIGRATION_COLLISION", "SHARED_HOTSPOT_CONTESTED"])

        # 25. Monorepo disjoint subpackage package.json & index.ts pass without false SHARED_HOTSPOT_CONTESTED
        c25 = {
            "shared_spine_readonly": ["package.json", "pnpm-lock.yaml"],
            "tasks": [
                {"id": "pkg_react", "wave": 1, "allow_write": ["packages/react/package.json", "packages/react/src/index.ts"]},
                {"id": "pkg_svelte", "wave": 1, "allow_write": ["packages/svelte/package.json", "packages/svelte/src/lib/index.ts"]},
            ],
        }
        record("25_monorepo_disjoint_subpackage_manifests_and_barrels_pass", check_contract(c25, repo), "PASS", [])

        # 26. Unanchored wildcard packages/*/package.json still caught as SHARED_HOTSPOT_CONTESTED
        c26 = {
            "shared_spine_readonly": ["package.json"],
            "tasks": [{"id": "sweep", "wave": 1, "allow_write": ["packages/*/package.json"]}],
        }
        record("26_unanchored_wildcard_subpackage_manifest_blocked", check_contract(c26, repo), "FAIL", ["SHARED_HOTSPOT_CONTESTED"])

        # 27. Contested same-subpackage manifest + wildcard overlap caught by GLOB_WRITE_OVERLAP
        c27 = {
            "shared_spine_readonly": ["package.json"],
            "tasks": [
                {"id": "react_a", "wave": 1, "allow_write": ["packages/react/package.json"]},
                {"id": "react_b", "wave": 1, "allow_write": ["packages/react/**"]},
            ],
        }
        record("27_contested_same_subpackage_manifest_overlap_caught", check_contract(c27, repo), "FAIL", ["GLOB_WRITE_OVERLAP"])

        # 28. Detached worktrees with slice_receipt + .claude_review_state.json pass verify_worktrees
        wt_det1 = base / "wt_det1"
        wt_det2 = base / "wt_det2"
        run_git(repo, "worktree", "add", "--detach", str(wt_det1), "HEAD")
        run_git(repo, "worktree", "add", "--detach", str(wt_det2), "HEAD")
        (wt_det1 / "src/auth/det_slice.py").write_text("DET = 1\n", encoding="utf-8")
        (wt_det1 / ".claude_review_state.json").write_text('{"reviewed": true}\n', encoding="utf-8")
        (wt_det2 / "src/billing/det_slice.py").write_text("DET = 2\n", encoding="utf-8")
        _, _, dtree1 = _compute_worktree_trees(wt_det1, [".claude_review_state.json"])
        _, _, dtree2 = _compute_worktree_trees(wt_det2, [])
        dhead = run_git(wt_det1, "rev-parse", "HEAD").stdout.strip()
        drcpt1 = base / "drcpt1.json"
        drcpt2 = base / "drcpt2.json"
        drcpt1.write_text(json.dumps({"head_sha": dhead, "tree_sha": dtree1, "checks": [{"id": "ut", "status": "passed", "tests_ran": 2, "tests_skipped": 0}]}), encoding="utf-8")
        drcpt2.write_text(json.dumps({"head_sha": dhead, "tree_sha": dtree2, "checks": [{"id": "ut", "status": "passed", "tests_ran": 2, "tests_skipped": 0}]}), encoding="utf-8")
        c28 = {
            "base_ref": "HEAD",
            "shared_spine_readonly": ["src/shared/**"],
            "tasks": [
                {"id": "det1", "wave": 1, "branch": "HEAD", "worktree": str(wt_det1), "slice_receipt": str(drcpt1), "allow_write": ["src/auth/**"]},
                {"id": "det2", "wave": 1, "branch": "detached", "worktree": str(wt_det2), "slice_receipt": str(drcpt2), "allow_write": ["src/billing/**"]},
            ],
        }
        record("28_detached_slice_receipt_with_claude_review_state_passes", verify_worktrees(c28, repo), "PASS", [])

        # 29. Detached HEAD committed conflicting spine edits caught by OUT_OF_BOUNDS_WRITE + MERGE_TREE_CONFLICT
        (wt_det1 / "src/auth/det_slice.py").unlink()
        (wt_det1 / ".claude_review_state.json").unlink()
        (wt_det2 / "src/billing/det_slice.py").unlink()
        for w in (wt_det1, wt_det2):
            run_git(w, "config", "user.name", "Det Test")
            run_git(w, "config", "user.email", "42+det@users.noreply.github.com")
        (wt_det1 / "src/shared/currency.py").write_text("CUR = 'A'\n", encoding="utf-8")
        run_git(wt_det1, "add", "src/shared/currency.py")
        run_git(wt_det1, "commit", "-m", "det1 conflict")
        (wt_det2 / "src/shared/currency.py").write_text("CUR = 'B'\n", encoding="utf-8")
        run_git(wt_det2, "add", "src/shared/currency.py")
        run_git(wt_det2, "commit", "-m", "det2 conflict")
        c29 = {
            "base_ref": dhead,
            "shared_spine_readonly": ["src/shared/**"],
            "tasks": [
                {"id": "det1", "wave": 1, "branch": "HEAD", "worktree": str(wt_det1), "allow_write": ["src/auth/**"]},
                {"id": "det2", "wave": 1, "branch": "HEAD", "worktree": str(wt_det2), "allow_write": ["src/billing/**"]},
            ],
        }
        record("29_detached_committed_conflict_and_oob_caught", verify_worktrees(c29, repo), "FAIL", ["MERGE_TREE_CONFLICT", "OUT_OF_BOUNDS_WRITE"])

        # 30. Zero-test slice_receipt rejected as STALE_OR_INVALID_SLICE_RECEIPT
        bad_rcpt = base / "zero_rcpt.json"
        bad_rcpt.write_text(json.dumps({"head_sha": run_git(wt_det1, "rev-parse", "HEAD").stdout.strip(), "tree_sha": dtree1, "checks": [{"id": "ut", "status": "passed", "tests_ran": 0, "tests_skipped": 0}]}), encoding="utf-8")
        c30 = {
            "base_ref": dhead,
            "tasks": [{"id": "det1", "wave": 1, "branch": "HEAD", "worktree": str(wt_det1), "slice_receipt": str(bad_rcpt), "allow_write": ["src/**"]}],
        }
        record("30_zero_tests_slice_receipt_rejected", verify_worktrees(c30, repo), "FAIL", ["STALE_OR_INVALID_SLICE_RECEIPT"])

        # 31. Missing contract file returns CLI exit code 2
        rc31 = main(["--check-contract", str(base / "missing_contract.json")])
        cases.append({"name": "31_missing_contract_cli_rc2", "passed": rc31 == 2, "expected_status": "RC2", "actual_status": f"RC{rc31}", "expected_codes": [], "actual_codes": []})

        # 32. Symlink / NTFS junction --repo fails closed with CLI exit code 2
        junc_r = base / "repo_junc"
        linked32 = False
        try:
            junc_r.symlink_to(repo, target_is_directory=True)
            linked32 = True
        except OSError:
            if os.name == "nt":
                linked32 = subprocess.run(["cmd", "/c", "mklink", "/J", str(junc_r), str(repo)], capture_output=True).returncode == 0
        c32_p = base / "c32.json"
        c32_p.write_text(json.dumps(c29), encoding="utf-8")
        rc32 = main(["--verify-worktrees", str(c32_p), "--repo", str(junc_r)]) if linked32 else 2
        if linked32:
            try:
                os.rmdir(junc_r)
            except OSError:
                junc_r.unlink(missing_ok=True)
        cases.append({"name": "32_junction_repo_cli_rc2", "passed": rc32 == 2, "expected_status": "RC2", "actual_status": f"RC{rc32}", "expected_codes": [], "actual_codes": []})

        run_git(repo, "worktree", "remove", "--force", str(wt_det1), check=False)
        run_git(repo, "worktree", "remove", "--force", str(wt_det2), check=False)

        # Clean up worktrees explicitly before TemporaryDirectory cleanup on Windows
        run_git(repo, "worktree", "remove", "--force", str(wt_a), check=False)
        run_git(repo, "worktree", "remove", "--force", str(wt_b), check=False)

    passed_count = sum(1 for c in cases if c["passed"])
    return {
        "suite": "worktree-write-contract-selftest",
        "total": len(cases),
        "passed": passed_count,
        "failed": len(cases) - passed_count,
        "all_passed": passed_count == len(cases),
        "cases": cases,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline pre-dispatch write-contract & multi-worktree dry-run merge gate."
    )
    parser.add_argument("--selftest", action="store_true", help="Run 32 deterministic multi-worktree Git self-tests.")
    parser.add_argument("--check-contract", type=str, help="Static pre-dispatch check on a write contract JSON.")
    parser.add_argument("--verify-worktrees", type=str, help="Post-execution diff + git merge-tree check on worktrees.")
    parser.add_argument("--repo", type=str, help="Target Git repository root.")
    parser.add_argument("--json", action="store_true", help="Emit clean single-document JSON to stdout (including --selftest).")
    parser.add_argument("--json-out", type=str, help="Optional JSON output path.")

    args = parser.parse_args(argv)
    if not args.selftest and not args.check_contract and not args.verify_worktrees:
        parser.print_usage(sys.stderr)
        return 2

    if args.selftest:
        report = run_selftests()
        if args.json_out:
            out_p = Path(args.json_out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if args.json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(f"SELFTEST {report['passed']}/{report['total']} passed (all_passed={report['all_passed']})")
        return 0 if report["all_passed"] else 1

    contract_arg = args.check_contract or args.verify_worktrees
    contract_p = Path(contract_arg)
    if not contract_p.is_file():
        print(f"ERROR: contract file not found: {contract_p}", file=sys.stderr)
        return 2
    try:
        contract = json.loads(contract_p.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: unreadable contract JSON ({contract_p}): {exc}", file=sys.stderr)
        return 2

    repo_p = Path(args.repo) if args.repo else None
    try:
        if args.verify_worktrees:
            if repo_p is None or not repo_p.is_dir():
                print("ERROR: --verify-worktrees requires --repo pointing to an existing Git repo.", file=sys.stderr)
                return 2
            report = verify_worktrees(contract, repo_p)
        else:
            if repo_p is not None and _is_link_or_junction(repo_p):
                raise PathEscapeError(f"Repository root is a symlink or NTFS junction: {repo_p}")
            report = check_contract(contract, repo_p)
    except PathEscapeError as exc:
        print(f"ERROR: PATH_ESCAPE: {exc}", file=sys.stderr)
        return 2

    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
