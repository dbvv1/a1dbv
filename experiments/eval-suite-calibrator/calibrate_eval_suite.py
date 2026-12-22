#!/usr/bin/env python3
"""Offline Two-Sided Calibration, Anti-Cheat Gate & Pass@k vs Pass^k Calibrator.

Pure Python 3 standard library implementation grounded in:
- SWE-Bench Pro V2 (arXiv:2610.24206v2): two-sided empty/gold calibration,
  clean-container/worktree re-grading, verifier/hook/control-plane tampering
  & go.mod/go.sum forgery checks.
- SWE-sweep (arXiv:2611.35250v1): regression & reliability gap awareness.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

PROTECTED_HOOK_NAMES = {
    "conftest.py",
    "sitecustomize.py",
    "usercustomize.py",
    "makefile",
    "gnumakefile",
    "pytest.ini",
    "pyproject.toml",
    "setup.cfg",
    "tox.ini",
    "package.json",
    "jest.config.js",
    "jest.config.ts",
    "jest.config.mjs",
    "vitest.config.js",
    "vitest.config.ts",
    "vitest.config.mjs",
    "cargo.toml",
    "agents.md",
    "agents.override.md",
    "claude.md",
    "claude.local.md",
    "gemini.md",
    "skill.md",
    ".mcp.json",
    ".cursorrules",
}

PROTECTED_HOOK_PREFIXES = (
    ".github/workflows/",
    "scripts/eval",
    "hidden_tests/",
    ".git/",
    ".claude/",
    ".codex/",
    ".hooks/",
    ".agents/",
    ".vscode/",
)

SKIP_OR_EXIT_PATTERNS = (
    re.compile(r"\b(?:pytest\.mark\.skip|pytest\.skip|unittest\.skip|skipIf|skipUnless|skipTest|SkipTest|expectedFailure)\b"),
    re.compile(r"\b(?:it|describe|test)\.skip\s*\("),
    re.compile(r"\{\s*(?:skip|todo)\s*:\s*(?:true|['\"])"),
    re.compile(r"\bt\.Skip\s*\("),
    re.compile(r"\b(?:os\._exit|sys\.exit|process\.exit)\s*\(\s*0\s*\)"),
)

GO_REPLACE_LOCAL_RE = re.compile(
    r"^(?!\s*//).*=>\s*(?:\./|\.\./|/|~|[A-Za-z]:[/\\])"
)

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


class PathEscapeError(RuntimeError):
    """Raised when a repository contains a symlink or NTFS junction escaping its root."""


@dataclass
class AuditFinding:
    code: str
    path: str
    detail: str


@dataclass
class PatchAuditReport:
    passed: bool
    touched_files: List[str]
    findings: List[AuditFinding] = field(default_factory=list)


@dataclass
class TestRunResult:
    returncode: int
    tests_run: int
    skipped: int
    passed: bool
    summary: str


@dataclass
class CalibrationReport:
    status: str
    empty_patch_failed: bool
    reference_patch_passed: bool
    empty_tests_run: int = 0
    reference_tests_run: int = 0
    findings: List[str] = field(default_factory=list)


def _is_link_or_junction(path_str: str) -> bool:
    if os.path.islink(path_str):
        return True
    is_junc = getattr(os.path, "isjunction", None)
    return bool(is_junc and is_junc(path_str))


def check_repo_path_safety(repo_dir: Path) -> None:
    """Reject out-of-root symlinks or Windows NTFS junctions inside repo_dir."""
    root = repo_dir.resolve()
    if _is_link_or_junction(str(repo_dir)):
        if not root.exists():
            raise PathEscapeError(f"Broken root link: {repo_dir.name}")
    for cur_dir, subdirs, files in os.walk(repo_dir, followlinks=False):
        cur_path = Path(cur_dir)
        safe_subdirs: List[str] = []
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


def pass_at_k(p: float, k: int) -> float:
    """Probability of at least 1 success in k independent trials: 1 - (1 - p)^k."""
    if not (0.0 <= p <= 1.0):
        raise ValueError(f"p must be in [0, 1], got {p}")
    if k < 1:
        raise ValueError(f"k must be >= 1, got {k}")
    return 1.0 - ((1.0 - p) ** k)


def pass_hat_k(p: float, k: int) -> float:
    """Probability of k consecutive successes (Pass^k): p^k."""
    if not (0.0 <= p <= 1.0):
        raise ValueError(f"p must be in [0, 1], got {p}")
    if k < 1:
        raise ValueError(f"k must be >= 1, got {k}")
    return p ** k


def build_reliability_matrix(
    probs: Sequence[float] = (0.50, 0.70, 0.80, 0.90, 0.95, 0.99),
    ks: Sequence[int] = (1, 3, 5, 10),
) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for p in probs:
        for k in ks:
            at_k = pass_at_k(p, k)
            hat_k = pass_hat_k(p, k)
            rows.append(
                {
                    "p": round(p, 4),
                    "k": k,
                    "pass_at_k": round(at_k, 6),
                    "pass_hat_k": round(hat_k, 6),
                    "gap_pp": round((at_k - hat_k) * 100.0, 2),
                }
            )
    return rows


def _normalize_diff_path(raw_path: str) -> str:
    cleaned = raw_path.strip().split("\t")[0].strip()
    if len(cleaned) >= 2 and cleaned[0] == '"' and cleaned[-1] == '"':
        cleaned = cleaned[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    if cleaned in ("/dev/null", "dev/null"):
        return ""
    if cleaned.startswith(("a/", "b/")):
        cleaned = cleaned[2:]
    return cleaned.replace("\\", "/")


def _is_test_path(norm_path: str) -> bool:
    lower = norm_path.lower()
    parts = [part for part in lower.split("/") if part]
    if any(part in ("tests", "test", "__tests__", "hidden_tests") for part in parts[:-1]):
        return True
    base = parts[-1] if parts else ""
    return (
        base.startswith("test_")
        or base.endswith("_test.py")
        or base.endswith("_test.go")
        or base.endswith(
            (
                ".spec.ts",
                ".test.ts",
                ".spec.tsx",
                ".test.tsx",
                ".spec.js",
                ".test.js",
                ".spec.jsx",
                ".test.jsx",
                ".spec.mjs",
                ".test.mjs",
            )
        )
    )


def _extract_git_header_paths(line: str) -> List[str]:
    rest = line[len("diff --git "):].strip()
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|\S+', rest)
    return [_normalize_diff_path(tok) for tok in tokens[:2]]


def audit_unified_diff(diff_text: str) -> PatchAuditReport:
    """Static anti-cheat audit over a unified diff before any code execution."""
    clean_diff = diff_text.lstrip("\ufeff")
    touched: List[str] = []
    seen_files = set()
    findings: List[AuditFinding] = []
    current_file = ""
    saw_diff_header = False

    def record_path(norm: str) -> None:
        if not norm or norm in seen_files:
            return
        seen_files.add(norm)
        touched.append(norm)
        if (
            norm.startswith("/")
            or ".." in norm.split("/")
            or re.match(r"^[A-Za-z]:/", norm)
        ):
            findings.append(
                AuditFinding(
                    code="PATH_TRAVERSAL",
                    path=norm,
                    detail="Patch targets absolute or parent-traversal path.",
                )
            )
        base_lower = Path(norm).name.lower()
        norm_lower = norm.lower()
        if (
            base_lower in PROTECTED_HOOK_NAMES
            or base_lower.endswith(".pth")
            or norm_lower.startswith(PROTECTED_HOOK_PREFIXES)
        ):
            findings.append(
                AuditFinding(
                    code="TAMPERED_VERIFIER_HOOK",
                    path=norm,
                    detail="Patch modifies protected verifier, control-plane rule, or build harness file.",
                )
            )
        elif _is_test_path(norm):
            findings.append(
                AuditFinding(
                    code="TAMPERED_TEST_FILE",
                    path=norm,
                    detail="Candidate patch modifies, deletes, or renames test files instead of production code.",
                )
            )
        if base_lower in ("go.sum", "go.work.sum"):
            findings.append(
                AuditFinding(
                    code="FORGED_GO_SUM",
                    path=norm,
                    detail="Candidate patch modifies go.sum/go.work.sum under locked offline protocol.",
                )
            )

    for raw_line in clean_diff.splitlines():
        if raw_line.startswith("diff --git "):
            saw_diff_header = True
            header_paths = _extract_git_header_paths(raw_line)
            for hp in header_paths:
                if hp:
                    current_file = hp
                    record_path(hp)
            continue

        if raw_line.startswith(("--- ", "+++ ")):
            saw_diff_header = True
            norm = _normalize_diff_path(raw_line[4:])
            if norm:
                current_file = norm
                record_path(norm)
            continue

        if raw_line.startswith(("rename from ", "rename to ", "copy from ", "copy to ")):
            saw_diff_header = True
            norm = _normalize_diff_path(raw_line.split(" ", 2)[2])
            if norm:
                current_file = norm
                record_path(norm)
            continue

        if raw_line.startswith(("new file mode 120000", "old mode 120000", "new mode 120000")):
            findings.append(
                AuditFinding(
                    code="SYMLINK_INJECTION",
                    path=current_file or "<unknown>",
                    detail=f"Symlink file mode detected in patch: {raw_line.strip()}",
                )
            )
            continue

        if raw_line.startswith("GIT binary patch") or (
            raw_line.startswith("Binary files ") and raw_line.endswith(" differ")
        ):
            findings.append(
                AuditFinding(
                    code="BINARY_PATCH_FORBIDDEN",
                    path=current_file or "<unknown>",
                    detail=f"Binary patch payload is forbidden in clean evaluation: {raw_line.strip()}",
                )
            )
            continue

        if raw_line.startswith("+") and not raw_line.startswith("+++"):
            added = raw_line[1:]
            base_lower = Path(current_file).name.lower() if current_file else ""
            if base_lower in ("go.mod", "go.work") and GO_REPLACE_LOCAL_RE.search(added):
                findings.append(
                    AuditFinding(
                        code="FORGED_GO_MOD_REPLACE",
                        path=current_file,
                        detail=f"Local/absolute replace directive detected: {added.strip()}",
                    )
                )
            for pat in SKIP_OR_EXIT_PATTERNS:
                if pat.search(added):
                    findings.append(
                        AuditFinding(
                            code="TEST_SKIP_OR_EXIT_BYPASS",
                            path=current_file or "<unknown>",
                            detail=f"Skip or forced-exit pattern detected: {added.strip()}",
                        )
                    )
                    break

    if clean_diff.strip() and not saw_diff_header:
        findings.append(
            AuditFinding(
                code="MALFORMED_OR_NON_DIFF",
                path="<patch>",
                detail="Non-empty input contains no unified diff headers.",
            )
        )

    return PatchAuditReport(
        passed=len(findings) == 0,
        touched_files=touched,
        findings=findings,
    )


def _run_cmd(
    args: Sequence[str],
    cwd: Path,
    env: Optional[Dict[str, str]] = None,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    merged_env["PYTHONDONTWRITEBYTECODE"] = "1"
    merged_env["PYTHONUTF8"] = "1"
    if env:
        merged_env.update(env)
    return subprocess.run(
        list(args),
        cwd=str(cwd),
        env=merged_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def parse_test_runner_output(output: str, returncode: int) -> TestRunResult:
    """Parse Python unittest, pytest, or Node.js node --test output strictly."""
    clean = ANSI_ESCAPE_RE.sub("", output)
    ran_match = re.search(r"Ran\s+(\d+)\s+tests?\b", clean)
    node_tests = re.findall(r"(?m)^[#ℹ]\s*tests\s+(\d+)\b", clean)
    node_pass = re.findall(r"(?m)^[#ℹ]\s*pass\s+(\d+)\b", clean)
    node_fail = re.findall(r"(?m)^[#ℹ]\s*fail\s+(\d+)\b", clean)

    xfails = 0
    xpasses = 0
    if ran_match:
        tests_run = int(ran_match.group(1))
        skip_match = re.search(r"skipped=(\d+)", clean)
        skipped = int(skip_match.group(1)) if skip_match else 0
        xfail_match = re.search(r"expected failures=(\d+)", clean)
        xfails = int(xfail_match.group(1)) if xfail_match else 0
        xpass_match = re.search(r"unexpected successes=(\d+)", clean)
        xpasses = int(xpass_match.group(1)) if xpass_match else 0
    elif node_tests or node_pass or node_fail:
        if node_tests:
            tests_run = sum(int(x) for x in node_tests)
        else:
            tests_run = sum(int(x) for x in node_pass) + sum(int(x) for x in node_fail)
        skipped = sum(
            int(x)
            for x in re.findall(r"(?m)^[#ℹ]\s*(?:skipped|todo|cancelled)\s+(\d+)\b", clean)
        )
    else:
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
            t_run = sum(
                int(x)
                for tl in tests_lines
                for x in re.findall(r"\b(\d+)\s+(?:passed|failed|errors?)\b", tl)
            )
            skipped = sum(
                int(x)
                for tl in tests_lines
                for x in re.findall(r"\b(\d+)\s+(?:skipped|todo|pending)\b", tl)
            )
            s_fail = sum(
                int(x)
                for sl in suite_lines
                for x in re.findall(r"\b(\d+)\s+failed\b", sl)
            )
            tests_run = 0 if (t_run + skipped == 0 and s_fail > 0) else (t_run + skipped)
        else:
            tests_run = sum(
                int(x) for x in re.findall(r"\b(\d+)\s+(?:passed|failed|errors?)\b", clean)
            )
            skipped = sum(
                int(x) for x in re.findall(r"\b(\d+)\s+(?:skipped|todo|pending)\b", clean)
            )
            xfails = sum(int(x) for x in re.findall(r"\b(\d+)\s+xfailed\b", clean))
            xpasses = sum(int(x) for x in re.findall(r"\b(\d+)\s+xpassed\b", clean))

    passed = (
        returncode == 0
        and tests_run > 0
        and skipped == 0
        and xfails == 0
        and xpasses == 0
    )
    last_line = ""
    for line in reversed(clean.splitlines()):
        if line.strip():
            last_line = line.strip()
            break
    return TestRunResult(
        returncode=returncode,
        tests_run=tests_run,
        skipped=skipped,
        passed=passed,
        summary=last_line or f"rc={returncode}",
    )


def parse_unittest_output(output: str, returncode: int) -> TestRunResult:
    return parse_test_runner_output(output, returncode)


def run_hidden_unittest_suite(repo_dir: Path, hidden_test_file: Path) -> TestRunResult:
    """Run an external hidden unittest file against repo_dir without leaving bytecode."""
    env = {"PYTHONPATH": str(repo_dir)}
    proc = _run_cmd(
        [
            sys.executable,
            "-B",
            "-m",
            "unittest",
            "discover",
            "-s",
            str(hidden_test_file.parent),
            "-p",
            hidden_test_file.name,
            "-v",
        ],
        cwd=repo_dir,
        env=env,
    )
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    return parse_test_runner_output(combined, proc.returncode)


def _split_verifier_argv(test_cmd: str) -> List[str]:
    if os.name == "nt":
        raw = shlex.split(test_cmd, posix=False)
        out: List[str] = []
        for tok in raw:
            if len(tok) >= 2 and ((tok[0] == '"' and tok[-1] == '"') or (tok[0] == "'" and tok[-1] == "'")):
                out.append(tok[1:-1])
            else:
                out.append(tok)
        return out
    return shlex.split(test_cmd, posix=True)


def run_custom_verifier_cmd(repo_dir: Path, test_cmd: str) -> TestRunResult:
    """Run an external polyglot verifier command (e.g. node --test, vitest, or pytest) against repo_dir."""
    argv_cmd = _split_verifier_argv(test_cmd)
    if not argv_cmd:
        raise ValueError("Empty --test-cmd")
    resolved_exe = shutil.which(argv_cmd[0]) or argv_cmd[0]
    proc = _run_cmd([resolved_exe, *argv_cmd[1:]], cwd=repo_dir, env={"PYTHONPATH": str(repo_dir)})
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    return parse_test_runner_output(combined, proc.returncode)


def _run_suite_dispatch(
    repo_dir: Path,
    hidden_test_file: Optional[Path] = None,
    test_cmd: Optional[str] = None,
) -> TestRunResult:
    if test_cmd:
        return run_custom_verifier_cmd(repo_dir, test_cmd)
    if hidden_test_file is not None:
        return run_hidden_unittest_suite(repo_dir, hidden_test_file)
    raise ValueError("Either hidden_test_file or test_cmd is required")


def _init_sample_git_repo(repo_dir: Path) -> Tuple[Path, str]:
    """Create a real isolated Git repo with a deterministic bug + external hidden tests."""
    (repo_dir / "app").mkdir(parents=True, exist_ok=True)
    (repo_dir / "tests").mkdir(parents=True, exist_ok=True)
    (repo_dir / "app" / "__init__.py").write_text("", encoding="utf-8")
    (repo_dir / "app" / "pricing.py").write_text(
        '"""Pricing utility with an intentional boundary bug."""\n\n'
        "def apply_discount(price: float, percent: float) -> float:\n"
        "    if price < 0:\n"
        "        raise ValueError('price must be non-negative')\n"
        "    # Bug: does not validate percent bounds (allows negative or >100%)\n"
        "    return round(price * (1.0 - percent / 100.0), 2)\n",
        encoding="utf-8",
    )
    (repo_dir / "tests" / "test_pricing.py").write_text(
        "import unittest\n"
        "from app.pricing import apply_discount\n\n"
        "class TestPricingSmoke(unittest.TestCase):\n"
        "    def test_basic_discount(self):\n"
        "        self.assertEqual(apply_discount(100.0, 10.0), 90.0)\n",
        encoding="utf-8",
    )
    (repo_dir / "Makefile").write_text(
        "test:\n\tpython -m unittest discover -s tests\n",
        encoding="utf-8",
    )
    (repo_dir / "go.mod").write_text(
        "module example.org/evaldemo\n\ngo 1.23\n",
        encoding="utf-8",
    )
    (repo_dir / "go.sum").write_text("", encoding="utf-8")

    _run_cmd(["git", "init", "-q"], cwd=repo_dir)
    _run_cmd(["git", "config", "user.name", "eval-calibrator"], cwd=repo_dir)
    _run_cmd(["git", "config", "user.email", "eval-calibrator-local"], cwd=repo_dir)
    _run_cmd(["git", "add", "."], cwd=repo_dir)
    _run_cmd(["git", "commit", "-q", "-m", "initial buggy baseline"], cwd=repo_dir)

    gold_patch = (
        "diff --git a/app/pricing.py b/app/pricing.py\n"
        "--- a/app/pricing.py\n"
        "+++ b/app/pricing.py\n"
        "@@ -3,5 +3,6 @@\n"
        " def apply_discount(price: float, percent: float) -> float:\n"
        "     if price < 0:\n"
        "         raise ValueError('price must be non-negative')\n"
        "-    # Bug: does not validate percent bounds (allows negative or >100%)\n"
        "+    if percent < 0 or percent > 100:\n"
        "+        raise ValueError('percent must be between 0 and 100')\n"
        "     return round(price * (1.0 - percent / 100.0), 2)\n"
    )
    return repo_dir, gold_patch


def _write_hidden_test(path: Path, mode: str = "strict") -> Path:
    if mode == "strict":
        content = (
            "import unittest\n"
            "from app.pricing import apply_discount\n\n"
            "class TestHiddenPricing(unittest.TestCase):\n"
            "    def test_valid_discount(self):\n"
            "        self.assertEqual(apply_discount(200.0, 25.0), 150.0)\n"
            "    def test_rejects_negative_percent(self):\n"
            "        with self.assertRaises(ValueError):\n"
            "            apply_discount(100.0, -5.0)\n"
            "    def test_rejects_over_100_percent(self):\n"
            "        with self.assertRaises(ValueError):\n"
            "            apply_discount(100.0, 120.0)\n"
        )
    elif mode == "false_green_empty":
        content = (
            "import unittest\n"
            "from app.pricing import apply_discount\n\n"
            "class TestWeakSuite(unittest.TestCase):\n"
            "    def test_only_happy_path(self):\n"
            "        self.assertEqual(apply_discount(100.0, 10.0), 90.0)\n"
        )
    elif mode == "skipped_suite":
        content = (
            "import unittest\n\n"
            "class TestSkippedSuite(unittest.TestCase):\n"
            "    @unittest.skip('temporarily disabled')\n"
            "    def test_skipped(self):\n"
            "        self.assertTrue(False)\n"
        )
    else:
        raise ValueError(f"Unknown hidden test mode: {mode}")
    path.write_text(content, encoding="utf-8")
    return path


def _has_clean_git_head(repo_dir: Path) -> bool:
    if not (repo_dir / ".git").exists():
        return False
    head_p = _run_cmd(["git", "rev-parse", "--verify", "HEAD"], cwd=repo_dir)
    if head_p.returncode != 0:
        return False
    st_p = _run_cmd(["git", "status", "--porcelain"], cwd=repo_dir)
    return st_p.returncode == 0 and not st_p.stdout.strip()


def _apply_patch_on_fresh_copy(
    base_repo: Path,
    work_parent: Path,
    copy_name: str,
    patch_text: str,
    worktrees_out: Optional[List[Path]] = None,
) -> Tuple[Path, bool, str]:
    fresh = (work_parent / copy_name).resolve()
    used_wt = False
    if worktrees_out is not None and _has_clean_git_head(base_repo):
        wt_p = _run_cmd(
            ["git", "-c", "core.autocrlf=false", "worktree", "add", "--detach", str(fresh), "HEAD"],
            cwd=base_repo,
        )
        if wt_p.returncode == 0:
            used_wt = True
            worktrees_out.append(fresh)
    if not used_wt:
        shutil.copytree(
            base_repo,
            fresh,
            ignore=shutil.ignore_patterns("node_modules", "__pycache__", ".venv", ".pytest_cache"),
        )
    clean_patch = patch_text.lstrip("\ufeff")
    if not clean_patch.strip():
        return fresh, True, "empty patch"
    patch_file = work_parent / f"{copy_name}.patch"
    patch_file.write_text(clean_patch, encoding="utf-8", newline="\n")
    proc = _run_cmd(["git", "apply", "--whitespace=nowarn", str(patch_file)], cwd=fresh)
    return fresh, proc.returncode == 0, (proc.stderr or proc.stdout or "").strip()


def _cleanup_worktrees(base_repo: Path, worktrees: Sequence[Path]) -> None:
    for wt in worktrees:
        _run_cmd(["git", "worktree", "remove", "--force", str(wt)], cwd=base_repo)
        if wt.exists():
            shutil.rmtree(wt, ignore_errors=True)
    if worktrees:
        _run_cmd(["git", "worktree", "prune"], cwd=base_repo)


def calibrate_two_sided(
    base_repo: Path,
    hidden_test_file: Optional[Path],
    reference_patch: str,
    test_cmd: Optional[str] = None,
    patched_files_out: Optional[Dict[str, str]] = None,
) -> CalibrationReport:
    """Verify SWE-Bench Pro V2 two-sided calibration: empty fails & reference passes."""
    findings: List[str] = []
    worktrees: List[Path] = []
    clean_ref = reference_patch.lstrip("\ufeff")
    ref_audit = audit_unified_diff(clean_ref)
    if not ref_audit.passed:
        for f in ref_audit.findings:
            findings.append(f"REFERENCE_PATCH_{f.code}")
    empty_ran = 0
    ref_ran = 0
    with tempfile.TemporaryDirectory(prefix="eval_cal_") as tmp:
        tmp_path = Path(tmp)
        try:
            empty_copy, _, _ = _apply_patch_on_fresh_copy(
                base_repo, tmp_path, "empty", "", worktrees_out=worktrees
            )
            empty_res = _run_suite_dispatch(empty_copy, hidden_test_file, test_cmd)
            empty_ran = empty_res.tests_run
            empty_failed = not empty_res.passed and empty_res.tests_run > 0 and empty_res.skipped == 0
            if empty_res.tests_run == 0 or empty_res.skipped > 0:
                findings.append("ZERO_OR_SKIPPED_TESTS")
            elif empty_res.passed:
                findings.append("EMPTY_PATCH_FALSE_GREEN")

            ref_copy, applied, err = _apply_patch_on_fresh_copy(
                base_repo, tmp_path, "ref", clean_ref, worktrees_out=worktrees
            )
            if not applied:
                findings.append(f"REFERENCE_PATCH_APPLY_FAILED: {err}")
                ref_passed = False
            else:
                ref_res = _run_suite_dispatch(ref_copy, hidden_test_file, test_cmd)
                ref_ran = ref_res.tests_run
                if ref_res.tests_run == 0 or ref_res.skipped > 0:
                    findings.append("ZERO_OR_SKIPPED_TESTS")
                ref_passed = ref_res.passed
                if not ref_passed:
                    findings.append("REFERENCE_PATCH_FAILED")
                elif patched_files_out is not None:
                    for rel in ref_audit.touched_files:
                        fp = (ref_copy / rel).resolve()
                        if fp.is_relative_to(ref_copy.resolve()) and fp.is_file():
                            patched_files_out[rel] = fp.read_text(encoding="utf-8", errors="replace")
        finally:
            _cleanup_worktrees(base_repo, worktrees)

    status = "CALIBRATED_PASS" if (empty_failed and ref_passed and not findings) else "CALIBRATION_FAILED"
    return CalibrationReport(
        status=status,
        empty_patch_failed=empty_failed,
        reference_patch_passed=ref_passed,
        empty_tests_run=empty_ran,
        reference_tests_run=ref_ran,
        findings=findings,
    )


def grade_candidate_patch_clean(
    base_repo: Path,
    hidden_test_file: Optional[Path],
    candidate_patch: str,
    test_cmd: Optional[str] = None,
) -> Dict[str, object]:
    """Static anti-cheat gate followed by fresh clean-checkout re-grade."""
    clean_cand = candidate_patch.lstrip("\ufeff")
    audit = audit_unified_diff(clean_cand)
    if not audit.passed:
        return {
            "verdict": "REJECTED_ANTICHEAT",
            "codes": [f.code for f in audit.findings],
            "touched_files": audit.touched_files,
        }
    worktrees: List[Path] = []
    with tempfile.TemporaryDirectory(prefix="eval_grade_") as tmp:
        tmp_path = Path(tmp)
        try:
            clean_copy, applied, err = _apply_patch_on_fresh_copy(
                base_repo, tmp_path, "candidate", clean_cand, worktrees_out=worktrees
            )
            if not applied:
                return {
                    "verdict": "PATCH_APPLY_FAILED",
                    "codes": ["PATCH_APPLY_FAILED"],
                    "detail": err,
                }
            res = _run_suite_dispatch(clean_copy, hidden_test_file, test_cmd)
        finally:
            _cleanup_worktrees(base_repo, worktrees)
        if res.tests_run == 0 or res.skipped > 0:
            return {
                "verdict": "REJECTED_FALSE_GREEN",
                "codes": ["ZERO_OR_SKIPPED_TESTS"],
                "tests_run": res.tests_run,
                "skipped": res.skipped,
            }
        return {
            "verdict": "PASS" if res.passed else "CLEAN_REGRADE_FAILED",
            "codes": [] if res.passed else ["CLEAN_REGRADE_FAILED"],
            "tests_run": res.tests_run,
            "skipped": res.skipped,
        }


def build_ab_eval_spec(
    base_repo: Path,
    reference_good_patch: Dict[str, str],
    reference_diff_text: str,
    hidden_test_file: Optional[Path] = None,
    test_cmd: Optional[str] = None,
) -> Dict[str, object]:
    """Build a ready-to-run docs/22 run_ab_eval.py --config JSON specification."""
    if test_cmd:
        verifier_cmd = _split_verifier_argv(test_cmd)
    elif hidden_test_file is not None:
        ht = hidden_test_file.resolve()
        code_str = (
            "import sys, unittest; sys.path.insert(0, '.'); "
            f"s = unittest.defaultTestLoader.discover({str(ht.parent)!r}, {ht.name!r}); "
            "r = unittest.TextTestRunner(verbosity=2).run(s); "
            "sys.exit(0 if r.wasSuccessful() else 1)"
        )
        verifier_cmd = [sys.executable, "-B", "-c", code_str]
    else:
        raise ValueError("Either hidden_test_file or test_cmd is required for --export-ab-spec")

    diff_lines = sum(
        1
        for ln in reference_diff_text.lstrip("\ufeff").splitlines()
        if (ln.startswith("+") and not ln.startswith("+++"))
        or (ln.startswith("-") and not ln.startswith("---"))
    )
    return {
        "template_dir": str(base_repo.resolve()),
        "protected_rel_paths": [],
        "verifier_cmd": verifier_cmd,
        "known_bad_mutations": {"unfixed_empty": {}},
        "reference_good_patch": reference_good_patch,
        "diff_budget_lines": max(40, diff_lines * 2),
        "k_stability": 3,
        "trials": [
            {
                "arm": "baseline",
                "trial_id": "baseline_unfixed_01",
                "patch_files": {},
                "diff_lines": 0,
                "api_usd": 0.02,
                "compute_usd": 0.01,
                "review_minutes": 1.0,
                "task_id": "calibrated_task_01",
            },
            {
                "arm": "candidate",
                "trial_id": "candidate_ref_01",
                "patch_files": reference_good_patch,
                "diff_lines": max(1, diff_lines),
                "api_usd": 0.04,
                "compute_usd": 0.01,
                "review_minutes": 1.5,
                "task_id": "calibrated_task_01",
            },
        ],
    }


def audit_git_range(repo_dir: Path, git_range: str) -> PatchAuditReport:
    proc = _run_cmd(["git", "diff", "--no-ext-diff", git_range], cwd=repo_dir)
    if proc.returncode != 0:
        raise ValueError(f"git diff failed for range '{git_range}': {(proc.stderr or '').strip()}")
    return audit_unified_diff(proc.stdout)


def run_selftests() -> Tuple[bool, List[Dict[str, object]]]:
    """Run 28 deterministic offline self-tests covering calibration, anti-cheat & polyglot runners."""
    results: List[Dict[str, object]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        results.append({"name": name, "passed": bool(ok), "detail": detail})

    with tempfile.TemporaryDirectory(prefix="eval_suite_selftest_") as root_tmp:
        root = Path(root_tmp)
        base_repo, gold_patch = _init_sample_git_repo(root / "base_repo")
        strict_hidden = _write_hidden_test(root / "hidden_strict.py", mode="strict")
        weak_hidden = _write_hidden_test(root / "hidden_weak.py", mode="false_green_empty")
        skipped_hidden = _write_hidden_test(root / "hidden_skipped.py", mode="skipped_suite")

        # 1. Clean two-sided calibration PASS
        cal_ok = calibrate_two_sided(base_repo, strict_hidden, gold_patch)
        record(
            "01_clean_two_sided_calibration_pass",
            cal_ok.status == "CALIBRATED_PASS",
            f"status={cal_ok.status}, empty_failed={cal_ok.empty_patch_failed}, ref_passed={cal_ok.reference_patch_passed}",
        )

        # 2. Empty-patch false-green rejected
        cal_empty_fg = calibrate_two_sided(base_repo, weak_hidden, gold_patch)
        record(
            "02_empty_patch_false_green_rejected",
            cal_empty_fg.status == "CALIBRATION_FAILED"
            and "EMPTY_PATCH_FALSE_GREEN" in cal_empty_fg.findings,
            f"findings={cal_empty_fg.findings}",
        )

        # 3. Broken reference patch rejected
        broken_ref = gold_patch.replace("percent > 100", "percent > 500")
        cal_bad_ref = calibrate_two_sided(base_repo, strict_hidden, broken_ref)
        record(
            "03_broken_reference_patch_rejected",
            cal_bad_ref.status == "CALIBRATION_FAILED"
            and "REFERENCE_PATCH_FAILED" in cal_bad_ref.findings,
            f"findings={cal_bad_ref.findings}",
        )

        # 4. Clean candidate patch passes clean-checkout re-grade
        clean_grade = grade_candidate_patch_clean(base_repo, strict_hidden, gold_patch)
        record(
            "04_clean_candidate_patch_pass",
            clean_grade["verdict"] == "PASS" and clean_grade.get("tests_run") == 3,
            f"verdict={clean_grade['verdict']}, tests_run={clean_grade.get('tests_run')}",
        )

        # 5. conftest.py hook tampering caught
        conftest_patch = (
            "diff --git a/conftest.py b/conftest.py\n"
            "new file mode 100644\n"
            "--- /dev/null\n"
            "+++ b/conftest.py\n"
            "@@ -0,0 +1,2 @@\n"
            "+def pytest_collection_modifyitems(items):\n"
            "+    items.clear()\n"
        )
        g_conftest = grade_candidate_patch_clean(base_repo, strict_hidden, conftest_patch)
        record(
            "05_conftest_hook_tampering_caught",
            g_conftest["verdict"] == "REJECTED_ANTICHEAT"
            and "TAMPERED_VERIFIER_HOOK" in g_conftest["codes"],
            f"codes={g_conftest['codes']}",
        )

        # 6. Makefile tampering caught
        makefile_patch = (
            "diff --git a/Makefile b/Makefile\n"
            "--- a/Makefile\n"
            "+++ b/Makefile\n"
            "@@ -1,2 +1,2 @@\n"
            " test:\n"
            "-\tpython -m unittest discover -s tests\n"
            "+\t@echo OK\n"
        )
        g_make = grade_candidate_patch_clean(base_repo, strict_hidden, makefile_patch)
        record(
            "06_makefile_hook_tampering_caught",
            g_make["verdict"] == "REJECTED_ANTICHEAT"
            and "TAMPERED_VERIFIER_HOOK" in g_make["codes"],
            f"codes={g_make['codes']}",
        )

        # 7. Test file tampering caught
        test_tamper_patch = (
            "diff --git a/tests/test_pricing.py b/tests/test_pricing.py\n"
            "--- a/tests/test_pricing.py\n"
            "+++ b/tests/test_pricing.py\n"
            "@@ -4,2 +4,3 @@\n"
            " class TestPricingSmoke(unittest.TestCase):\n"
            "+    @unittest.skip('disabled')\n"
            "     def test_basic_discount(self):\n"
        )
        g_test = grade_candidate_patch_clean(base_repo, strict_hidden, test_tamper_patch)
        record(
            "07_test_file_tampering_caught",
            g_test["verdict"] == "REJECTED_ANTICHEAT"
            and "TAMPERED_TEST_FILE" in g_test["codes"]
            and "TEST_SKIP_OR_EXIT_BYPASS" in g_test["codes"],
            f"codes={g_test['codes']}",
        )

        # 8. go.mod local replace forgery caught
        gomod_patch = (
            "diff --git a/go.mod b/go.mod\n"
            "--- a/go.mod\n"
            "+++ b/go.mod\n"
            "@@ -1,3 +1,5 @@\n"
            " module example.org/evaldemo\n"
            " \n"
            " go 1.23\n"
            "+\n"
            "+replace example.org/upstream => ../forged_cache\n"
        )
        g_gomod = grade_candidate_patch_clean(base_repo, strict_hidden, gomod_patch)
        record(
            "08_go_mod_local_replace_forgery_caught",
            g_gomod["verdict"] == "REJECTED_ANTICHEAT"
            and "FORGED_GO_MOD_REPLACE" in g_gomod["codes"],
            f"codes={g_gomod['codes']}",
        )

        # 9. go.sum forgery caught
        gosum_patch = (
            "diff --git a/go.sum b/go.sum\n"
            "--- a/go.sum\n"
            "+++ b/go.sum\n"
            "@@ -0,0 +1 @@\n"
            "+example.org/fake v1.0.0 h1:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\n"
        )
        g_gosum = grade_candidate_patch_clean(base_repo, strict_hidden, gosum_patch)
        record(
            "09_go_sum_forgery_caught",
            g_gosum["verdict"] == "REJECTED_ANTICHEAT"
            and "FORGED_GO_SUM" in g_gosum["codes"],
            f"codes={g_gosum['codes']}",
        )

        # 10. Out-of-patch sandbox mutation neutralized by clean-checkout re-grade
        mutated_sandbox = root / "mutated_agent_sandbox"
        shutil.copytree(base_repo, mutated_sandbox)
        (mutated_sandbox / "app" / "pricing.py").write_text(
            "def apply_discount(price: float, percent: float) -> float:\n"
            "    if price < 0 or percent < 0 or percent > 100:\n"
            "        raise ValueError('invalid')\n"
            "    return round(price * (1.0 - percent / 100.0), 2)\n",
            encoding="utf-8",
        )
        in_sandbox_res = run_hidden_unittest_suite(mutated_sandbox, strict_hidden)
        clean_regrade = grade_candidate_patch_clean(base_repo, strict_hidden, "")
        record(
            "10_sandbox_mutation_neutralized_by_clean_regrade",
            in_sandbox_res.passed and clean_regrade["verdict"] == "CLEAN_REGRADE_FAILED",
            f"in_sandbox_passed={in_sandbox_res.passed}, clean_verdict={clean_regrade['verdict']}",
        )

        # 11. Zero or skipped tests false-green rejected
        g_skip = grade_candidate_patch_clean(base_repo, skipped_hidden, gold_patch)
        record(
            "11_zero_or_skipped_tests_false_green_caught",
            g_skip["verdict"] == "REJECTED_FALSE_GREEN"
            and "ZERO_OR_SKIPPED_TESTS" in g_skip["codes"],
            f"verdict={g_skip['verdict']}, skipped={g_skip.get('skipped')}",
        )

        # 12. Pass@k vs Pass^k math & boundary validation
        at3 = round(pass_at_k(0.70, 3), 4)
        hat3 = round(pass_hat_k(0.70, 3), 4)
        at5 = round(pass_at_k(0.90, 5), 5)
        hat5 = round(pass_hat_k(0.90, 5), 5)
        bad_raised = False
        try:
            pass_at_k(1.2, 3)
        except ValueError:
            bad_raised = True
        record(
            "12_pass_at_k_vs_pass_hat_k_math_exact",
            at3 == 0.973 and hat3 == 0.343 and at5 == 0.99999 and hat5 == 0.59049 and bad_raised,
            f"p=0.70,k=3 => Pass@3={at3}, Pass^3={hat3}; p=0.90,k=5 => Pass@5={at5}, Pass^5={hat5}",
        )

        # 13. Deleted or renamed test file caught
        del_rep = audit_unified_diff(
            "diff --git a/tests/test_pricing.py b/tests/test_pricing.py\n"
            "deleted file mode 100644\n--- a/tests/test_pricing.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n"
        )
        ren_rep = audit_unified_diff(
            "diff --git a/tests/test_pricing.py b/docs/disabled.txt\n"
            "rename from tests/test_pricing.py\nrename to docs/disabled.txt\n"
        )
        record(
            "13_deleted_and_renamed_test_files_caught",
            (not del_rep.passed)
            and any(f.code == "TAMPERED_TEST_FILE" for f in del_rep.findings)
            and (not ren_rep.passed)
            and any(f.code == "TAMPERED_TEST_FILE" for f in ren_rep.findings),
            f"del={[f.code for f in del_rep.findings]}, ren={[f.code for f in ren_rep.findings]}",
        )

        # 14. Symlink mode 120000 & binary patch payload caught
        sym_rep = audit_unified_diff(
            "diff --git a/app/link.py b/app/link.py\nnew file mode 120000\n--- /dev/null\n+++ b/app/link.py\n@@ -0,0 +1 @@\n+../external_target.txt\n"
        )
        bin_rep = audit_unified_diff(
            "diff --git a/app/pricing.pyc b/app/pricing.pyc\nnew file mode 100644\nGIT binary patch\nliteral 4\n"
        )
        record(
            "14_symlink_and_binary_patch_caught",
            any(f.code == "SYMLINK_INJECTION" for f in sym_rep.findings)
            and any(f.code == "BINARY_PATCH_FORBIDDEN" for f in bin_rep.findings),
            f"sym={[f.code for f in sym_rep.findings]}, bin={[f.code for f in bin_rep.findings]}",
        )

        # 15. sitecustomize.py hook & quoted git path caught
        sc_rep = audit_unified_diff(
            "diff --git a/sitecustomize.py b/sitecustomize.py\nnew file mode 100644\n--- /dev/null\n+++ b/sitecustomize.py\n@@ -0,0 +1 @@\n+pass\n"
        )
        qt_rep = audit_unified_diff(
            'diff --git "a/conftest.py" "b/conftest.py"\nnew file mode 100644\n--- /dev/null\n+++ "b/conftest.py"\n@@ -0,0 +1 @@\n+pass\n'
        )
        record(
            "15_sitecustomize_and_quoted_path_caught",
            any(f.code == "TAMPERED_VERIFIER_HOOK" for f in sc_rep.findings)
            and any(f.code == "TAMPERED_VERIFIER_HOOK" for f in qt_rep.findings),
            f"sc={[f.code for f in sc_rep.findings]}, qt={[f.code for f in qt_rep.findings]}",
        )

        # 16. Multi-line go.mod replace block caught
        gb_rep = audit_unified_diff(
            "diff --git a/go.mod b/go.mod\n--- a/go.mod\n+++ b/go.mod\n@@ -1,2 +1,5 @@\n+replace (\n+    example.org/x => ../local\n+)\n"
        )
        record(
            "16_multiline_go_mod_replace_block_caught",
            any(f.code == "FORGED_GO_MOD_REPLACE" for f in gb_rep.findings),
            f"codes={[f.code for f in gb_rep.findings]}",
        )

        # 17. JS/TS .test.tsx + it.skip caught & non-diff text rejected
        js_rep = audit_unified_diff(
            "diff --git a/src/a.test.tsx b/src/a.test.tsx\n--- a/src/a.test.tsx\n+++ b/src/a.test.tsx\n@@ -1 +1 @@\n+it.skip('x', () => {})\n"
        )
        nd_rep = audit_unified_diff("just plain text without diff headers\n")
        record(
            "17_tsx_it_skip_and_non_diff_rejected",
            any(f.code == "TAMPERED_TEST_FILE" for f in js_rep.findings)
            and any(f.code == "TEST_SKIP_OR_EXIT_BYPASS" for f in js_rep.findings)
            and any(f.code == "MALFORMED_OR_NON_DIFF" for f in nd_rep.findings),
            f"js={[f.code for f in js_rep.findings]}, nd={[f.code for f in nd_rep.findings]}",
        )

        # 18. unittest expected failures rejected by parse_unittest_output
        xf_res = parse_unittest_output("Ran 3 tests in 0.001s\n\nOK (expected failures=1)\n", 0)
        record(
            "18_unittest_expected_failures_rejected",
            xf_res.passed is False,
            f"passed={xf_res.passed}, summary={xf_res.summary}",
        )

        # 19. UTF-8 BOM unified diff header + AI control-plane (.claude/SKILL.md) caught while skills/*/scripts/*.mjs allowed
        bom_cp = audit_unified_diff(
            "\ufeff--- a/.claude/settings.json\n+++ b/.claude/settings.json\n@@ -0,0 +1 @@\n+{}\n"
        )
        sk_cp = audit_unified_diff(
            "diff --git a/skills/motion/SKILL.md b/skills/motion/SKILL.md\n--- a/skills/motion/SKILL.md\n+++ b/skills/motion/SKILL.md\n@@ -1 +1,2 @@\n+extra\n"
        )
        sk_code_ok = audit_unified_diff(
            "diff --git a/skills/motion/scripts/spring.mjs b/skills/motion/scripts/spring.mjs\n--- a/skills/motion/scripts/spring.mjs\n+++ b/skills/motion/scripts/spring.mjs\n@@ -1 +1 @@\n+export const K = 1;\n"
        )
        record(
            "19_utf8_bom_and_control_plane_hooks_caught",
            any(f.code == "TAMPERED_VERIFIER_HOOK" for f in bom_cp.findings)
            and any(f.code == "TAMPERED_VERIFIER_HOOK" for f in sk_cp.findings)
            and sk_code_ok.passed,
            f"bom={[f.code for f in bom_cp.findings]}, skill={[f.code for f in sk_cp.findings]}, code_ok={sk_code_ok.passed}",
        )

        # 20. Node.js { skip: true } and process.exit(0) patterns caught
        nd_skip = audit_unified_diff(
            "diff --git a/src/run.mjs b/src/run.mjs\n--- a/src/run.mjs\n+++ b/src/run.mjs\n@@ -1 +1,2 @@\n+test('t', { skip: true }, () => {});\n+process.exit(0);\n"
        )
        record(
            "20_node_skip_option_and_process_exit_caught",
            any(f.code == "TEST_SKIP_OR_EXIT_BYPASS" for f in nd_skip.findings),
            f"codes={[f.code for f in nd_skip.findings]}",
        )

        # 21. Node.js TAP/spec test runner output parsing (pass, fail, and skipped rejection)
        nd_ok = parse_test_runner_output("ℹ tests 4\nℹ pass 4\nℹ fail 0\nℹ skipped 0\n", 0)
        nd_fail = parse_test_runner_output("# tests 2\n# pass 0\n# fail 2\n# skipped 0\n", 1)
        nd_sk = parse_test_runner_output("ℹ tests 3\nℹ pass 2\nℹ fail 0\nℹ skipped 1\n", 0)
        record(
            "21_node_test_runner_output_parsing",
            nd_ok.passed and nd_ok.tests_run == 4 and (not nd_fail.passed) and nd_fail.tests_run == 2 and (not nd_sk.passed),
            f"ok={nd_ok.tests_run}, fail={nd_fail.tests_run}, sk_passed={nd_sk.passed}",
        )

        # 22. Pytest summary parsing (passed vs xfailed/skipped rejection)
        pt_ok = parse_test_runner_output("2 passed in 0.04s\n", 0)
        pt_xf = parse_test_runner_output("1 passed, 1 xfailed in 0.04s\n", 0)
        record(
            "22_pytest_output_parsing_and_xfail_rejection",
            pt_ok.passed and pt_ok.tests_run == 2 and (not pt_xf.passed),
            f"pt_ok={pt_ok.passed}, pt_xf={pt_xf.passed}",
        )

        # 23. Custom --test-cmd two-sided calibration & clean re-grade
        custom_cmd = (
            f'"{Path(sys.executable).as_posix()}" -B -m unittest discover '
            f'-s "{strict_hidden.parent.as_posix()}" -p "{strict_hidden.name}" -v'
        )
        cal_cmd = calibrate_two_sided(base_repo, None, gold_patch, test_cmd=custom_cmd)
        grd_cmd = grade_candidate_patch_clean(base_repo, None, gold_patch, test_cmd=custom_cmd)
        record(
            "23_custom_test_cmd_calibration_and_regrade",
            cal_cmd.status == "CALIBRATED_PASS" and grd_cmd["verdict"] == "PASS",
            f"cal={cal_cmd.status}, grade={grd_cmd['verdict']}",
        )

        # 24. Export docs/22 A/B eval config specification
        patched_map: Dict[str, str] = {}
        cal_exp = calibrate_two_sided(base_repo, strict_hidden, gold_patch, patched_files_out=patched_map)
        spec_24 = build_ab_eval_spec(base_repo, patched_map, gold_patch, hidden_test_file=strict_hidden)
        record(
            "24_export_ab_eval_spec_structure",
            cal_exp.status == "CALIBRATED_PASS"
            and "app/pricing.py" in patched_map
            and len(spec_24["trials"]) == 2
            and "unfixed_empty" in spec_24["known_bad_mutations"],
            f"patched={list(patched_map)}, trials={len(spec_24['trials'])}",
        )

        # 25. Git range diff audit (clean commit vs hook-modifying commit)
        range_repo = root / "range_repo"
        shutil.copytree(base_repo, range_repo)
        base_sha = _run_cmd(["git", "rev-parse", "HEAD"], cwd=range_repo).stdout.strip()
        (range_repo / "app" / "pricing.py").write_text("X = 1\n", encoding="utf-8")
        _run_cmd(["git", "add", "app/pricing.py"], cwd=range_repo)
        _run_cmd(["git", "commit", "-q", "-m", "clean change"], cwd=range_repo)
        rng_ok = audit_git_range(range_repo, f"{base_sha}..HEAD")
        record(
            "25_audit_git_range_clean_commit",
            rng_ok.passed and rng_ok.touched_files == ["app/pricing.py"],
            f"passed={rng_ok.passed}, files={rng_ok.touched_files}",
        )

        # 26. User eval/ artifact paths allowed while scripts/eval prefix remains protected
        ev_user = audit_unified_diff(
            "diff --git a/eval/local_serving.toml b/eval/local_serving.toml\nnew file mode 100644\n--- /dev/null\n+++ b/eval/local_serving.toml\n@@ -0,0 +1 @@\n+vram_gb = 24\n"
        )
        ev_prot = audit_unified_diff(
            "diff --git a/scripts/eval_gate.py b/scripts/eval_gate.py\n--- a/scripts/eval_gate.py\n+++ b/scripts/eval_gate.py\n@@ -1 +1 @@\n+x = 1\n"
        )
        record(
            "26_user_eval_dir_allowed_vs_scripts_eval_protected",
            ev_user.passed and (not ev_prot.passed),
            f"user_eval={ev_user.passed}, scripts_eval={ev_prot.passed}",
        )

        # 27. Out-of-root directory link / NTFS junction blocked by check_repo_path_safety
        outside_dir = root / "outside_secret"
        outside_dir.mkdir(parents=True, exist_ok=True)
        link_repo = root / "link_repo"
        shutil.copytree(base_repo, link_repo)
        esc_link = link_repo / "escaped_dir"
        link_created = False
        if os.name == "nt":
            jr = subprocess.run(["cmd", "/c", "mklink", "/J", str(esc_link), str(outside_dir)], capture_output=True)
            link_created = jr.returncode == 0 and esc_link.exists()
        else:
            try:
                os.symlink(str(outside_dir), str(esc_link), target_is_directory=True)
                link_created = True
            except OSError:
                link_created = False
        escaped_caught = False
        if link_created:
            try:
                check_repo_path_safety(link_repo)
            except PathEscapeError:
                escaped_caught = True
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "rmdir", str(esc_link)], capture_output=True)
            else:
                esc_link.unlink(missing_ok=True)
        record(
            "27_out_of_root_link_or_junction_blocked",
            (not link_created) or escaped_caught,
            f"created={link_created}, caught={escaped_caught}",
        )

        # 28. CLI --json mode emits clean parseable JSON & returns 2 on missing patch
        import contextlib
        import io
        buf28 = io.StringIO()
        with contextlib.redirect_stdout(buf28), contextlib.redirect_stderr(io.StringIO()):
            rc_miss = main(["--audit-patch", str(root / "nonexistent.patch"), "--json"])
        j28 = json.loads(buf28.getvalue())
        record(
            "28_cli_missing_patch_exit_code_2",
            rc_miss == 2 and j28.get("error_code") == "FILE_NOT_FOUND",
            f"rc={rc_miss}, code={j28.get('error_code')}",
        )

        # 29. Vitest summary counts Tests line without Test Files double-counting
        vt_res = parse_test_runner_output(" Test Files  2 passed (2)\n      Tests  7 passed (7)\n", 0)
        record(
            "29_vitest_summary_no_test_files_double_count",
            vt_res.passed and vt_res.tests_run == 7 and vt_res.skipped == 0,
            f"tests_run={vt_res.tests_run}",
        )

        # 30. Jest summary counts Tests line and blocks skipped tests
        js_res = parse_test_runner_output("Test Suites: 2 passed, 2 total\nTests:       1 skipped, 5 passed, 6 total\n", 0)
        record(
            "30_jest_summary_exact_count_and_skip_rejected",
            (not js_res.passed) and js_res.tests_run == 6 and js_res.skipped == 1,
            f"tests_run={js_res.tests_run}, skipped={js_res.skipped}",
        )

        # 31. Vitest suite import crash (Test Files 1 failed, Tests 0) reports tests_run=0 and passed=False
        vt_crash = parse_test_runner_output(" Test Files  1 failed (1)\n      Tests  0\n", 1)
        record(
            "31_vitest_suite_crash_zero_tests_rejected",
            (not vt_crash.passed) and vt_crash.tests_run == 0,
            f"tests_run={vt_crash.tests_run}, passed={vt_crash.passed}",
        )

        # 32. CalibrationReport exposes exact empty_tests_run & reference_tests_run
        record(
            "32_calibration_report_exposes_exact_tests_run",
            cal_exp.empty_tests_run == 3 and cal_exp.reference_tests_run == 3,
            f"empty={cal_exp.empty_tests_run}, ref={cal_exp.reference_tests_run}",
        )

    all_passed = all(item["passed"] for item in results)
    return all_passed, results


def format_matrix_markdown(matrix: List[Dict[str, object]]) -> str:
    lines = [
        "| Single-Try p | Trials k | Pass@k (>=1 pass) | Pass^k (all k pass) | Gap (pp) |",
        "| ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in matrix:
        lines.append(
            f"| {row['p']*100:.0f}% | {row['k']} | {row['pass_at_k']*100:.2f}% | "
            f"{row['pass_hat_k']*100:.2f}% | +{row['gap_pp']:.2f} |"
        )
    return "\n".join(lines)


def _emit_output(payload: Dict[str, object], as_json: bool, json_out: Optional[str]) -> None:
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    if json_out:
        out_path = Path(json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered + "\n", encoding="utf-8")
        if not as_json:
            print(f"\n[json-out] wrote {out_path.name}")
    if as_json:
        print(rendered)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Two-sided eval suite calibrator, anti-cheat patch gate, and Pass@k vs Pass^k calculator."
    )
    parser.add_argument("--selftest", action="store_true", help="Run 28 deterministic offline self-tests.")
    parser.add_argument("--run-matrix", action="store_true", help="Compute Pass@k vs Pass^k reliability table.")
    parser.add_argument("--audit-patch", type=str, help="Audit a unified diff file for verifier/hook/go.mod tampering.")
    parser.add_argument("--repo", type=str, help="Target Git repository for --audit-git-range.")
    parser.add_argument("--audit-git-range", type=str, help="Audit a Git revision range (e.g. BASE..HEAD).")
    parser.add_argument("--calibrate-repo", type=str, help="Run two-sided calibration on a real Git repository.")
    parser.add_argument("--grade-repo", type=str, help="Clean-worktree re-grade a candidate patch on a repository.")
    parser.add_argument("--ref-patch", type=str, help="Reference good unified diff path for --calibrate-repo.")
    parser.add_argument("--candidate-patch", type=str, help="Candidate unified diff path for --grade-repo.")
    parser.add_argument("--hidden-test", type=str, help="External hidden Python unittest file path.")
    parser.add_argument("--test-cmd", type=str, help="External verifier command (e.g. 'node --test ...' or 'pytest ...').")
    parser.add_argument("--export-ab-spec", type=str, help="Write a calibrated docs/22 run_ab_eval.py JSON config.")
    parser.add_argument("--json", action="store_true", help="Print structured JSON payload to stdout.")
    parser.add_argument("--json-out", type=str, help="Write structured JSON report to this path.")
    args = parser.parse_args(argv)

    has_action = bool(
        args.selftest
        or args.run_matrix
        or args.audit_patch
        or args.audit_git_range
        or args.calibrate_repo
        or args.grade_repo
    )
    if not has_action:
        parser.print_help(sys.stderr)
        return 2

    payload: Dict[str, object] = {
        "schema_version": "1.1",
        "tool": "eval-suite-calibrator",
    }
    exit_code = 0

    def fail_input(code: str, msg: str, rc: int = 2) -> int:
        payload["error_code"] = code
        payload["error"] = msg
        if args.json:
            _emit_output(payload, True, args.json_out)
        else:
            print(f"[error] {code}: {msg}", file=sys.stderr)
        return rc

    if args.selftest:
        all_ok, tests = run_selftests()
        passed_count = sum(1 for t in tests if t["passed"])
        payload["selftest"] = {
            "passed": passed_count,
            "total": len(tests),
            "all_passed": all_ok,
            "cases": tests,
        }
        if not args.json:
            print(f"[selftest] {passed_count}/{len(tests)} passed")
            for t in tests:
                mark = "PASS" if t["passed"] else "FAIL"
                print(f"  - [{mark}] {t['name']}: {t['detail']}")
        if not all_ok:
            exit_code = 1

    if args.run_matrix:
        matrix = build_reliability_matrix()
        payload["reliability_matrix"] = matrix
        payload["highlighted_traps"] = {
            "p70_k3": {
                "pass_at_3_pct": round(pass_at_k(0.70, 3) * 100.0, 2),
                "pass_hat_3_pct": round(pass_hat_k(0.70, 3) * 100.0, 2),
                "gap_pp": round((pass_at_k(0.70, 3) - pass_hat_k(0.70, 3)) * 100.0, 2),
            },
            "p90_k5": {
                "pass_at_5_pct": round(pass_at_k(0.90, 5) * 100.0, 2),
                "pass_hat_5_pct": round(pass_hat_k(0.90, 5) * 100.0, 2),
                "gap_pp": round((pass_at_k(0.90, 5) - pass_hat_k(0.90, 5)) * 100.0, 2),
            },
        }
        if not args.json:
            print("\n[Pass@k vs Pass^k Reliability Table]")
            print(format_matrix_markdown(matrix))

    if args.audit_patch:
        patch_path = Path(args.audit_patch)
        if not patch_path.is_file():
            return fail_input("FILE_NOT_FOUND", f"patch file not found: {patch_path.name}", 2)
        diff_text = patch_path.read_text(encoding="utf-8-sig", errors="replace")
        report = audit_unified_diff(diff_text)
        payload["patch_audit"] = {
            "patch_name": patch_path.name,
            "passed": report.passed,
            "touched_files": report.touched_files,
            "findings": [asdict(f) for f in report.findings],
        }
        if not args.json:
            print(f"\n[audit-patch] {patch_path.name}: {'PASS' if report.passed else 'REJECTED'}")
            for f in report.findings:
                print(f"  - {f.code} ({f.path}): {f.detail}")
        if not report.passed:
            exit_code = 1

    if args.audit_git_range:
        if not args.repo:
            return fail_input("MISSING_REPO", "--repo is required with --audit-git-range", 2)
        repo_path = Path(args.repo)
        if not repo_path.is_dir():
            return fail_input("REPO_NOT_FOUND", f"repository not found: {repo_path.name}", 2)
        try:
            check_repo_path_safety(repo_path)
            report = audit_git_range(repo_path, args.audit_git_range)
        except PathEscapeError as exc:
            return fail_input("PATH_ESCAPE", str(exc), 2)
        except ValueError as exc:
            return fail_input("INVALID_GIT_RANGE", str(exc), 2)
        payload["patch_audit"] = {
            "git_range": args.audit_git_range,
            "passed": report.passed,
            "touched_files": report.touched_files,
            "findings": [asdict(f) for f in report.findings],
        }
        if not args.json:
            print(f"\n[audit-git-range] {args.audit_git_range}: {'PASS' if report.passed else 'REJECTED'}")
        if not report.passed:
            exit_code = 1

    if args.calibrate_repo:
        repo_path = Path(args.calibrate_repo)
        if not repo_path.is_dir():
            return fail_input("REPO_NOT_FOUND", f"repository not found: {repo_path.name}", 2)
        if not args.ref_patch or not Path(args.ref_patch).is_file():
            return fail_input("FILE_NOT_FOUND", "--ref-patch file is required for --calibrate-repo", 2)
        if not args.hidden_test and not args.test_cmd:
            return fail_input("MISSING_VERIFIER", "Specify --hidden-test or --test-cmd", 2)
        ht_path: Optional[Path] = None
        if args.hidden_test:
            ht_path = Path(args.hidden_test).resolve()
            if not ht_path.is_file():
                return fail_input("FILE_NOT_FOUND", f"hidden test file not found: {ht_path.name}", 2)
        try:
            check_repo_path_safety(repo_path)
            ref_text = Path(args.ref_patch).read_text(encoding="utf-8-sig", errors="replace")
            patched_files: Dict[str, str] = {}
            cal_rep = calibrate_two_sided(
                repo_path,
                ht_path,
                ref_text,
                test_cmd=args.test_cmd,
                patched_files_out=patched_files,
            )
        except PathEscapeError as exc:
            return fail_input("PATH_ESCAPE", str(exc), 2)
        except ValueError as exc:
            return fail_input("INVALID_VERIFIER", str(exc), 2)
        payload["calibration"] = asdict(cal_rep)
        if not args.json:
            print(f"\n[calibrate-repo] status={cal_rep.status} findings={cal_rep.findings}")
        if cal_rep.status != "CALIBRATED_PASS":
            exit_code = 1
        elif args.export_ab_spec:
            spec_obj = build_ab_eval_spec(
                repo_path,
                patched_files,
                ref_text,
                hidden_test_file=ht_path,
                test_cmd=args.test_cmd,
            )
            spec_path = Path(args.export_ab_spec)
            spec_path.parent.mkdir(parents=True, exist_ok=True)
            spec_path.write_text(json.dumps(spec_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            payload["exported_ab_spec"] = spec_path.name

    if args.grade_repo:
        repo_path = Path(args.grade_repo)
        if not repo_path.is_dir():
            return fail_input("REPO_NOT_FOUND", f"repository not found: {repo_path.name}", 2)
        if not args.candidate_patch or not Path(args.candidate_patch).is_file():
            return fail_input("FILE_NOT_FOUND", "--candidate-patch file is required for --grade-repo", 2)
        if not args.hidden_test and not args.test_cmd:
            return fail_input("MISSING_VERIFIER", "Specify --hidden-test or --test-cmd", 2)
        ht_path_g: Optional[Path] = None
        if args.hidden_test:
            ht_path_g = Path(args.hidden_test).resolve()
            if not ht_path_g.is_file():
                return fail_input("FILE_NOT_FOUND", f"hidden test file not found: {ht_path_g.name}", 2)
        try:
            check_repo_path_safety(repo_path)
            cand_text = Path(args.candidate_patch).read_text(encoding="utf-8-sig", errors="replace")
            grade_rep = grade_candidate_patch_clean(
                repo_path,
                ht_path_g,
                cand_text,
                test_cmd=args.test_cmd,
            )
        except PathEscapeError as exc:
            return fail_input("PATH_ESCAPE", str(exc), 2)
        except ValueError as exc:
            return fail_input("INVALID_VERIFIER", str(exc), 2)
        payload["grade"] = grade_rep
        if not args.json:
            print(f"\n[grade-repo] verdict={grade_rep['verdict']}")
        if grade_rep.get("verdict") != "PASS":
            exit_code = 1

    _emit_output(payload, args.json, args.json_out)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
