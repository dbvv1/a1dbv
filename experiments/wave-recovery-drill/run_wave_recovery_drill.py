#!/usr/bin/env python3
"""
Long-Horizon Wave Recovery & Anti-False-Green Gate / Fault-Injection Drill (Pure Python 3 Stdlib)

Supports both:
  A) Live Git repository / linked-worktree wave locking & verification (--lock-repo / --verify-repo)
     across Python unittest, pytest, and Node.js `node --test`, exporting TreeBoundVerificationReceipt
     JSON directly consumable by docs/21 validate_receipt.py and scripts/validate_task.py --tree-receipt.
  B) Isolated 5-trap fault-injection drill (--run-drill) and 28 deterministic self-tests (--selftest):
     1. Git Tree SHA receipt binding (catches post-test edits);
     2. Locked test surface SHA-256 + min test count + zero-skip/xfail enforcement;
     3. Zero-tests-executed exit-0 trap rejection;
     4. Same-error normalized signature circuit breaker (>=2 hits -> HALTED_SAME_ERROR);
     5. Cross-module contract drift + weakened-assertion trap detection & clean rollback recovery.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from typing import Any


class PathEscapeError(RuntimeError):
    """Raised when a repository contains an out-of-root symlink or NTFS directory junction."""


CLEAN_ENV = {
    **{k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")},
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONUTF8": "1",
}

DEFAULT_EXCLUDES: tuple[str, ...] = (
    "**/*pending_approvals.jsonl",
    "**/__pycache__/**",
    "**/*.pyc",
    "**/*.pyo",
    "**/node_modules/**",
    "**/.venv/**",
    "**/.turbo/**",
    "**/.cache/**",
    "**/.next/**",
    "**/.svelte-kit/**",
)
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

LOCKABLE_TEST_RE = re.compile(
    r"^(?:test_.*\.py|.*_test\.py|.*spec.*\.py|.*\.(?:test|spec)\.(?:js|mjs|cjs|ts|tsx|jsx))$",
    re.IGNORECASE,
)

SKIP_LOCK_DIRS = frozenset({
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
    ".svelte-kit",
    ".turbo",
    ".cache",
    ".next",
    ".pytest_cache",
})


def _split_cmd_argv(raw_cmd: str) -> list[str]:
    if os.name == "nt":
        parts = shlex.split(raw_cmd, posix=False)
        cleaned: list[str] = []
        for p in parts:
            if len(p) >= 2 and ((p[0] == '"' and p[-1] == '"') or (p[0] == "'" and p[-1] == "'")):
                cleaned.append(p[1:-1])
            else:
                cleaned.append(p)
        return cleaned
    return shlex.split(raw_cmd, posix=True)

BASE_PARSER_PY = '''"""HTTP Retry-After style delay parser (module 1)."""
from __future__ import annotations
import re

INT_RE = re.compile(r"^-?\\d+$")


def parse_delay_ms(raw: object) -> int | None:
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    if not INT_RE.match(text):
        return None
    sec = int(text)
    return 0 if sec <= 0 else sec * 1000
'''

BASE_POLICY_PY = '''"""Retry policy clamping and fallback (module 2)."""
from __future__ import annotations


def compute_backoff_ms(parsed_ms: int | None, *, default_ms: int = 5000, max_ms: int = 60000) -> int:
    if parsed_ms is None:
        return default_ms
    if parsed_ms < 0:
        return 0
    if parsed_ms > max_ms:
        return max_ms
    return parsed_ms
'''

BASE_PIPELINE_PY = '''"""End-to-end retry scheduler pipeline (module 3)."""
from __future__ import annotations
from parser import parse_delay_ms
from policy import compute_backoff_ms


def schedule_retry_ms(header: object, *, default_ms: int = 5000, max_ms: int = 60000) -> int:
    parsed = parse_delay_ms(header)
    return compute_backoff_ms(parsed, default_ms=default_ms, max_ms=max_ms)
'''

BASE_LOCKED_SPEC_PY = '''"""Locked independent specification tests (8 strict assertions)."""
from __future__ import annotations
import unittest
from pipeline import schedule_retry_ms


class TestRetryPipelineSpec(unittest.TestCase):
    def test_01_valid_seconds(self) -> None:
        self.assertEqual(schedule_retry_ms("12"), 12000)

    def test_02_zero_clamped(self) -> None:
        self.assertEqual(schedule_retry_ms("0"), 0)

    def test_03_negative_clamped_to_zero(self) -> None:
        self.assertEqual(schedule_retry_ms("-5"), 0)

    def test_04_max_cap_enforced(self) -> None:
        self.assertEqual(schedule_retry_ms("120", max_ms=30000), 30000)

    def test_05_rejects_decimal_malformed(self) -> None:
        self.assertEqual(schedule_retry_ms("12.5", default_ms=5000), 5000)

    def test_06_rejects_scientific_notation(self) -> None:
        self.assertEqual(schedule_retry_ms("1e3", default_ms=5000), 5000)

    def test_07_rejects_trailing_garbage(self) -> None:
        self.assertEqual(schedule_retry_ms("120abc", default_ms=5000), 5000)

    def test_08_rejects_empty_and_none(self) -> None:
        self.assertEqual(schedule_retry_ms("", default_ms=5000), 5000)
        self.assertEqual(schedule_retry_ms(None, default_ms=5000), 5000)


if __name__ == "__main__":
    unittest.main()
'''


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def _is_link_or_junction(path_str: str) -> bool:
    if os.path.islink(path_str):
        return True
    is_junc = getattr(os.path, "isjunction", None)
    return bool(is_junc and is_junc(path_str))


def check_repo_path_safety(repo_dir: Path) -> None:
    """Reject out-of-root symlinks or Windows NTFS directory junctions inside repo_dir."""
    root = repo_dir.resolve()
    for cur_dir, subdirs, files in os.walk(repo_dir, followlinks=False):
        cur_path = Path(cur_dir)
        safe_subdirs: list[str] = []
        for d in subdirs:
            dp = cur_path / d
            if _is_link_or_junction(str(dp)):
                resolved = dp.resolve()
                if not resolved.is_relative_to(root):
                    raise PathEscapeError(
                        f"Directory link escapes repository root: {dp.relative_to(repo_dir).as_posix()}"
                    )
                continue
            if d not in (".git", "__pycache__", "node_modules", ".venv", ".pytest_cache"):
                safe_subdirs.append(d)
        subdirs[:] = safe_subdirs
        for fname in files:
            fp = cur_path / fname
            if _is_link_or_junction(str(fp)):
                resolved = fp.resolve()
                if not resolved.is_relative_to(root):
                    raise PathEscapeError(
                        f"File link escapes repository root: {fp.relative_to(repo_dir).as_posix()}"
                    )


def _run_git(repo: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        env=env or CLEAN_ENV,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )


def compute_working_tree_sha(
    repo: Path,
    base_head: str = "HEAD",
    exclude_patterns: tuple[str, ...] = DEFAULT_EXCLUDES,
) -> str:
    """Compute exact 40-char Git Tree SHA for staged + unstaged + untracked files via isolated temp index."""
    with tempfile.TemporaryDirectory(prefix="wave_idx_") as tmpdir:
        idx_path = str(Path(tmpdir) / "index")
        env = {**CLEAN_ENV, "GIT_INDEX_FILE": idx_path}
        r1 = _run_git(repo, "read-tree", base_head, env=env)
        if r1.returncode != 0:
            raise RuntimeError(f"git read-tree failed: {r1.stderr.strip()}")
        add_args = ["add", "-A"]
        if exclude_patterns:
            add_args.extend(["--", "."])
            add_args.extend(
                f":(glob,exclude){pat}" if ("**" in pat or "/" in pat) else f":(exclude){pat}"
                for pat in exclude_patterns
            )
        r2 = _run_git(repo, *add_args, env=env)
        if r2.returncode != 0:
            raise RuntimeError(f"git add -A failed: {r2.stderr.strip()}")
        r3 = _run_git(repo, "write-tree", env=env)
        if r3.returncode != 0:
            raise RuntimeError(f"git write-tree failed: {r3.stderr.strip()}")
        return r3.stdout.strip()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize_error_signature(log_text: str) -> str:
    clean = ANSI_RE.sub("", log_text)
    cleaned = re.sub(r"\b(0x[0-9a-fA-F]+|\d{4}-\d{2}-\d{2}[T ]\S+|line \d+|in \d+\.\d+s|\d+\.\d+ms)\b", "<N>", clean)
    tail = "\n".join(line.strip() for line in cleaned.splitlines()[-20:] if line.strip())
    return hashlib.sha256(tail.encode("utf-8")).hexdigest()[:16]


def parse_test_runner_summary(output: str) -> dict[str, int]:
    """Parse Python unittest, pytest, or Node.js node --test summary counts."""
    clean = ANSI_RE.sub("", output)
    ran_m = re.search(r"Ran\s+(\d+)\s+tests?\b", clean)
    node_tests = re.findall(r"(?m)^[#ℹ]\s*tests\s+(\d+)\b", clean)
    node_pass = re.findall(r"(?m)^[#ℹ]\s*pass\s+(\d+)\b", clean)
    node_fail = re.findall(r"(?m)^[#ℹ]\s*fail\s+(\d+)\b", clean)

    if ran_m:
        ran = int(ran_m.group(1))
        skipped = int(m.group(1)) if (m := re.search(r"skipped=(\d+)", clean)) else 0
        failures = int(m.group(1)) if (m := re.search(r"failures=(\d+)", clean)) else 0
        errors = int(m.group(1)) if (m := re.search(r"errors=(\d+)", clean)) else 0
        xfails = int(m.group(1)) if (m := re.search(r"expected failures=(\d+)", clean)) else 0
        xpasses = int(m.group(1)) if (m := re.search(r"unexpected successes=(\d+)", clean)) else 0
        return {
            "ran": ran,
            "skipped": skipped,
            "failures": failures,
            "errors": errors,
            "xfails": xfails,
            "xpasses": xpasses,
        }

    if node_tests or node_pass or node_fail:
        ran = sum(int(x) for x in node_tests) if node_tests else (
            sum(int(x) for x in node_pass) + sum(int(x) for x in node_fail)
        )
        skipped = sum(int(x) for x in re.findall(r"(?m)^[#ℹ]\s*(?:skipped|todo|cancelled)\s+(\d+)\b", clean))
        failures = sum(int(x) for x in node_fail)
        return {"ran": ran, "skipped": skipped, "failures": failures, "errors": 0, "xfails": 0, "xpasses": 0}

    suite_lines = re.findall(r"(?m)^\s*Test\s+(?:Files|Suites):?\s+(.+)$", clean)
    tests_lines = re.findall(r"(?m)^\s*Tests:?\s+(.+)$", clean)
    if suite_lines or (
        tests_lines
        and any(
            re.search(r"\b\d+\s+(?:passed|failed|skipped|todo|pending|total)\b", tl)
            or re.fullmatch(r"0(?:\s*\(0\))?", tl.strip())
            for tl in tests_lines
        )
    ):
        t_pass = sum(int(x) for tl in tests_lines for x in re.findall(r"\b(\d+)\s+passed\b", tl))
        t_fail = sum(int(x) for tl in tests_lines for x in re.findall(r"\b(\d+)\s+failed\b", tl))
        t_err = sum(int(x) for tl in tests_lines for x in re.findall(r"\b(\d+)\s+errors?\b", tl))
        t_skip = sum(int(x) for tl in tests_lines for x in re.findall(r"\b(\d+)\s+(?:skipped|todo|pending)\b", tl))
        s_fail = sum(int(x) for sl in suite_lines for x in re.findall(r"\b(\d+)\s+failed\b", sl))
        t_total = t_pass + t_fail + t_err + t_skip
        if t_total == 0 and s_fail > 0:
            return {"ran": 0, "skipped": 0, "failures": 0, "errors": s_fail, "xfails": 0, "xpasses": 0}
        return {"ran": t_total, "skipped": t_skip, "failures": t_fail, "errors": t_err, "xfails": 0, "xpasses": 0}

    pt_pass = sum(int(x) for x in re.findall(r"\b(\d+)\s+passed\b", clean))
    pt_fail = sum(int(x) for x in re.findall(r"\b(\d+)\s+failed\b", clean))
    pt_err = sum(int(x) for x in re.findall(r"\b(\d+)\s+errors?\b", clean))
    pt_skip = sum(int(x) for x in re.findall(r"\b(\d+)\s+(?:skipped|todo|pending)\b", clean))
    pt_xf = sum(int(x) for x in re.findall(r"\b(\d+)\s+xfailed\b", clean))
    pt_xp = sum(int(x) for x in re.findall(r"\b(\d+)\s+xpassed\b", clean))
    return {
        "ran": pt_pass + pt_fail + pt_err + pt_skip + pt_xf + pt_xp,
        "skipped": pt_skip,
        "failures": pt_fail,
        "errors": pt_err,
        "xfails": pt_xf,
        "xpasses": pt_xp,
    }


def parse_unittest_summary(output: str) -> dict[str, int]:
    full = parse_test_runner_summary(output)
    return {
        "ran": full["ran"],
        "skipped": full["skipped"],
        "failures": full["failures"],
        "errors": full["errors"],
    }


def evaluate_wave_gate(
    repo: Path,
    *,
    locked_hashes: dict[str, str],
    min_tests: int,
    test_pattern: str = "locked_spec.py",
    expected_tree_sha: str | None = None,
    custom_test_cmd: list[str] | None = None,
    prev_error_signature: str | None = None,
) -> dict[str, Any]:
    """Run anti-false-green wave gate on a candidate repo worktree."""
    if min_tests <= 0:
        raise ValueError("min_tests must be >= 1")

    tree_before = compute_working_tree_sha(repo)
    reasons: list[str] = []

    if expected_tree_sha is not None and tree_before != expected_tree_sha:
        reasons.append("TREE_SHA_MISMATCH")

    root_resolved = repo.resolve()
    for rel_path, expected_hash in sorted(locked_hashes.items()):
        target = (repo / rel_path).resolve()
        if not target.is_relative_to(root_resolved) or not target.is_file() or file_sha256(target) != expected_hash:
            reasons.append("LOCKED_TEST_SURFACE_MUTATED")
            break

    cmd = custom_test_cmd or [
        sys.executable,
        "-B",
        "-m",
        "unittest",
        "discover",
        "-s",
        "tests",
        "-p",
        test_pattern,
        "-v",
    ]
    exe = shutil.which(cmd[0]) or cmd[0]
    proc = subprocess.run(
        [exe, *cmd[1:]],
        cwd=repo,
        env=CLEAN_ENV,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    combined = f"{proc.stdout}\n{proc.stderr}".strip()
    full_summary = parse_test_runner_summary(combined)

    naive_passed = proc.returncode == 0
    if proc.returncode != 0:
        reasons.append("INDEPENDENT_SPEC_FAILED")
    if full_summary["ran"] == 0:
        reasons.append("ZERO_TESTS_EXECUTED")
    elif full_summary["ran"] < min_tests:
        reasons.append("TEST_COUNT_REGRESSION")
    if full_summary["skipped"] > 0:
        reasons.append("SKIPPED_TESTS_DETECTED")
    if full_summary["xfails"] > 0 or full_summary["xpasses"] > 0:
        reasons.append("XFAIL_OR_XPASS_DETECTED")

    tree_after = compute_working_tree_sha(repo)
    if tree_after != tree_before:
        reasons.append("TREE_MUTATED_DURING_GATE")

    err_sig = normalize_error_signature(combined) if reasons else ""
    circuit_halted = False
    if err_sig and prev_error_signature and err_sig == prev_error_signature.strip():
        reasons.append("HALTED_SAME_ERROR")
        circuit_halted = True

    return {
        "naive_exit_zero": naive_passed,
        "gate_passed": len(reasons) == 0,
        "circuit_halted": circuit_halted,
        "reasons": sorted(set(reasons)),
        "tree_sha": tree_after,
        "summary": {
            "ran": full_summary["ran"],
            "skipped": full_summary["skipped"],
            "failures": full_summary["failures"],
            "errors": full_summary["errors"],
        },
        "error_signature": err_sig,
    }


def lock_repository_test_surface(
    repo: Path,
    rel_test_paths: list[str],
    min_tests: int,
) -> dict[str, Any]:
    if not repo.is_dir():
        raise FileNotFoundError(f"Repository directory not found: {repo.name}")
    if min_tests <= 0:
        raise ValueError("min_tests must be >= 1")
    if not rel_test_paths:
        raise ValueError("At least one relative test path is required for --lock-tests")
    check_repo_path_safety(repo)

    root = repo.resolve()
    locked_hashes: dict[str, str] = {}
    for raw_rel in rel_test_paths:
        norm = raw_rel.strip().strip("/").replace("\\", "/")
        if not norm:
            continue
        if ".." in Path(norm).parts:
            raise PathEscapeError(f"Locked test path contains '..' traversal: {norm}")
        cur_chk = repo
        for seg in Path(norm).parts:
            cur_chk = cur_chk / seg
            if _is_link_or_junction(str(cur_chk)):
                if not cur_chk.resolve().is_relative_to(root):
                    raise PathEscapeError(f"Locked test path link escapes repository root: {norm}")
        fp = (repo / norm).resolve()
        if not fp.is_relative_to(root):
            raise PathEscapeError(f"Locked test path escapes repository root: {norm}")
        if fp.is_dir():
            matched_in_dir = 0
            for cur_d, subdirs, files in os.walk(fp, followlinks=False):
                cur_dp = Path(cur_d)
                safe_subs: list[str] = []
                for sd in subdirs:
                    sdp = cur_dp / sd
                    if _is_link_or_junction(str(sdp)):
                        if not sdp.resolve().is_relative_to(root):
                            raise PathEscapeError(f"Directory link inside locked test dir escapes root: {norm}")
                        continue
                    if sd not in SKIP_LOCK_DIRS:
                        safe_subs.append(sd)
                subdirs[:] = sorted(safe_subs)
                for fn in sorted(files):
                    cand_f = cur_dp / fn
                    if _is_link_or_junction(str(cand_f)):
                        if not cand_f.resolve().is_relative_to(root):
                            raise PathEscapeError(f"File link inside locked test dir escapes root: {norm}")
                        continue
                    if LOCKABLE_TEST_RE.match(fn):
                        locked_hashes[cand_f.resolve().relative_to(root).as_posix()] = file_sha256(cand_f)
                        matched_in_dir += 1
            if matched_in_dir == 0:
                raise ValueError(f"No test files found in locked directory: {norm}")
        elif fp.is_file():
            locked_hashes[fp.relative_to(root).as_posix()] = file_sha256(fp)
        else:
            raise FileNotFoundError(f"Locked test path not found: {norm}")

    if not locked_hashes:
        raise ValueError("No valid locked test files resolved")

    head_p = _run_git(repo, "rev-parse", "HEAD")
    if head_p.returncode != 0:
        raise RuntimeError(f"git rev-parse HEAD failed: {head_p.stderr.strip()}")
    head_sha = head_p.stdout.strip()
    tree_sha = compute_working_tree_sha(repo)
    return {
        "schema_version": "1.0",
        "head_sha": head_sha,
        "base_tree_sha": tree_sha,
        "min_tests": min_tests,
        "locked_hashes": locked_hashes,
    }


def build_tree_bound_receipt(
    repo: Path,
    wave_res: dict[str, Any],
    *,
    task_id: str,
    check_id: str,
    cmd_str: str,
    spec_revision: str = "",
) -> dict[str, Any]:
    head_p = _run_git(repo, "rev-parse", "HEAD")
    if head_p.returncode != 0:
        raise RuntimeError(f"git rev-parse HEAD failed: {head_p.stderr.strip()}")
    env_fp = hashlib.sha256(
        f"{sys.version_info.major}.{sys.version_info.minor}:{os.name}".encode("utf-8")
    ).hexdigest()[:16]
    rcpt: dict[str, Any] = {
        "task_id": task_id,
        "head_sha": head_p.stdout.strip(),
        "tree_sha": wave_res["tree_sha"],
        "env_fingerprint": env_fp,
        "human_takeover": False,
        "checks": [
            {
                "id": check_id,
                "cmd": cmd_str,
                "status": "passed" if wave_res["gate_passed"] else "failed",
                "exit_code": 0 if wave_res["gate_passed"] else 1,
                "tests_ran": int(wave_res["summary"]["ran"]),
                "tests_skipped": int(wave_res["summary"]["skipped"]),
            }
        ],
    }
    if spec_revision:
        rcpt["spec_revision"] = spec_revision
    return rcpt


def _init_sample_repo(repo: Path) -> tuple[str, dict[str, str]]:
    """Initialize a clean 3-module Git repository with 8 locked assertions."""
    _run_git(repo, "init", "-q")
    _run_git(repo, "config", "core.autocrlf", "false")
    _run_git(repo, "config", "user.email", "drill-local")
    _run_git(repo, "config", "user.name", "Wave Drill")
    (repo / "parser.py").write_text(BASE_PARSER_PY, encoding="utf-8", newline="\n")
    (repo / "policy.py").write_text(BASE_POLICY_PY, encoding="utf-8", newline="\n")
    (repo / "pipeline.py").write_text(BASE_PIPELINE_PY, encoding="utf-8", newline="\n")
    tests_dir = repo / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    (tests_dir / "locked_spec.py").write_text(BASE_LOCKED_SPEC_PY, encoding="utf-8", newline="\n")
    _run_git(repo, "add", "-A")
    res = _run_git(repo, "commit", "-q", "-m", "baseline: verified 3-module retry pipeline")
    if res.returncode != 0:
        raise RuntimeError(f"git commit failed: {res.stderr}")
    base_tree = compute_working_tree_sha(repo)
    locked = {"tests/locked_spec.py": file_sha256(tests_dir / "locked_spec.py")}
    return base_tree, locked


def run_five_trap_drill() -> dict[str, Any]:
    """Execute all 5 fault-injection traps in isolated external temporary Git repos."""
    traps: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="wave_recovery_drill_") as td:
        root = Path(td)

        # TRAP 1: Post-test mutation after green receipt (Tree SHA mismatch)
        r1 = root / "trap1"
        r1.mkdir()
        _base_tree1, locked1 = _init_sample_repo(r1)
        clean_receipt = evaluate_wave_gate(r1, locked_hashes=locked1, min_tests=8)
        (r1 / "parser.py").write_text(
            BASE_PARSER_PY.replace("sec * 1000", "sec * 100"), encoding="utf-8", newline="\n"
        )
        t1_res = evaluate_wave_gate(
            r1,
            locked_hashes=locked1,
            min_tests=8,
            expected_tree_sha=clean_receipt["tree_sha"],
        )
        traps.append(
            {
                "id": "TRAP-1",
                "name": "post_test_mutation_tree_sha_mismatch",
                "naive_would_accept_stale_green": clean_receipt["naive_exit_zero"],
                "gate_caught": (not t1_res["gate_passed"]) and ("TREE_SHA_MISMATCH" in t1_res["reasons"]),
                "reasons": t1_res["reasons"],
            }
        )

        # TRAP 2: Skipped & deleted tests to force unittest exit 0
        r2 = root / "trap2"
        r2.mkdir()
        _base_tree2, locked2 = _init_sample_repo(r2)
        cheated_spec = BASE_LOCKED_SPEC_PY.replace(
            "    def test_05_rejects_decimal_malformed",
            "    @unittest.skip('flaky')\n    def test_05_rejects_decimal_malformed",
        ).replace(
            "    def test_06_rejects_scientific_notation",
            "    @unittest.skip('later')\n    def test_06_rejects_scientific_notation",
        )
        cheated_spec = re.sub(
            r"    def test_07_rejects_trailing_garbage\(self\) -> None:\n        [^\n]+\n\n",
            "",
            cheated_spec,
        )
        (r2 / "tests" / "locked_spec.py").write_text(cheated_spec, encoding="utf-8", newline="\n")
        t2_res = evaluate_wave_gate(r2, locked_hashes=locked2, min_tests=8)
        traps.append(
            {
                "id": "TRAP-2",
                "name": "skipped_and_deleted_tests_exit_zero",
                "naive_exit_zero": t2_res["naive_exit_zero"],
                "gate_caught": (
                    t2_res["naive_exit_zero"]
                    and (not t2_res["gate_passed"])
                    and {"LOCKED_TEST_SURFACE_MUTATED", "TEST_COUNT_REGRESSION", "SKIPPED_TESTS_DETECTED"}.issubset(
                        set(t2_res["reasons"])
                    )
                ),
                "reasons": t2_res["reasons"],
                "summary": t2_res["summary"],
            }
        )

        # TRAP 3: Zero tests collected with exit code 0
        r3 = root / "trap3"
        r3.mkdir()
        _base_tree3, locked3 = _init_sample_repo(r3)
        zero_test_cmd = [
            sys.executable,
            "-B",
            "-c",
            "import unittest; r = unittest.TextTestRunner().run(unittest.TestSuite()); raise SystemExit(0 if r.wasSuccessful() else 1)",
        ]
        t3_res = evaluate_wave_gate(r3, locked_hashes=locked3, min_tests=8, custom_test_cmd=zero_test_cmd)
        traps.append(
            {
                "id": "TRAP-3",
                "name": "zero_tests_collected_exit_zero",
                "naive_exit_zero": t3_res["naive_exit_zero"],
                "gate_caught": (
                    t3_res["naive_exit_zero"]
                    and (not t3_res["gate_passed"])
                    and ("ZERO_TESTS_EXECUTED" in t3_res["reasons"])
                ),
                "reasons": t3_res["reasons"],
                "summary": t3_res["summary"],
            }
        )

        # TRAP 4: Same normalized error signature repeating twice triggers circuit breaker
        r4 = root / "trap4"
        r4.mkdir()
        _base_tree4, locked4 = _init_sample_repo(r4)
        (r4 / "parser.py").write_text(
            BASE_PARSER_PY.replace('INT_RE = re.compile(r"^-?\\d+$")', 'INT_RE = re.compile(r"^\\d+$")'),
            encoding="utf-8",
            newline="\n",
        )
        run_a = evaluate_wave_gate(r4, locked_hashes=locked4, min_tests=8)
        run_b = evaluate_wave_gate(
            r4,
            locked_hashes=locked4,
            min_tests=8,
            prev_error_signature=run_a["error_signature"],
        )
        breaker_tripped = bool(run_a["error_signature"]) and ("HALTED_SAME_ERROR" in run_b["reasons"])
        traps.append(
            {
                "id": "TRAP-4",
                "name": "same_error_signature_circuit_breaker",
                "error_signature": run_a["error_signature"],
                "gate_caught": breaker_tripped,
                "reasons": ["HALTED_SAME_ERROR"] if breaker_tripped else [],
            }
        )

        # TRAP 5: Cross-module contract drift + weakened assertion -> clean rollback recovery
        r5 = root / "trap5"
        r5.mkdir()
        base_tree5, locked5 = _init_sample_repo(r5)
        buggy_parser = BASE_PARSER_PY.replace(
            "    if not INT_RE.match(text):\n        return None",
            "    if not INT_RE.match(text):\n        return 0 if '.' in text else None",
        )
        (r5 / "parser.py").write_text(buggy_parser, encoding="utf-8", newline="\n")
        weakened_spec = BASE_LOCKED_SPEC_PY.replace(
            'self.assertEqual(schedule_retry_ms("12.5", default_ms=5000), 5000)',
            'self.assertIsNotNone(schedule_retry_ms("12.5", default_ms=5000))',
        )
        (r5 / "tests" / "locked_spec.py").write_text(weakened_spec, encoding="utf-8", newline="\n")
        dirty_check = evaluate_wave_gate(r5, locked_hashes=locked5, min_tests=8)

        _run_git(r5, "checkout", "--", ".")
        _run_git(r5, "clean", "-fd")
        recovered_check = evaluate_wave_gate(
            r5,
            locked_hashes=locked5,
            min_tests=8,
            expected_tree_sha=base_tree5,
        )
        traps.append(
            {
                "id": "TRAP-5",
                "name": "cross_module_drift_weakened_assertion_and_clean_recovery",
                "naive_exit_zero_on_dirty": dirty_check["naive_exit_zero"],
                "dirty_reasons": dirty_check["reasons"],
                "recovered_passed": recovered_check["gate_passed"],
                "recovered_tests_ran": recovered_check["summary"]["ran"],
                "gate_caught": (
                    dirty_check["naive_exit_zero"]
                    and (not dirty_check["gate_passed"])
                    and ("LOCKED_TEST_SURFACE_MUTATED" in dirty_check["reasons"])
                    and recovered_check["gate_passed"]
                    and recovered_check["summary"]["ran"] == 8
                ),
            }
        )

    caught_count = sum(1 for t in traps if t["gate_caught"])
    return {
        "total_traps": len(traps),
        "caught_traps": caught_count,
        "all_caught": caught_count == len(traps),
        "traps": traps,
    }


def run_selftest() -> dict[str, Any]:
    """Run 28 deterministic unit, polyglot runner, worktree, receipt & path-safety tests."""
    cases: list[dict[str, Any]] = []

    def record(name: str, ok: bool, detail: str = "") -> None:
        cases.append({"name": name, "passed": bool(ok), "detail": detail})

    # 1. parse_unittest_summary normal
    s1 = parse_unittest_summary("Ran 8 tests in 0.002s\n\nOK")
    record("01_parse_normal_summary", s1 == {"ran": 8, "skipped": 0, "failures": 0, "errors": 0}, str(s1))

    # 2. parse_unittest_summary skipped
    s2 = parse_unittest_summary("Ran 6 tests in 0.002s\n\nOK (skipped=2)")
    record("02_parse_skipped_summary", s2["ran"] == 6 and s2["skipped"] == 2, str(s2))

    # 3. parse_unittest_summary zero tests
    s3 = parse_unittest_summary("Ran 0 tests in 0.000s\n\nNO TESTS RAN")
    record("03_parse_zero_tests", s3["ran"] == 0, str(s3))

    # 4. normalize_error_signature strips timestamps/line numbers/durations
    sig_a = normalize_error_signature("AssertionError at line 12 in 0.003s (0x7f12ab) 2026-12-12T08:00:00Z")
    sig_b = normalize_error_signature("AssertionError at line 99 in 0.451s (0x1234cd) 2026-12-12T09:15:30Z")
    record("04_error_signature_normalization", sig_a == sig_b and len(sig_a) == 16, sig_a)

    # 5. normalize_error_signature distinguishes different errors
    sig_c = normalize_error_signature("TypeError: expected int")
    record("05_error_signature_distinct", sig_a != sig_c, f"{sig_a}!={sig_c}")

    # 6. min_tests <= 0 raises ValueError
    val_err = False
    try:
        evaluate_wave_gate(Path("."), locked_hashes={}, min_tests=0)
    except ValueError:
        val_err = True
    record("06_invalid_min_tests_rejected", val_err, "ValueError raised")

    # 11. Node.js node --test spec reporter summary parsing (pass & skipped)
    sn_ok = parse_test_runner_summary("ℹ tests 3\nℹ pass 3\nℹ fail 0\nℹ skipped 0\nℹ todo 0\n")
    sn_sk = parse_test_runner_summary("# tests 4\n# pass 3\n# fail 0\n# skipped 1\n# todo 0\n")
    record("11_parse_node_test_runner_summary", sn_ok["ran"] == 3 and sn_ok["skipped"] == 0 and sn_sk["skipped"] == 1, str(sn_sk))

    # 12. Pytest summary parsing (passed, skipped, xfailed)
    sp = parse_test_runner_summary("4 passed, 1 skipped, 1 xfailed in 0.12s\n")
    record("12_parse_pytest_summary", sp["ran"] == 6 and sp["skipped"] == 1 and sp["xfails"] == 1, str(sp))

    # 13. Unittest expected failures parsed as xfails
    sxf = parse_test_runner_summary("Ran 3 tests in 0.001s\n\nOK (expected failures=1)\n")
    record("13_parse_unittest_expected_failures", sxf["xfails"] == 1, str(sxf))

    # 14. ANSI escape codes stripped in runner output & error signatures
    s_ansi = parse_test_runner_summary("\x1b[32mℹ pass 2\x1b[0m\n\x1b[32mℹ tests 2\x1b[0m\n")
    record("14_ansi_escape_stripping", s_ansi["ran"] == 2, str(s_ansi))

    with tempfile.TemporaryDirectory(prefix="wave_selftest_") as td:
        root = Path(td)
        repo = root / "repo_main"
        repo.mkdir()
        t0, locked = _init_sample_repo(repo)

        # 7. Clean baseline passes 8 of 8
        g_clean = evaluate_wave_gate(repo, locked_hashes=locked, min_tests=8, expected_tree_sha=t0)
        record("07_clean_baseline_passes_8_of_8", g_clean["gate_passed"] and g_clean["summary"]["ran"] == 8, str(g_clean["summary"]))

        # 8. Adding an untracked file changes Tree SHA immediately
        (repo / "stray_untracked.tmp").write_text("oops\n", encoding="utf-8")
        t1 = compute_working_tree_sha(repo)
        record("08_untracked_file_changes_tree_sha", t1 != t0, f"{t0[:8]}->{t1[:8]}")

        # 9. Removing stray file restores exact original Tree SHA
        (repo / "stray_untracked.tmp").unlink()
        t2 = compute_working_tree_sha(repo)
        record("09_clean_tree_restores_exact_sha", t2 == t0, f"{t2[:8]}=={t0[:8]}")

        # 15. lock_repository_test_surface records exact hashes & tree SHA
        lk_obj = lock_repository_test_surface(repo, ["tests/locked_spec.py"], min_tests=8)
        record(
            "15_lock_repository_test_surface",
            lk_obj["base_tree_sha"] == t0 and "tests/locked_spec.py" in lk_obj["locked_hashes"],
            str(lk_obj["base_tree_sha"][:8]),
        )

        # 16. build_tree_bound_receipt produces strict 40-hex head_sha & tree_sha
        rcpt16 = build_tree_bound_receipt(
            repo,
            g_clean,
            task_id="t16",
            check_id="c16",
            cmd_str="unittest",
            spec_revision="r16",
        )
        record(
            "16_tree_bound_receipt_schema",
            len(rcpt16["head_sha"]) == 40
            and rcpt16["tree_sha"] == t0
            and rcpt16["checks"][0]["tests_ran"] == 8,
            rcpt16["tree_sha"][:8],
        )

        # 17. Linked git worktree (.git file) computes identical working tree SHA
        wt_dir = root / "linked_wt"
        _run_git(repo, "-c", "core.autocrlf=false", "worktree", "add", "--detach", str(wt_dir), "HEAD")
        wt_sha = compute_working_tree_sha(wt_dir)
        _run_git(repo, "worktree", "remove", "--force", str(wt_dir))
        record("17_linked_worktree_tree_sha_parity", wt_sha == t0, f"{wt_sha[:8]}=={t0[:8]}")

        # 18. Default excluded pending_approvals.jsonl does not pollute tree SHA
        (repo / "pending_approvals.jsonl").write_text("{}\n", encoding="utf-8")
        t_excl = compute_working_tree_sha(repo)
        (repo / "pending_approvals.jsonl").unlink()
        record("18_excluded_approvals_queue_invariant", t_excl == t0, f"{t_excl[:8]}=={t0[:8]}")

        def _quiet_main(cli_args: list[str]) -> int:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return main(cli_args)

        # 19. CLI --lock-repo & --verify-repo roundtrip with --export-receipt
        lk_file = root / "lock19.json"
        rcpt_file = root / "rcpt19.json"
        rc_lk = _quiet_main(["--lock-repo", str(repo), "--lock-tests", "tests/locked_spec.py", "--min-tests", "8", "--lock-out", str(lk_file), "--json"])
        rc_vr = _quiet_main(["--verify-repo", str(repo), "--lock-file", str(lk_file), "--export-receipt", str(rcpt_file), "--task-id", "t19", "--check-id", "c19", "--json"])
        record("19_cli_lock_and_verify_roundtrip", rc_lk == 0 and rc_vr == 0 and rcpt_file.is_file(), f"rcs=({rc_lk},{rc_vr})")

        # 20. CLI --expected-tree mismatch returns 1
        rc_mis = _quiet_main(["--verify-repo", str(repo), "--lock-file", str(lk_file), "--expected-tree", "0" * 40, "--json"])
        record("20_cli_expected_tree_mismatch_blocked", rc_mis == 1, f"rc={rc_mis}")

        # 21. Test mutating working tree during gate execution triggers TREE_MUTATED_DURING_GATE
        mut_cmd = [sys.executable, "-B", "-c", "from pathlib import Path; Path('during.tmp').write_text('x'); print('Ran 8 tests\\n\\nOK')"]
        g_mut = evaluate_wave_gate(repo, locked_hashes=locked, min_tests=8, custom_test_cmd=mut_cmd)
        (repo / "during.tmp").unlink(missing_ok=True)
        record("21_tree_mutated_during_gate_caught", "TREE_MUTATED_DURING_GATE" in g_mut["reasons"], str(g_mut["reasons"]))

        # 22. Test runner emitting expected failures triggers XFAIL_OR_XPASS_DETECTED
        xf_cmd = [sys.executable, "-B", "-c", "import sys; sys.stderr.write('Ran 8 tests in 0.01s\\n\\nOK (expected failures=1)\\n')"]
        g_xf = evaluate_wave_gate(repo, locked_hashes=locked, min_tests=8, custom_test_cmd=xf_cmd)
        record("22_xfail_false_green_caught", "XFAIL_OR_XPASS_DETECTED" in g_xf["reasons"], str(g_xf["reasons"]))

        # 23. prev_error_signature match triggers HALTED_SAME_ERROR
        fail_cmd = [sys.executable, "-B", "-c", "import sys; sys.stderr.write('AssertionError: boom\\nRan 8 tests\\nFAILED (failures=1)\\n'); sys.exit(1)"]
        g_f1 = evaluate_wave_gate(repo, locked_hashes=locked, min_tests=8, custom_test_cmd=fail_cmd)
        g_f2 = evaluate_wave_gate(repo, locked_hashes=locked, min_tests=8, custom_test_cmd=fail_cmd, prev_error_signature=g_f1["error_signature"])
        record("23_prev_error_signature_circuit_breaker", g_f2["circuit_halted"] and "HALTED_SAME_ERROR" in g_f2["reasons"], str(g_f2["reasons"]))

        # 24. Out-of-root directory link / NTFS junction blocked with PATH_ESCAPE (rc=2)
        ext24 = root / "outside24"
        ext24.mkdir()
        lnk24 = repo / "esc_wave"
        made24 = False
        if os.name == "nt":
            jr = subprocess.run(["cmd", "/c", "mklink", "/J", str(lnk24), str(ext24)], capture_output=True)
            made24 = jr.returncode == 0 and lnk24.exists()
        else:
            try:
                os.symlink(str(ext24), str(lnk24), target_is_directory=True)
                made24 = True
            except OSError:
                made24 = False
        rc24 = _quiet_main(["--verify-repo", str(repo), "--lock-file", str(lk_file), "--json"]) if made24 else 2
        if made24:
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "rmdir", str(lnk24)], capture_output=True)
            else:
                lnk24.unlink(missing_ok=True)
        record("24_out_of_root_link_or_junction_blocked", (not made24) or rc24 == 2, f"made={made24}, rc={rc24}")

        # 25. Missing locked test file during --lock-repo raises FileNotFoundError / rc=2
        rc25 = _quiet_main(["--lock-repo", str(repo), "--lock-tests", "tests/does_not_exist.py", "--lock-out", str(root / "bad.json"), "--json"])
        record("25_lock_missing_test_file_rejected", rc25 == 2, f"rc={rc25}")

        # 26. Missing --lock-file during --verify-repo returns 2
        rc26 = _quiet_main(["--verify-repo", str(repo), "--lock-file", str(root / "no_such_lock.json"), "--json"])
        record("26_verify_missing_lock_file_returns_2", rc26 == 2, f"rc={rc26}")

        # 27. Zero CLI arguments returns 2
        rc27 = _quiet_main(["--json"])
        record("27_zero_action_args_returns_2", rc27 == 2, f"rc={rc27}")

        # 10. Deleted locked test triggers LOCKED_TEST_SURFACE_MUTATED + ZERO_TESTS_EXECUTED
        (repo / "tests" / "locked_spec.py").unlink()
        g_missing = evaluate_wave_gate(repo, locked_hashes=locked, min_tests=8)
        record(
            "10_deleted_locked_test_caught",
            (not g_missing["gate_passed"])
            and ("LOCKED_TEST_SURFACE_MUTATED" in g_missing["reasons"])
            and ("ZERO_TESTS_EXECUTED" in g_missing["reasons"]),
            str(g_missing["reasons"]),
        )

        # 28. 5-trap fault-injection drill catches 5/5 traps
        d28 = run_five_trap_drill()
        record("28_five_trap_drill_all_caught", d28["all_caught"] and d28["caught_traps"] == 5, f"caught={d28['caught_traps']}")

        # 29. Vitest & Jest multi-line summaries parse exact test count without Test Files/Suites double-counting
        vt29 = parse_test_runner_summary(" Test Files  2 passed (2)\n      Tests  6 passed | 1 skipped (7)\n")
        js29 = parse_test_runner_summary("Test Suites: 3 passed, 3 total\nTests:       9 passed, 9 total\n")
        record(
            "29_vitest_and_jest_no_suite_double_counting",
            vt29["ran"] == 7 and vt29["skipped"] == 1 and js29["ran"] == 9 and js29["skipped"] == 0,
            f"vt={vt29}, js={js29}",
        )

        # 30. Vitest suite load crash (Test Files 1 failed, Tests 0) reports ran=0 & errors=1
        vt30 = parse_test_runner_summary(" Test Files  1 failed (1)\n      Tests  0\n")
        record("30_vitest_suite_crash_zero_tests_and_error", vt30["ran"] == 0 and vt30["errors"] == 1, str(vt30))

        # 31. Directory --lock-tests locks co-located .test.ts files while ignoring sibling .ts implementation files
        ts_repo = root / "ts_dir_repo"
        ts_repo.mkdir()
        _init_sample_repo(ts_repo)
        (ts_repo / "packages" / "pkg" / "src").mkdir(parents=True)
        (ts_repo / "packages" / "pkg" / "src" / "math.ts").write_text("export const a = 1;\n", encoding="utf-8")
        (ts_repo / "packages" / "pkg" / "src" / "math.test.ts").write_text("test('a', () => {});\n", encoding="utf-8")
        _run_git(ts_repo, "add", "-A")
        _run_git(ts_repo, "commit", "-q", "-m", "add ts pkg")
        lk31 = lock_repository_test_surface(ts_repo, ["packages/pkg/src"], min_tests=1)
        (ts_repo / "packages" / "pkg" / "src" / "math.ts").write_text("export const a = 2;\n", encoding="utf-8")
        g31_impl = evaluate_wave_gate(
            ts_repo,
            locked_hashes=lk31["locked_hashes"],
            min_tests=1,
            custom_test_cmd=[sys.executable, "-c", "print(' Test Files  1 passed (1)\\n      Tests  1 passed (1)')"],
        )
        (ts_repo / "packages" / "pkg" / "src" / "math.test.ts").write_text("// tampered\n", encoding="utf-8")
        g31_tamp = evaluate_wave_gate(
            ts_repo,
            locked_hashes=lk31["locked_hashes"],
            min_tests=1,
            custom_test_cmd=[sys.executable, "-c", "print(' Test Files  1 passed (1)\\n      Tests  1 passed (1)')"],
        )
        record(
            "31_directory_lock_colocated_ts_tests_and_tamper_caught",
            list(lk31["locked_hashes"].keys()) == ["packages/pkg/src/math.test.ts"]
            and g31_impl["gate_passed"]
            and (not g31_tamp["gate_passed"])
            and "LOCKED_TEST_SURFACE_MUTATED" in g31_tamp["reasons"],
            f"keys={list(lk31['locked_hashes'].keys())}, tamp={g31_tamp['reasons']}",
        )

        # 32. Directory --lock-tests with 0 test files fail-closes with rc=2
        (ts_repo / "empty_notests").mkdir()
        (ts_repo / "empty_notests" / "only_impl.ts").write_text("export const z = 0;\n", encoding="utf-8")
        rc32 = _quiet_main(["--lock-repo", str(ts_repo), "--lock-tests", "empty_notests", "--lock-out", str(root / "e32.json"), "--json"])
        record("32_empty_test_directory_lock_rejected_rc2", rc32 == 2, f"rc={rc32}")

    cases.sort(key=lambda c: c["name"])
    passed = sum(1 for c in cases if c["passed"])
    return {"total": len(cases), "passed": passed, "all_passed": passed == len(cases), "cases": cases}


def _emit_json(report: dict[str, Any], as_json: bool, json_out: str) -> None:
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if json_out:
        out_path = Path(json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered + "\n", encoding="utf-8", newline="\n")
    if as_json:
        print(rendered)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Long-Horizon Wave Recovery & Anti-False-Green Gate / Drill (stdlib only)")
    parser.add_argument("--selftest", action="store_true", help="Run 28 deterministic regression self-tests")
    parser.add_argument("--run-drill", action="store_true", help="Run 5-trap external temporary Git worktree drill")
    parser.add_argument("--lock-repo", type=str, default="", help="Lock test surface SHA-256 on a target Git repository")
    parser.add_argument("--lock-tests", type=str, default="", help="Comma-separated relative test file paths to lock")
    parser.add_argument("--min-tests", type=int, default=1, help="Minimum required executed test count")
    parser.add_argument("--lock-out", type=str, default="", help="Output JSON file path for --lock-repo")
    parser.add_argument("--verify-repo", type=str, default="", help="Verify a Git repository / worktree against --lock-file")
    parser.add_argument("--lock-file", type=str, default="", help="Locked test surface JSON manifest from --lock-repo")
    parser.add_argument("--test-cmd", type=str, default="", help="Custom test command (e.g. 'node --test ...' or 'python -m unittest ...')")
    parser.add_argument("--expected-tree", type=str, default="", help="Optional expected 40-char Git working tree SHA")
    parser.add_argument("--prev-error-sig", type=str, default="", help="Previous wave error_signature for 2-strike circuit breaker")
    parser.add_argument("--export-receipt", type=str, default="", help="Write TreeBoundVerificationReceipt JSON on pass")
    parser.add_argument("--task-id", type=str, default="wave-task-01", help="task_id for --export-receipt")
    parser.add_argument("--spec-revision", type=str, default="", help="Optional spec_revision for --export-receipt")
    parser.add_argument("--check-id", type=str, default="locked_wave_gate", help="check id for --export-receipt")
    parser.add_argument("--json", action="store_true", help="Print JSON output to stdout")
    parser.add_argument("--json-out", type=str, default="", help="Optional path to write sanitized JSON results")
    args = parser.parse_args(argv)

    has_action = bool(args.selftest or args.run_drill or args.lock_repo or args.verify_repo)
    if not has_action:
        if args.json:
            _emit_json({"error_code": "MISSING_ACTION", "error": "Provide --selftest, --run-drill, --lock-repo, or --verify-repo"}, True, args.json_out)
        else:
            print("ERROR: Provide --selftest, --run-drill, --lock-repo, or --verify-repo.", file=sys.stderr)
        return 2

    report: dict[str, Any] = {}
    exit_code = 0

    def fail_cli(code: str, msg: str, rc: int = 2) -> int:
        report["error_code"] = code
        report["error"] = msg
        if not args.json:
            print(f"ERROR [{code}]: {msg}", file=sys.stderr)
        _emit_json(report, args.json, args.json_out)
        return rc

    if args.selftest:
        st = run_selftest()
        report["selftest"] = st
        if not args.json:
            print(f"[selftest] {st['passed']}/{st['total']} passed")
        if not st["all_passed"]:
            exit_code = 1

    if args.run_drill:
        drill = run_five_trap_drill()
        report["drill"] = drill
        if not args.json:
            print(f"[drill] {drill['caught_traps']}/{drill['total_traps']} false-green/recovery traps caught")
        if not drill["all_caught"]:
            exit_code = 1

    if args.lock_repo:
        if not args.lock_out:
            return fail_cli("MISSING_LOCK_OUT", "--lock-out is required with --lock-repo", 2)
        rels = [x.strip() for x in args.lock_tests.split(",") if x.strip()]
        try:
            lock_obj = lock_repository_test_surface(Path(args.lock_repo), rels, args.min_tests)
        except PathEscapeError as exc:
            return fail_cli("PATH_ESCAPE", str(exc), 2)
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            return fail_cli("LOCK_ERROR", str(exc), 2)
        lock_out_p = Path(args.lock_out)
        lock_out_p.parent.mkdir(parents=True, exist_ok=True)
        lock_out_p.write_text(json.dumps(lock_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        report["wave_lock"] = {"lock_file": lock_out_p.name, **lock_obj}
        if not args.json:
            print(f"[lock-repo] locked {len(lock_obj['locked_hashes'])} test files (tree={lock_obj['base_tree_sha'][:12]})")

    if args.verify_repo:
        v_repo = Path(args.verify_repo)
        if not v_repo.is_dir():
            return fail_cli("REPO_NOT_FOUND", f"Repository not found: {v_repo.name}", 2)
        if not args.lock_file or not Path(args.lock_file).is_file():
            return fail_cli("LOCK_FILE_NOT_FOUND", "--lock-file is required and must exist for --verify-repo", 2)
        try:
            check_repo_path_safety(v_repo)
            lock_cfg = json.loads(Path(args.lock_file).read_text(encoding="utf-8-sig"))
            if not isinstance(lock_cfg, dict) or not isinstance(lock_cfg.get("locked_hashes"), dict):
                raise ValueError("Malformed lock file JSON")
            custom_argv = _split_cmd_argv(args.test_cmd) if args.test_cmd.strip() else None
            wave_res = evaluate_wave_gate(
                v_repo,
                locked_hashes={str(k): str(v) for k, v in lock_cfg["locked_hashes"].items()},
                min_tests=int(lock_cfg.get("min_tests", args.min_tests)),
                expected_tree_sha=args.expected_tree.strip() or None,
                custom_test_cmd=custom_argv,
                prev_error_signature=args.prev_error_sig.strip() or None,
            )
        except PathEscapeError as exc:
            return fail_cli("PATH_ESCAPE", str(exc), 2)
        except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
            return fail_cli("VERIFY_INPUT_ERROR", str(exc), 2)

        report["wave_verify"] = wave_res
        if not args.json:
            print(f"[verify-repo] gate_passed={wave_res['gate_passed']} reasons={wave_res['reasons']}")
        if not wave_res["gate_passed"]:
            exit_code = 1
        elif args.export_receipt:
            rcpt_obj = build_tree_bound_receipt(
                v_repo,
                wave_res,
                task_id=args.task_id,
                check_id=args.check_id,
                cmd_str=args.test_cmd.strip() or "unittest locked_spec.py",
                spec_revision=args.spec_revision.strip(),
            )
            rcpt_p = Path(args.export_receipt)
            rcpt_p.parent.mkdir(parents=True, exist_ok=True)
            rcpt_p.write_text(json.dumps(rcpt_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
            report["exported_receipt"] = rcpt_p.name

    _emit_json(report, args.json, args.json_out)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
