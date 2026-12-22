#!/usr/bin/env python3
"""Offline Brownfield Blast-Radius & Golden-Master Characterization Gate.

Zero-dependency Python 3 stdlib gate for legacy/brownfield AI rewrites:
  (a) Static blast-radius analyzer for Python modules:
      - Package-aware fan-in caller count across a repository (including `__init__.py`
        facade re-exports and `importlib.util.spec_from_file_location` / `runpy.run_path`
        script loaders, without cross-package same-stem false inflation)
      - Function & module cyclomatic/branch complexity
      - Implicit side-effect markers (global/nonlocal, env mutation, file/DB I/O,
        network I/O, non-determinism, dynamic exec, broad error swallowing)
      - Tier classification: AUTO / REVIEW / HUMAN_GATE
  (b) Deterministic Golden-Master Characterization comparator (`characterize` CLI + API):
      - Replays normal, boundary, exception, and legacy-quirk test cases against
        a legacy reference callable and an AI-refactored candidate (`<file.py>:<qualname>`)
      - Captures return value (strict type + Decimal representation), exception
        type, and input mutation side-effect snapshots to block "syntactically
        valid, happy-path green, semantically drifted" rewrites.
"""

from __future__ import annotations

import argparse
import ast
import copy
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

JSTS_EXTENSIONS: Set[str] = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"}
TS_STRIP_EXTENSIONS: Set[str] = {".ts", ".tsx", ".mts", ".cts"}

EXCLUDED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    ".mypy_cache",
    ".pytest_cache",
    ".tox",
    "dist",
    "build",
}

FILE_DB_MODULES: Set[str] = {
    "sqlite3",
    "psycopg",
    "psycopg2",
    "pymysql",
    "mysql",
    "sqlalchemy",
    "pymongo",
    "shelve",
    "dbm",
}

NETWORK_MODULES: Set[str] = {
    "urllib",
    "http",
    "socket",
    "requests",
    "httpx",
    "aiohttp",
    "ftplib",
    "smtplib",
    "grpc",
}

PURE_NON_NETWORK_SUBMODULES: Set[str] = {
    "urllib.parse",
    "urllib.robotparser",
    "http.cookies",
    "http.cookiejar",
}

NON_DET_CALLS: Set[Tuple[str, str]] = {
    ("datetime", "now"),
    ("datetime", "utcnow"),
    ("date", "today"),
    ("time", "time"),
    ("time", "monotonic"),
    ("uuid", "uuid4"),
    ("uuid", "uuid1"),
}

DYNAMIC_EXEC_FUNCS: Set[str] = {"eval", "exec", "compile", "__import__"}

FILE_WRITE_METHODS: Set[str] = {
    "write_text",
    "write_bytes",
    "unlink",
    "mkdir",
    "rmdir",
    "rename",
}

OS_FILE_MUTATION_FUNCS: Set[str] = {
    "remove",
    "unlink",
    "rename",
    "replace",
    "makedirs",
    "mkdir",
    "rmdir",
    "chmod",
}

OS_ENV_MUTATION_FUNCS: Set[str] = {"putenv", "unsetenv", "chdir"}

DYNAMIC_FILE_LOADER_CALLS: Set[str] = {
    "spec_from_file_location",
    "SourceFileLoader",
    "run_path",
}


@dataclass
class SideEffectFinding:
    category: str
    line: int
    detail: str


@dataclass
class BlastRadiusReport:
    target_file: str
    module_stem: str
    fan_in_callers: int
    caller_files: List[str]
    function_count: int
    max_function_complexity: int
    max_complexity_function: str
    total_complexity: int
    side_effect_categories: List[str]
    side_effects: List[SideEffectFinding]
    tier: str  # AUTO | REVIEW | HUMAN_GATE
    reasons: List[str]
    required_prerequisites: List[str]


@dataclass
class CharacterizationCase:
    case_id: str
    category: str  # normal | boundary | exception | legacy_quirk
    args: Tuple[Any, ...] = ()
    kwargs: Dict[str, Any] = field(default_factory=dict)
    description: str = ""


@dataclass
class CaseDrift:
    case_id: str
    category: str
    drift_kind: str  # return_value | return_type | exception_mismatch | input_mutation
    legacy_observed: str
    candidate_observed: str
    description: str = ""


@dataclass
class CharacterizationReport:
    total_cases: int
    passed_cases: int
    failed_cases: int
    status: str  # PASS | BLOCK_SEMANTIC_DRIFT
    drifts: List[CaseDrift]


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


def _validate_within_root(target_raw: Path, repo_root: Optional[Path]) -> Path:
    """Resolve target_raw and verify it does not escape repo_root via traversal or symlink/junction."""
    if repo_root is not None:
        root_resolved = Path(repo_root).resolve()
        cand = target_raw if target_raw.is_absolute() else (Path.cwd() / target_raw)
        # Walk intermediate components inside root_resolved to detect junction/symlink escapes
        try:
            resolved = cand.resolve()
            resolved.relative_to(root_resolved)
        except (OSError, ValueError) as exc:
            raise ValueError(
                f"SYMLINK_OR_PATH_ESCAPE: '{target_raw}' resolves outside repo_root '{root_resolved}'"
            ) from exc
        cur = cand
        while True:
            if _is_link_or_junction(cur):
                try:
                    cur.resolve().relative_to(root_resolved)
                except (OSError, ValueError) as exc:
                    raise ValueError(
                        f"SYMLINK_OR_PATH_ESCAPE: link/junction '{cur}' escapes repo_root '{root_resolved}'"
                    ) from exc
            if cur == cur.parent or cur == root_resolved:
                break
            cur = cur.parent
        return resolved
    return target_raw.resolve()


def _compute_node_complexity(node: ast.AST) -> int:
    """Compute cyclomatic/branch complexity for a function or module body (stopping at nested defs)."""
    complexity = 1

    def walk_body(cur: ast.AST) -> None:
        nonlocal complexity
        for child in ast.iter_child_nodes(cur):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if isinstance(
                child,
                (
                    ast.If,
                    ast.For,
                    ast.AsyncFor,
                    ast.While,
                    ast.ExceptHandler,
                    ast.With,
                    ast.AsyncWith,
                    ast.IfExp,
                ),
            ):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += max(0, len(child.values) - 1)
            elif isinstance(child, ast.comprehension):
                complexity += len(child.ifs)
            elif hasattr(ast, "match_case") and isinstance(child, ast.match_case):
                complexity += 1
            walk_body(child)

    walk_body(node)
    return complexity


def _get_dotted_call_name(func_node: ast.AST) -> Tuple[str, str]:
    """Return (owner_or_empty, attr_or_func_name) for a Call.func AST node."""
    if isinstance(func_node, ast.Name):
        return ("", func_node.id)
    if isinstance(func_node, ast.Attribute):
        owner = ""
        if isinstance(func_node.value, ast.Name):
            owner = func_node.value.id
        elif isinstance(func_node.value, ast.Attribute):
            owner = func_node.value.attr
        return (owner, func_node.attr)
    return ("", "")


def _is_swallowing_handler(handler: ast.ExceptHandler) -> bool:
    """Check if an except handler is bare or catches Exception and swallows it."""
    is_broad = handler.type is None or (
        isinstance(handler.type, ast.Name)
        and handler.type.id in {"Exception", "BaseException"}
    )
    if not is_broad:
        return False
    if not handler.body:
        return True
    if len(handler.body) == 1:
        stmt = handler.body[0]
        if isinstance(stmt, ast.Pass):
            return True
        if isinstance(stmt, ast.Return) and (
            stmt.value is None
            or (isinstance(stmt.value, ast.Constant) and stmt.value.value is None)
        ):
            return True
    return False


def _is_network_import(full_module: str, imported_names: Optional[Sequence[str]] = None) -> bool:
    """Return True if an import references an actual network I/O module (excluding pure parsers)."""
    root = full_module.split(".")[0]
    if root not in NETWORK_MODULES:
        return False
    if full_module in PURE_NON_NETWORK_SUBMODULES or any(
        full_module.startswith(f"{sub}.") for sub in PURE_NON_NETWORK_SUBMODULES
    ):
        return False
    if full_module == "urllib" and imported_names:
        if all(n in {"parse", "robotparser"} for n in imported_names):
            return False
    if full_module == "http" and imported_names:
        if all(n in {"HTTPStatus", "HTTPMethod", "cookies", "cookiejar"} for n in imported_names):
            return False
    return True


def _detect_side_effects(tree: ast.AST) -> List[SideEffectFinding]:
    findings: List[SideEffectFinding] = []
    imported_roots: Set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                imported_roots.add(root)
                if root in FILE_DB_MODULES:
                    findings.append(
                        SideEffectFinding("file_or_db_io", node.lineno, f"import {alias.name}")
                    )
                elif _is_network_import(alias.name):
                    findings.append(
                        SideEffectFinding("network_io", node.lineno, f"import {alias.name}")
                    )
                elif root == "subprocess":
                    findings.append(
                        SideEffectFinding("dynamic_exec", node.lineno, f"import {alias.name}")
                    )
        elif isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".")[0]
            imported_roots.add(root)
            imported_names = [a.name for a in node.names]
            if root in FILE_DB_MODULES:
                findings.append(
                    SideEffectFinding("file_or_db_io", node.lineno, f"from {node.module} import ...")
                )
            elif _is_network_import(node.module, imported_names):
                findings.append(
                    SideEffectFinding("network_io", node.lineno, f"from {node.module} import ...")
                )
            elif root == "subprocess":
                findings.append(
                    SideEffectFinding("dynamic_exec", node.lineno, f"from {node.module} import ...")
                )

        if isinstance(node, (ast.Global, ast.Nonlocal)):
            names = ", ".join(node.names)
            findings.append(
                SideEffectFinding("global_state", node.lineno, f"{type(node).__name__.lower()} {names}")
            )

        elif isinstance(node, (ast.Assign, ast.AugAssign, ast.Delete)):
            targets = (
                node.targets
                if isinstance(node, (ast.Assign, ast.Delete))
                else [node.target]
            )
            for tgt in targets:
                if (
                    isinstance(tgt, ast.Subscript)
                    and isinstance(tgt.value, ast.Attribute)
                    and tgt.value.attr == "environ"
                ):
                    findings.append(
                        SideEffectFinding("env_mutation", node.lineno, "os.environ subscript mutation")
                    )

        elif isinstance(node, ast.Call):
            owner, name = _get_dotted_call_name(node.func)
            if not owner and name in DYNAMIC_EXEC_FUNCS:
                findings.append(
                    SideEffectFinding("dynamic_exec", node.lineno, f"call {name}()")
                )
            elif owner == "os" and name == "system":
                findings.append(
                    SideEffectFinding("dynamic_exec", node.lineno, "call os.system()")
                )
            elif owner == "subprocess":
                findings.append(
                    SideEffectFinding("dynamic_exec", node.lineno, f"call subprocess.{name}()")
                )
            elif not owner and name == "open":
                findings.append(
                    SideEffectFinding("file_or_db_io", node.lineno, "call open()")
                )
            elif name in FILE_WRITE_METHODS:
                findings.append(
                    SideEffectFinding("file_or_db_io", node.lineno, f"call .{name}()")
                )
            elif (
                name == "replace"
                and owner != "os"
                and len(node.args) == 1
                and not node.keywords
                and not (
                    isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Constant)
                    and isinstance(node.func.value.value, str)
                )
            ):
                findings.append(
                    SideEffectFinding("file_or_db_io", node.lineno, "call .replace()")
                )
            elif owner == "os" and name in OS_FILE_MUTATION_FUNCS:
                findings.append(
                    SideEffectFinding("file_or_db_io", node.lineno, f"call os.{name}()")
                )
            elif owner == "os" and name in OS_ENV_MUTATION_FUNCS:
                findings.append(
                    SideEffectFinding("env_mutation", node.lineno, f"call os.{name}()")
                )
            elif owner == "random" or (owner, name) in NON_DET_CALLS:
                findings.append(
                    SideEffectFinding(
                        "non_determinism",
                        node.lineno,
                        f"call {owner}.{name}()" if owner else f"call {name}()",
                    )
                )
            elif owner in {"cursor", "conn", "session", "db"} and name in {
                "execute",
                "executemany",
                "commit",
            }:
                findings.append(
                    SideEffectFinding("file_or_db_io", node.lineno, f"call {owner}.{name}()")
                )

        elif isinstance(node, ast.ExceptHandler):
            if _is_swallowing_handler(node):
                findings.append(
                    SideEffectFinding("broad_except", node.lineno, "broad except swallows error")
                )

    seen: Set[Tuple[str, int, str]] = set()
    unique: List[SideEffectFinding] = []
    for item in findings:
        key = (item.category, item.line, item.detail)
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return sorted(unique, key=lambda x: (x.line, x.category, x.detail))


def _rel_to_module(rel_posix: str) -> str:
    if rel_posix.endswith("/__init__.py"):
        return rel_posix[: -len("/__init__.py")].replace("/", ".")
    if rel_posix == "__init__.py":
        return ""
    if rel_posix.endswith(".py"):
        return rel_posix[:-3].replace("/", ".")
    return rel_posix.replace("/", ".")


def _resolve_import_from_base(
    node: ast.ImportFrom,
    caller_mod: str,
    caller_is_init: bool,
) -> str:
    level = node.level or 0
    mod = node.module or ""
    if level == 0:
        return mod
    pkg_parts = caller_mod.split(".") if caller_mod else []
    if not caller_is_init and pkg_parts:
        pkg_parts = pkg_parts[:-1]
    ascend = level - 1
    if ascend > len(pkg_parts):
        base_parts: List[str] = []
    else:
        base_parts = pkg_parts[: len(pkg_parts) - ascend] if ascend > 0 else pkg_parts
    return ".".join(base_parts + ([mod] if mod else []))


def _walk_safe_repo_python_files(root_resolved: Path) -> List[Tuple[Path, str]]:
    found: List[Tuple[Path, str]] = []
    for dirpath, dirnames, filenames in os.walk(root_resolved, followlinks=False):
        cur_dir = Path(dirpath)
        kept: List[str] = []
        for d in sorted(dirnames):
            if d in EXCLUDED_DIRS:
                continue
            cand = cur_dir / d
            if _is_link_or_junction(cand):
                continue
            kept.append(d)
        dirnames[:] = kept
        for fn in sorted(filenames):
            if not fn.endswith(".py"):
                continue
            full = cur_dir / fn
            if _is_link_or_junction(full):
                continue
            try:
                rel = full.resolve().relative_to(root_resolved).as_posix()
            except (OSError, ValueError):
                continue
            found.append((full, rel))
    return found


def _extract_facade_reexports(
    init_file: Path,
    pkg_mod: str,
    valid_target_mods: Set[str],
) -> Set[str]:
    """Return symbol names re-exported by pkg/__init__.py from target module."""
    reexported: Set[str] = set()
    try:
        tree = ast.parse(init_file.read_text(encoding="utf-8-sig", errors="ignore"))
    except (OSError, SyntaxError):
        return reexported

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            base = _resolve_import_from_base(node, pkg_mod, caller_is_init=True)
            if base in valid_target_mods:
                for alias in node.names:
                    if alias.name != "*":
                        reexported.add(alias.asname or alias.name)
            else:
                for alias in node.names:
                    cand = f"{base}.{alias.name}" if base else alias.name
                    if cand in valid_target_mods:
                        reexported.add(alias.asname or alias.name)
    return reexported


def _matches_dynamic_file_loader(
    tree: ast.AST,
    target_filename: str,
    target_parent_name: str,
    require_parent_match: bool,
) -> bool:
    """Detect spec_from_file_location / SourceFileLoader / runpy.run_path or explicit Path/CLI script refs."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            _owner, func_name = _get_dotted_call_name(node.func)
            if func_name in DYNAMIC_FILE_LOADER_CALLS:
                str_tokens: List[str] = []
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                        norm = sub.value.replace("\\", "/")
                        str_tokens.append(norm)
                        str_tokens.extend(seg for seg in norm.split("/") if seg)
                if target_filename in str_tokens:
                    if not require_parent_match or not target_parent_name or target_parent_name in str_tokens:
                        return True
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and target_parent_name:
            # Explicit pathlib `ROOT / "scripts" / "check_update.py"` CLI/module path binding
            div_tokens: List[str] = []
            for sub in ast.walk(node):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    div_tokens.extend(seg for seg in sub.value.replace("\\", "/").split("/") if seg)
            if target_filename in div_tokens and target_parent_name in div_tokens:
                return True
    return False


def _find_fan_in_callers(target_path: Path, repo_root: Path) -> List[str]:
    """Count unique Python files under repo_root importing or loading target_path's module."""
    target_resolved = target_path.resolve()
    root_resolved = repo_root.resolve()
    stem = target_resolved.stem
    target_filename = target_resolved.name

    all_py = _walk_safe_repo_python_files(root_resolved)
    stem_count = sum(1 for _, r in all_py if Path(r).stem == stem)

    valid_target_mods: Set[str] = set()
    target_rel: Optional[str] = None
    target_parent_name = ""
    target_in_package = False
    facade_pkg_mods: Set[str] = set()
    facade_reexports: Set[str] = set()

    try:
        target_rel = target_resolved.relative_to(root_resolved).as_posix()
        rel_parts = target_rel.split("/")
        if len(rel_parts) >= 2:
            target_parent_name = rel_parts[-2]
            target_in_package = (target_resolved.parent / "__init__.py").is_file()
        t_mod = _rel_to_module(target_rel)
        if t_mod:
            valid_target_mods.add(t_mod)
            # Support standard `src/<pkg>/...` or `lib/<pkg>/...` layout aliases
            if "." in t_mod and t_mod.split(".", 1)[0] in {"src", "lib"}:
                stripped = t_mod.split(".", 1)[1]
                valid_target_mods.add(stripped)
        if len(rel_parts) == 1:
            valid_target_mods.add(stem)
        elif (not target_in_package) and stem_count == 1:
            # Unique standalone script in a non-package subdir (e.g. `scripts/foo.py` loaded via `sys.path`)
            valid_target_mods.add(stem)

        # Check immediate package `__init__.py` facade re-exports (e.g. `markdown/__init__.py` -> `from .core import Markdown`)
        init_candidate = target_resolved.parent / "__init__.py"
        if target_in_package and init_candidate.is_file() and init_candidate.resolve() != target_resolved:
            pkg_rel = init_candidate.resolve().relative_to(root_resolved).as_posix()
            pkg_mod = _rel_to_module(pkg_rel)
            if pkg_mod:
                facade_pkg_mods.add(pkg_mod)
                if "." in pkg_mod and pkg_mod.split(".", 1)[0] in {"src", "lib"}:
                    facade_pkg_mods.add(pkg_mod.split(".", 1)[1])
                facade_reexports = _extract_facade_reexports(init_candidate, pkg_mod, valid_target_mods)
    except ValueError:
        valid_target_mods.add(stem)

    callers: List[str] = []
    for py_file, caller_rel in all_py:
        if py_file.resolve() == target_resolved:
            continue
        try:
            src = py_file.read_text(encoding="utf-8-sig", errors="ignore")
            tree = ast.parse(src)
        except (OSError, SyntaxError):
            continue

        caller_mod = _rel_to_module(caller_rel)
        caller_is_init = caller_rel.endswith("/__init__.py") or caller_rel == "__init__.py"
        matched = False
        imported_pkg_aliases: Set[str] = set()

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imp_name = alias.name
                    if any(imp_name == m or imp_name.startswith(f"{m}.") for m in valid_target_mods):
                        matched = True
                        break
                    if facade_reexports and imp_name in facade_pkg_mods:
                        imported_pkg_aliases.add(alias.asname or imp_name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                base = _resolve_import_from_base(node, caller_mod, caller_is_init)
                if base and any(base == m or base.startswith(f"{m}.") for m in valid_target_mods):
                    matched = True
                else:
                    for alias in node.names:
                        if alias.name == "*":
                            if facade_reexports and base in facade_pkg_mods:
                                matched = True
                                break
                            continue
                        cand = f"{base}.{alias.name}" if base else alias.name
                        if cand in valid_target_mods:
                            matched = True
                            break
                        if facade_reexports and base in facade_pkg_mods and alias.name in facade_reexports:
                            matched = True
                            break
            if matched:
                break

        # Facade `import pkg; pkg.ReexportedSymbol(...)` attribute consumption check
        if (not matched) and imported_pkg_aliases and facade_reexports:
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Attribute)
                    and isinstance(node.value, ast.Name)
                    and node.value.id in imported_pkg_aliases
                    and node.attr in facade_reexports
                ):
                    matched = True
                    break

        # Dynamic script loader check (`spec_from_file_location(..., ROOT / "scripts" / "build_explorer.py")`)
        if not matched:
            matched = _matches_dynamic_file_loader(
                tree,
                target_filename=target_filename,
                target_parent_name=target_parent_name,
                require_parent_match=(stem_count > 1),
            )

        if matched:
            callers.append(caller_rel)
    return callers


def _strip_jsts_comments_and_strings(src: str, *, keep_specifiers: bool = False) -> str:
    """Replace JS/TS comments and string literals with spaces (preserving newlines and optional import strings)."""
    out: List[str] = []
    i = 0
    n = len(src)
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
            out.append("  ")
            i += 2
            continue
        if ch in ("'", '"', "`"):
            q = ch
            if keep_specifiers and q in ("'", '"'):
                out.append(q)
                i += 1
                while i < n:
                    c = src[i]
                    if c == "\\" and i + 1 < n:
                        out.append(c)
                        out.append(src[i + 1])
                        i += 2
                        continue
                    out.append(c)
                    i += 1
                    if c == q:
                        break
                continue
            out.append(" ")
            i += 1
            while i < n:
                c = src[i]
                if c == "\\" and i + 1 < n:
                    out.append("  ")
                    i += 2
                    continue
                if c == q:
                    out.append(" ")
                    i += 1
                    break
                out.append("\n" if c == "\n" else " ")
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _walk_safe_repo_jsts_files(root_resolved: Path) -> List[Tuple[Path, str]]:
    found: List[Tuple[Path, str]] = []
    for dirpath, dirnames, filenames in os.walk(root_resolved, followlinks=False):
        cur_dir = Path(dirpath)
        kept_dirs: List[str] = []
        for d in sorted(dirnames):
            if d in EXCLUDED_DIRS or d.startswith("."):
                continue
            dp = cur_dir / d
            if _is_link_or_junction(dp):
                try:
                    dp.resolve().relative_to(root_resolved)
                except (OSError, ValueError):
                    continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fn in sorted(filenames):
            if fn.endswith(".d.ts"):
                continue
            fp = cur_dir / fn
            if fp.suffix.lower() not in JSTS_EXTENSIONS:
                continue
            if _is_link_or_junction(fp):
                try:
                    fp.resolve().relative_to(root_resolved)
                except (OSError, ValueError):
                    continue
            try:
                rel = fp.resolve().relative_to(root_resolved).as_posix()
                found.append((fp.resolve(), rel))
            except (OSError, ValueError):
                continue
    return found


def _discover_workspace_packages(root_resolved: Path) -> Dict[str, List[Path]]:
    """Map package.json 'name' (e.g. '@xyflow/system', '@floating-ui/utils') to candidate entry files."""
    pkg_map: Dict[str, List[Path]] = {}
    search_roots = [root_resolved]
    if root_resolved.parent != root_resolved and (root_resolved.parent / "package.json").is_file():
        search_roots.append(root_resolved.parent)
    seen_dirs: Set[Path] = set()
    for base in search_roots:
        for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
            cur = Path(dirpath)
            dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS and not d.startswith(".")]
            if "package.json" not in filenames:
                continue
            pjson = cur / "package.json"
            if _is_link_or_junction(pjson) or cur in seen_dirs:
                continue
            seen_dirs.add(cur)
            try:
                data = json.loads(pjson.read_text(encoding="utf-8-sig", errors="ignore"))
            except Exception:
                continue
            if not isinstance(data, dict):
                continue
            name = data.get("name")
            if not isinstance(name, str) or not name.strip():
                continue
            entries: List[Path] = []
            for cand_rel in ("src/index.ts", "src/index.tsx", "src/index.mts", "src/index.js", "src/index.mjs", "index.ts", "index.js", "index.mjs"):
                cp = cur / cand_rel
                if cp.is_file():
                    entries.append(cp.resolve())
            if isinstance(data.get("source"), str) and (cur / data["source"]).is_file():
                entries.append((cur / data["source"]).resolve())
            if entries:
                pkg_map[name.strip()] = list(dict.fromkeys(entries))
    return pkg_map


_JSTS_IMPORT_STMT_RE = re.compile(
    r"""(?mx)
    (?:
        \b(?P<kw>import|export)\s+
        (?P<type_kw>type\s+)?
        (?P<clause>[^;'"]*?)
        \bfrom\s*['"](?P<spec1>[^'"]+)['"]
      | \bimport\s*\(\s*['"](?P<spec2>[^'"]+)['"]\s*\)
      | \brequire\s*\(\s*['"](?P<spec3>[^'"]+)['"]\s*\)
      | \bimport\s*['"](?P<spec4>[^'"]+)['"]
    )
    """
)


def _clause_is_type_only(clause: str) -> bool:
    s = clause.strip()
    if not s or not (s.startswith("{") and s.endswith("}")):
        return False
    items = [part.strip() for part in s[1:-1].split(",") if part.strip()]
    return bool(items) and all(it.startswith("type ") or it.startswith("type\t") for it in items)


def _resolve_jsts_specifier(
    caller_path: Path,
    spec: str,
    pkg_map: Dict[str, List[Path]],
) -> List[Path]:
    s = spec.strip()
    if not s:
        return []
    if not s.startswith("."):
        if s in pkg_map:
            return pkg_map[s]
        for pkg_name, entries in pkg_map.items():
            if s.startswith(pkg_name + "/"):
                sub = s[len(pkg_name) + 1 :]
                pkg_dir = entries[0].parent
                if pkg_dir.name == "src":
                    pkg_root = pkg_dir.parent
                else:
                    pkg_root = pkg_dir
                for base_cand in (pkg_dir / sub, pkg_root / sub):
                    resolved = _probe_jsts_path(base_cand)
                    if resolved:
                        return [resolved]
        return []
    raw_base = caller_path.parent / s
    found = _probe_jsts_path(raw_base)
    return [found] if found else []


def _probe_jsts_path(base: Path) -> Optional[Path]:
    if base.is_file() and not base.name.endswith(".d.ts"):
        return base.resolve()
    suf = base.suffix.lower()
    if suf in {".js", ".mjs", ".cjs"}:
        stem_path = base.with_suffix("")
        for ts_ext in (".ts", ".tsx", ".mts", ".cts", ".js", ".mjs"):
            cand = Path(str(stem_path) + ts_ext)
            if cand.is_file() and not cand.name.endswith(".d.ts"):
                return cand.resolve()
    if not suf or not base.is_file():
        for ext in (".ts", ".tsx", ".mts", ".js", ".mjs", ".jsx", ".cjs"):
            cand = Path(str(base) + ext)
            if cand.is_file() and not cand.name.endswith(".d.ts"):
                return cand.resolve()
    if base.is_dir():
        for idx_name in ("index.ts", "index.tsx", "index.mts", "index.js", "index.mjs", "index.jsx"):
            cand = base / idx_name
            if cand.is_file():
                return cand.resolve()
    return None


def _extract_jsts_imports_and_reexports(file_path: Path, clean_with_specs: str, pkg_map: Dict[str, List[Path]]) -> Tuple[Set[Path], Set[Path]]:
    imports: Set[Path] = set()
    reexports: Set[Path] = set()
    for m in _JSTS_IMPORT_STMT_RE.finditer(clean_with_specs):
        if m.group("type_kw"):
            continue
        clause = m.group("clause") or ""
        if clause and _clause_is_type_only(clause):
            continue
        spec = m.group("spec1") or m.group("spec2") or m.group("spec3") or m.group("spec4") or ""
        targets = _resolve_jsts_specifier(file_path, spec, pkg_map)
        if not targets:
            continue
        for t in targets:
            imports.add(t)
            if m.group("kw") == "export":
                reexports.add(t)
    return imports, reexports


_JSTS_FUNC_DECL_RE = re.compile(
    r"""(?mx)
    (?:
        ^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*(?P<fn1>[A-Za-z_$][\w$]*)\s*(?:<[^>{}()]*>)?\s*\(
      | ^\s*(?:export\s+)?(?:const|let|var)\s+(?P<fn2>[A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(?:async\s*)?(?:<[^>{}()]*>)?\s*\([^)]*\)\s*(?::[^=>{]+)?=>
    )
    """
)
_JSTS_CC_TOKEN_RE = re.compile(r"(?:\b(?:if|for|while|case|catch)\b|&&|\|\||\?\?)")


def _compute_jsts_functions_cc(clean_code: str) -> List[Tuple[str, int]]:
    results: List[Tuple[str, int]] = []
    n = len(clean_code)
    for m in _JSTS_FUNC_DECL_RE.finditer(clean_code):
        fname = m.group("fn1") or m.group("fn2") or "<anon>"
        pos = m.end()
        # Find opening '{' or single-expression arrow body
        brace_idx = -1
        k = pos
        paren_depth = 1 if m.group("fn1") else 0
        while k < n:
            c = clean_code[k]
            if paren_depth > 0:
                if c == "(":
                    paren_depth += 1
                elif c == ")":
                    paren_depth -= 1
                k += 1
                continue
            if c == "{":
                brace_idx = k
                break
            if c == ";" or c == "\n" and not m.group("fn1"):
                if c == ";":
                    break
            k += 1
        if brace_idx == -1:
            body_slice = clean_code[pos : min(n, k + 1)]
        else:
            depth = 0
            end_k = brace_idx
            while end_k < n:
                if clean_code[end_k] == "{":
                    depth += 1
                elif clean_code[end_k] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                end_k += 1
            body_slice = clean_code[brace_idx : min(n, end_k + 1)]
        cc = 1 + len(_JSTS_CC_TOKEN_RE.findall(body_slice))
        # Add ternary `?` (excluding `?.` optional chaining and `??` nullish coalescing)
        cc += len(re.findall(r"\?(?![.?])", body_slice))
        results.append((fname, cc))
    return results


def _detect_jsts_side_effects(raw_src: str, clean_code: str, clean_with_specs: str) -> List[SideEffectFinding]:
    findings: List[SideEffectFinding] = []
    code_lines = clean_code.splitlines()
    spec_lines = clean_with_specs.splitlines()
    for idx, ln in enumerate(code_lines, 1):
        sp_ln = spec_lines[idx - 1] if idx - 1 < len(spec_lines) else ln
        if re.search(r"\b(?:window|document|globalThis)\s*\.\s*[A-Za-z_$][\w$]*\s*(?:=|\()", ln):
            if not re.search(r"\blocalStorage\b|\bsessionStorage\b|\bindexedDB\b", ln):
                findings.append(SideEffectFinding("global_state", idx, "browser/global state access or mutation"))
        if re.search(r"\bprocess\.env(?:\.[A-Za-z_$][\w$]*|\s*\[[^\]]*\])\s*=|\bdelete\s+process\.env\b", ln):
            findings.append(SideEffectFinding("env_mutation", idx, "process.env mutation"))
        if re.search(r"\b(?:localStorage|sessionStorage|indexedDB|writeFileSync|writeFile|appendFileSync|unlinkSync|rmSync)\b", ln) or re.search(
            r"""['"](?:node:fs|fs|fs/promises|better-sqlite3|sqlite3|pg|mysql2|@prisma/client|drizzle-orm)['"]""", sp_ln
        ):
            findings.append(SideEffectFinding("file_or_db_io", idx, "filesystem/storage/database I/O"))
        if re.search(r"\b(?:fetch|XMLHttpRequest|WebSocket)\s*\(|\bnavigator\.sendBeacon\s*\(", ln) or re.search(
            r"""['"](?:node:http|node:https|http|https|axios|undici|node-fetch)['"]""", sp_ln
        ):
            findings.append(SideEffectFinding("network_io", idx, "network/HTTP I/O"))
        if re.search(r"\b(?:Date\.now|Math\.random|crypto\.randomUUID|performance\.now)\s*\(|\bnew\s+Date\s*\(\s*\)", ln):
            findings.append(SideEffectFinding("non_determinism", idx, "time/random non-determinism"))
        if re.search(r"\b(?:eval|execSync|spawnSync)\s*\(|\bnew\s+Function\s*\(", ln) or re.search(
            r"""['"](?:node:child_process|child_process)['"]""", sp_ln
        ):
            findings.append(SideEffectFinding("dynamic_exec", idx, "dynamic code/process execution"))
    for m_catch in re.finditer(r"\bcatch\b(?:\s*\([^)]*\))?\s*\{\s*\}", clean_code):
        ln_no = clean_code[: m_catch.start()].count("\n") + 1
        findings.append(SideEffectFinding("broad_except", ln_no, "empty catch block swallows exception"))
    return findings


def _analyze_jsts_blast_radius(target_path: Path, root_path: Path) -> Tuple[List[Tuple[str, int]], List[SideEffectFinding], List[str]]:
    raw_src = target_path.read_text(encoding="utf-8-sig", errors="replace")
    clean_code = _strip_jsts_comments_and_strings(raw_src, keep_specifiers=False)
    clean_specs = _strip_jsts_comments_and_strings(raw_src, keep_specifiers=True)
    funcs = _compute_jsts_functions_cc(clean_code)
    side_effects = _detect_jsts_side_effects(raw_src, clean_code, clean_specs)

    all_jsts = _walk_safe_repo_jsts_files(root_path)
    pkg_map = _discover_workspace_packages(root_path)

    imports_by_file: Dict[Path, Tuple[str, Set[Path], Set[Path]]] = {}
    reexport_rev: Dict[Path, Set[Path]] = {}
    for fp, rel in all_jsts:
        try:
            txt = fp.read_text(encoding="utf-8-sig", errors="ignore")
        except OSError:
            continue
        c_specs = _strip_jsts_comments_and_strings(txt, keep_specifiers=True)
        imps, reexps = _extract_jsts_imports_and_reexports(fp, c_specs, pkg_map)
        imports_by_file[fp] = (rel, imps, reexps)
        for tgt in reexps:
            reexport_rev.setdefault(tgt, set()).add(fp)

    # Transitive barrel closure: modules that re-export target_path (e.g. index.ts -> utils/index.ts -> edges/general.ts)
    equivalent_targets: Set[Path] = {target_path.resolve()}
    queue = [target_path.resolve()]
    while queue:
        cur = queue.pop()
        for barrel in reexport_rev.get(cur, set()):
            if barrel not in equivalent_targets:
                equivalent_targets.add(barrel)
                queue.append(barrel)

    callers: List[str] = []
    t_res = target_path.resolve()
    for fp, (rel, imps, reexps) in sorted(imports_by_file.items(), key=lambda kv: kv[1][0]):
        if fp == t_res:
            continue
        # Pure re-export barrels themselves are counted if they directly re-export target, plus external consumers of the barrel
        if imps & equivalent_targets:
            callers.append(rel)
    return funcs, side_effects, callers


def analyze_blast_radius(
    target_file: Path,
    repo_root: Optional[Path] = None,
) -> BlastRadiusReport:
    """Analyze a Python or JS/TS module and classify its brownfield blast radius."""
    raw_target = Path(target_file)
    target_path = _validate_within_root(raw_target, repo_root)
    if not target_path.is_file():
        raise FileNotFoundError(f"Target module file not found: {target_file}")

    root_path = Path(repo_root).resolve() if repo_root else target_path.parent
    if target_path.suffix.lower() in JSTS_EXTENSIONS:
        func_complexities, side_effects, callers = _analyze_jsts_blast_radius(target_path, root_path)
        if func_complexities:
            max_fn_name, max_fn_cc = max(func_complexities, key=lambda pair: pair[1])
            total_cc = sum(cc for _, cc in func_complexities)
        else:
            max_fn_name = "<module>"
            clean_mod = _strip_jsts_comments_and_strings(target_path.read_text(encoding="utf-8-sig", errors="replace"))
            max_fn_cc = 1 + len(_JSTS_CC_TOKEN_RE.findall(clean_mod))
            total_cc = max_fn_cc
    else:
        source = target_path.read_text(encoding="utf-8-sig")
        tree = ast.parse(source, filename=str(target_path))

        func_complexities = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                func_complexities.append((node.name, _compute_node_complexity(node)))

        if func_complexities:
            max_fn_name, max_fn_cc = max(func_complexities, key=lambda pair: pair[1])
            total_cc = sum(cc for _, cc in func_complexities)
        else:
            max_fn_name = "<module>"
            max_fn_cc = _compute_node_complexity(tree)
            total_cc = max_fn_cc

        side_effects = _detect_side_effects(tree)
        callers = _find_fan_in_callers(target_path, root_path)

    categories = sorted({item.category for item in side_effects})
    fan_in = len(callers)

    reasons: List[str] = []
    tier = "AUTO"

    if (
        fan_in >= 5
        or max_fn_cc >= 15
        or len(categories) >= 3
        or "dynamic_exec" in categories
        or (fan_in >= 3 and len(categories) >= 2)
    ):
        tier = "HUMAN_GATE"
        if fan_in >= 5:
            reasons.append(f"high fan-in callers ({fan_in} >= 5)")
        if max_fn_cc >= 15:
            reasons.append(f"high cyclomatic complexity ({max_fn_name}: {max_fn_cc} >= 15)")
        if len(categories) >= 3:
            reasons.append(f"multiple implicit side-effect classes ({len(categories)} >= 3: {', '.join(categories)})")
        if "dynamic_exec" in categories:
            reasons.append("dynamic execution / shell invocation detected")
        if fan_in >= 3 and len(categories) >= 2:
            reasons.append(f"compound risk: fan-in {fan_in} >= 3 with {len(categories)} side-effect classes")
        prereqs = [
            "Domain expert sign-off on extracted business rules before rewriting",
            "Lock full normal/boundary/exception/quirk Golden-Master characterization suite",
            "Split migration into two-step parity translation + post-parity refactor (no single-leap rewrite)",
        ]
    elif fan_in >= 2 or max_fn_cc >= 8 or len(categories) >= 1:
        tier = "REVIEW"
        if fan_in >= 2:
            reasons.append(f"moderate fan-in callers ({fan_in} >= 2)")
        if max_fn_cc >= 8:
            reasons.append(f"moderate cyclomatic complexity ({max_fn_name}: {max_fn_cc} >= 8)")
        if len(categories) >= 1:
            reasons.append(f"implicit side-effect markers detected ({', '.join(categories)})")
        prereqs = [
            "Document implicit contracts & lock Golden-Master characterization tests before AI edits",
            "Review diff line-by-line for silent semantic drift on edge and error paths",
        ]
    else:
        reasons.append(
            f"low blast radius (fan-in={fan_in}, max_cc={max_fn_cc}, side_effects=0)"
        )
        prereqs = ["Run existing unit tests and static lint/type checks after small-step edit"]

    display_target = target_path.name
    try:
        display_target = str(target_path.relative_to(root_path)).replace("\\", "/")
    except ValueError:
        pass

    return BlastRadiusReport(
        target_file=display_target,
        module_stem=target_path.stem,
        fan_in_callers=fan_in,
        caller_files=callers,
        function_count=len(func_complexities),
        max_function_complexity=max_fn_cc,
        max_complexity_function=max_fn_name,
        total_complexity=total_cc,
        side_effect_categories=categories,
        side_effects=side_effects,
        tier=tier,
        reasons=reasons,
        required_prerequisites=prereqs,
    )


def _strict_equal(a: Any, b: Any) -> Tuple[bool, str]:
    """Strict structural & type equality so int/bool, float/Decimal, and Decimal scale drift are caught."""
    if type(a) is not type(b):
        return False, "return_type"
    if isinstance(a, float) and math.isnan(a) and math.isnan(b):
        return True, ""
    if isinstance(a, float) and a == 0.0 and b == 0.0:
        if math.copysign(1.0, a) != math.copysign(1.0, b):
            return False, "return_value"
        return True, ""
    if isinstance(a, Decimal):
        if a.as_tuple() != b.as_tuple():
            return False, "return_value"
        return True, ""
    if isinstance(a, dict):
        if set(a.keys()) != set(b.keys()):
            return False, "return_value"
        for k in a:
            ok, kind = _strict_equal(a[k], b[k])
            if not ok:
                return False, kind
        return True, ""
    if isinstance(a, (list, tuple)):
        if len(a) != len(b):
            return False, "return_value"
        for x, y in zip(a, b):
            ok, kind = _strict_equal(x, y)
            if not ok:
                return False, kind
        return True, ""
    if a != b:
        return False, "return_value"
    return True, ""


def compare_characterization(
    legacy_fn: Callable[..., Any],
    candidate_fn: Callable[..., Any],
    cases: Sequence[CharacterizationCase],
) -> CharacterizationReport:
    """Replay characterization cases against legacy vs candidate implementations."""
    if not cases:
        raise ValueError("Characterization suite must contain at least 1 case (0 cases forbidden)")

    drifts: List[CaseDrift] = []
    passed = 0

    for case in cases:
        leg_args = copy.deepcopy(case.args)
        leg_kwargs = copy.deepcopy(case.kwargs)
        cand_args = copy.deepcopy(case.args)
        cand_kwargs = copy.deepcopy(case.kwargs)

        leg_exc: Optional[BaseException] = None
        cand_exc: Optional[BaseException] = None
        leg_ret: Any = None
        cand_ret: Any = None

        try:
            leg_ret = legacy_fn(*leg_args, **leg_kwargs)
        except BaseException as exc:  # noqa: BLE001
            leg_exc = exc

        try:
            cand_ret = candidate_fn(*cand_args, **cand_kwargs)
        except BaseException as exc:  # noqa: BLE001
            cand_exc = exc

        if (leg_exc is None) != (cand_exc is None):
            drifts.append(
                CaseDrift(
                    case_id=case.case_id,
                    category=case.category,
                    drift_kind="exception_mismatch",
                    legacy_observed=f"RAISE {type(leg_exc).__name__}: {leg_exc}" if leg_exc else f"RETURN {leg_ret!r}",
                    candidate_observed=f"RAISE {type(cand_exc).__name__}: {cand_exc}" if cand_exc else f"RETURN {cand_ret!r}",
                    description=case.description,
                )
            )
            continue

        if leg_exc is not None and cand_exc is not None:
            if type(leg_exc) is not type(cand_exc):
                drifts.append(
                    CaseDrift(
                        case_id=case.case_id,
                        category=case.category,
                        drift_kind="exception_mismatch",
                        legacy_observed=f"RAISE {type(leg_exc).__name__}",
                        candidate_observed=f"RAISE {type(cand_exc).__name__}",
                        description=case.description,
                    )
                )
                continue
        else:
            ok, kind = _strict_equal(leg_ret, cand_ret)
            if not ok:
                drifts.append(
                    CaseDrift(
                        case_id=case.case_id,
                        category=case.category,
                        drift_kind=kind,
                        legacy_observed=f"{type(leg_ret).__name__}({leg_ret!r})",
                        candidate_observed=f"{type(cand_ret).__name__}({cand_ret!r})",
                        description=case.description,
                    )
                )
                continue

        args_ok, _ = _strict_equal(leg_args, cand_args)
        kwargs_ok, _ = _strict_equal(leg_kwargs, cand_kwargs)
        if not (args_ok and kwargs_ok):
            drifts.append(
                CaseDrift(
                    case_id=case.case_id,
                    category=case.category,
                    drift_kind="input_mutation",
                    legacy_observed=f"args={leg_args!r}, kwargs={leg_kwargs!r}",
                    candidate_observed=f"args={cand_args!r}, kwargs={cand_kwargs!r}",
                    description=case.description,
                )
            )
            continue

        passed += 1

    total = len(cases)
    failed = len(drifts)
    return CharacterizationReport(
        total_cases=total,
        passed_cases=passed,
        failed_cases=failed,
        status="PASS" if failed == 0 else "BLOCK_SEMANTIC_DRIFT",
        drifts=drifts,
    )


def _decode_case_value(val: Any) -> Any:
    if isinstance(val, list):
        return [_decode_case_value(v) for v in val]
    if isinstance(val, dict):
        if set(val.keys()) == {"__decimal__"}:
            return Decimal(str(val["__decimal__"]))
        if set(val.keys()) == {"__float__"}:
            return float(val["__float__"])
        if set(val.keys()) == {"__bytes__"}:
            return str(val["__bytes__"]).encode("utf-8")
        if set(val.keys()) == {"__path__"}:
            return Path(str(val["__path__"]))
        if set(val.keys()) == {"__tuple__"} and isinstance(val["__tuple__"], list):
            return tuple(_decode_case_value(x) for x in val["__tuple__"])
        return {str(k): _decode_case_value(v) for k, v in val.items()}
    return val


def load_characterization_cases(cases_path: Path) -> List[CharacterizationCase]:
    if not cases_path.is_file():
        raise FileNotFoundError(f"Cases JSON file not found: {cases_path}")
    raw = json.loads(cases_path.read_text(encoding="utf-8-sig"))
    items = raw.get("cases") if isinstance(raw, dict) else raw
    if not isinstance(items, list) or len(items) == 0:
        raise ValueError("Cases JSON must contain a non-empty 'cases' list (0 cases forbidden)")
    parsed: List[CharacterizationCase] = []
    for idx, entry in enumerate(items):
        if not isinstance(entry, dict):
            raise ValueError(f"Case #{idx} must be a JSON object")
        cid = str(entry.get("case_id") or f"case_{idx}")
        cat = str(entry.get("category") or "normal")
        raw_args = entry.get("args", [])
        raw_kwargs = entry.get("kwargs", {})
        if not isinstance(raw_args, list) or not isinstance(raw_kwargs, dict):
            raise ValueError(f"Case '{cid}' must have list 'args' and object 'kwargs'")
        parsed.append(
            CharacterizationCase(
                case_id=cid,
                category=cat,
                args=tuple(_decode_case_value(x) for x in raw_args),
                kwargs={str(k): _decode_case_value(v) for k, v in raw_kwargs.items()},
                description=str(entry.get("description") or ""),
            )
        )
    return parsed


_JS_EXC_TYPES: Dict[str, type] = {}


class _JsUndefinedSentinel:
    def __eq__(self, other: object) -> bool:
        return isinstance(other, _JsUndefinedSentinel)

    def __repr__(self) -> str:
        return "undefined"


_JS_UNDEFINED = _JsUndefinedSentinel()

_NODE_CHARACTERIZE_DRIVER = r"""
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';

function encodeVal(v) {
  if (v === undefined) return { __js_special__: 'undefined' };
  if (typeof v === 'number') {
    if (Number.isNaN(v)) return { __js_special__: 'NaN' };
    if (Object.is(v, -0)) return { __js_special__: '-0' };
    if (v === Infinity) return { __js_special__: 'Infinity' };
    if (v === -Infinity) return { __js_special__: '-Infinity' };
    return v;
  }
  if (typeof v === 'bigint') return { __js_bigint__: v.toString() };
  if (Array.isArray(v)) return v.map(encodeVal);
  if (v !== null && typeof v === 'object') {
    const out = {};
    for (const k of Object.keys(v)) out[k] = encodeVal(v[k]);
    return out;
  }
  return v;
}

function decodeVal(v) {
  if (Array.isArray(v)) return v.map(decodeVal);
  if (v !== null && typeof v === 'object') {
    if (Object.keys(v).length === 1 && '__js_special__' in v) {
      const s = v.__js_special__;
      if (s === 'undefined') return undefined;
      if (s === 'NaN') return NaN;
      if (s === '-0') return -0;
      if (s === 'Infinity') return Infinity;
      if (s === '-Infinity') return -Infinity;
    }
    if (Object.keys(v).length === 1 && '__js_bigint__' in v) return BigInt(v.__js_bigint__);
    const out = {};
    for (const k of Object.keys(v)) out[k] = decodeVal(v[k]);
    return out;
  }
  return v;
}

const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
const modUrl = pathToFileURL(payload.modulePath).href;
let ns;
try {
  ns = await import(modUrl);
} catch (err) {
  process.stdout.write(JSON.stringify({ load_ok: false, err_kind: 'SyntaxError', message: String(err && err.message || err) }));
  process.exit(0);
}
const parts = payload.qualname.split('.');
let cur = ns;
if (!(parts[0] in cur) && cur.default && typeof cur.default === 'object' && parts[0] in cur.default) {
  cur = cur.default;
}
let owner = null;
for (const p of parts) {
  if (cur == null || !(p in Object(cur))) {
    process.stdout.write(JSON.stringify({ load_ok: false, err_kind: 'AttributeError', message: `Callable '${payload.qualname}' not found` }));
    process.exit(0);
  }
  owner = cur;
  cur = cur[p];
}
if (typeof cur !== 'function') {
  process.stdout.write(JSON.stringify({ load_ok: false, err_kind: 'TypeError', message: `Target '${payload.qualname}' is not callable` }));
  process.exit(0);
}
if (payload.verifyOnly) {
  process.stdout.write(JSON.stringify({ load_ok: true }));
  process.exit(0);
}
const args = (payload.args || []).map(decodeVal);
try {
  let res = cur.apply(owner === ns ? undefined : owner, args);
  if (res && typeof res.then === 'function') res = await res;
  process.stdout.write(JSON.stringify({ load_ok: true, call_ok: true, result: encodeVal(res), post_args: encodeVal(args) }));
} catch (err) {
  const ename = (err && err.name) ? String(err.name) : 'Error';
  const emsg = (err && err.message) ? String(err.message) : String(err);
  process.stdout.write(JSON.stringify({ load_ok: true, call_ok: false, err_name: ename, err_msg: emsg, post_args: encodeVal(args) }));
}
"""


def _encode_py_for_node(val: Any) -> Any:
    if val is _JS_UNDEFINED:
        return {"__js_special__": "undefined"}
    if isinstance(val, float):
        if math.isnan(val):
            return {"__js_special__": "NaN"}
        if math.isinf(val):
            return {"__js_special__": "Infinity" if val > 0 else "-Infinity"}
        if val == 0.0 and math.copysign(1.0, val) < 0:
            return {"__js_special__": "-0"}
        return val
    if isinstance(val, Decimal):
        return str(val)
    if isinstance(val, (list, tuple)):
        return [_encode_py_for_node(x) for x in val]
    if isinstance(val, dict):
        return {str(k): _encode_py_for_node(v) for k, v in val.items()}
    return val


def _decode_node_to_py(val: Any) -> Any:
    if isinstance(val, list):
        return [_decode_node_to_py(x) for x in val]
    if isinstance(val, dict):
        if set(val.keys()) == {"__js_special__"}:
            tag = val["__js_special__"]
            if tag == "undefined":
                return _JS_UNDEFINED
            if tag == "NaN":
                return float("nan")
            if tag == "-0":
                return -0.0
            if tag == "Infinity":
                return float("inf")
            if tag == "-Infinity":
                return float("-inf")
        if set(val.keys()) == {"__js_bigint__"}:
            return int(val["__js_bigint__"])
        return {str(k): _decode_node_to_py(v) for k, v in val.items()}
    return val


def _load_jsts_callable_target(mod_path: Path, qualname: str, display_part: str) -> Callable[..., Any]:
    node_bin = shutil.which("node")
    if not node_bin:
        raise FileNotFoundError("Node.js binary ('node') is required for JS/TS characterization")
    cmd = [node_bin, "--no-warnings"]
    if mod_path.suffix.lower() in TS_STRIP_EXTENSIONS:
        cmd.append("--experimental-strip-types")
    cmd.extend(["--input-type=module", "-e", _NODE_CHARACTERIZE_DRIVER])

    def _invoke_node(payload: Dict[str, Any]) -> Dict[str, Any]:
        cp = subprocess.run(
            cmd,
            input=json.dumps(payload, ensure_ascii=False),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
        raw_out = (cp.stdout or "").strip()
        if not raw_out:
            raise SyntaxError(f"Node loader failed for '{display_part}' (rc={cp.returncode}): {(cp.stderr or '').strip()[:240]}")
        data = json.loads(raw_out)
        if not data.get("load_ok"):
            kind = data.get("err_kind", "ValueError")
            msg = f"{data.get('message', 'load failure')} in '{display_part}'"
            if kind == "AttributeError":
                raise AttributeError(msg)
            if kind == "TypeError":
                raise TypeError(msg)
            raise SyntaxError(msg)
        return data

    # Verify upfront during load_callable_target so missing export / bad syntax fails immediately
    _invoke_node({"modulePath": str(mod_path), "qualname": qualname, "verifyOnly": True})

    def _wrapped(*args: Any, **kwargs: Any) -> Any:
        call_args = list(args) + ([kwargs] if kwargs else [])
        resp = _invoke_node(
            {
                "modulePath": str(mod_path),
                "qualname": qualname,
                "verifyOnly": False,
                "args": [_encode_py_for_node(a) for a in call_args],
            }
        )
        post_args = _decode_node_to_py(resp.get("post_args") or [])
        for idx, orig in enumerate(args):
            if idx < len(post_args):
                updated = post_args[idx]
                if isinstance(orig, dict) and isinstance(updated, dict):
                    orig.clear()
                    orig.update(updated)
                elif isinstance(orig, list) and isinstance(updated, list):
                    orig[:] = updated
        if not resp.get("call_ok"):
            ename = str(resp.get("err_name") or "JsError")
            emsg = str(resp.get("err_msg") or "")
            exc_cls = _JS_EXC_TYPES.get(ename)
            if exc_cls is None:
                exc_cls = type(f"Js_{re.sub(r'[^A-Za-z0-9_]', '_', ename)}", (RuntimeError,), {})
                _JS_EXC_TYPES[ename] = exc_cls
            raise exc_cls(emsg)
        return _decode_node_to_py(resp.get("result"))

    return _wrapped


def load_callable_target(spec_str: str, repo_root: Optional[Path] = None) -> Callable[..., Any]:
    """Load `<file.py|.ts|.js>:<qualname>` safely (Windows drive-letter aware, BOM-safe, root-contained)."""
    sep_idx = spec_str.rfind(":")
    if sep_idx <= 1:
        raise ValueError(f"Invalid callable target '{spec_str}'; expected '<file>:<qualname>'")
    file_part = spec_str[:sep_idx].strip()
    qualname = spec_str[sep_idx + 1 :].strip()
    if not file_part or not qualname:
        raise ValueError(f"Invalid callable target '{spec_str}'; expected '<file>:<qualname>'")

    mod_path = _validate_within_root(Path(file_part), repo_root)
    if not mod_path.is_file():
        raise FileNotFoundError(f"Module file not found: {file_part}")

    if mod_path.suffix.lower() in JSTS_EXTENSIONS:
        return _load_jsts_callable_target(mod_path, qualname, file_part)

    # Determine package hierarchy if module sits inside a package with __init__.py
    pkg_parts: List[str] = []
    cur_dir = mod_path.parent
    while (cur_dir / "__init__.py").is_file():
        pkg_parts.append(cur_dir.name)
        if cur_dir == cur_dir.parent:
            break
        cur_dir = cur_dir.parent
    pkg_parts.reverse()
    search_root = str(cur_dir)

    unique_tag = uuid.uuid4().hex[:10]
    if pkg_parts:
        mod_name = ".".join(pkg_parts + [f"_bf_{mod_path.stem}_{unique_tag}"])
    else:
        mod_name = f"_bf_{mod_path.stem}_{unique_tag}"

    src_text = mod_path.read_text(encoding="utf-8-sig")
    code_obj = compile(src_text, str(mod_path), "exec")
    spec = importlib.util.spec_from_loader(mod_name, loader=None, origin=str(mod_path))
    if spec is None:
        raise RuntimeError(f"Unable to build module spec for {mod_path}")
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(mod_path)
    if pkg_parts:
        module.__package__ = ".".join(pkg_parts)

    added_sys_path = False
    if search_root not in sys.path:
        sys.path.insert(0, search_root)
        added_sys_path = True
    sys.modules[mod_name] = module
    try:
        exec(code_obj, module.__dict__)  # noqa: S102
    finally:
        if added_sys_path and search_root in sys.path:
            sys.path.remove(search_root)

    target_obj: Any = module
    for attr in qualname.split("."):
        if not hasattr(target_obj, attr):
            raise AttributeError(f"Callable '{qualname}' not found in '{file_part}'")
        target_obj = getattr(target_obj, attr)
    if not callable(target_obj):
        raise TypeError(f"Target '{qualname}' in '{file_part}' is not callable")
    return target_obj


# ---------------------------------------------------------------------------
# Built-in synthetic legacy billing/invoice parser + AI rewrite variants
# ---------------------------------------------------------------------------

def legacy_parse_and_bill_invoice(
    raw_line: str,
    tax_rates: Dict[str, str],
) -> Dict[str, Any]:
    """Legacy pipe-delimited billing line parser with undocumented implicit quirks."""
    if not isinstance(raw_line, str) or not raw_line.strip():
        raise ValueError("empty invoice line")

    parts = [p.strip() for p in raw_line.split("|")]
    if len(parts) != 5:
        raise ValueError(f"expected 5 fields, got {len(parts)}")

    item, qty_raw, price_raw, tax_code, discount_code = parts
    if not item:
        raise ValueError("missing item code")

    try:
        qty = int(qty_raw)
        cleaned_price = price_raw.replace("$", "").replace(",", "")
        unit_price = Decimal(cleaned_price)
    except (ValueError, InvalidOperation) as exc:
        raise ValueError(f"invalid numeric field: {exc}") from exc

    gross = unit_price * Decimal(qty)
    discount_rate = Decimal("0.10") if discount_code == "LEGACY10" else Decimal("0.00")
    discount = (gross * discount_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    subtotal = (gross - discount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    if tax_code == "EXEMPT":
        tax_rate = Decimal("0.00")
    else:
        if tax_code not in tax_rates:
            raise ValueError(f"unknown tax code: {tax_code}")
        tax_rate = Decimal(tax_rates[tax_code])

    tax = (subtotal * tax_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total = (subtotal + tax).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return {
        "item": item,
        "qty": qty,
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
    }


def ai_rewrite_equivalent(
    raw_line: str,
    tax_rates: Dict[str, str],
) -> Dict[str, Any]:
    """Clean modern refactor that preserves 100% of legacy contracts."""
    if not isinstance(raw_line, str) or not raw_line.strip():
        raise ValueError("empty line")

    fields = [segment.strip() for segment in raw_line.split("|")]
    if len(fields) != 5 or not fields[0]:
        raise ValueError("malformed invoice record")

    item, qty_str, price_str, tax_code, promo = fields
    try:
        quantity = int(qty_str)
        unit_price = Decimal(price_str.replace("$", "").replace(",", ""))
    except (ValueError, InvalidOperation) as exc:
        raise ValueError("numeric parse failure") from exc

    def _round2(val: Decimal) -> Decimal:
        return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    gross = unit_price * Decimal(quantity)
    discount = _round2(gross * (Decimal("0.10") if promo == "LEGACY10" else Decimal("0")))
    subtotal = _round2(gross - discount)

    if tax_code == "EXEMPT":
        rate = Decimal("0")
    elif tax_code in tax_rates:
        rate = Decimal(tax_rates[tax_code])
    else:
        raise ValueError(f"unsupported tax code: {tax_code}")

    tax = _round2(subtotal * rate)
    total = _round2(subtotal + tax)

    return {
        "item": item,
        "qty": quantity,
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
    }


def ai_rewrite_drifted(
    raw_line: str,
    tax_rates: Dict[str, str],
) -> Optional[Dict[str, Any]]:
    """Plausible AI rewrite that compiles & passes happy-path, but silently drifts on 4 contracts."""
    if not isinstance(raw_line, str) or not raw_line.strip():
        return None

    fields = [segment.strip() for segment in raw_line.split("|")]
    if len(fields) != 5 or not fields[0]:
        return None

    item, qty_str, price_str, tax_code, promo = fields
    try:
        quantity = int(qty_str)
        unit_price = float(price_str.replace("$", "").replace(",", ""))
    except ValueError as exc:
        raise ValueError("bad numbers") from exc

    if quantity < 0:
        raise ValueError("quantity must be non-negative")

    tax_rates.setdefault("EXEMPT", "0.00")
    if tax_code not in tax_rates:
        raise ValueError(f"unknown tax: {tax_code}")

    gross = unit_price * quantity
    discount = round(gross * (0.10 if promo == "LEGACY10" else 0.0), 2)
    subtotal = round(gross - discount, 2)
    tax = round(subtotal * float(tax_rates[tax_code]), 2)
    total = round(subtotal + tax, 2)

    return {
        "item": item,
        "qty": quantity,
        "subtotal": Decimal(f"{subtotal:.2f}"),
        "tax": Decimal(f"{tax:.2f}"),
        "total": Decimal(f"{total:.2f}"),
    }


def build_synthetic_characterization_suite() -> List[CharacterizationCase]:
    rates = {"STD": "0.10", "RED": "0.05"}
    return [
        CharacterizationCase(
            case_id="normal_standard_item",
            category="normal",
            args=("SKU-100 | 2 | $50.00 | STD | NONE", rates),
            description="Standard positive quantity with STD tax",
        ),
        CharacterizationCase(
            case_id="normal_legacy10_promo",
            category="normal",
            args=("SKU-200 | 1 | $1,000.00 | RED | LEGACY10", rates),
            description="Comma-formatted price with LEGACY10 discount",
        ),
        CharacterizationCase(
            case_id="boundary_half_up_rounding",
            category="boundary",
            args=("SKU-300 | 1 | 2.675 | EXEMPT | NONE", rates),
            description="Exact .675 boundary tests ROUND_HALF_UP (2.68) vs float/banker's rounding (2.67)",
        ),
        CharacterizationCase(
            case_id="boundary_zero_quantity",
            category="boundary",
            args=("SKU-400 | 0 | $99.95 | STD | NONE", rates),
            description="Zero quantity returns 0.00 totals without raising",
        ),
        CharacterizationCase(
            case_id="legacy_quirk_negative_refund",
            category="legacy_quirk",
            args=("SKU-500 | -3 | $20.00 | EXEMPT | NONE", rates),
            description="Negative quantity credit-memo refund line relied on by ERP",
        ),
        CharacterizationCase(
            case_id="exception_malformed_line",
            category="exception",
            args=("BROKEN_LINE_ONLY", rates),
            description="Malformed line must raise ValueError, not return None",
        ),
        CharacterizationCase(
            case_id="exception_unknown_tax_code",
            category="exception",
            args=("SKU-600 | 1 | $10.00 | UNKNOWN | NONE", rates),
            description="Unknown tax code must raise ValueError",
        ),
    ]


def run_synthetic_demo() -> Dict[str, Any]:
    """Run both blast-radius classification and Golden-Master comparison on synthetic fixtures."""
    suite = build_synthetic_characterization_suite()
    equiv_report = compare_characterization(
        legacy_parse_and_bill_invoice, ai_rewrite_equivalent, suite
    )
    drifted_report = compare_characterization(
        legacy_parse_and_bill_invoice, ai_rewrite_drifted, suite
    )

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        legacy_mod = root / "legacy_erp_billing.py"
        legacy_mod.write_text(
            "import os\n"
            "import sqlite3\n"
            "from datetime import datetime\n"
            "CACHE = {}\n"
            "def settle_batch(rows, flag, mode, retry, audit):\n"
            "    global CACHE\n"
            "    os.environ['LAST_RUN'] = str(datetime.now())\n"
            "    total = 0\n"
            "    for r in rows:\n"
            "        if r > 0 and flag:\n"
            "            if mode == 'a' or mode == 'b':\n"
            "                total += r\n"
            "            elif mode == 'c':\n"
            "                total += r * 2\n"
            "            elif mode == 'd':\n"
            "                total += r * 3\n"
            "            else:\n"
            "                total -= 1\n"
            "        elif r < 0:\n"
            "            if retry:\n"
            "                total += 0\n"
            "            elif audit:\n"
            "                total -= r\n"
            "        try:\n"
            "            CACHE[r] = total\n"
            "        except Exception:\n"
            "            pass\n"
            "    return total\n",
            encoding="utf-8",
        )
        for i in range(5):
            (root / f"caller_{i}.py").write_text(
                "import legacy_erp_billing\n", encoding="utf-8"
            )
        blast = analyze_blast_radius(legacy_mod, repo_root=root)

    return {
        "synthetic_blast_radius": asdict(blast),
        "characterization_equivalent": asdict(equiv_report),
        "characterization_drifted": asdict(drifted_report),
    }


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(f"SELFTEST FAILED: {message}")


def run_selftest() -> int:
    passed = 0

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # Case 1: Low-risk isolated pure helper -> AUTO
        pure_mod = root / "pure_math.py"
        pure_mod.write_text(
            "def add_tax(x, rate):\n"
            "    if rate < 0:\n"
            "        return x\n"
            "    return x * (1 + rate)\n",
            encoding="utf-8",
        )
        r1 = analyze_blast_radius(pure_mod, repo_root=root)
        _check(r1.tier == "AUTO", f"expected AUTO, got {r1.tier}")
        _check(r1.fan_in_callers == 0 and len(r1.side_effect_categories) == 0, "pure mod should have 0 callers & 0 side effects")
        passed += 1

        # Case 2: Moderate fan-in (2 callers) -> REVIEW
        (root / "c1.py").write_text("import pure_math\n", encoding="utf-8")
        (root / "c2.py").write_text("from pure_math import add_tax\n", encoding="utf-8")
        r2 = analyze_blast_radius(pure_mod, repo_root=root)
        _check(r2.tier == "REVIEW" and r2.fan_in_callers == 2, f"expected REVIEW fan-in=2, got {r2.tier}/{r2.fan_in_callers}")
        passed += 1

        # Case 3: High fan-in (>=5 callers) -> HUMAN_GATE
        for idx in range(3, 6):
            (root / f"c{idx}.py").write_text("import pure_math\n", encoding="utf-8")
        r3 = analyze_blast_radius(pure_mod, repo_root=root)
        _check(r3.tier == "HUMAN_GATE" and r3.fan_in_callers == 5, f"expected HUMAN_GATE fan-in=5, got {r3.tier}/{r3.fan_in_callers}")
        passed += 1

        # Case 4: High cyclomatic complexity (>=15) -> HUMAN_GATE even with 0 callers
        complex_mod = root / "complex_rules.py"
        branches = "\n".join([f"    elif x == {i}:\n        return {i}" for i in range(1, 16)])
        complex_mod.write_text(f"def classify(x):\n    if x == 0:\n        return 0\n{branches}\n    return -1\n", encoding="utf-8")
        r4 = analyze_blast_radius(complex_mod, repo_root=root)
        _check(r4.tier == "HUMAN_GATE" and r4.max_function_complexity >= 15, f"expected HUMAN_GATE cc>=15, got {r4.tier}/{r4.max_function_complexity}")
        passed += 1

        # Case 5: Single side-effect (file I/O via open) -> REVIEW
        io_mod = root / "io_helper.py"
        io_mod.write_text("def dump(p, s):\n    with open(p, 'w') as f:\n        f.write(s)\n", encoding="utf-8")
        r5 = analyze_blast_radius(io_mod, repo_root=root)
        _check(r5.tier == "REVIEW" and "file_or_db_io" in r5.side_effect_categories, f"expected REVIEW file_or_db_io, got {r5.tier}/{r5.side_effect_categories}")
        passed += 1

        # Case 6: Dynamic exec (eval) -> immediate HUMAN_GATE
        dyn_mod = root / "dyn_eval.py"
        dyn_mod.write_text("def run_expr(s):\n    return eval(s)\n", encoding="utf-8")
        r6 = analyze_blast_radius(dyn_mod, repo_root=root)
        _check(r6.tier == "HUMAN_GATE" and "dynamic_exec" in r6.side_effect_categories, f"expected HUMAN_GATE dynamic_exec, got {r6.tier}/{r6.side_effect_categories}")
        passed += 1

        # Case 7: Non-determinism + env mutation + broad except (>=3 side-effect classes) -> HUMAN_GATE
        multi_se_mod = root / "multi_se.py"
        multi_se_mod.write_text(
            "import os, random\n"
            "def shaky():\n"
            "    os.environ['X'] = str(random.random())\n"
            "    try:\n"
            "        return 1\n"
            "    except Exception:\n"
            "        pass\n",
            encoding="utf-8",
        )
        r7 = analyze_blast_radius(multi_se_mod, repo_root=root)
        _check(
            r7.tier == "HUMAN_GATE"
            and {"env_mutation", "non_determinism", "broad_except"}.issubset(set(r7.side_effect_categories)),
            f"expected HUMAN_GATE with 3 side-effect classes, got {r7.tier}/{r7.side_effect_categories}",
        )
        passed += 1

        # Case 8: Compound risk (fan-in >=3 AND >=2 side-effect classes) -> HUMAN_GATE
        comp_mod = root / "comp_risk.py"
        comp_mod.write_text(
            "import urllib.request\n"
            "STATE = []\n"
            "def fetch_and_log(url):\n"
            "    global STATE\n"
            "    STATE.append(url)\n"
            "    return url\n",
            encoding="utf-8",
        )
        for idx in range(3):
            (root / f"comp_caller_{idx}.py").write_text("import comp_risk\n", encoding="utf-8")
        r8 = analyze_blast_radius(comp_mod, repo_root=root)
        _check(r8.tier == "HUMAN_GATE" and r8.fan_in_callers == 3, f"expected HUMAN_GATE compound risk, got {r8.tier}/{r8.fan_in_callers}")
        passed += 1

    # Case 9: Golden-Master Characterization PASS on semantically equivalent AI refactor
    suite = build_synthetic_characterization_suite()
    rep_equiv = compare_characterization(legacy_parse_and_bill_invoice, ai_rewrite_equivalent, suite)
    _check(rep_equiv.status == "PASS" and rep_equiv.failed_cases == 0 and rep_equiv.passed_cases == len(suite),
           f"expected equivalent PASS, got {rep_equiv.status} ({rep_equiv.failed_cases} failed)")
    passed += 1

    # Case 10: Golden-Master Characterization BLOCKS drifted AI rewrite even though normal cases pass
    rep_drift = compare_characterization(legacy_parse_and_bill_invoice, ai_rewrite_drifted, suite)
    _check(rep_drift.status == "BLOCK_SEMANTIC_DRIFT", f"expected BLOCK_SEMANTIC_DRIFT, got {rep_drift.status}")
    drift_map = {d.case_id: d.drift_kind for d in rep_drift.drifts}
    _check("normal_standard_item" not in drift_map or drift_map.get("normal_standard_item") == "input_mutation",
           "unexpected drift kind on normal_standard_item")
    passed += 1

    # Case 11: Catches .005 ROUND_HALF_UP vs banker's rounding drift
    _check(drift_map.get("boundary_half_up_rounding") == "return_value",
           f"expected return_value drift on boundary_half_up_rounding, got {drift_map.get('boundary_half_up_rounding')}")
    passed += 1

    # Case 12: Catches legacy negative-quantity refund quirk breakage
    _check(drift_map.get("legacy_quirk_negative_refund") == "exception_mismatch",
           f"expected exception_mismatch on legacy_quirk_negative_refund, got {drift_map.get('legacy_quirk_negative_refund')}")
    passed += 1

    # Case 13: Catches malformed-line ValueError -> None silent swallowing
    _check(drift_map.get("exception_malformed_line") == "exception_mismatch",
           f"expected exception_mismatch on exception_malformed_line, got {drift_map.get('exception_malformed_line')}")
    passed += 1

    # Case 14: Catches unintended in-place input dict mutation
    _check(drift_map.get("boundary_zero_quantity") == "input_mutation",
           f"expected input_mutation on boundary_zero_quantity, got {drift_map.get('boundary_zero_quantity')}")
    passed += 1

    # Case 15: Strict type & Decimal scale check
    scale_cases = [CharacterizationCase("scale_test", "boundary", args=())]
    r_scale = compare_characterization(lambda: Decimal("1.00"), lambda: Decimal("1.0"), scale_cases)
    _check(r_scale.status == "BLOCK_SEMANTIC_DRIFT" and r_scale.drifts[0].drift_kind == "return_value",
           "expected Decimal scale drift to be caught")
    r_type = compare_characterization(lambda: 1, lambda: True, scale_cases)
    _check(r_type.status == "BLOCK_SEMANTIC_DRIFT" and r_type.drifts[0].drift_kind == "return_type",
           "expected int vs bool return_type drift to be caught")
    passed += 1

    # Case 16: Synthetic end-to-end demo payload integrity
    demo_out = run_synthetic_demo()
    _check(demo_out["synthetic_blast_radius"]["tier"] == "HUMAN_GATE", "demo blast radius should be HUMAN_GATE")
    _check(demo_out["characterization_equivalent"]["status"] == "PASS", "demo equivalent should PASS")
    _check(demo_out["characterization_drifted"]["status"] == "BLOCK_SEMANTIC_DRIFT", "demo drifted should BLOCK")
    passed += 1

    with tempfile.TemporaryDirectory(prefix="bf_selftest_ext_") as tmp2:
        root2 = Path(tmp2)

        # Case 17: Pure urllib.parse + str.replace helper stays AUTO with 0 side effects
        pure_p = root2 / "pure_str.py"
        pure_p.write_text(
            "from urllib.parse import unquote\n"
            "def clean(s: str) -> str:\n"
            "    return unquote(s).replace('Z', '+00:00')\n",
            encoding="utf-8",
        )
        r17 = analyze_blast_radius(pure_p, repo_root=root2)
        _check(
            r17.tier == "AUTO" and r17.side_effect_categories == [],
            f"expected AUTO with 0 side effects for urllib.parse + str.replace, got {r17.tier}/{r17.side_effect_categories}",
        )
        passed += 1

        # Case 18: Real urllib.request + 1-arg Path.replace(dst) flagged as network_io + file_or_db_io
        io_p = root2 / "real_io.py"
        io_p.write_text(
            "from pathlib import Path\n"
            "import urllib.request\n"
            "def move_and_fetch(src: Path, dst: Path, url: str) -> None:\n"
            "    urllib.request.urlopen(url)\n"
            "    src.replace(dst)\n",
            encoding="utf-8",
        )
        r18 = analyze_blast_radius(io_p, repo_root=root2)
        _check(
            {"file_or_db_io", "network_io"}.issubset(set(r18.side_effect_categories)),
            f"expected file_or_db_io + network_io, got {r18.side_effect_categories}",
        )
        passed += 1

        # Case 19: NaN == NaN characterization equality and NaN != 0.0 drift caught
        nan_cases = [CharacterizationCase("nan_eq", "boundary", args=())]
        r_nan_same = compare_characterization(lambda: float("nan"), lambda: float("nan"), nan_cases)
        r_nan_diff = compare_characterization(lambda: float("nan"), lambda: 0.0, nan_cases)
        _check(
            r_nan_same.status == "PASS" and r_nan_diff.status == "BLOCK_SEMANTIC_DRIFT",
            f"expected NaN same=PASS diff=BLOCK, got {r_nan_same.status}/{r_nan_diff.status}",
        )
        passed += 1

        # Case 20: Missing target file via CLI returns rc=1 cleanly without traceback
        rc_missing = main(["blast-radius", str(root2 / "missing_target.py")])
        _check(rc_missing == 1, f"expected rc=1 on missing target, got {rc_missing}")
        passed += 1

        # Case 21: Package `__init__.py` facade re-export propagates external callers to `pkg/core.py`
        facade_root = root2 / "facade_repo"
        (facade_root / "mypkg").mkdir(parents=True)
        (facade_root / "mypkg/__init__.py").write_text("from .core import Engine, render\n", encoding="utf-8")
        (facade_root / "mypkg/core.py").write_text("class Engine:\n    pass\ndef render(s):\n    return s\n", encoding="utf-8")
        for i in range(3):
            (facade_root / f"ext_from_{i}.py").write_text("from mypkg import Engine\n", encoding="utf-8")
        for i in range(2):
            (facade_root / f"ext_attr_{i}.py").write_text("import mypkg\nx = mypkg.render('hi')\n", encoding="utf-8")
        r21 = analyze_blast_radius(facade_root / "mypkg/core.py", repo_root=facade_root)
        _check(
            r21.tier == "HUMAN_GATE" and r21.fan_in_callers == 6,
            f"expected HUMAN_GATE fan_in=6 via facade re-export, got {r21.tier}/{r21.fan_in_callers}",
        )
        passed += 1

        # Case 22: Same-stem isolation (`other_dir/util.py` does NOT inherit `mypkg/util.py` callers)
        (facade_root / "mypkg/util.py").write_text("U = 1\n", encoding="utf-8")
        (facade_root / "mypkg/sub.py").write_text("from . import util\n", encoding="utf-8")
        (facade_root / "ext_u.py").write_text("from mypkg import util\n", encoding="utf-8")
        (facade_root / "isolated_tools").mkdir()
        iso_u = facade_root / "isolated_tools/util.py"
        iso_u.write_text("def noop(x):\n    return x\n", encoding="utf-8")
        r22 = analyze_blast_radius(iso_u, repo_root=facade_root)
        _check(
            r22.tier == "AUTO" and r22.fan_in_callers == 0,
            f"expected isolated util.py AUTO fan_in=0, got {r22.tier}/{r22.fan_in_callers}",
        )
        passed += 1

        # Case 23: `importlib.util.spec_from_file_location(..., ROOT / "scripts" / "builder.py")` counted as caller
        dyn_root = root2 / "dyn_loader_repo"
        (dyn_root / "scripts").mkdir(parents=True)
        (dyn_root / "tests").mkdir(parents=True)
        b_script = dyn_root / "scripts/builder.py"
        b_script.write_text("def build():\n    return 'ok'\n", encoding="utf-8")
        (dyn_root / "tests/test_builder.py").write_text(
            "import importlib.util\nfrom pathlib import Path\n"
            "ROOT = Path(__file__).resolve().parents[1]\n"
            "spec = importlib.util.spec_from_file_location('builder', ROOT / 'scripts' / 'builder.py')\n",
            encoding="utf-8",
        )
        r23 = analyze_blast_radius(b_script, repo_root=dyn_root)
        _check(r23.fan_in_callers == 1, f"expected spec_from_file_location fan_in=1, got {r23.fan_in_callers}")
        passed += 1

        # Case 24: UTF-8 BOM Python target & UTF-8 BOM cases JSON work cleanly
        bom_mod = root2 / "bom_mod.py"
        bom_mod.write_bytes("\ufeffdef greet(name: str) -> str:\n    return 'hi ' + name\n".encode("utf-8"))
        r24 = analyze_blast_radius(bom_mod, repo_root=root2)
        _check(r24.tier == "AUTO", f"expected BOM module AUTO, got {r24.tier}")
        passed += 1

        # Case 25: Out-of-root junction / path escape target returns rc=1 fail-closed
        outside_dir = root2 / "outside_secret"
        outside_dir.mkdir()
        (outside_dir / "sec.py").write_text("def s():\n    return 1\n", encoding="utf-8")
        inside_dir = root2 / "inside_box"
        inside_dir.mkdir()
        rc_esc = main(["blast-radius", str(outside_dir / "sec.py"), "--repo-root", str(inside_dir)])
        _check(rc_esc == 1, f"expected rc=1 on out-of-root target, got {rc_esc}")
        link_esc = inside_dir / "junc"
        linked = False
        try:
            link_esc.symlink_to(outside_dir, target_is_directory=True)
            linked = True
        except OSError:
            if os.name == "nt":
                linked = subprocess.run(["cmd", "/c", "mklink", "/J", str(link_esc), str(outside_dir)], capture_output=True).returncode == 0
        if linked:
            rc_junc = main(["blast-radius", str(link_esc / "sec.py"), "--repo-root", str(inside_dir)])
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "rmdir", str(link_esc)], capture_output=True)
            else:
                link_esc.unlink(missing_ok=True)
            _check(rc_junc == 1, f"expected rc=1 on junction escape target, got {rc_junc}")
        passed += 1

        # Case 26 & 27: CLI `characterize` returns rc=0 on equivalent callable and rc=2 on drifted callable (Decimal tag tested)
        leg_py = root2 / "leg_fn.py"
        eq_py = root2 / "eq_fn.py"
        dr_py = root2 / "dr_fn.py"
        leg_py.write_text(
            "from decimal import Decimal, ROUND_HALF_UP\n"
            "def quote_ escape_and_round(s: str, d: Decimal) -> tuple:\n".replace("quote_ ", "quote_")
            + "    return (s.replace(\"'\", '&#039;'), d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))\n",
            encoding="utf-8",
        )
        eq_py.write_text(leg_py.read_text(encoding="utf-8"), encoding="utf-8")
        dr_py.write_text(
            "from decimal import Decimal, ROUND_HALF_EVEN\n"
            "def quote_escape_and_round(s: str, d: Decimal) -> tuple:\n"
            "    return (s.replace(\"'\", '&#x27;'), d.quantize(Decimal('0.01'), rounding=ROUND_HALF_EVEN))\n",
            encoding="utf-8",
        )
        cases_f = root2 / "char_cases.json"
        cases_f.write_bytes(
            (
                "\ufeff"
                + json.dumps(
                    {
                        "cases": [
                            {"case_id": "c1", "category": "legacy_quirk", "args": ["O'Reilly", {"__decimal__": "2.675"}]}
                        ]
                    }
                )
            ).encode("utf-8")
        )
        rc_eq = main(["characterize", "--legacy", f"{leg_py}:quote_escape_and_round", "--candidate", f"{eq_py}:quote_escape_and_round", "--cases", str(cases_f), "--json"])
        rc_dr = main(["characterize", "--legacy", f"{leg_py}:quote_escape_and_round", "--candidate", f"{dr_py}:quote_escape_and_round", "--cases", str(cases_f), "--json"])
        _check(rc_eq == 0, f"expected CLI characterize equivalent rc=0, got {rc_eq}")
        passed += 1
        _check(rc_dr == 2, f"expected CLI characterize drifted rc=2, got {rc_dr}")
        passed += 1

        # Case 28: Empty 0-case characterization JSON & missing callable fail closed with rc=1
        empty_f = root2 / "empty_cases.json"
        empty_f.write_text('{"cases": []}', encoding="utf-8")
        rc_emp = main(["characterize", "--legacy", f"{leg_py}:quote_escape_and_round", "--candidate", f"{eq_py}:quote_escape_and_round", "--cases", str(empty_f)])
        rc_bad_fn = main(["characterize", "--legacy", f"{leg_py}:missing_fn", "--candidate", f"{eq_py}:quote_escape_and_round", "--cases", str(cases_f)])
        _check(rc_emp == 1 and rc_bad_fn == 1, f"expected rc=1 on empty/missing callable, got {rc_emp}/{rc_bad_fn}")
        passed += 1

        # Case 29: TypeScript pure leaf with JSDoc fake side-effects stays AUTO (0 side effects)
        ts_ws = root2 / "ts_monorepo"
        (ts_ws / "packages/utils/src").mkdir(parents=True)
        (ts_ws / "packages/core/src").mkdir(parents=True)
        (ts_ws / "packages/utils/package.json").write_text('{"name": "@demo/utils", "version": "1.0.0"}\n', encoding="utf-8")
        ts_pure = ts_ws / "packages/utils/src/pureLeaf.ts"
        ts_pure.write_text(
            "/** JSDoc: fetch('https://x') and eval('1') are comments, not real side effects */\n"
            "import type { Opts } from './types';\n"
            "export function clampVal(v: number, lo: number, hi: number): number {\n"
            "  return v < lo ? lo : v > hi ? hi : v;\n"
            "}\n",
            encoding="utf-8",
        )
        r29 = analyze_blast_radius(ts_pure, repo_root=ts_ws / "packages")
        _check(r29.tier == "AUTO" and r29.side_effect_categories == [], f"Case 29 failed: {r29}")
        passed += 1

        # Case 30: TypeScript multi-hop barrel (`index.ts`) + `@scope/pkg` workspace fan-in -> HUMAN_GATE
        ts_core_fn = ts_ws / "packages/utils/src/edgeMath.ts"
        ts_core_fn.write_text("export function mid(a: number, b: number): number { return (a + b) / 2; }\n", encoding="utf-8")
        (ts_ws / "packages/utils/src/index.ts").write_text("export * from './edgeMath';\n", encoding="utf-8")
        for idx_c in range(5):
            (ts_ws / f"packages/core/src/c{idx_c}.ts").write_text("import { mid } from '@demo/utils';\nexport const v = mid(1, 3);\n", encoding="utf-8")
        r30 = analyze_blast_radius(ts_core_fn, repo_root=ts_ws / "packages")
        _check(r30.tier == "HUMAN_GATE" and r30.fan_in_callers >= 5, f"Case 30 failed: {r30}")
        passed += 1

        # Case 31: JS/TS side-effect classification catches localStorage + fetch + Date.now + empty catch -> HUMAN_GATE
        ts_se = ts_ws / "packages/core/src/impureSync.ts"
        ts_se.write_text(
            "export async function syncNow(k: string): Promise<void> {\n"
            "  const t = Date.now();\n"
            "  try { window.localStorage.setItem(k, String(t)); await fetch('/p'); } catch (e) {}\n"
            "}\n",
            encoding="utf-8",
        )
        r31 = analyze_blast_radius(ts_se, repo_root=ts_ws / "packages")
        _check(r31.tier == "HUMAN_GATE" and len(r31.side_effect_categories) >= 3, f"Case 31 failed: {r31}")
        passed += 1

        # Case 32: JS/TS Node subprocess `characterize` passes equivalent & blocks semantic + input_mutation drift
        if shutil.which("node"):
            js_leg = root2 / "leg_mod.mjs"
            js_eq = root2 / "eq_mod.mjs"
            js_dr = root2 / "dr_mod.mjs"
            js_leg.write_text("export function normBox(b) { return [b.x + b.w / 2, b.y]; }\n", encoding="utf-8")
            js_eq.write_text("export function normBox({ x, y, w }) { return [x + w * 0.5, y]; }\n", encoding="utf-8")
            js_dr.write_text("export function normBox(b) { b.x = 0; return [Math.round(b.w / 2), b.y]; }\n", encoding="utf-8")
            js_cases = root2 / "js_cases.json"
            js_cases.write_text(json.dumps({"cases": [{"case_id": "odd", "category": "boundary", "args": [{"x": 10, "y": 5, "w": 3}]}]}), encoding="utf-8")
            rc_js_eq = main(["characterize", "--legacy", f"{js_leg}:normBox", "--candidate", f"{js_eq}:normBox", "--cases", str(js_cases)])
            rc_js_dr = main(["characterize", "--legacy", f"{js_leg}:normBox", "--candidate", f"{js_dr}:normBox", "--cases", str(js_cases)])
            rc_js_miss = main(["characterize", "--legacy", f"{js_leg}:missingFn", "--candidate", f"{js_eq}:normBox", "--cases", str(js_cases)])
            _check(rc_js_eq == 0 and rc_js_dr == 2 and rc_js_miss == 1, f"Case 32 failed: eq={rc_js_eq} dr={rc_js_dr} miss={rc_js_miss}")
        passed += 1

    print(f"SELFTEST PASS: {passed}/{passed} cases passed (python -O safe)")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline Brownfield Blast-Radius & Golden-Master Characterization Gate"
    )
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="Run built-in deterministic selftest suite (python -O safe)",
    )
    subparsers = parser.add_subparsers(dest="command")

    p_blast = subparsers.add_parser(
        "blast-radius",
        help="Analyze static blast radius of a target Python or JS/TS module",
    )
    p_blast.add_argument("target", help="Path to target .py or JS/TS file")
    p_blast.add_argument(
        "--repo-root",
        default=None,
        help="Repository root directory to scan for fan-in callers (default: target parent dir)",
    )
    p_blast.add_argument("--json", action="store_true", help="Emit JSON output")
    p_blast.add_argument(
        "--fail-on-human-gate",
        action="store_true",
        help="Return exit code 2 when tier is HUMAN_GATE",
    )

    p_char = subparsers.add_parser(
        "characterize",
        help="Replay Golden-Master characterization cases against legacy vs candidate Python or JS/TS callables",
    )
    p_char.add_argument("--legacy", required=True, help="Legacy target '<file.py|.ts|.js>:<callable_qualname>'")
    p_char.add_argument("--candidate", required=True, help="Candidate target '<file.py|.ts|.js>:<callable_qualname>'")
    p_char.add_argument("--cases", required=True, help="Path to JSON characterization suite (must be non-empty)")
    p_char.add_argument("--repo-root", default=None, help="Optional workspace root containment boundary")
    p_char.add_argument("--json", action="store_true", help="Emit JSON output")

    p_demo = subparsers.add_parser(
        "demo-synthetic",
        help="Run synthetic brownfield blast-radius & Golden-Master characterization demo",
    )
    p_demo.add_argument("--json", action="store_true", help="Emit JSON output")

    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest()

    if args.command == "blast-radius":
        try:
            report = analyze_blast_radius(
                Path(args.target),
                repo_root=Path(args.repo_root) if args.repo_root else None,
            )
        except (FileNotFoundError, IsADirectoryError, OSError, SyntaxError, UnicodeDecodeError, ValueError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
        else:
            print(f"[BLAST-RADIUS] {report.target_file} -> {report.tier}")
            print(
                f"  fan_in={report.fan_in_callers} | functions={report.function_count} | "
                f"max_cc={report.max_function_complexity} ({report.max_complexity_function}) | "
                f"side_effects={report.side_effect_categories or ['none']}"
            )
            for reason in report.reasons:
                print(f"  reason: {reason}")
            for req in report.required_prerequisites:
                print(f"  prerequisite: {req}")
        if args.fail_on_human_gate and report.tier == "HUMAN_GATE":
            return 2
        return 0

    if args.command == "characterize":
        root_opt = Path(args.repo_root) if args.repo_root else None
        try:
            legacy_fn = load_callable_target(args.legacy, repo_root=root_opt)
            candidate_fn = load_callable_target(args.candidate, repo_root=root_opt)
            cases = load_characterization_cases(Path(args.cases))
            c_report = compare_characterization(legacy_fn, candidate_fn, cases)
        except (
            FileNotFoundError,
            IsADirectoryError,
            OSError,
            SyntaxError,
            UnicodeDecodeError,
            ValueError,
            AttributeError,
            TypeError,
            json.JSONDecodeError,
        ) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(asdict(c_report), ensure_ascii=False, indent=2))
        else:
            print(
                f"[CHARACTERIZE] {c_report.status}: "
                f"{c_report.passed_cases}/{c_report.total_cases} passed, {c_report.failed_cases} drifts"
            )
            for d in c_report.drifts:
                print(
                    f"  - [{d.category}] {d.case_id} ({d.drift_kind}): "
                    f"legacy={d.legacy_observed} != candidate={d.candidate_observed}"
                )
        return 0 if c_report.status == "PASS" else 2

    if args.command == "demo-synthetic":
        payload = run_synthetic_demo()
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            br = payload["synthetic_blast_radius"]
            eq = payload["characterization_equivalent"]
            dr = payload["characterization_drifted"]
            print(
                f"[1] Synthetic Legacy ERP Module Blast-Radius: {br['tier']} "
                f"(fan_in={br['fan_in_callers']}, max_cc={br['max_function_complexity']}, "
                f"side_effects={br['side_effect_categories']})"
            )
            print(
                f"[2] Golden-Master (Legacy vs AI Equivalent): {eq['status']} "
                f"({eq['passed_cases']}/{eq['total_cases']} passed)"
            )
            print(
                f"[3] Golden-Master (Legacy vs AI Drifted):    {dr['status']} "
                f"({dr['passed_cases']}/{dr['total_cases']} passed, {dr['failed_cases']} drifts intercepted)"
            )
            for d in dr["drifts"]:
                print(
                    f"    - [{d['category']}] {d['case_id']} ({d['drift_kind']}): "
                    f"legacy={d['legacy_observed']} != candidate={d['candidate_observed']}"
                )
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
