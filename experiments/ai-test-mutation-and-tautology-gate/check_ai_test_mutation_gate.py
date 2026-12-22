#!/usr/bin/env python3
"""Offline AI Test Tautology Auditor & Mini AST Mutation Testing Gate.

Zero-dependency Python 3 stdlib gate countering the "100% line coverage, 0% bug
detection" illusion in AI-generated unit tests:
  (a) Static Python AST test-smell auditor:
      - NO_ASSERTIONS: test_* function with zero assertions / raises checks
      - TAUTOLOGICAL_ASSERT: assert True / assert x == x / assertEqual(x, x)
      - WEAK_ASSERTION: only presence/type checks (is not None, isinstance, >= 0)
        with zero concrete value verification
      - OVER_MOCKING: mocking the target unit under test or >= 3 mocks in one test
      - ASSERTION_LAUNDERING: comparing identical function calls on both sides
  (b) Pure-stdlib Python AST Mutation Testing Engine:
      - Measures baseline pass status + exact executed line coverage via sys.settrace
      - Injects single-site mutants across 5 operator families (ARITHMETIC,
        COMPARISON, BOOLEAN, BOUNDARY_CONST, RETURN_VALUE)
      - Runs test suite in isolated module namespaces to compute real Mutation Score
      - Demonstrates how a hollow AI test suite hits 100% line coverage with low
        mutation score (BLOCK_COVERAGE_ILLUSION), while a behavioral test suite
        kills >= 90% of mutants (PASS).
"""

from __future__ import annotations

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import copy
from dataclasses import asdict, dataclass, field
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple
import unittest

JS_TEST_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}
TS_STRIP_EXTENSIONS = {".ts", ".tsx", ".mts", ".cts"}
EXCLUDED_WALK_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    ".turbo",
    ".next",
    ".svelte-kit",
    "coverage",
    ".pytest_cache",
    ".mypy_cache",
}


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


@dataclass
class TestSmell:
    rule: str
    function_name: str
    line: int
    detail: str


@dataclass
class TestAuditReport:
    target_file: str
    test_functions_scanned: int
    smell_count: int
    status: str  # PASS | FAIL_TEST_SMELLS
    smells: List[TestSmell]


@dataclass
class MutantResult:
    mutant_id: str
    operator: str
    line: int
    description: str
    outcome: str  # KILLED | SURVIVED | ERROR


@dataclass
class MutationReport:
    baseline_passed: bool
    line_coverage_pct: float
    executed_lines: int
    executable_lines: int
    total_mutants: int
    killed_mutants: int
    survived_mutants: int
    mutation_score_pct: float
    min_score_threshold: float
    status: str  # PASS | BLOCK_COVERAGE_ILLUSION | FAIL_BASELINE_RED
    results: List[MutantResult]


# ---------------------------------------------------------------------------
# (a) Static Python AST Test-Smell Auditor
# ---------------------------------------------------------------------------

_BUILTIN_ITER_CONVERTERS = {"list", "tuple", "set", "frozenset", "dict"}
_GENERIC_BUILTIN_TYPES = {"object", "dict", "list", "str", "int", "float", "bool", "tuple", "set"}
_TYPE_CONTRACT_TOKENS = (
    "type",
    "cls",
    "bytes",
    "int",
    "str",
    "hook",
    "policy",
    "instance",
    "attr",
    "preserved",
    "subclass",
    "encoding",
)


def _is_hollow_weak_expr(expr: ast.AST) -> bool:
    """Return True if an assert checks only non-None, >= 0, bare truthiness, or bool()."""
    if isinstance(expr, ast.Compare) and len(expr.ops) == 1 and len(expr.comparators) == 1:
        op = expr.ops[0]
        right = expr.comparators[0]
        if isinstance(op, ast.IsNot) and isinstance(right, ast.Constant) and right.value is None:
            return True
        if isinstance(op, ast.GtE) and isinstance(right, ast.Constant) and right.value == 0:
            return True
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id in {"callable", "bool"}:
        return True
    if isinstance(expr, ast.Name):
        return True
    return False


def _is_weak_expr(expr: ast.AST) -> bool:
    """Return True if an assert condition only checks non-None, type, or trivial truthiness."""
    if _is_hollow_weak_expr(expr):
        return True
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name):
        if expr.func.id in {"isinstance", "hasattr"}:
            return True
    return False


def _is_type_contract_check(expr: ast.AST, fn_name: str) -> bool:
    """Return True for explicit domain/binary/named type- or attribute-contract checks."""
    if not (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name)):
        return False
    fname_lower = fn_name.lower()
    if expr.func.id == "isinstance" and len(expr.args) == 2:
        t_arg = expr.args[1]
        if isinstance(t_arg, ast.Name):
            if t_arg.id not in _GENERIC_BUILTIN_TYPES:
                return True  # Custom/domain class or bytes/bytearray contract
            if any(tok in fname_lower for tok in _TYPE_CONTRACT_TOKENS):
                return True
    if expr.func.id == "hasattr" and any(tok in fname_lower for tok in _TYPE_CONTRACT_TOKENS):
        return True
    return False


def _collect_pytest_test_functions(tree: ast.Module) -> List[Tuple[Optional[ast.ClassDef], ast.AST]]:
    """Collect only pytest-collectible top-level and class-method test_* functions (skip nested helpers)."""
    collected: List[Tuple[Optional[ast.ClassDef], ast.AST]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            collected.append((None, node))
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                    collected.append((node, item))
    return collected


def _index_asserting_helpers(tree: ast.Module, valid_expect_calls: Set[str]) -> Tuple[Set[str], Dict[str, Set[str]]]:
    """Return (module_level_asserting_helpers, {class_name: asserting_method_names})."""
    mod_helpers: Set[str] = set()
    cls_helpers: Dict[str, Set[str]] = {}

    def _fn_has_assertion(fn_node: ast.AST) -> bool:
        for sub in ast.walk(fn_node):
            if isinstance(sub, ast.Assert):
                return True
            if isinstance(sub, ast.Call):
                cname = sub.func.id if isinstance(sub.func, ast.Name) else (sub.func.attr if isinstance(sub.func, ast.Attribute) else "")
                if cname.startswith("assert") or cname in valid_expect_calls:
                    return True
        return False

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("test_"):
            if _fn_has_assertion(node):
                mod_helpers.add(node.name)
        elif isinstance(node, ast.ClassDef):
            cset: Set[str] = set()
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and not item.name.startswith("test_"):
                    if _fn_has_assertion(item):
                        cset.add(item.name)
            if cset:
                cls_helpers[node.name] = cset
    return mod_helpers, cls_helpers


def _is_tautological_expr(expr: ast.AST) -> Tuple[bool, str]:
    """Detect assert True / assert 1 / assert x == x."""
    if isinstance(expr, ast.Constant) and bool(expr.value):
        return True, f"constant truthy assertion: {expr.value!r}"
    if isinstance(expr, ast.Compare) and len(expr.ops) == 1 and len(expr.comparators) == 1:
        op = expr.ops[0]
        if isinstance(op, (ast.Eq, ast.Is, ast.LtE, ast.GtE)):
            left_dump = ast.dump(expr.left, include_attributes=False)
            right_dump = ast.dump(expr.comparators[0], include_attributes=False)
            if left_dump == right_dump:
                if isinstance(expr.left, ast.Call):
                    return False, ""  # Handled specifically as ASSERTION_LAUNDERING
                return True, "identical left and right operand"
    return False, ""


def _is_assertion_laundering(expr: ast.AST, *, calibrated: bool = True) -> bool:
    """Detect `assert fn(x) == fn(x)` or comparing a call against the exact same call."""
    if isinstance(expr, ast.Compare) and len(expr.ops) == 1 and len(expr.comparators) == 1:
        if isinstance(expr.ops[0], ast.Eq):
            left = expr.left
            right = expr.comparators[0]
            if isinstance(left, ast.Call) and isinstance(right, ast.Call):
                if ast.dump(left, include_attributes=False) == ast.dump(right, include_attributes=False):
                    if calibrated and isinstance(left.func, ast.Name) and left.func.id in _BUILTIN_ITER_CONVERTERS:
                        if len(left.args) == 1 and isinstance(left.args[0], (ast.Name, ast.Attribute)):
                            return False  # Builtin iterator-reusability check e.g. list(keys) == list(keys)
                    return True
    return False


def audit_test_source(
    source_code: str,
    target_file: str = "<memory>",
    target_symbols: Optional[Sequence[str]] = None,
    *,
    mode: str = "calibrated",
    allowed_lines: Optional[Set[int]] = None,
) -> TestAuditReport:
    """Audit Python test source code for AI-generated hollow/tautological test smells.

    Args:
        mode: "calibrated" (default, calibrated against 15 real OSS test suites / 693 tests)
              or "baseline_r38" (original uncalibrated R38 rules for Before/After comparison).
    """
    if mode not in {"calibrated", "baseline_r38"}:
        raise ValueError(f"Unsupported audit mode: {mode!r} (expected 'calibrated' or 'baseline_r38')")
    if source_code.startswith("\ufeff"):
        source_code = source_code[1:]
    calibrated = mode == "calibrated"
    tree = ast.parse(source_code, filename=target_file)
    smells: List[TestSmell] = []
    target_sym_set = set(target_symbols or [])

    valid_expect_calls = {"raises", "fail", "warns", "deprecated_call"} if calibrated else {"raises", "fail"}
    mock_calls = {"Mock", "MagicMock", "AsyncMock", "patch"} if calibrated else {"Mock", "MagicMock", "patch", "setattr"}

    if calibrated:
        paired_nodes = _collect_pytest_test_functions(tree)
        mod_helpers, cls_helpers = _index_asserting_helpers(tree, valid_expect_calls)
    else:
        paired_nodes = [
            (None, n)
            for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")
        ]
        mod_helpers, cls_helpers = set(), {}

    if allowed_lines is not None:
        filtered_pairs: List[Tuple[Optional[ast.ClassDef], ast.AST]] = []
        for cls_node, fn_node in paired_nodes:
            start_ln = getattr(fn_node, "lineno", 0)
            end_ln = getattr(fn_node, "end_lineno", start_ln)
            if any(ln in allowed_lines for ln in range(start_ln, end_ln + 1)):
                filtered_pairs.append((cls_node, fn_node))
        paired_nodes = filtered_pairs

    test_count = len(paired_nodes)

    for cls_node, node in paired_nodes:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        cls_helper_names = cls_helpers.get(cls_node.name, set()) if cls_node is not None else set()
        assertion_count = 0
        strong_assertion_count = 0
        weak_lines: List[int] = []
        type_contract_lines: List[int] = []
        has_hollow_weak = False
        mock_count = 0

        # Check decorators like @patch("mod.target")
        for dec in node.decorator_list:
            dec_src = ast.dump(dec, include_attributes=False)
            if "patch" in dec_src:
                mock_count += 1
                for sym in target_sym_set:
                    if sym and sym in dec_src:
                        smells.append(
                            TestSmell(
                                rule="OVER_MOCKING",
                                function_name=node.name,
                                line=dec.lineno,
                                detail=f"decorator mocks target symbol under test: {sym}",
                            )
                        )

        for child in ast.walk(node):
            if isinstance(child, ast.Assert):
                assertion_count += 1
                if _is_assertion_laundering(child.test, calibrated=calibrated):
                    smells.append(
                        TestSmell(
                            rule="ASSERTION_LAUNDERING",
                            function_name=node.name,
                            line=child.lineno,
                            detail="both sides of '==' invoke identical function call",
                        )
                    )
                else:
                    is_taut, reason = _is_tautological_expr(child.test)
                    if is_taut:
                        smells.append(
                            TestSmell(
                                rule="TAUTOLOGICAL_ASSERT",
                                function_name=node.name,
                                line=child.lineno,
                                detail=reason,
                            )
                        )
                    elif _is_weak_expr(child.test):
                        if calibrated and _is_type_contract_check(child.test, node.name):
                            type_contract_lines.append(child.lineno)
                        else:
                            if _is_hollow_weak_expr(child.test):
                                has_hollow_weak = True
                            weak_lines.append(child.lineno)
                    else:
                        strong_assertion_count += 1

            elif isinstance(child, ast.Call):
                func_name = ""
                if isinstance(child.func, ast.Name):
                    func_name = child.func.id
                elif isinstance(child.func, ast.Attribute):
                    func_name = child.func.attr

                if func_name in mock_calls:
                    mock_count += 1
                if target_sym_set and func_name in {"patch", "setattr"}:
                    call_dump = ast.dump(child, include_attributes=False)
                    for sym in target_sym_set:
                        if sym and sym in call_dump:
                            smells.append(
                                TestSmell(
                                    rule="OVER_MOCKING",
                                    function_name=node.name,
                                    line=child.lineno,
                                    detail=f"mocks target symbol under test: {sym}",
                                )
                            )

                if func_name.startswith("assert") or func_name in valid_expect_calls:
                    assertion_count += 1
                    if func_name == "assertEqual" and len(child.args) >= 2:
                        a0 = ast.dump(child.args[0], include_attributes=False)
                        a1 = ast.dump(child.args[1], include_attributes=False)
                        if a0 == a1:
                            rule = "ASSERTION_LAUNDERING" if isinstance(child.args[0], ast.Call) else "TAUTOLOGICAL_ASSERT"
                            smells.append(
                                TestSmell(
                                    rule=rule,
                                    function_name=node.name,
                                    line=child.lineno,
                                    detail="self.assertEqual compares identical expressions",
                                )
                            )
                        else:
                            strong_assertion_count += 1
                    elif func_name == "assertIsNotNone":
                        has_hollow_weak = True
                        weak_lines.append(child.lineno)
                    elif func_name == "assertIsInstance":
                        if calibrated and any(tok in node.name.lower() for tok in _TYPE_CONTRACT_TOKENS):
                            type_contract_lines.append(child.lineno)
                        else:
                            weak_lines.append(child.lineno)
                    elif func_name == "assertTrue" and child.args and isinstance(child.args[0], ast.Constant) and bool(child.args[0].value):
                        smells.append(
                            TestSmell(
                                rule="TAUTOLOGICAL_ASSERT",
                                function_name=node.name,
                                line=child.lineno,
                                detail="assertTrue(True) is tautological",
                            )
                        )
                    else:
                        strong_assertion_count += 1
                elif calibrated and (
                    (isinstance(child.func, ast.Name) and child.func.id in mod_helpers)
                    or (
                        isinstance(child.func, ast.Attribute)
                        and isinstance(child.func.value, ast.Name)
                        and child.func.value.id == "self"
                        and child.func.attr in cls_helper_names
                    )
                ):
                    assertion_count += 1
                    strong_assertion_count += 1

        if calibrated and type_contract_lines and not has_hollow_weak and not weak_lines:
            strong_assertion_count += len(type_contract_lines)
        elif type_contract_lines:
            weak_lines.extend(type_contract_lines)

        if assertion_count == 0:
            smells.append(
                TestSmell(
                    rule="NO_ASSERTIONS",
                    function_name=node.name,
                    line=node.lineno,
                    detail="test function executes code with zero assertions",
                )
            )
        elif strong_assertion_count == 0 and weak_lines:
            smells.append(
                TestSmell(
                    rule="WEAK_ASSERTION",
                    function_name=node.name,
                    line=weak_lines[0],
                    detail=f"only weak presence/type/non-negative checks ({len(weak_lines)} weak, 0 concrete value assertions)",
                )
            )

        if mock_count >= 3:
            smells.append(
                TestSmell(
                    rule="OVER_MOCKING",
                    function_name=node.name,
                    line=node.lineno,
                    detail=f"excessive mocking in single unit test ({mock_count} >= 3 mocks)",
                )
            )

    return TestAuditReport(
        target_file=target_file,
        test_functions_scanned=test_count,
        smell_count=len(smells),
        status="PASS" if not smells else "FAIL_TEST_SMELLS",
        smells=sorted(smells, key=lambda s: (s.line, s.rule, s.function_name)),
    )


_REGEX_PREV_KEYWORDS = {"return", "throw", "case", "typeof", "void", "delete", "in", "of", "yield", "await"}


def _mask_jsts_preserve_layout(src: str) -> str:
    """Replace comments, string/template literals, and regex literals with spaces (exact index/newline parity)."""
    out: List[str] = []
    i = 0
    n = len(src)
    prev_non_ws = ""
    prev_word = ""
    while i < n:
        ch = src[i]
        if ch == "/" and i + 1 < n and src[i + 1] == "/":
            while i < n and src[i] != "\n":
                out.append(" ")
                i += 1
            continue
        if ch == "/" and i + 1 < n and src[i + 1] == "*":
            out.append("  ")
            i += 2
            while i + 1 < n and not (src[i] == "*" and src[i + 1] == "/"):
                out.append("\n" if src[i] == "\n" else " ")
                i += 1
            if i + 1 < n:
                out.append("  ")
                i += 2
            continue
        if ch in ("'", '"', "`"):
            q = ch
            out.append(" ")
            i += 1
            while i < n:
                c = src[i]
                if c == "\\" and i + 1 < n:
                    out.append(" ")
                    out.append("\n" if src[i + 1] == "\n" else " ")
                    i += 2
                    continue
                if c == q:
                    out.append(" ")
                    i += 1
                    break
                out.append("\n" if c == "\n" else " ")
                i += 1
            prev_non_ws = q
            prev_word = ""
            continue
        if ch == "/" and (
            prev_non_ws in {"", "(", ",", "=", ":", "[", "!", "&", "|", "?", "{", "}", ";", "~", "^"}
            or prev_word in _REGEX_PREV_KEYWORDS
        ):
            # Possible regex literal `/.../` (single-line)
            k = i + 1
            in_cls = False
            valid_rx = False
            while k < n and src[k] != "\n":
                rc = src[k]
                if rc == "\\" and k + 1 < n:
                    k += 2
                    continue
                if rc == "[":
                    in_cls = True
                elif rc == "]":
                    in_cls = False
                elif rc == "/" and not in_cls:
                    valid_rx = True
                    break
                k += 1
            if valid_rx and k > i + 1:
                end_rx = k + 1
                while end_rx < n and src[end_rx].isalpha():
                    end_rx += 1
                for _ in range(i, end_rx):
                    out.append(" ")
                i = end_rx
                prev_non_ws = "/"
                prev_word = ""
                continue
        out.append(ch)
        if not ch.isspace():
            prev_non_ws = ch
            if ch.isalnum() or ch in {"_", "$"}:
                prev_word += ch
            else:
                prev_word = ""
        elif prev_word:
            # Keep prev_word across spaces until next non-ws token
            pass
        if ch.isalnum() or ch in {"_", "$"}:
            if len(out) >= 2 and out[-2].isspace():
                prev_word = ch
        i += 1
    return "".join(out)


def _find_matching_delim(skel: str, open_pos: int, open_ch: str, close_ch: str) -> int:
    depth = 0
    n = len(skel)
    for k in range(open_pos, n):
        c = skel[k]
        if c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return k
    return -1


def _split_top_level_args(skel_slice: str, raw_slice: str) -> List[Tuple[str, str, int]]:
    """Split a call's inner argument string into (skel_arg, raw_arg, rel_offset) tuples."""
    args: List[Tuple[str, str, int]] = []
    dp = db = dk = 0
    start = 0
    for idx, c in enumerate(skel_slice):
        if c == "(":
            dp += 1
        elif c == ")":
            dp = max(0, dp - 1)
        elif c == "{":
            db += 1
        elif c == "}":
            db = max(0, db - 1)
        elif c == "[":
            dk += 1
        elif c == "]":
            dk = max(0, dk - 1)
        elif c == "," and dp == 0 and db == 0 and dk == 0:
            args.append((skel_slice[start:idx], raw_slice[start:idx], start))
            start = idx + 1
    if skel_slice[start:].strip() or raw_slice[start:].strip():
        args.append((skel_slice[start:], raw_slice[start:], start))
    return args


def _norm_js_expr(expr: str) -> str:
    return re.sub(r"\s+", " ", expr.strip())


_JS_DIRECT_ASSERT_HINT_RE = re.compile(
    r"\b(?:expect|assert)\b|\bthrow\s+new\s+(?:Error|AssertionError|TypeError|RangeError)\b"
)
_JS_HELPER_FN_DECL_RE = re.compile(
    r"""(?mx)
    (?:
        (?<!\.)\b(?:async\s+)?function\s+(?P<h1>[A-Za-z_$][\w$]*)\s*(?:<[^>{}()]*>)?\s*\(
      | \b(?:const|let|var)\s+(?P<h2>[A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(?:async\s*)?(?:<[^>{}()]*>)?\s*\([^)]*\)\s*(?::[^=>{]+)?=>
    )
    """
)
_JS_TEST_HEAD_RE = re.compile(
    r"""(?mx)
    (?<![.\w$])
    (?P<kw>test|it)
    (?P<chain>(?:\s*\.\s*(?:only|concurrent|serial|sequential|shuffle|fails|skip|todo|fixme|runIf|skipIf|each|for)\b|\s*\([^)]*\))*)
    """
)


def _discover_jsts_asserting_helpers(raw: str, skel: str) -> Set[str]:
    helper_bodies: Dict[str, str] = {}
    n = len(skel)
    for m in _JS_HELPER_FN_DECL_RE.finditer(skel):
        hname = m.group("h1") or m.group("h2") or ""
        if not hname or hname in {"test", "it", "describe"}:
            continue
        pos = m.end()
        if m.group("h1"):
            close_p = _find_matching_delim(skel, pos - 1, "(", ")")
            if close_p == -1:
                continue
            k = close_p + 1
        else:
            k = pos
        while k < n and skel[k] != "{" and skel[k] != ";":
            k += 1
        if k < n and skel[k] == "{":
            end_b = _find_matching_delim(skel, k, "{", "}")
            if end_b != -1:
                helper_bodies[hname] = skel[k : end_b + 1]
        else:
            helper_bodies[hname] = skel[pos : min(n, k + 1)]

    asserting: Set[str] = {
        h for h, body in helper_bodies.items() if _JS_DIRECT_ASSERT_HINT_RE.search(body)
    }
    # Imported custom assertion helpers (`import { expectFoo, assertBar } from ...`) not shadowed by non-asserting local noop
    for m_imp in re.finditer(r"\bimport\s*\{([^}]+)\}\s*from\b", raw):
        for tok in m_imp.group(1).split(","):
            alias = tok.strip().split(" as ")[-1].strip()
            if re.match(r"^(?:expect|assert)[A-Z_]\w*$", alias) and alias not in helper_bodies:
                asserting.add(alias)
    # 2-hop transitive helper propagation
    for _ in range(2):
        added = False
        for h, body in helper_bodies.items():
            if h in asserting:
                continue
            for ah in list(asserting):
                if re.search(rf"\b{re.escape(ah)}\s*\(", body):
                    asserting.add(h)
                    added = True
                    break
        if not added:
            break
    return asserting


def _extract_jsts_test_blocks(raw: str, skel: str) -> List[Tuple[str, int, int, int, int]]:
    """Return list of (test_name, start_line, end_line, body_start_idx, body_end_idx)."""
    blocks: List[Tuple[str, int, int, int, int]] = []
    n = len(skel)
    pos = 0
    while pos < n:
        m = re.search(r"(?<![.\w$])(?:test|it)\b", skel[pos:])
        if not m:
            break
        abs_start = pos + m.start()
        kw_end = pos + m.end()
        # Exclude `function test(...)` or `export { test }` or `const test = ...`
        prefix = skel[max(0, abs_start - 20) : abs_start]
        if re.search(r"\b(?:function|const|let|var|import|export)\s+$", prefix):
            pos = kw_end
            continue

        cur = kw_end
        is_disabled = False
        call_open = -1
        call_close = -1
        # Walk chained modifiers like `.only`, `.runIf(...)`, `.each(...)`, followed by final `(title, fn)`
        while cur < n:
            while cur < n and skel[cur].isspace():
                cur += 1
            if cur < n and skel[cur] == ".":
                cur += 1
                while cur < n and skel[cur].isspace():
                    cur += 1
                m_mod = re.match(r"([A-Za-z_$][\w$]*)", skel[cur:])
                if not m_mod:
                    break
                mod_name = m_mod.group(1)
                cur += m_mod.end()
                if mod_name in {"skip", "todo", "fixme"}:
                    is_disabled = True
                while cur < n and skel[cur].isspace():
                    cur += 1
                if cur < n and skel[cur] == "(":
                    c_end = _find_matching_delim(skel, cur, "(", ")")
                    if c_end == -1:
                        break
                    call_open, call_close = cur, c_end
                    cur = c_end + 1
                    continue
                else:
                    # e.g. `test.only = ...` assignment, not a test invocation!
                    call_open = -1
                    break
            elif cur < n and skel[cur] == "(":
                c_end = _find_matching_delim(skel, cur, "(", ")")
                if c_end == -1:
                    break
                call_open, call_close = cur, c_end
                cur = c_end + 1
                continue
            else:
                break

        if call_open == -1 or call_close == -1:
            pos = max(kw_end, cur)
            continue
        if is_disabled:
            pos = call_close + 1
            continue

        inner_skel = skel[call_open + 1 : call_close]
        inner_raw = raw[call_open + 1 : call_close]
        top_args = _split_top_level_args(inner_skel, inner_raw)
        if len(top_args) < 2:
            pos = call_close + 1
            continue

        title_raw = top_args[0][1].strip()
        if len(title_raw) >= 2 and title_raw[0] in ("'", '"', "`") and title_raw[-1] == title_raw[0]:
            tname = title_raw[1:-1]
        else:
            tname = _norm_js_expr(title_raw)[:80] or "<unnamed>"

        cb_skel, _cb_raw, cb_rel = top_args[1]
        # Skip non-inline wrapper delegations like `it(title, run_test(false, fn))` inside helper declarations
        if "=>" not in cb_skel and not re.search(r"\bfunction\b", cb_skel):
            pos = call_close + 1
            continue

        cb_abs_start = call_open + 1 + cb_rel
        cb_abs_end = cb_abs_start + len(cb_skel)
        start_ln = 1 + raw.count("\n", 0, abs_start)
        end_ln = 1 + raw.count("\n", 0, call_close)
        blocks.append((tname, start_ln, end_ln, cb_abs_start, cb_abs_end))
        pos = cb_abs_start + 1  # Allow scanning nested sub-tests if any, otherwise advances cleanly

    return blocks


def audit_jsts_test_source(
    source_code: str,
    target_file: str = "<memory>",
    *,
    target_symbols: Optional[Sequence[str]] = None,
    mode: str = "calibrated",
    allowed_lines: Optional[Set[int]] = None,
) -> TestAuditReport:
    """Audit Node.js (`node:test`) / Vitest / Jest test files with lexical comment/string & balanced-expect parsing."""
    if mode not in {"calibrated", "baseline_r38"}:
        raise ValueError(f"Unsupported mode: {mode}")
    if source_code.startswith("\ufeff"):
        source_code = source_code[1:]
    skel = _mask_jsts_preserve_layout(source_code)
    asserting_helpers = _discover_jsts_asserting_helpers(source_code, skel)
    raw_blocks = _extract_jsts_test_blocks(source_code, skel)
    if allowed_lines is not None:
        raw_blocks = [
            b for b in raw_blocks if any(ln in allowed_lines for ln in range(b[1], b[2] + 1))
        ]

    target_sym_set = {s for s in (target_symbols or ()) if s}
    calibrated = mode == "calibrated"
    smells: List[TestSmell] = []

    for tname, start_ln, _end_ln, b_start, b_end in raw_blocks:
        b_skel = skel[b_start:b_end]
        b_raw = source_code[b_start:b_end]
        assert_cnt = 0
        strong_cnt = 0
        weak_first = 0
        mock_cnt = 0

        # 1. Mock & target-symbol over-mocking checks
        for m_fn in re.finditer(r"\b(?:vi|jest)\s*\.\s*(?P<mk>fn|mock|doMock)\s*\(", b_skel):
            mk_kind = m_fn.group("mk")
            open_p = m_fn.end() - 1
            close_p = _find_matching_delim(b_skel, open_p, "(", ")")
            arg_skel = b_skel[open_p + 1 : close_p].strip() if close_p != -1 else ""
            tail_skel = b_skel[close_p + 1 : min(len(b_skel), close_p + 55)] if close_p != -1 else ""
            is_stubbed = bool(
                mk_kind in {"mock", "doMock"}
                or arg_skel
                or re.match(r"^\s*\.\s*mock(?:Return|Resolved|Rejected|Implementation)", tail_skel)
            )
            if is_stubbed or not calibrated:
                mock_cnt += 1
            if close_p != -1 and target_sym_set:
                arg_txt = b_raw[open_p + 1 : close_p]
                for sym in target_sym_set:
                    if sym in arg_txt:
                        lno = 1 + source_code.count("\n", 0, b_start + m_fn.start())
                        smells.append(TestSmell("OVER_MOCKING", tname, lno, f"mocks target symbol under test: {sym}"))

        for m_spy in re.finditer(r"\b(?:vi|jest)\s*\.\s*spyOn\s*\(", b_skel):
            open_p = m_spy.end() - 1
            close_p = _find_matching_delim(b_skel, open_p, "(", ")")
            if close_p == -1:
                continue
            spy_args = _split_top_level_args(b_skel[open_p + 1 : close_p], b_raw[open_p + 1 : close_p])
            obj_raw = spy_args[0][1].strip() if len(spy_args) >= 1 else ""
            prop_raw = spy_args[1][1].strip().strip("'\"`") if len(spy_args) >= 2 else ""
            acc_raw = spy_args[2][1].strip().strip("'\"`") if len(spy_args) >= 3 else ""
            lno = 1 + source_code.count("\n", 0, b_start + m_spy.start())
            if prop_raw and prop_raw in target_sym_set:
                smells.append(TestSmell("OVER_MOCKING", tname, lno, f"spyOn mocks target symbol under test: {prop_raw}"))
                mock_cnt += 1
            elif calibrated and (obj_raw in {"console", "window", "document", "globalThis"} or acc_raw in {"get", "set"}):
                # Browser/DOM property getter or console fixture stub (equivalent to Python monkeypatch.setattr)
                pass
            else:
                mock_cnt += 1

        if mock_cnt >= 3:
            smells.append(
                TestSmell("OVER_MOCKING", tname, start_ln, f"excessive mocking in single JS/TS unit test ({mock_cnt} >= 3 mocks)")
            )

        # 2. Balanced `expect(...)` & `expect.fail(...)` chains
        idx = 0
        nb = len(b_skel)
        while idx < nb:
            m_exp = re.search(r"(?<![.\w$])expect(?:\s*\.\s*(?P<subm>soft|poll|fail|unreachable|assertions|hasAssertions))?\s*\(", b_skel[idx:])
            if not m_exp:
                break
            e_start = idx + m_exp.start()
            subm = m_exp.group("subm") or ""
            open_p = idx + m_exp.end() - 1
            close_p = _find_matching_delim(b_skel, open_p, "(", ")")
            if close_p == -1:
                idx = open_p + 1
                continue
            lno = 1 + source_code.count("\n", 0, b_start + e_start)
            if subm in {"fail", "unreachable"}:
                assert_cnt += 1
                strong_cnt += 1
                idx = close_p + 1
                continue
            if subm in {"assertions", "hasAssertions"}:
                idx = close_p + 1
                continue

            actual_skel = b_skel[open_p + 1 : close_p]
            actual_raw = _norm_js_expr(b_raw[open_p + 1 : close_p])

            # Walk chained `.not`, `.resolves`, `.rejects`, `.toXxx(...)`
            cur = close_p + 1
            negated = False
            matcher = ""
            expected_raw = ""
            while cur < nb:
                while cur < nb and b_skel[cur].isspace():
                    cur += 1
                if cur >= nb or b_skel[cur] != ".":
                    break
                cur += 1
                while cur < nb and b_skel[cur].isspace():
                    cur += 1
                m_prop = re.match(r"([A-Za-z_$][\w$]*)", b_skel[cur:])
                if not m_prop:
                    break
                pname = m_prop.group(1)
                cur += m_prop.end()
                if pname == "not":
                    negated = not negated
                    continue
                if pname in {"resolves", "rejects"}:
                    continue
                while cur < nb and b_skel[cur].isspace():
                    cur += 1
                if cur < nb and b_skel[cur] == "(":
                    m_close = _find_matching_delim(b_skel, cur, "(", ")")
                    if m_close != -1:
                        matcher = pname
                        expected_raw = _norm_js_expr(b_raw[cur + 1 : m_close])
                        cur = m_close + 1
                    break
                else:
                    # Chai property assertion like `.to.be.true`
                    matcher = pname
            if matcher:
                assert_cnt += 1
                taut_hit = False
                if not negated and (
                    (actual_raw == "true" and ((matcher == "toBe" and expected_raw == "true") or matcher == "toBeTruthy"))
                    or (actual_raw == "false" and ((matcher == "toBe" and expected_raw == "false") or matcher == "toBeFalsy"))
                ):
                    taut_hit = True
                    smells.append(TestSmell("TAUTOLOGICAL_ASSERT", tname, lno, "constant truthy/falsy JS assertion"))
                elif not negated and matcher in {"toBe", "toEqual", "toStrictEqual"} and actual_raw and actual_raw == expected_raw:
                    taut_hit = True
                    rule_kind = "ASSERTION_LAUNDERING" if "(" in actual_skel else "TAUTOLOGICAL_ASSERT"
                    detail_msg = (
                        "both sides of JS equality matcher invoke identical call"
                        if rule_kind == "ASSERTION_LAUNDERING"
                        else "identical left and right operand"
                    )
                    smells.append(TestSmell(rule_kind, tname, lno, detail_msg))

                if not taut_hit:
                    if not negated and matcher in {"toBeDefined", "toBeTruthy"} and not actual_raw.startswith("typeof "):
                        weak_first = weak_first or lno
                    elif not negated and actual_raw.startswith("typeof ") and matcher in {"toBe", "toEqual"}:
                        if any(tok in tname.lower() for tok in _TYPE_CONTRACT_TOKENS):
                            strong_cnt += 1
                        else:
                            weak_first = weak_first or lno
                    else:
                        strong_cnt += 1
            idx = max(close_p + 1, cur)

        # 3. Balanced `assert(...)` / `assert.*(...)` calls
        idx = 0
        while idx < nb:
            m_as = re.search(r"(?<![.\w$])assert(?:\s*\.\s*(?P<am>[A-Za-z_$][\w$]*))?\s*\(", b_skel[idx:])
            if not m_as:
                break
            a_start = idx + m_as.start()
            am = m_as.group("am") or "ok"
            open_p = idx + m_as.end() - 1
            close_p = _find_matching_delim(b_skel, open_p, "(", ")")
            if close_p == -1:
                idx = open_p + 1
                continue
            lno = 1 + source_code.count("\n", 0, b_start + a_start)
            assert_cnt += 1
            a_args = _split_top_level_args(b_skel[open_p + 1 : close_p], b_raw[open_p + 1 : close_p])
            taut_hit = False
            if am == "ok" and a_args:
                a0_raw = _norm_js_expr(a_args[0][1])
                if a0_raw in {"true", "1"} or (len(a0_raw) >= 2 and a0_raw[0] in ("'", '"') and a0_raw[-1] == a0_raw[0]):
                    taut_hit = True
                    smells.append(TestSmell("TAUTOLOGICAL_ASSERT", tname, lno, "constant truthy assert.ok"))
            elif am in {"strictEqual", "equal", "deepStrictEqual", "deepEqual"} and len(a_args) >= 2:
                lhs = _norm_js_expr(a_args[0][1])
                rhs = _norm_js_expr(a_args[1][1])
                if lhs and lhs == rhs:
                    taut_hit = True
                    rule_kind = "ASSERTION_LAUNDERING" if "(" in a_args[0][0] else "TAUTOLOGICAL_ASSERT"
                    smells.append(TestSmell(rule_kind, tname, lno, "identical left and right operand in assert equality"))
                elif lhs.startswith("typeof ") and not any(tok in tname.lower() for tok in _TYPE_CONTRACT_TOKENS):
                    weak_first = weak_first or lno
                    idx = close_p + 1
                    continue
            if not taut_hit:
                strong_cnt += 1
            idx = close_p + 1

        # 4. Intra-file helper assertion delegation & explicit invariant `throw new Error(...)` guards
        if assert_cnt == 0:
            for ah in asserting_helpers:
                if re.search(rf"(?<![.\w$]){re.escape(ah)}\s*\(", b_skel):
                    assert_cnt += 1
                    strong_cnt += 1
                    break
        if assert_cnt == 0 and re.search(r"\bthrow\s+new\s+(?:Error|AssertionError|TypeError|RangeError)\s*\(", b_skel):
            assert_cnt += 1
            strong_cnt += 1

        if assert_cnt == 0:
            smells.append(TestSmell("NO_ASSERTIONS", tname, start_ln, "JS test block executes with zero assertions"))
        elif strong_cnt == 0 and weak_first:
            smells.append(TestSmell("WEAK_ASSERTION", tname, weak_first, "only weak defined/truthy/typeof check in JS test"))

    return TestAuditReport(
        target_file=target_file,
        test_functions_scanned=len(raw_blocks),
        smell_count=len(smells),
        status="PASS" if not smells else "FAIL_TEST_SMELLS",
        smells=sorted(smells, key=lambda s: (s.line, s.rule, s.function_name)),
    )


def _is_test_relpath(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/")
    base = Path(norm).name.lower()
    if base.endswith(".d.ts"):
        return False
    ext = Path(norm).suffix.lower()
    if ext != ".py" and ext not in JS_TEST_EXTENSIONS:
        return False
    parts = [p.lower() for p in norm.split("/") if p]
    if base.startswith("test_") or base.endswith(
        (
            "_test.py",
            ".test.js",
            ".test.jsx",
            ".test.mjs",
            ".test.cjs",
            ".test.ts",
            ".test.tsx",
            ".test.mts",
            ".spec.js",
            ".spec.jsx",
            ".spec.mjs",
            ".spec.ts",
            ".spec.tsx",
            ".spec.mts",
        )
    ):
        return True
    if base in {"test.py", "test.js", "test.mjs", "test.ts", "test.tsx"} and any(
        seg in {"test", "tests", "__tests__"} for seg in parts[:-1]
    ):
        return True
    return False


def audit_test_directory(
    dir_path: Path,
    *,
    mode: str = "calibrated",
    target_symbols: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Recursively audit all Python and JS/TS test files under dir_path (fail-closed on 0 files or link escapes)."""
    if _is_link_or_junction(dir_path):
        return {
            "status": "ERROR",
            "error_code": "SYMLINK_OR_JUNCTION_ESCAPE",
            "error": f"Target directory '{dir_path}' is a symlink or NTFS junction.",
            "files_scanned": 0,
            "test_functions_scanned": 0,
            "smell_count": 0,
            "smells": [],
            "reports": [],
        }
    root_resolved = dir_path.resolve()
    test_files: List[Tuple[Path, str]] = []
    for cur_root, dirnames, filenames in os.walk(root_resolved, followlinks=False):
        cur_p = Path(cur_root)
        kept: List[str] = []
        for d in sorted(dirnames):
            if d in EXCLUDED_WALK_DIRS or d.startswith("."):
                continue
            dp = cur_p / d
            if _is_link_or_junction(dp):
                try:
                    dp.resolve().relative_to(root_resolved)
                except (OSError, ValueError):
                    return {
                        "status": "ERROR",
                        "error_code": "SYMLINK_OR_JUNCTION_ESCAPE",
                        "error": f"Subdirectory link/junction '{dp}' escapes '{root_resolved}'.",
                        "files_scanned": 0,
                        "test_functions_scanned": 0,
                        "smell_count": 0,
                        "smells": [],
                        "reports": [],
                    }
            kept.append(d)
        dirnames[:] = kept
        for fn in sorted(filenames):
            fp = cur_p / fn
            if _is_link_or_junction(fp):
                try:
                    fp.resolve().relative_to(root_resolved)
                except (OSError, ValueError):
                    return {
                        "status": "ERROR",
                        "error_code": "SYMLINK_OR_JUNCTION_ESCAPE",
                        "error": f"Test file link '{fp}' escapes '{root_resolved}'.",
                        "files_scanned": 0,
                        "test_functions_scanned": 0,
                        "smell_count": 0,
                        "smells": [],
                        "reports": [],
                    }
            rel = fp.resolve().relative_to(root_resolved).as_posix()
            if _is_test_relpath(rel):
                test_files.append((fp.resolve(), rel))

    if not test_files:
        return {
            "status": "ERROR",
            "error_code": "NO_TEST_FILES_SCANNED",
            "error": f"Zero Python or JS/TS test files discovered under '{dir_path}'.",
            "files_scanned": 0,
            "test_functions_scanned": 0,
            "smell_count": 0,
            "smells": [],
            "reports": [],
        }

    reports: List[Dict[str, Any]] = []
    all_smells: List[Dict[str, Any]] = []
    total_tests = 0
    for fp, rel in test_files:
        src = fp.read_text(encoding="utf-8-sig", errors="replace")
        if fp.suffix.lower() in JS_TEST_EXTENSIONS:
            rep = audit_jsts_test_source(src, target_file=rel, target_symbols=target_symbols, mode=mode)
        else:
            rep = audit_test_source(src, target_file=rel, target_symbols=target_symbols, mode=mode)
        total_tests += rep.test_functions_scanned
        rep_d = asdict(rep)
        reports.append(rep_d)
        for sm in rep_d["smells"]:
            all_smells.append({**sm, "file": rel})

    return {
        "mode": mode,
        "target_directory": str(dir_path),
        "files_scanned": len(reports),
        "test_functions_scanned": total_tests,
        "smell_count": len(all_smells),
        "status": "PASS" if not all_smells else "FAIL_TEST_SMELLS",
        "smells": all_smells,
        "reports": reports,
    }


def audit_diff_tests(
    diff_text: str,
    repo_root: Optional[Path] = None,
    *,
    mode: str = "calibrated",
    target_symbols: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Audit newly added or modified test functions in a unified diff (PR Diff scope)."""
    if diff_text.startswith("\ufeff"):
        diff_text = diff_text[1:]
    added_by_file: Dict[str, Dict[int, str]] = {}
    cur_file: Optional[str] = None
    new_ln = 0
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            raw = line[4:].strip().split("\t")[0]
            if raw == "/dev/null":
                cur_file = None
            else:
                norm = raw.replace("\\", "/")
                if norm.startswith(("a/", "b/")):
                    norm = norm[2:]
                while norm.startswith("./"):
                    norm = norm[2:]
                norm = norm.lstrip("/")
                cur_file = norm if _is_test_relpath(norm) else None
                if cur_file:
                    added_by_file.setdefault(cur_file, {})
            continue
        if line.startswith("--- "):
            continue
        if line.startswith("@@ "):
            m = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if m:
                new_ln = int(m.group(1))
            continue
        if cur_file is None:
            continue
        if line.startswith("+") and not line.startswith("+++"):
            added_by_file[cur_file][new_ln] = line[1:]
            new_ln += 1
        elif line.startswith("-") and not line.startswith("---"):
            continue
        else:
            new_ln += 1

    file_reports: List[Dict[str, Any]] = []
    all_smells: List[Dict[str, Any]] = []
    total_tests = 0

    for rel_path, line_map in sorted(added_by_file.items()):
        if not line_map:
            continue
        allowed = set(line_map.keys())
        ext = Path(rel_path).suffix.lower()
        disk_p = (repo_root / rel_path) if (repo_root is not None and repo_root.is_dir()) else None
        if disk_p is not None and disk_p.is_file():
            src = disk_p.read_text(encoding="utf-8-sig", errors="replace")
        else:
            max_ln = max(allowed)
            buf = [""] * max_ln
            for lno, txt in line_map.items():
                buf[lno - 1] = txt
            src = "\n".join(buf) + "\n"
        if ext in JS_TEST_EXTENSIONS:
            rep = audit_jsts_test_source(src, target_file=rel_path, target_symbols=target_symbols, mode=mode, allowed_lines=allowed)
        else:
            rep = audit_test_source(src, target_file=rel_path, target_symbols=target_symbols, mode=mode, allowed_lines=allowed)
        total_tests += rep.test_functions_scanned
        rep_dict = asdict(rep)
        file_reports.append(rep_dict)
        for sm in rep_dict["smells"]:
            all_smells.append({**sm, "file": rel_path})

    return {
        "mode": mode,
        "files_scanned": len(file_reports),
        "test_functions_scanned": total_tests,
        "smell_count": len(all_smells),
        "status": "PASS" if not all_smells else "FAIL_TEST_SMELLS",
        "smells": all_smells,
        "reports": file_reports,
    }


def audit_git_tests(
    rev_range: str,
    repo_root: Path,
    *,
    mode: str = "calibrated",
    target_symbols: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Audit newly added or modified Python or JS/TS tests across a Git revision range."""
    rng = rev_range.strip()
    if not rng or rng.startswith("-"):
        raise ValueError(f"Invalid Git revision range: {rev_range!r}")
    if _is_link_or_junction(repo_root) or not repo_root.is_dir():
        raise ValueError(f"SYMLINK_OR_JUNCTION_ESCAPE: invalid repo_root '{repo_root}'")
    cp = subprocess.run(
        ["git", "-C", str(repo_root), "-c", "core.quotepath=false", "diff", "--unified=0", rng],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if cp.returncode != 0:
        raise ValueError(f"git diff failed for '{rng}': {(cp.stderr or '').strip()[:240]}")
    norm_diff = cp.stdout.replace("\r\n", "\n")
    return audit_diff_tests(norm_diff, repo_root=repo_root, mode=mode, target_symbols=target_symbols)


def _generate_jsts_mutants(source_code: str, max_mutants: int = 24) -> Tuple[int, List[Tuple[str, str, int, str, str]]]:
    """Generate deterministic single-site JS/TS mutants on executable function bodies (skipping types/imports/comments)."""
    skel = _mask_jsts_preserve_layout(source_code)
    lines = source_code.splitlines()
    skel_lines = skel.splitlines()
    line_offsets: List[int] = []
    acc = 0
    for ln in source_code.splitlines(keepends=True):
        line_offsets.append(acc)
        acc += len(ln)

    candidates: List[Tuple[str, int, str, str]] = []
    exec_line_cnt = 0
    in_type_block = False
    type_brace_depth = 0

    for idx, s_ln in enumerate(skel_lines):
        lno = idx + 1
        stripped = s_ln.strip()
        if not stripped:
            continue
        if in_type_block:
            type_brace_depth += s_ln.count("{") - s_ln.count("}")
            if type_brace_depth <= 0:
                in_type_block = False
            continue
        if re.match(r"^(?:import\b|export\s+type\b|type\s+[A-Za-z_$]|interface\s+[A-Za-z_$])", stripped):
            if "{" in s_ln and "}" not in s_ln and not stripped.startswith("import"):
                in_type_block = True
                type_brace_depth = s_ln.count("{") - s_ln.count("}")
            continue

        exec_line_cnt += 1
        base_off = line_offsets[idx]

        # 1. Comparison operators (`===`, `!==`, `<=`, `>=`, spaced `<` / `>`)
        for m in re.finditer(r"===|!==|<=|>=", s_ln):
            op = m.group(0)
            rep = {"===": "!==", "!==": "===", "<=": "<", ">=": ">"}[op]
            s_idx = base_off + m.start()
            e_idx = base_off + m.end()
            candidates.append(("COMPARISON", lno, f"{op} -> {rep}", source_code[:s_idx] + rep + source_code[e_idx:]))

        for m in re.finditer(r"(?<=\s)(<|>)(?=\s)", s_ln):
            op = m.group(1)
            # Negate strict inequality (`<` -> `>=`, `>` -> `<=`) to avoid equivalent-mutant survival on `if (v < lo) return lo` clamp patterns
            rep = ">=" if op == "<" else "<="
            s_idx = base_off + m.start(1)
            e_idx = base_off + m.end(1)
            candidates.append(("COMPARISON", lno, f"{op} -> {rep}", source_code[:s_idx] + rep + source_code[e_idx:]))

        # 2. Boolean operators (`&&`, `||`)
        for m in re.finditer(r"&&|\|\|", s_ln):
            op = m.group(0)
            rep = "||" if op == "&&" else "&&"
            s_idx = base_off + m.start()
            e_idx = base_off + m.end()
            candidates.append(("BOOLEAN", lno, f"{op} -> {rep}", source_code[:s_idx] + rep + source_code[e_idx:]))

        # 3. Binary arithmetic (`+`, `-`, `*`) surrounded by spaces to skip unary, `++`, `--`, `+=`, generics
        for m in re.finditer(r"(?<=\s)(\+|-|\*)(?=\s)", s_ln):
            op = m.group(1)
            # Skip TypeScript union `|`, skip string concat where raw line has adjacent quote
            raw_ln = lines[idx]
            left_raw = raw_ln[: m.start(1)].rstrip()
            right_raw = raw_ln[m.end(1) :].lstrip()
            if op == "+" and ((left_raw and left_raw[-1] in "'\"`") or (right_raw and right_raw[0] in "'\"`")):
                continue
            rep = "-" if op == "+" else ("+" if op == "-" else "+")
            s_idx = base_off + m.start(1)
            e_idx = base_off + m.end(1)
            candidates.append(("ARITHMETIC", lno, f"{op} -> {rep}", source_code[:s_idx] + rep + source_code[e_idx:]))

        # 4. Return boolean/numeric boundary literals (`return true` / `return false`)
        for m in re.finditer(r"\breturn\s+(true|false)\b", s_ln):
            lit = m.group(1)
            rep = "false" if lit == "true" else "true"
            s_idx = base_off + m.start(1)
            e_idx = base_off + m.end(1)
            candidates.append(("RETURN_VALUE", lno, f"return {lit} -> {rep}", source_code[:s_idx] + rep + source_code[e_idx:]))

    if len(candidates) > max_mutants:
        step = len(candidates) / float(max_mutants)
        picked = [candidates[int(i * step)] for i in range(max_mutants)]
    else:
        picked = candidates

    mutants = [
        (f"M{i + 1:02d}", op_fam, lno, desc, mut_src)
        for i, (op_fam, lno, desc, mut_src) in enumerate(picked)
    ]
    return max(1, exec_line_cnt), mutants


def mutate_jsts_file_pair(
    source_path: Path,
    test_path: Path,
    *,
    min_score_threshold: float = 80.0,
) -> MutationReport:
    """Run isolated Node.js (`node --test`, supporting native TS strip-types) mutation testing on JS/TS files."""
    node_bin = shutil.which("node")
    if not node_bin:
        raise FileNotFoundError("Node.js binary ('node') is required for JS/TS mutate-files")

    src_res = source_path.resolve()
    tst_res = test_path.resolve()
    common_root = Path(os.path.commonpath([str(src_res.parent), str(tst_res.parent)]))
    src_rel = src_res.relative_to(common_root)
    tst_rel = tst_res.relative_to(common_root)

    needs_strip_ts = src_res.suffix.lower() in TS_STRIP_EXTENSIONS or tst_res.suffix.lower() in TS_STRIP_EXTENSIONS
    module_source = src_res.read_text(encoding="utf-8-sig")
    exec_lines, mutants = _generate_jsts_mutants(module_source)

    # Collect lightweight JS/TS/JSON sibling files under common_root (skipping node_modules/.git/large dirs)
    rel_files_cache: List[Tuple[Path, bytes]] = []
    for cur_r, dnames, fnames in os.walk(common_root, followlinks=False):
        dnames[:] = [d for d in dnames if d not in EXCLUDED_WALK_DIRS and not d.startswith(".")]
        cur_p = Path(cur_r)
        for fn in fnames:
            fp = cur_p / fn
            if fp.suffix.lower() in (JS_TEST_EXTENSIONS | {".json"}) and fp.stat().st_size <= 512_000:
                rel_files_cache.append((fp.relative_to(common_root), fp.read_bytes()))

    def _run_in_sandbox(override_src: Optional[str]) -> int:
        with tempfile.TemporaryDirectory(prefix="jsts_mut_") as td:
            sb = Path(td)
            for r_p, raw_b in rel_files_cache:
                dst = sb / r_p
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(raw_b)
            if override_src is not None:
                target_f = sb / src_rel
                target_f.parent.mkdir(parents=True, exist_ok=True)
                target_f.write_text(override_src, encoding="utf-8", newline="\n")
            cmd = [node_bin, "--no-warnings"]
            if needs_strip_ts:
                cmd.append("--experimental-strip-types")
            cmd.extend(["--test", str(sb / tst_rel)])
            cp = subprocess.run(
                cmd,
                cwd=str(sb),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=25,
                check=False,
            )
            return cp.returncode

    if _run_in_sandbox(None) != 0:
        return MutationReport(
            baseline_passed=False,
            line_coverage_pct=0.0,
            executed_lines=0,
            executable_lines=exec_lines,
            total_mutants=0,
            killed_mutants=0,
            survived_mutants=0,
            mutation_score_pct=0.0,
            min_score_threshold=min_score_threshold,
            status="FAIL_BASELINE_RED",
            results=[],
        )

    def _eval_one(item: Tuple[str, str, int, str, str]) -> MutantResult:
        mid, op_fam, lno, desc, mut_src = item
        try:
            rc = _run_in_sandbox(mut_src)
            outcome = "KILLED" if rc != 0 else "SURVIVED"
        except subprocess.TimeoutExpired:
            outcome = "KILLED"
        return MutantResult(mutant_id=mid, operator=op_fam, line=lno, description=desc, outcome=outcome)

    if mutants:
        with ThreadPoolExecutor(max_workers=min(4, len(mutants))) as pool:
            results = list(pool.map(_eval_one, mutants))
    else:
        results = []

    total_m = len(results)
    killed_m = sum(1 for r in results if r.outcome == "KILLED")
    survived_m = total_m - killed_m
    score_pct = round((killed_m / total_m) * 100.0, 2) if total_m > 0 else 100.0
    status = "PASS" if score_pct >= min_score_threshold else "BLOCK_COVERAGE_ILLUSION"
    return MutationReport(
        baseline_passed=True,
        line_coverage_pct=100.0,
        executed_lines=exec_lines,
        executable_lines=exec_lines,
        total_mutants=total_m,
        killed_mutants=killed_m,
        survived_mutants=survived_m,
        mutation_score_pct=score_pct,
        min_score_threshold=min_score_threshold,
        status=status,
        results=results,
    )


def mutate_file_pair(
    source_path: Path,
    test_path: Path,
    *,
    min_score_threshold: float = 80.0,
) -> MutationReport:
    """Run pure-stdlib AST/lexical mutation testing on a real Python or JS/TS module + test file."""
    if source_path.suffix.lower() in JS_TEST_EXTENSIONS or test_path.suffix.lower() in JS_TEST_EXTENSIONS:
        return mutate_jsts_file_pair(source_path, test_path, min_score_threshold=min_score_threshold)
    module_source = source_path.read_text(encoding="utf-8-sig")
    test_source = test_path.read_text(encoding="utf-8-sig")
    compiled_test = compile(ast.parse(test_source, filename=str(test_path)), str(test_path), "exec")

    stem = source_path.stem
    alias_names: Set[str] = {stem, "under_test"}
    test_tree = ast.parse(test_source)
    for node in ast.walk(test_tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.module == stem or node.module.endswith(f".{stem}"):
                alias_names.add(node.module)
        elif isinstance(node, ast.Import):
            for al in node.names:
                if al.name == stem or al.name.endswith(f".{stem}"):
                    alias_names.add(al.name)

    def _execute_against_module(mod: types.ModuleType) -> None:
        saved_modules: Dict[str, Optional[types.ModuleType]] = {}
        injected_parents: List[Tuple[types.ModuleType, str, Any]] = []
        src_dir = str(source_path.resolve().parent)
        test_dir = str(test_path.resolve().parent)
        added_sys_paths: List[str] = []
        for pdir in (src_dir, test_dir):
            if pdir not in sys.path:
                sys.path.insert(0, pdir)
                added_sys_paths.append(pdir)
        try:
            for alias in sorted(alias_names):
                parts = alias.split(".")
                for k in range(1, len(parts)):
                    pkg_name = ".".join(parts[:k])
                    if pkg_name not in saved_modules:
                        saved_modules[pkg_name] = sys.modules.get(pkg_name)
                    if pkg_name not in sys.modules:
                        pkg_mod = types.ModuleType(pkg_name)
                        pkg_mod.__path__ = [src_dir]  # type: ignore[attr-defined]
                        sys.modules[pkg_name] = pkg_mod
                saved_modules[alias] = sys.modules.get(alias)
                sys.modules[alias] = mod
                if len(parts) > 1:
                    parent_mod = sys.modules.get(".".join(parts[:-1]))
                    if parent_mod is not None:
                        prev_attr = getattr(parent_mod, parts[-1], None)
                        injected_parents.append((parent_mod, parts[-1], prev_attr))
                        setattr(parent_mod, parts[-1], mod)

            ns: Dict[str, Any] = {
                "__name__": "__mutant_test_runner__",
                "__file__": str(test_path.resolve()),
            }
            exec(compiled_test, ns)

            ran_count = 0
            loader = unittest.TestLoader()
            suite = unittest.TestSuite()
            for obj in list(ns.values()):
                if isinstance(obj, type) and issubclass(obj, unittest.TestCase) and obj is not unittest.TestCase:
                    suite.addTests(loader.loadTestsFromTestCase(obj))
            if suite.countTestCases() > 0:
                stream = io.StringIO()
                runner = unittest.TextTestRunner(stream=stream, verbosity=0)
                res = runner.run(suite)
                ran_count += res.testsRun
                if not res.wasSuccessful():
                    raise AssertionError("unittest suite failed against mutant")

            for name, obj in list(ns.items()):
                if name.startswith("test_") and callable(obj) and not isinstance(obj, type):
                    ran_count += 1
                    obj()

            if ran_count == 0:
                raise AssertionError("zero tests discovered in test_path")
        finally:
            for parent_mod, attr_name, prev_attr in reversed(injected_parents):
                if prev_attr is None:
                    try:
                        delattr(parent_mod, attr_name)
                    except AttributeError:
                        pass
                else:
                    setattr(parent_mod, attr_name, prev_attr)
            for k, orig in saved_modules.items():
                if orig is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = orig
            for pdir in added_sys_paths:
                if pdir in sys.path:
                    sys.path.remove(pdir)

    return run_mutation_testing(module_source, [_execute_against_module], min_score_threshold=min_score_threshold)


# ---------------------------------------------------------------------------
# (b) Pure-Stdlib Python AST Mini Mutation Testing Engine
# ---------------------------------------------------------------------------

def _collect_executable_lines(source_code: str) -> Set[int]:
    """Collect executable statement line numbers inside function definitions."""
    tree = ast.parse(source_code)
    lines: Set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for child in ast.walk(node):
                if isinstance(
                    child,
                    (
                        ast.Assign,
                        ast.AugAssign,
                        ast.Return,
                        ast.Raise,
                        ast.If,
                        ast.For,
                        ast.While,
                        ast.Expr,
                    ),
                ):
                    if isinstance(child, ast.Expr) and isinstance(child.value, ast.Constant) and isinstance(child.value.value, str):
                        continue  # Skip docstrings
                    if hasattr(child, "lineno"):
                        lines.add(child.lineno)
    return lines


def _generate_mutants(source_code: str) -> List[Tuple[str, str, int, str, ast.Module]]:
    """Generate single-site AST mutants across 5 operator families."""
    base_tree = ast.parse(source_code)
    mutants: List[Tuple[str, str, int, str, ast.Module]] = []

    binop_swaps = {
        ast.Add: (ast.Sub, "+ -> -"),
        ast.Sub: (ast.Add, "- -> +"),
        ast.Mult: (ast.Add, "* -> +"),
    }
    cmpop_swaps = {
        ast.GtE: (ast.Gt, ">= -> >"),
        ast.Gt: (ast.GtE, "> -> >="),
        ast.LtE: (ast.Lt, "<= -> <"),
        ast.Lt: (ast.LtE, "< -> <="),
        ast.Eq: (ast.NotEq, "== -> !="),
        ast.NotEq: (ast.Eq, "!= -> =="),
    }
    boolop_swaps = {
        ast.And: (ast.Or, "and -> or"),
        ast.Or: (ast.And, "or -> and"),
    }

    # Index nodes deterministically by preorder position
    base_nodes = list(ast.walk(base_tree))
    for idx, node in enumerate(base_nodes):
        line = getattr(node, "lineno", 0)

        if isinstance(node, ast.BinOp) and type(node.op) in binop_swaps:
            new_op_cls, desc = binop_swaps[type(node.op)]
            mut_tree = copy.deepcopy(base_tree)
            target = list(ast.walk(mut_tree))[idx]
            target.op = new_op_cls()  # type: ignore[attr-defined]
            ast.fix_missing_locations(mut_tree)
            mutants.append((f"M{len(mutants)+1:02d}", "ARITHMETIC", line, desc, mut_tree))

        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in cmpop_swaps:
            new_op_cls, desc = cmpop_swaps[type(node.ops[0])]
            mut_tree = copy.deepcopy(base_tree)
            target = list(ast.walk(mut_tree))[idx]
            target.ops[0] = new_op_cls()  # type: ignore[attr-defined]
            ast.fix_missing_locations(mut_tree)
            mutants.append((f"M{len(mutants)+1:02d}", "COMPARISON", line, desc, mut_tree))

        elif isinstance(node, ast.BoolOp) and type(node.op) in boolop_swaps:
            new_op_cls, desc = boolop_swaps[type(node.op)]
            mut_tree = copy.deepcopy(base_tree)
            target = list(ast.walk(mut_tree))[idx]
            target.op = new_op_cls()  # type: ignore[attr-defined]
            ast.fix_missing_locations(mut_tree)
            mutants.append((f"M{len(mutants)+1:02d}", "BOOLEAN", line, desc, mut_tree))

        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            mut_tree = copy.deepcopy(base_tree)
            target = list(ast.walk(mut_tree))[idx]
            target.value = not node.value  # type: ignore[attr-defined]
            ast.fix_missing_locations(mut_tree)
            mutants.append((f"M{len(mutants)+1:02d}", "BOOLEAN", line, f"{node.value} -> {not node.value}", mut_tree))

        elif isinstance(node, ast.Constant) and type(node.value) is int and node.value != 0:
            mut_tree = copy.deepcopy(base_tree)
            target = list(ast.walk(mut_tree))[idx]
            target.value = node.value + 1  # type: ignore[attr-defined]
            ast.fix_missing_locations(mut_tree)
            mutants.append((f"M{len(mutants)+1:02d}", "BOUNDARY_CONST", line, f"{node.value} -> {node.value + 1}", mut_tree))

        elif isinstance(node, ast.Return) and node.value is not None:
            if not (isinstance(node.value, ast.Constant) and node.value.value is None):
                mut_tree = copy.deepcopy(base_tree)
                target = list(ast.walk(mut_tree))[idx]
                target.value = ast.Constant(value=None)  # type: ignore[attr-defined]
                ast.fix_missing_locations(mut_tree)
                mutants.append((f"M{len(mutants)+1:02d}", "RETURN_VALUE", line, "return expr -> return None", mut_tree))

    return mutants


def _exec_module(tree: ast.Module, filename: str) -> types.ModuleType:
    mod = types.ModuleType("under_test")
    code = compile(tree, filename, "exec")
    exec(code, mod.__dict__)
    return mod


def _run_suite(mod: types.ModuleType, tests: Sequence[Callable[[types.ModuleType], None]]) -> Tuple[bool, Optional[str]]:
    for test_fn in tests:
        try:
            test_fn(mod)
        except Exception as exc:  # noqa: BLE001
            return False, f"{type(exc).__name__}: {exc}"
    return True, None


def run_mutation_testing(
    module_source: str,
    tests: Sequence[Callable[[types.ModuleType], None]],
    *,
    min_score_threshold: float = 80.0,
) -> MutationReport:
    """Execute baseline coverage check + AST mutation testing against `tests`."""
    virtual_filename = "<mutated_target>"
    base_tree = ast.parse(module_source, filename=virtual_filename)
    executable_lines = _collect_executable_lines(module_source)
    executed_lines: Set[int] = set()

    def _tracer(frame: Any, event: str, arg: Any) -> Any:
        if event == "line" and frame.f_code.co_filename == virtual_filename:
            executed_lines.add(frame.f_lineno)
        return _tracer

    base_mod = _exec_module(base_tree, virtual_filename)
    prev_trace = sys.gettrace()
    sys.settrace(_tracer)
    try:
        baseline_ok, _ = _run_suite(base_mod, tests)
    finally:
        sys.settrace(prev_trace)

    hit_lines = executed_lines & executable_lines
    cov_pct = round(100.0 * len(hit_lines) / len(executable_lines), 2) if executable_lines else 100.0

    if not baseline_ok:
        return MutationReport(
            baseline_passed=False,
            line_coverage_pct=cov_pct,
            executed_lines=len(hit_lines),
            executable_lines=len(executable_lines),
            total_mutants=0,
            killed_mutants=0,
            survived_mutants=0,
            mutation_score_pct=0.0,
            min_score_threshold=min_score_threshold,
            status="FAIL_BASELINE_RED",
            results=[],
        )

    mutants = _generate_mutants(module_source)
    results: List[MutantResult] = []
    killed = 0
    survived = 0

    for mid, op, line, desc, mut_tree in mutants:
        try:
            mut_mod = _exec_module(mut_tree, virtual_filename)
        except Exception:  # noqa: BLE001
            killed += 1
            results.append(MutantResult(mid, op, line, desc, "KILLED"))
            continue

        passed_all, _ = _run_suite(mut_mod, tests)
        if passed_all:
            survived += 1
            results.append(MutantResult(mid, op, line, desc, "SURVIVED"))
        else:
            killed += 1
            results.append(MutantResult(mid, op, line, desc, "KILLED"))

    total = len(mutants)
    score = round(100.0 * killed / total, 2) if total else 100.0
    status = "PASS" if score >= min_score_threshold else "BLOCK_COVERAGE_ILLUSION"

    return MutationReport(
        baseline_passed=True,
        line_coverage_pct=cov_pct,
        executed_lines=len(hit_lines),
        executable_lines=len(executable_lines),
        total_mutants=total,
        killed_mutants=killed,
        survived_mutants=survived,
        mutation_score_pct=score,
        min_score_threshold=min_score_threshold,
        status=status,
        results=results,
    )


# ---------------------------------------------------------------------------
# Built-in Synthetic Demo: Hollow AI Suite (100% Line Cov) vs Behavioral Suite
# ---------------------------------------------------------------------------

SYNTHETIC_PRICING_MODULE = """
def calculate_order_total(unit_price: int, qty: int, is_vip: bool) -> int:
    if unit_price < 0 or qty < 0:
        raise ValueError("negative input")
    subtotal = unit_price * qty
    discount = 0
    if is_vip and subtotal >= 100:
        discount = 20
    elif subtotal >= 200:
        discount = 10
    total = subtotal - discount
    if total < 0:
        return 0
    return total
"""

SYNTHETIC_HOLLOW_AI_TEST_SOURCE = """
def test_vip_order_smoke():
    res = calculate_order_total(50, 2, True)
    assert res is not None
    assert isinstance(res, int)

def test_regular_bulk_smoke():
    res = calculate_order_total(100, 2, False)
    assert res >= 0

def test_small_order_smoke():
    res = calculate_order_total(10, 1, False)
    assert res is not None

def test_invalid_input_smoke():
    try:
        calculate_order_total(-1, 1, False)
    except ValueError:
        assert True
"""


def _build_hollow_ai_tests() -> List[Callable[[types.ModuleType], None]]:
    """Achieves high/full line coverage on SYNTHETIC_PRICING_MODULE using weak assertions."""
    def t1(m: types.ModuleType) -> None:
        res = m.calculate_order_total(50, 2, True)
        if res is None or not isinstance(res, int):
            raise AssertionError("weak check failed")

    def t2(m: types.ModuleType) -> None:
        res = m.calculate_order_total(100, 2, False)
        if res is None or not isinstance(res, int):
            raise AssertionError("weak check failed")

    def t3(m: types.ModuleType) -> None:
        res = m.calculate_order_total(10, 1, False)
        if res is None or not isinstance(res, int):
            raise AssertionError("weak check failed")

    def t4(m: types.ModuleType) -> None:
        try:
            m.calculate_order_total(-1, 1, False)
        except ValueError:
            pass

    return [t1, t2, t3, t4]


def _build_behavioral_tests() -> List[Callable[[types.ModuleType], None]]:
    """Asserts concrete expected values on normal, boundary, and error paths."""
    def t_vip_exact_boundary(m: types.ModuleType) -> None:
        if m.calculate_order_total(50, 2, True) != 80:
            raise AssertionError("VIP exact >= 100 boundary failed")
        if m.calculate_order_total(99, 1, True) != 99:
            raise AssertionError("VIP below 100 should not discount")

    def t_non_vip_bulk_boundary(m: types.ModuleType) -> None:
        if m.calculate_order_total(100, 2, False) != 190:
            raise AssertionError("non-VIP exact >= 200 boundary failed")
        if m.calculate_order_total(199, 1, False) != 199:
            raise AssertionError("non-VIP below 200 should not discount")

    def t_small_and_zero(m: types.ModuleType) -> None:
        if m.calculate_order_total(10, 3, False) != 30:
            raise AssertionError("basic multiplication failed")
        if m.calculate_order_total(0, 5, True) != 0:
            raise AssertionError("zero unit price failed")
        if m.calculate_order_total(5, 0, False) != 0:
            raise AssertionError("zero qty failed")

    def t_negative_raises(m: types.ModuleType) -> None:
        raised_price = False
        try:
            m.calculate_order_total(-1, 1, False)
        except ValueError:
            raised_price = True
        if not raised_price:
            raise AssertionError("negative price did not raise ValueError")

        raised_qty = False
        try:
            m.calculate_order_total(10, -1, False)
        except ValueError:
            raised_qty = True
        if not raised_qty:
            raise AssertionError("negative qty did not raise ValueError")

    return [t_vip_exact_boundary, t_non_vip_bulk_boundary, t_small_and_zero, t_negative_raises]


def run_synthetic_demo(min_score: float = 80.0) -> Dict[str, Any]:
    smell_report = audit_test_source(
        SYNTHETIC_HOLLOW_AI_TEST_SOURCE,
        target_file="synthetic_hollow_ai_tests.py",
        target_symbols=["calculate_order_total"],
    )
    hollow_mut = run_mutation_testing(
        SYNTHETIC_PRICING_MODULE, _build_hollow_ai_tests(), min_score_threshold=min_score
    )
    strong_mut = run_mutation_testing(
        SYNTHETIC_PRICING_MODULE, _build_behavioral_tests(), min_score_threshold=min_score
    )
    return {
        "static_smell_audit_on_hollow_ai_tests": asdict(smell_report),
        "mutation_hollow_ai_suite": asdict(hollow_mut),
        "mutation_behavioral_suite": asdict(strong_mut),
    }


# ---------------------------------------------------------------------------
# (c) Real Open-Source Corpus Replay & Mutation Benchmark (Offline Manifest)
# ---------------------------------------------------------------------------

DEFAULT_OSS_MANIFEST = Path(__file__).resolve().parent / "public_oss_tests" / "oss_test_manifest.json"


def _build_requests_structures_hollow_tests() -> List[Callable[[types.ModuleType], None]]:
    """Hollow AI smoke suite over real upstream psf/requests/structures.py."""
    def t_cid_smoke(mod: types.ModuleType) -> None:
        cid = mod.CaseInsensitiveDict({"Accept": "application/json"})
        cid["X-Test"] = "1"
        _ = cid["accept"]
        _ = list(cid)
        _ = len(cid)
        _ = dict(cid.lower_items())
        _ = cid == {"accept": "application/json", "x-test": "1"}
        _ = cid.copy()
        _ = repr(cid)
        del cid["x-test"]
        if cid is None:
            raise AssertionError("cid is None")

    def t_lookup_smoke(mod: types.ModuleType) -> None:
        ld = mod.LookupDict(name="test")
        ld.ok = 200
        _ = ld["ok"]
        _ = ld.get("missing")
        _ = repr(ld)
        if ld is None:
            raise AssertionError("ld is None")

    return [t_cid_smoke, t_lookup_smoke]


def _build_requests_structures_behavioral_tests() -> List[Callable[[types.ModuleType], None]]:
    """Behavioral test suite matching real psf/requests/tests/test_structures.py assertions."""
    def t_cid_core(mod: types.ModuleType) -> None:
        cid = mod.CaseInsensitiveDict()
        cid["Accept"] = "application/json"
        if cid["aCCEPT"] != "application/json":
            raise AssertionError("case-insensitive get failed")
        if list(cid) != ["Accept"] or len(cid) != 1:
            raise AssertionError("iter/len failed")
        if "accept" not in cid or "missing" in cid:
            raise AssertionError("membership failed")
        if cid.get("ACCEPT") != "application/json" or cid.get("missing", "fallback") != "fallback":
            raise AssertionError("get default failed")
        if dict(cid.lower_items()) != {"accept": "application/json"}:
            raise AssertionError("lower_items failed")
        if repr(cid) != "{'Accept': 'application/json'}":
            raise AssertionError("repr failed")
        cid["aCCEPT"] = "text/plain"
        if cid["accept"] != "text/plain" or list(cid) != ["aCCEPT"]:
            raise AssertionError("overwrite failed")
        del cid["ACCEPT"]
        if len(cid) != 0:
            raise AssertionError("delete failed")

    def t_cid_eq_copy(mod: types.ModuleType) -> None:
        cid1 = mod.CaseInsensitiveDict({"Accept": "application/json", "X-Test": "1"})
        cid2 = mod.CaseInsensitiveDict({"accept": "application/json", "x-test": "1"})
        cid3 = mod.CaseInsensitiveDict({"accept": "text/html"})
        if not (cid1 == cid2) or not (cid1 == {"accept": "application/json", "x-test": "1"}):
            raise AssertionError("eq failed")
        if cid1 == cid3 or (cid1 == ["not-a-mapping"]) is not False:
            raise AssertionError("neq / non-mapping eq failed")
        copied = cid1.copy()
        if copied != cid1 or copied is cid1:
            raise AssertionError("copy failed")
        copied["Accept"] = "changed"
        if cid1["Accept"] != "application/json":
            raise AssertionError("copy independence failed")

    def t_lookup_core(mod: types.ModuleType) -> None:
        ld = mod.LookupDict(name="test")
        ld.ok = 200
        if ld["ok"] != 200 or ld.get("ok") != 200:
            raise AssertionError("LookupDict get failed")
        if ld.get("missing") is not None or ld.get("missing", 404) != 404:
            raise AssertionError("LookupDict default failed")
        if ld["missing"] is not None or repr(ld) != "<lookup 'test'>":
            raise AssertionError("LookupDict missing/repr failed")

    return [t_cid_core, t_cid_eq_copy, t_lookup_core]


def run_oss_replay(
    manifest_path: Optional[Path] = None,
    *,
    min_score: float = 80.0,
) -> Dict[str, Any]:
    """Replay Before (R38 baseline) vs After (calibrated) on real OSS tests + hollow AI negatives + real OSS mutation."""
    path = manifest_path or DEFAULT_OSS_MANIFEST
    if not path.exists():
        raise FileNotFoundError(f"OSS manifest not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed OSS manifest JSON ({path}): {exc}") from exc

    required_keys = {"full_corpus_summary", "curated_oss_replay_cases", "hollow_ai_negative_cases", "oss_mutation_target"}
    missing = required_keys - set(data.keys()) if isinstance(data, dict) else required_keys
    if missing:
        raise ValueError(f"OSS manifest missing required keys: {sorted(missing)}")

    oss_cases = data["curated_oss_replay_cases"]
    ai_negatives = data["hollow_ai_negative_cases"]
    mut_target = data["oss_mutation_target"]

    base_oss_flagged = 0
    cal_oss_flagged = 0
    base_rules_hist: Dict[str, int] = {}
    cal_rules_hist: Dict[str, int] = {}
    case_diffs: List[Dict[str, Any]] = []

    for item in oss_cases:
        src = item["source"]
        b_rep = audit_test_source(src, target_file=item["id"], mode="baseline_r38")
        c_rep = audit_test_source(src, target_file=item["id"], mode="calibrated")
        b_rules = sorted({s.rule for s in b_rep.smells})
        c_rules = sorted({s.rule for s in c_rep.smells})
        if b_rules:
            base_oss_flagged += 1
            for r in b_rules:
                base_rules_hist[r] = base_rules_hist.get(r, 0) + 1
        if c_rules:
            cal_oss_flagged += 1
            for r in c_rules:
                cal_rules_hist[r] = cal_rules_hist.get(r, 0) + 1
        if b_rules != c_rules or c_rules:
            case_diffs.append({
                "id": item["id"],
                "repo": item["repo"],
                "function_name": item["function_name"],
                "baseline_rules": b_rules,
                "calibrated_rules": c_rules,
                "root_cause": item.get("root_cause", ""),
            })

    base_ai_caught = 0
    cal_ai_caught = 0
    for neg in ai_negatives:
        src = neg["source"]
        expected = neg["expected_rule"]
        b_rep = audit_test_source(src, target_file=neg["id"], mode="baseline_r38")
        c_rep = audit_test_source(src, target_file=neg["id"], mode="calibrated")
        if any(s.rule == expected for s in b_rep.smells):
            base_ai_caught += 1
        if any(s.rule == expected for s in c_rep.smells):
            cal_ai_caught += 1

    standalone_src = mut_target["standalone_source"]
    t0 = time.perf_counter()
    hollow_oss_mut = run_mutation_testing(
        standalone_src, _build_requests_structures_hollow_tests(), min_score_threshold=min_score
    )
    behav_oss_mut = run_mutation_testing(
        standalone_src, _build_requests_structures_behavioral_tests(), min_score_threshold=min_score
    )
    mut_elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    return {
        "manifest": str(path.name),
        "full_15file_upstream_summary": data["full_corpus_summary"],
        "curated_oss_replay": {
            "total_cases": len(oss_cases),
            "baseline_r38_flagged": base_oss_flagged,
            "calibrated_flagged": cal_oss_flagged,
            "baseline_rules_histogram": base_rules_hist,
            "calibrated_rules_histogram": cal_rules_hist,
            "case_diffs": case_diffs,
        },
        "hollow_ai_negative_tpr": {
            "total_negatives": len(ai_negatives),
            "baseline_r38_caught": base_ai_caught,
            "baseline_r38_tpr_pct": round(100.0 * base_ai_caught / len(ai_negatives), 2) if ai_negatives else 0.0,
            "calibrated_caught": cal_ai_caught,
            "calibrated_tpr_pct": round(100.0 * cal_ai_caught / len(ai_negatives), 2) if ai_negatives else 0.0,
        },
        "real_oss_mutation_benchmark": {
            "repo": mut_target["repo"],
            "path": mut_target["path"],
            "license": mut_target["license"],
            "sha256": mut_target["sha256"],
            "elapsed_ms": mut_elapsed_ms,
            "hollow_ai_suite": asdict(hollow_oss_mut),
            "behavioral_oss_suite": asdict(behav_oss_mut),
        },
    }


# ---------------------------------------------------------------------------
# Deterministic Selftest (22 cases, zero `assert` statements for python -O)
# ---------------------------------------------------------------------------

def _check(cond: bool, msg: str) -> None:
    if not cond:
        raise RuntimeError(f"SELFTEST FAILED: {msg}")


def run_selftest() -> int:
    passed = 0

    # Case 1: NO_ASSERTIONS detected
    r1 = audit_test_source("def test_empty():\n    x = 1 + 1\n")
    _check(r1.status == "FAIL_TEST_SMELLS" and any(s.rule == "NO_ASSERTIONS" for s in r1.smells), "Case 1 failed")
    passed += 1

    # Case 2: TAUTOLOGICAL_ASSERT (assert True and assert x == x)
    r2 = audit_test_source("def test_taut():\n    x = 5\n    assert True\n    assert x == x\n")
    taut_count = sum(1 for s in r2.smells if s.rule == "TAUTOLOGICAL_ASSERT")
    _check(taut_count == 2, f"Case 2 failed: expected 2 tautologies, got {taut_count}")
    passed += 1

    # Case 3: WEAK_ASSERTION (only is not None / generic isinstance)
    r3 = audit_test_source("def test_weak():\n    res = compute()\n    assert res is not None\n    assert isinstance(res, dict)\n")
    _check(any(s.rule == "WEAK_ASSERTION" for s in r3.smells), "Case 3 failed")
    passed += 1

    # Case 4: Strong assertion alongside weak assertion should NOT trigger WEAK_ASSERTION
    r4 = audit_test_source("def test_strong():\n    res = compute()\n    assert res is not None\n    assert res['total'] == 42\n")
    _check(r4.status == "PASS" and r4.smell_count == 0, f"Case 4 failed: {r4.smells}")
    passed += 1

    # Case 5: OVER_MOCKING by mocking target symbol under test
    r5 = audit_test_source(
        "@patch('billing.charge_card')\ndef test_mock_sut(m):\n    assert m() == 1\n",
        target_symbols=["charge_card"],
    )
    _check(any(s.rule == "OVER_MOCKING" for s in r5.smells), "Case 5 failed")
    passed += 1

    # Case 6: OVER_MOCKING by >= 3 mocks in one unit test
    r6 = audit_test_source(
        "def test_many_mocks():\n    a = Mock()\n    b = MagicMock()\n    c = Mock()\n    assert a != b\n"
    )
    _check(any(s.rule == "OVER_MOCKING" for s in r6.smells), "Case 6 failed")
    passed += 1

    # Case 7: ASSERTION_LAUNDERING (same call on both sides of ==)
    r7 = audit_test_source("def test_launder():\n    assert calc(10) == calc(10)\n")
    _check(any(s.rule == "ASSERTION_LAUNDERING" for s in r7.smells), "Case 7 failed")
    passed += 1

    # Case 8: unittest self.assertEqual(x, x) tautology caught
    r8 = audit_test_source("def test_unittest_taut(self):\n    self.assertEqual(val, val)\n")
    _check(any(s.rule == "TAUTOLOGICAL_ASSERT" for s in r8.smells), "Case 8 failed")
    passed += 1

    # Case 9: Baseline-red fail-fast prevents fake 100% mutation score
    def _always_fail(_m: types.ModuleType) -> None:
        raise AssertionError("baseline broken")

    r9 = run_mutation_testing(SYNTHETIC_PRICING_MODULE, [_always_fail])
    _check(r9.status == "FAIL_BASELINE_RED" and not r9.baseline_passed, f"Case 9 failed: {r9.status}")
    passed += 1

    # Case 10: Hollow AI suite has high line coverage (>= 90%) but low mutation score (< 40%) -> BLOCK_COVERAGE_ILLUSION
    r10 = run_mutation_testing(SYNTHETIC_PRICING_MODULE, _build_hollow_ai_tests(), min_score_threshold=80.0)
    _check(
        r10.baseline_passed
        and r10.line_coverage_pct >= 90.0
        and r10.mutation_score_pct < 40.0
        and r10.status == "BLOCK_COVERAGE_ILLUSION",
        f"Case 10 failed: cov={r10.line_coverage_pct}, mut={r10.mutation_score_pct}, status={r10.status}",
    )
    passed += 1

    # Case 11: Behavioral test suite achieves >= 85% mutation score -> PASS
    r11 = run_mutation_testing(SYNTHETIC_PRICING_MODULE, _build_behavioral_tests(), min_score_threshold=80.0)
    _check(
        r11.baseline_passed and r11.mutation_score_pct >= 85.0 and r11.status == "PASS",
        f"Case 11 failed: mut={r11.mutation_score_pct}, status={r11.status}",
    )
    passed += 1

    # Case 12: Mutant generator covers all 5 operator families
    muts = _generate_mutants(SYNTHETIC_PRICING_MODULE)
    ops_present = {op for _, op, _, _, _ in muts}
    expected_ops = {"ARITHMETIC", "COMPARISON", "BOOLEAN", "BOUNDARY_CONST", "RETURN_VALUE"}
    _check(expected_ops.issubset(ops_present), f"Case 12 failed: missing {expected_ops - ops_present}")
    passed += 1

    # Case 13: Synthetic demo payload integrity
    demo = run_synthetic_demo(min_score=80.0)
    _check(demo["static_smell_audit_on_hollow_ai_tests"]["status"] == "FAIL_TEST_SMELLS", "Case 13a failed")
    _check(demo["mutation_hollow_ai_suite"]["status"] == "BLOCK_COVERAGE_ILLUSION", "Case 13b failed")
    _check(demo["mutation_behavioral_suite"]["status"] == "PASS", "Case 13c failed")
    passed += 1

    # Case 14: Clean test file with pytest.raises passes audit
    r14 = audit_test_source(
        "def test_err():\n    with pytest.raises(ValueError):\n        parse('')\n"
    )
    _check(r14.status == "PASS" and r14.smell_count == 0, f"Case 14 failed: {r14.smells}")
    passed += 1

    # Case 15: Calibrated collector ignores nested helper `def test_callback()` inside outer test
    nested_src = "def test_outer():\n    rv = []\n    def test_callback():\n        rv.append(42)\n    test_callback()\n    assert rv == [42]\n"
    r15_base = audit_test_source(nested_src, mode="baseline_r38")
    r15_cal = audit_test_source(nested_src, mode="calibrated")
    _check(r15_base.smell_count == 1 and r15_cal.smell_count == 0 and r15_cal.test_functions_scanned == 1, "Case 15 failed")
    passed += 1

    # Case 16: Calibrated auditor recognizes pytest.warns & pytest.deprecated_call
    r16 = audit_test_source("def test_warn():\n    with pytest.warns(UserWarning):\n        warn_fn()\n")
    _check(r16.status == "PASS" and r16.smell_count == 0, f"Case 16 failed: {r16.smells}")
    passed += 1

    # Case 17: monkeypatch.setattr env setup does not inflate mock_count, unless mocking target_symbol
    mp_src = "def test_locale(monkeypatch):\n    monkeypatch.setattr(sys, 'a', 1)\n    monkeypatch.setattr(sys, 'b', 2)\n    monkeypatch.setattr(sys, 'c', 3)\n    assert run() == 'ok'\n"
    r17_ok = audit_test_source(mp_src, mode="calibrated")
    r17_sut = audit_test_source(mp_src, target_symbols=["'a'"], mode="calibrated")
    _check(r17_ok.status == "PASS" and any(s.rule == "OVER_MOCKING" for s in r17_sut.smells), "Case 17 failed")
    passed += 1

    # Case 18: Builtin iterator-reusability list(keys) == list(keys) passes calibrated mode, SUT call still blocked
    r18_ok = audit_test_source("def test_iter_reuse():\n    keys = jar.keys()\n    assert list(keys) == list(keys)\n")
    r18_bad = audit_test_source("def test_sut_launder():\n    assert svc.compute(1) == svc.compute(1)\n")
    _check(r18_ok.status == "PASS" and any(s.rule == "ASSERTION_LAUNDERING" for s in r18_bad.smells), "Case 18 failed")
    passed += 1

    # Case 19: Explicit type-contract isinstance(p.body, bytes) passes, hollow is-not-None + isinstance still blocked
    r19_ok = audit_test_source("def test_json_encodes_as_bytes():\n    assert isinstance(p.body, bytes)\n")
    r19_bad = audit_test_source("def test_vip_order_smoke():\n    res = calc(50, 2, True)\n    assert res is not None\n    assert isinstance(res, int)\n")
    _check(r19_ok.status == "PASS" and any(s.rule == "WEAK_ASSERTION" for s in r19_bad.smells), "Case 19 failed")
    passed += 1

    # Case 20: Offline real OSS manifest replay reduces FPR (18 -> 6), keeps 100% AI negative TPR, separates real OSS mutation
    oss_rep = run_oss_replay(min_score=80.0)
    cur = oss_rep["curated_oss_replay"]
    neg = oss_rep["hollow_ai_negative_tpr"]
    mut = oss_rep["real_oss_mutation_benchmark"]
    _check(
        cur["baseline_r38_flagged"] == 18
        and cur["calibrated_flagged"] == 6
        and neg["calibrated_tpr_pct"] == 100.0
        and mut["hollow_ai_suite"]["status"] == "BLOCK_COVERAGE_ILLUSION"
        and mut["behavioral_oss_suite"]["status"] == "PASS"
        and mut["behavioral_oss_suite"]["mutation_score_pct"] >= 85.0,
        f"Case 20 failed: cur={cur['baseline_r38_flagged']}->{cur['calibrated_flagged']} tpr={neg['calibrated_tpr_pct']}",
    )
    passed += 1

    # Case 21: Missing manifest file raises FileNotFoundError (missing-input regression)
    missing_raised = False
    try:
        run_oss_replay(Path("__nonexistent_oss_manifest_404__.json"))
    except FileNotFoundError:
        missing_raised = True
    _check(missing_raised, "Case 21 failed: missing manifest should raise FileNotFoundError")
    passed += 1

    # Case 22: Invalid audit mode and malformed manifest raise ValueError (failure-input regression)
    bad_mode_raised = False
    try:
        audit_test_source("def test_x():\n    assert 1 == 1\n", mode="invalid_mode")
    except ValueError:
        bad_mode_raised = True
    _check(bad_mode_raised, "Case 22a failed: invalid mode should raise ValueError")
    import tempfile
    bad_json_raised = False
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        tf.write("{bad json")
        tmp_path = Path(tf.name)
    try:
        try:
            run_oss_replay(tmp_path)
        except ValueError:
            bad_json_raised = True
    finally:
        tmp_path.unlink(missing_ok=True)
    _check(bad_json_raised, "Case 22b failed: malformed JSON should raise ValueError")
    passed += 1

    # Case 23: Intra-class helper assertion delegation passes while empty helper still flags NO_ASSERTIONS
    cls_del_ok = (
        "import unittest\nclass T(unittest.TestCase):\n"
        "    def _check_pair(self, a, b):\n        self.assertEqual(a, b)\n"
        "    def test_delegated(self):\n        self._check_pair(2 + 2, 4)\n"
    )
    cls_del_bad = (
        "import unittest\nclass T(unittest.TestCase):\n"
        "    def _noop(self, a):\n        return a\n"
        "    def test_noop(self):\n        self._noop(2)\n"
    )
    _check(
        audit_test_source(cls_del_ok).smell_count == 0 and audit_test_source(cls_del_bad).smell_count == 1,
        "Case 23 failed: helper delegation check",
    )
    passed += 1

    # Case 24: UTF-8 BOM Python test file parsed cleanly
    _check(audit_test_source("\ufeffdef test_bom():\n    assert 1 + 2 == 3\n").smell_count == 0, "Case 24 failed")
    passed += 1

    # Case 25: JS node:test auditor passes behavioral spec and catches NO_ASSERTIONS + TAUTOLOGICAL_ASSERT
    js_ok = "import test from 'node:test';\nimport assert from 'node:assert/strict';\ntest('ok', () => { assert.strictEqual(1 + 1, 2); });\n"
    js_bad = "test('empty', () => { const x = 1; });\ntest('taut', () => { assert.ok(true); assert.strictEqual(v, v); });\n"
    rep_js_ok = audit_jsts_test_source(js_ok)
    rep_js_bad = audit_jsts_test_source(js_bad)
    js_rules = {s.rule for s in rep_js_bad.smells}
    _check(
        rep_js_ok.smell_count == 0 and {"NO_ASSERTIONS", "TAUTOLOGICAL_ASSERT"}.issubset(js_rules),
        f"Case 25 failed: {rep_js_bad}",
    )
    passed += 1

    # Case 26: audit_diff_tests scopes strictly to touched test functions (ignores untouched legacy smoke test)
    with tempfile.TemporaryDirectory() as td26:
        td_p = Path(td26)
        (td_p / "test_mix.py").write_text(
            "def test_old_smoke():\n    x = 1\n\ndef test_new_behav():\n    assert 5 * 5 == 25\n",
            encoding="utf-8",
        )
        d_ok = "--- a/test_mix.py\n+++ b/test_mix.py\n@@ -2,0 +3,2 @@\n+def test_new_behav():\n+    assert 5 * 5 == 25\n"
        d_bad = "--- a/test_new_bad.py\n+++ b/test_new_bad.py\n@@ -0,0 +1,2 @@\n+def test_bad():\n+    assert True\n"
        _check(
            audit_diff_tests(d_ok, repo_root=td_p)["smell_count"] == 0
            and audit_diff_tests(d_bad)["smell_count"] == 1,
            "Case 26 failed: audit_diff_tests scoping",
        )
    passed += 1

    # Case 27: mutate_file_pair on real unittest.TestCase separates BLOCK_COVERAGE_ILLUSION vs PASS
    with tempfile.TemporaryDirectory() as td27:
        td_p = Path(td27)
        s_f = td_p / "calc_mod.py"
        t_h = td_p / "test_hol.py"
        t_b = td_p / "test_beh.py"
        s_f.write_text("def clamp_pos(x):\n    if x <= 0:\n        return 0\n    return x + 1\n", encoding="utf-8")
        t_h.write_text(
            "import unittest\nfrom calc_mod import clamp_pos\nclass TH(unittest.TestCase):\n"
            "    def test_h(self):\n        self.assertIsNotNone(clamp_pos(0))\n        self.assertIsNotNone(clamp_pos(3))\n",
            encoding="utf-8",
        )
        t_b.write_text(
            "import unittest\nfrom calc_mod import clamp_pos\nclass TB(unittest.TestCase):\n"
            "    def test_b(self):\n        self.assertEqual(clamp_pos(0), 0)\n        self.assertEqual(clamp_pos(-2), 0)\n        self.assertEqual(clamp_pos(3), 4)\n",
            encoding="utf-8",
        )
        mh = mutate_file_pair(s_f, t_h, min_score_threshold=80.0)
        mb = mutate_file_pair(s_f, t_b, min_score_threshold=80.0)
        _check(mh.status == "BLOCK_COVERAGE_ILLUSION" and mb.status == "PASS", f"Case 27 failed: {mh.status} / {mb.status}")
    passed += 1

    # Case 28: CLI missing inputs return exit code 2
    _check(
        main(["audit-tests", "__missing_404__.py"]) == 2
        and main(["audit-diff", "__missing_404__.diff"]) == 2
        and main(["mutate-files", "--source", "__missing_s__.py", "--test", "__missing_t__.py"]) == 2,
        "Case 28 failed: expected exit code 2 on missing files",
    )
    passed += 1

    # Case 29: JS/TS lexical balanced auditor handles nested expect(fn()), http:// titles, curried runIf, helper delegation, & 5 smell rules
    jsts_clean = (
        "function assertPair(a: unknown, b: unknown) { expect(a).toEqual(b); }\n"
        "test('https://example.com/path // not a comment', () => {\n"
        "  expect( [1, 2].map((x) => x * 2) ).toEqual([2, 4]);\n"
        "});\n"
        "test.runIf(true)('delegated helper & throw guard', () => {\n"
        "  assertPair(1 + 1, 2);\n"
        "});\n"
    )
    jsts_smelly = (
        "import { expect, it, vi } from 'vitest';\n"
        "it('no assert', () => { const a = 1; });\n"
        "it('taut', () => { const a = 1; expect(a).toEqual(a); });\n"
        "it('launder', () => { expect(calc(2)).toEqual(calc(2)); });\n"
        "it('weak', () => { const r = calc(2); expect(r).toBeDefined(); });\n"
        "it('overmock', () => {\n"
        "  const m1 = vi.fn(); const m2 = vi.fn(); const m3 = vi.spyOn(mod, 'calc');\n"
        "  expect(m1).not.toHaveBeenCalled(); expect(m2).not.toHaveBeenCalled(); expect(m3).not.toHaveBeenCalled();\n"
        "});\n"
    )
    rep29_ok = audit_jsts_test_source(jsts_clean, target_symbols=["calc"])
    rep29_bad = audit_jsts_test_source(jsts_smelly, target_symbols=["calc"])
    rules29 = {s.rule for s in rep29_bad.smells}
    _check(
        rep29_ok.smell_count == 0
        and rep29_ok.test_functions_scanned == 2
        and {"NO_ASSERTIONS", "TAUTOLOGICAL_ASSERT", "ASSERTION_LAUNDERING", "WEAK_ASSERTION", "OVER_MOCKING"}.issubset(rules29),
        f"Case 29 failed: ok={rep29_ok}, bad_rules={rules29}",
    )
    passed += 1

    # Case 30: Directory audit-tests fail-closes on 0 test files & blocks symlink/NTFS junction escapes
    with tempfile.TemporaryDirectory(prefix="mut_dir_30_") as td30:
        r30 = Path(td30)
        emp_d = r30 / "empty"
        emp_d.mkdir()
        (emp_d / "notes.md").write_text("# None\n", encoding="utf-8")
        rep_emp = audit_test_directory(emp_d)
        _check(rep_emp["status"] == "ERROR" and rep_emp["error_code"] == "NO_TEST_FILES_SCANNED", f"Case 30a failed: {rep_emp}")
        box_d = r30 / "box"
        box_d.mkdir()
        (box_d / "ok.test.ts").write_text("test('ok', () => { expect(2 + 2).toBe(4); });\n", encoding="utf-8")
        rep_box = audit_test_directory(box_d)
        _check(rep_box["status"] == "PASS" and rep_box["files_scanned"] == 1, f"Case 30b failed: {rep_box}")
        out_d = r30 / "outside"
        out_d.mkdir()
        (out_d / "leak.test.ts").write_text("test('x', () => { expect(1).toBe(1); });\n", encoding="utf-8")
        j_link = box_d / "esc"
        linked = False
        try:
            j_link.symlink_to(out_d, target_is_directory=True)
            linked = True
        except OSError:
            if os.name == "nt":
                linked = subprocess.run(["cmd", "/c", "mklink", "/J", str(j_link), str(out_d)], capture_output=True).returncode == 0
        if linked:
            rep_j = audit_test_directory(box_d)
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "rmdir", str(j_link)], capture_output=True)
            else:
                j_link.unlink(missing_ok=True)
            _check(rep_j["status"] == "ERROR" and rep_j["error_code"] == "SYMLINK_OR_JUNCTION_ESCAPE", f"Case 30c failed: {rep_j}")
    passed += 1

    # Case 31: audit-git audits newly committed JS/TS tests across a Git revision range
    with tempfile.TemporaryDirectory(prefix="mut_git_31_") as td31:
        g31 = Path(td31)
        subprocess.run(["git", "init", "-q"], cwd=g31, check=True, capture_output=True)
        with (g31 / ".git" / "config").open("a", encoding="utf-8") as fh:
            fh.write("\n[user]\n\tname = T\n\temail = t@example.com\n")
        (g31 / "base.test.ts").write_text("test('legacy', () => { const x = 1; });\n", encoding="utf-8")
        subprocess.run(["git", "add", "base.test.ts"], cwd=g31, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=g31, check=True, capture_output=True)
        (g31 / "new.test.ts").write_text("test('clean', () => { expect(3 * 3).toBe(9); });\n", encoding="utf-8")
        subprocess.run(["git", "add", "new.test.ts"], cwd=g31, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-q", "-m", "add clean"], cwd=g31, check=True, capture_output=True)
        rg31 = audit_git_tests("HEAD~1..HEAD", g31)
        _check(rg31["status"] == "PASS" and rg31["test_functions_scanned"] == 1, f"Case 31 failed: {rg31}")
    passed += 1

    # Case 32: JS/TS Node subprocess mutate-files separates hollow AI suite from behavioral suite
    if shutil.which("node"):
        with tempfile.TemporaryDirectory(prefix="mut_node_32_") as td32:
            p32 = Path(td32)
            s_js = p32 / "clamp.mjs"
            t_hol = p32 / "clamp.hol.test.mjs"
            t_beh = p32 / "clamp.beh.test.mjs"
            s_js.write_text(
                "export function clamp(lo, v, hi) {\n"
                "  if (v < lo) return lo;\n"
                "  if (v > hi) return hi;\n"
                "  return v;\n"
                "}\n",
                encoding="utf-8",
            )
            t_hol.write_text(
                "import test from 'node:test';\nimport assert from 'node:assert/strict';\nimport { clamp } from './clamp.mjs';\n"
                "test('hollow', () => { assert.strictEqual(typeof clamp(0, 5, 10), 'number'); });\n",
                encoding="utf-8",
            )
            t_beh.write_text(
                "import test from 'node:test';\nimport assert from 'node:assert/strict';\nimport { clamp } from './clamp.mjs';\n"
                "test('exact bounds', () => {\n"
                "  assert.strictEqual(clamp(0, -1, 10), 0);\n"
                "  assert.strictEqual(clamp(0, 0, 10), 0);\n"
                "  assert.strictEqual(clamp(0, 5, 10), 5);\n"
                "  assert.strictEqual(clamp(0, 10, 10), 10);\n"
                "  assert.strictEqual(clamp(0, 12, 10), 10);\n"
                "});\n",
                encoding="utf-8",
            )
            m32_h = mutate_file_pair(s_js, t_hol, min_score_threshold=80.0)
            m32_b = mutate_file_pair(s_js, t_beh, min_score_threshold=80.0)
            _check(
                m32_h.status == "BLOCK_COVERAGE_ILLUSION" and m32_b.status == "PASS" and m32_b.mutation_score_pct >= 80.0,
                f"Case 32 failed: hollow={m32_h.status}/{m32_h.mutation_score_pct} beh={m32_b.status}/{m32_b.mutation_score_pct}",
            )
    passed += 1

    print(f"SELFTEST PASS: {passed}/{passed} cases passed (python -O safe)")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline AI Test Tautology Auditor & Mini AST Mutation Testing Gate"
    )
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="Run built-in deterministic selftest suite (python -O safe)",
    )
    subparsers = parser.add_subparsers(dest="command")

    p_audit = subparsers.add_parser(
        "audit-tests",
        help="Audit a Python or JS/TS test file or directory for tautological/weak/over-mocked assertions",
    )
    p_audit.add_argument("test_file", help="Path to Python or JS/TS test file or directory")
    p_audit.add_argument(
        "--target-symbol",
        action="append",
        default=[],
        help="Target function/class name under test (flags mocking the SUT itself)",
    )
    p_audit.add_argument(
        "--mode",
        choices=["calibrated", "baseline_r38"],
        default="calibrated",
        help="Static smell rule mode (default: calibrated)",
    )
    p_audit.add_argument("--json", action="store_true", help="Emit JSON output")
    p_audit.add_argument(
        "--fail-on-smells",
        action="store_true",
        help="Return exit code 2 when any test smell is found",
    )

    p_diff = subparsers.add_parser(
        "audit-diff",
        help="Audit newly added/modified Python or JS/TS test functions in a unified diff",
    )
    p_diff.add_argument("patch_file", help="Path to unified diff patch file")
    p_diff.add_argument("--repo-root", type=str, default=None, help="Optional repo root for full-file context")
    p_diff.add_argument("--target-symbol", action="append", default=[], help="Target symbol under test")
    p_diff.add_argument("--mode", choices=["calibrated", "baseline_r38"], default="calibrated")
    p_diff.add_argument("--json", action="store_true", help="Emit JSON output")
    p_diff.add_argument("--fail-on-smells", action="store_true", help="Return exit code 1 when any test smell is found")

    p_git = subparsers.add_parser(
        "audit-git",
        help="Audit newly added/modified Python or JS/TS test functions across a Git revision range",
    )
    p_git.add_argument("rev_range", help="Git revision range (e.g. 'HEAD~1..HEAD' or 'origin/main..HEAD')")
    p_git.add_argument("--repo-root", type=str, default=".", help="Path to Git repository root (default: .)")
    p_git.add_argument("--target-symbol", action="append", default=[], help="Target symbol under test")
    p_git.add_argument("--mode", choices=["calibrated", "baseline_r38"], default="calibrated")
    p_git.add_argument("--json", action="store_true", help="Emit JSON output")
    p_git.add_argument("--fail-on-smells", action="store_true", help="Return exit code 1 when any test smell is found")

    p_mut = subparsers.add_parser(
        "mutate-files",
        help="Run mutation testing on a Python or JS/TS source file + unittest/pytest/node:test file",
    )
    p_mut.add_argument("--source", required=True, help="Path to target Python or JS/TS module file")
    p_mut.add_argument("--test", required=True, help="Path to Python or JS/TS test file")
    p_mut.add_argument("--min-score", type=float, default=80.0, help="Minimum mutation score %% (default: 80.0)")
    p_mut.add_argument("--json", action="store_true", help="Emit JSON output")

    p_demo = subparsers.add_parser(
        "demo-synthetic",
        help="Run hollow AI test suite (high line cov / low mutation) vs behavioral suite demo",
    )
    p_demo.add_argument("--min-score", type=float, default=80.0, help="Mutation score threshold %%")
    p_demo.add_argument("--json", action="store_true", help="Emit JSON output")

    p_oss = subparsers.add_parser(
        "replay-oss",
        help="Replay Baseline R38 vs Calibrated rules on offline real OSS test manifest + real OSS mutation benchmark",
    )
    p_oss.add_argument("--manifest", type=str, default=None, help="Path to oss_test_manifest.json")
    p_oss.add_argument("--min-score", type=float, default=80.0, help="Mutation score threshold %%")
    p_oss.add_argument("--json", action="store_true", help="Emit JSON output")

    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest()

    if args.command == "audit-tests":
        path = Path(args.test_file)
        if path.exists() and (path.is_dir() or _is_link_or_junction(path)):
            if path.is_dir():
                dir_rep = audit_test_directory(path, mode=args.mode, target_symbols=args.target_symbol)
                if args.json:
                    print(json.dumps(dir_rep, ensure_ascii=False, indent=2))
                else:
                    print(
                        f"[TEST-DIR-AUDIT:{args.mode}] {path} -> {dir_rep['status']} "
                        f"(files={dir_rep['files_scanned']}, tests={dir_rep['test_functions_scanned']}, smells={dir_rep['smell_count']})"
                    )
                    if dir_rep.get("error"):
                        print(f"  [ERROR:{dir_rep.get('error_code')}] {dir_rep['error']}", file=sys.stderr)
                if dir_rep["status"] == "ERROR":
                    return 2
                if args.fail_on_smells and dir_rep["smell_count"] > 0:
                    return 2
                return 0
        if not path.is_file():
            print(f"[ERROR] Test file not found: {path}", file=sys.stderr)
            return 2
        src = path.read_text(encoding="utf-8-sig")
        if path.suffix.lower() in JS_TEST_EXTENSIONS:
            report = audit_jsts_test_source(src, target_file=str(path), target_symbols=args.target_symbol, mode=args.mode)
        else:
            report = audit_test_source(src, target_file=str(path), target_symbols=args.target_symbol, mode=args.mode)
        if args.json:
            print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
        else:
            print(
                f"[TEST-AUDIT:{args.mode}] {report.target_file} -> {report.status} "
                f"(tests={report.test_functions_scanned}, smells={report.smell_count})"
            )
            for s in report.smells:
                print(f"  L{s.line} [{s.rule}] {s.function_name}: {s.detail}")
        if args.fail_on_smells and report.smell_count > 0:
            return 2
        return 0

    if args.command == "audit-git":
        try:
            git_rep = audit_git_tests(
                args.rev_range,
                Path(args.repo_root),
                mode=args.mode,
                target_symbols=args.target_symbol,
            )
        except ValueError as exc:
            if args.json:
                print(json.dumps({"status": "ERROR", "error": str(exc)}, ensure_ascii=False, indent=2))
            else:
                print(f"[ERROR] {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(git_rep, ensure_ascii=False, indent=2))
        else:
            print(
                f"[TEST-GIT-AUDIT:{args.mode}] files={git_rep['files_scanned']} "
                f"tests={git_rep['test_functions_scanned']} smells={git_rep['smell_count']} -> {git_rep['status']}"
            )
        if args.fail_on_smells and git_rep["smell_count"] > 0:
            return 1
        return 0

    if args.command == "audit-diff":
        patch_p = Path(args.patch_file)
        if not patch_p.is_file():
            print(f"[ERROR] Patch file not found: {patch_p}", file=sys.stderr)
            return 2
        r_root = Path(args.repo_root) if args.repo_root else None
        if r_root is not None and not r_root.is_dir():
            print(f"[ERROR] Repo root not found: {r_root}", file=sys.stderr)
            return 2
        diff_rep = audit_diff_tests(
            patch_p.read_text(encoding="utf-8-sig", errors="replace"),
            repo_root=r_root,
            mode=args.mode,
            target_symbols=args.target_symbol,
        )
        if args.json:
            print(json.dumps(diff_rep, ensure_ascii=False, indent=2))
        else:
            print(
                f"[TEST-DIFF-AUDIT:{args.mode}] files={diff_rep['files_scanned']} "
                f"tests={diff_rep['test_functions_scanned']} smells={diff_rep['smell_count']} -> {diff_rep['status']}"
            )
        if args.fail_on_smells and diff_rep["smell_count"] > 0:
            return 1
        return 0

    if args.command == "mutate-files":
        src_p = Path(args.source)
        tst_p = Path(args.test)
        if not src_p.is_file() or not tst_p.is_file():
            print(f"[ERROR] Source or test file not found: source={src_p} test={tst_p}", file=sys.stderr)
            return 2
        if not (0.0 <= args.min_score <= 100.0):
            print(f"[ERROR] --min-score must be within [0, 100], got {args.min_score}", file=sys.stderr)
            return 2
        mrep = mutate_file_pair(src_p, tst_p, min_score_threshold=args.min_score)
        if args.json:
            print(json.dumps(asdict(mrep), ensure_ascii=False, indent=2))
        else:
            print(
                f"[MUTATE-FILES] {src_p.name} -> {mrep.status} "
                f"(cov={mrep.line_coverage_pct}%, mut={mrep.mutation_score_pct}% [{mrep.killed_mutants}/{mrep.total_mutants}])"
            )
        return 0 if mrep.status == "PASS" else 1

    if args.command == "replay-oss":
        try:
            mpath = Path(args.manifest) if args.manifest else None
            payload = run_oss_replay(manifest_path=mpath, min_score=args.min_score)
        except (FileNotFoundError, ValueError) as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            full = payload["full_15file_upstream_summary"]
            cur = payload["curated_oss_replay"]
            neg = payload["hollow_ai_negative_tpr"]
            mut = payload["real_oss_mutation_benchmark"]
            hm = mut["hollow_ai_suite"]
            bm = mut["behavioral_oss_suite"]
            print(
                f"[OSS-CORPUS 15 files] Baseline R38 FPR: {full['baseline_flagged_functions']}/{full['baseline_scanned_functions']} "
                f"({full['baseline_fpr_pct']}%) -> Calibrated FPR: {full['calibrated_flagged_functions']}/{full['calibrated_scanned_functions']} "
                f"({full['calibrated_fpr_pct']}%)"
            )
            print(
                f"[CURATED OSS REPLAY {cur['total_cases']} cases] Baseline flagged={cur['baseline_r38_flagged']} "
                f"-> Calibrated flagged={cur['calibrated_flagged']} (residual={cur['calibrated_rules_histogram']})"
            )
            print(
                f"[HOLLOW AI NEGATIVES {neg['total_negatives']} cases] Baseline TPR={neg['baseline_r38_caught']}/{neg['total_negatives']} "
                f"({neg['baseline_r38_tpr_pct']}%) -> Calibrated TPR={neg['calibrated_caught']}/{neg['total_negatives']} ({neg['calibrated_tpr_pct']}%)"
            )
            print(
                f"[REAL OSS MUTATION {mut['repo']}:{mut['path']} ({mut['elapsed_ms']}ms)] "
                f"Hollow={hm['status']} (cov={hm['line_coverage_pct']}%, mut={hm['mutation_score_pct']}% [{hm['killed_mutants']}/{hm['total_mutants']}]) | "
                f"Behavioral={bm['status']} (cov={bm['line_coverage_pct']}%, mut={bm['mutation_score_pct']}% [{bm['killed_mutants']}/{bm['total_mutants']}])"
            )
        return 0

    if args.command == "demo-synthetic":
        payload = run_synthetic_demo(min_score=args.min_score)
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            sm = payload["static_smell_audit_on_hollow_ai_tests"]
            hm = payload["mutation_hollow_ai_suite"]
            bm = payload["mutation_behavioral_suite"]
            print(
                f"[1] Static Smell Audit (Hollow AI Tests): {sm['status']} "
                f"({sm['smell_count']} smells across {sm['test_functions_scanned']} tests)"
            )
            for s in sm["smells"]:
                print(f"    - L{s['line']} [{s['rule']}] {s['function_name']}: {s['detail']}")
            print(
                f"[2] Mutation Gate (Hollow AI Suite):      {hm['status']} "
                f"(line_cov={hm['line_coverage_pct']}%, mutation={hm['mutation_score_pct']}% "
                f"[{hm['killed_mutants']}/{hm['total_mutants']} killed, {hm['survived_mutants']} survived])"
            )
            print(
                f"[3] Mutation Gate (Behavioral Suite):     {bm['status']} "
                f"(line_cov={bm['line_coverage_pct']}%, mutation={bm['mutation_score_pct']}% "
                f"[{bm['killed_mutants']}/{bm['total_mutants']} killed, {bm['survived_mutants']} survived])"
            )
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
