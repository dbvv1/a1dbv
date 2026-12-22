#!/usr/bin/env python3
"""Offline Python AST + JS/TS structural architecture drift, cycle, clone & complexity gate.

Zero external dependencies (Python 3 stdlib only).
Checks:
  1. ILLEGAL_LAYER_IMPORT        - Cross-layer import violating explicit layer whitelist policy (Python & JS/TS/@scope/pkg)
  2. CIRCULAR_DEPENDENCY         - Cyclic module dependencies via Tarjan's Strongly Connected Components (SCC)
  3. LOGIC_CLONE_BLOCK           - Duplicated function/method logic via local-normalized AST/token hashing
  4. CYCLOMATIC_COMPLEXITY_SPIKE - Function/method McCabe cyclomatic complexity exceeding threshold (or diff ratchet)
  5. SYMLINK_OR_JUNCTION_ESCAPE  - Out-of-root symlink or Windows NTFS reparse/junction escape
  6. NO_SOURCE_FILES_SCANNED     - Fail-closed guard against vacuous 0-file scans (override via --allow-empty)
"""

from __future__ import annotations

import argparse
import ast
from collections import defaultdict
from dataclasses import asdict, dataclass
import fnmatch
import hashlib
import io
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import tarfile
import tempfile
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

PY_EXTENSIONS = (".py",)
JSTS_EXTENSIONS = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs")
EXCLUDED_JSTS_SUFFIXES = (".d.ts", ".d.mts", ".d.cts", ".min.js", ".min.mjs", ".min.cjs")

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
    ".next",
    ".svelte-kit",
    "coverage",
}

TEST_LIFECYCLE_HOOKS = {
    "setUp",
    "tearDown",
    "setUpClass",
    "tearDownClass",
    "asyncSetUp",
    "asyncTearDown",
}


@dataclass
class Finding:
    rule_id: str
    severity: str
    path: str
    line: int
    message: str
    evidence: str


def _matches_exclude(rel_posix: str, name: str, exclude_patterns: Sequence[str]) -> bool:
    for pat in exclude_patterns:
        norm_pat = pat.strip().replace("\\", "/").strip("/")
        if not norm_pat:
            continue
        if name == norm_pat or rel_posix == norm_pat or rel_posix.startswith(norm_pat + "/"):
            return True
        if fnmatch.fnmatch(rel_posix, norm_pat) or fnmatch.fnmatch(name, norm_pat):
            return True
    return False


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


def _escapes_root(candidate: Path, root_resolved: Path) -> bool:
    try:
        resolved = candidate.resolve()
        resolved.relative_to(root_resolved)
        return False
    except (OSError, ValueError):
        return True


def _is_supported_source_file(fname: str) -> bool:
    low = fname.lower()
    if low.endswith(EXCLUDED_JSTS_SUFFIXES):
        return False
    return low.endswith(PY_EXTENSIONS) or low.endswith(JSTS_EXTENSIONS)


def _is_jsts_path(rel_path: str) -> bool:
    low = rel_path.lower()
    return (not low.endswith(EXCLUDED_JSTS_SUFFIXES)) and low.endswith(JSTS_EXTENSIONS)


def _collect_python_files(
    root: Path,
    exclude_patterns: Optional[Sequence[str]] = None,
) -> Tuple[List[Tuple[Path, str]], List[Finding], Dict[str, str]]:
    excludes = list(exclude_patterns or [])
    root_resolved = root.resolve()
    collected: List[Tuple[Path, str]] = []
    escape_findings: List[Finding] = []
    pkg_dir_map: Dict[str, str] = {}

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        cur_dir = Path(dirpath)
        rel_dir = cur_dir.relative_to(root).as_posix()
        kept_dirs: List[str] = []
        for d in sorted(dirnames):
            if d in SKIP_DIRS:
                continue
            cand_dir = cur_dir / d
            cand_rel = d if rel_dir == "." else f"{rel_dir}/{d}"
            if excludes and _matches_exclude(cand_rel, d, excludes):
                continue
            if _is_link_or_junction(cand_dir):
                if _escapes_root(cand_dir, root_resolved):
                    escape_findings.append(
                        Finding(
                            rule_id="SYMLINK_OR_JUNCTION_ESCAPE",
                            severity="HIGH",
                            path=cand_rel,
                            line=1,
                            message=f"Directory symlink/junction escapes workspace root: {cand_rel}",
                            evidence=str(cand_dir),
                        )
                    )
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        if "package.json" in filenames:
            pj_full = cur_dir / "package.json"
            if not (_is_link_or_junction(pj_full) and _escapes_root(pj_full, root_resolved)):
                try:
                    pj_data = json.loads(pj_full.read_text(encoding="utf-8-sig", errors="replace"))
                    if isinstance(pj_data, dict) and isinstance(pj_data.get("name"), str) and pj_data["name"].strip():
                        pkg_dir_map[pj_data["name"].strip()] = "" if rel_dir == "." else rel_dir
                except (OSError, json.JSONDecodeError):
                    pass

        for fname in sorted(filenames):
            if not _is_supported_source_file(fname):
                continue
            full = cur_dir / fname
            rel = full.relative_to(root).as_posix()
            if excludes and _matches_exclude(rel, fname, excludes):
                continue
            if _is_link_or_junction(full) and _escapes_root(full, root_resolved):
                escape_findings.append(
                    Finding(
                        rule_id="SYMLINK_OR_JUNCTION_ESCAPE",
                        severity="HIGH",
                        path=rel,
                        line=1,
                        message=f"File symlink escapes workspace root: {rel}",
                        evidence=str(full),
                    )
                )
                continue
            collected.append((full, rel))

    return collected, escape_findings, pkg_dir_map


def iter_python_files(root: Path, exclude_patterns: Optional[Sequence[str]] = None) -> Iterable[Tuple[Path, str]]:
    files, _, _ = _collect_python_files(root, exclude_patterns=exclude_patterns)
    yield from files


def rel_path_to_module(rel_path: str) -> str:
    norm = rel_path.replace("\\", "/")
    if norm.endswith("/__init__.py"):
        norm = norm[: -len("/__init__.py")]
    elif norm == "__init__.py":
        return ""
    elif norm.endswith(".py"):
        norm = norm[:-3]
    else:
        low = norm.lower()
        for ext in JSTS_EXTENSIONS:
            if low.endswith(ext):
                norm = norm[: -len(ext)]
                break
    return norm.replace("/", ".")


def infer_layer(module_name: str, known_layers: Set[str]) -> Optional[str]:
    if not module_name or not known_layers:
        return None
    parts = module_name.split(".")
    for part in parts:
        if part in known_layers:
            return part
    return None


def resolve_import_targets(
    node: ast.AST,
    current_module: str,
    is_package_init: bool,
    known_modules: Set[str],
) -> List[str]:
    targets: List[str] = []
    if isinstance(node, ast.Import):
        for alias in node.names:
            targets.append(alias.name)
    elif isinstance(node, ast.ImportFrom):
        level = node.level or 0
        mod = node.module or ""
        if level == 0:
            base = mod
        else:
            pkg_parts = current_module.split(".") if current_module else []
            if not is_package_init and pkg_parts:
                pkg_parts = pkg_parts[:-1]
            ascend = level - 1
            if ascend > len(pkg_parts):
                base_parts: List[str] = []
            else:
                base_parts = pkg_parts[: len(pkg_parts) - ascend] if ascend > 0 else pkg_parts
            base = ".".join(base_parts + ([mod] if mod else []))

        if not node.names:
            if base:
                targets.append(base)
        else:
            for alias in node.names:
                if alias.name == "*":
                    if base:
                        targets.append(base)
                    continue
                cand = f"{base}.{alias.name}" if base else alias.name
                if cand in known_modules:
                    # Importing a child submodule (`from . import util` or `from ..infra import db`)
                    # targets that child module directly without fabricating a cycle edge back to `base/__init__.py`.
                    targets.append(cand)
                elif base:
                    targets.append(base)

    return list(dict.fromkeys(targets))


def match_internal_module(raw_target: str, known_modules: Set[str]) -> Optional[str]:
    if raw_target in known_modules:
        return raw_target
    parts = raw_target.split(".")
    while len(parts) > 1:
        parts.pop()
        prefix = ".".join(parts)
        if prefix in known_modules:
            return prefix
    return None


def tarjan_scc(graph: Dict[str, Set[str]]) -> List[List[str]]:
    index_counter = 0
    indices: Dict[str, int] = {}
    lowlink: Dict[str, int] = {}
    stack: List[str] = []
    on_stack: Set[str] = set()
    sccs: List[List[str]] = []

    nodes = sorted(graph.keys())

    def strongconnect(node: str) -> None:
        nonlocal index_counter
        indices[node] = index_counter
        lowlink[node] = index_counter
        index_counter += 1
        stack.append(node)
        on_stack.add(node)

        for nxt in sorted(graph.get(node, ())):
            if nxt not in graph:
                continue
            if nxt not in indices:
                strongconnect(nxt)
                lowlink[node] = min(lowlink[node], lowlink[nxt])
            elif nxt in on_stack:
                lowlink[node] = min(lowlink[node], indices[nxt])

        if lowlink[node] == indices[node]:
            comp: List[str] = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                comp.append(w)
                if w == node:
                    break
            sccs.append(sorted(comp))

    for n in nodes:
        if n not in indices:
            strongconnect(n)

    return sccs


def _collect_bound_local_names(func_node: ast.AST) -> Set[str]:
    """Collect parameter, store-target, exception, and nested def names bound locally in func_node."""
    bound: Set[str] = set()
    if isinstance(func_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        for a in func_node.args.posonlyargs + func_node.args.args + func_node.args.kwonlyargs:
            bound.add(a.arg)
        if func_node.args.vararg:
            bound.add(func_node.args.vararg.arg)
        if func_node.args.kwarg:
            bound.add(func_node.args.kwarg.arg)

    for child in ast.walk(func_node):
        if child is not func_node and isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(child.name)
        elif isinstance(child, ast.Name) and isinstance(child.ctx, (ast.Store, ast.Del)):
            bound.add(child.id)
        elif isinstance(child, ast.ExceptHandler) and isinstance(child.name, str) and child.name:
            bound.add(child.name)
    return bound


class _AstNormalizer(ast.NodeTransformer):
    """Normalize bound local/parameter identifiers while preserving external/global references."""

    def __init__(self, local_names: Set[str]) -> None:
        self._local_names = local_names
        self._var_map: Dict[str, str] = {}

    def _canonical(self, name: str) -> str:
        if name not in self._var_map:
            self._var_map[name] = f"V{len(self._var_map)}"
        return self._var_map[name]

    def visit_Name(self, node: ast.Name) -> ast.AST:
        if node.id in self._local_names:
            return ast.copy_location(ast.Name(id=self._canonical(node.id), ctx=type(node.ctx)()), node)
        return node

    def visit_arg(self, node: ast.arg) -> ast.AST:
        return ast.copy_location(ast.arg(arg=self._canonical(node.arg), annotation=None), node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> ast.AST:
        if isinstance(node.name, str) and node.name:
            node.name = self._canonical(node.name)
        self.generic_visit(node)
        return node


def _strip_docstring(body: Sequence[ast.stmt]) -> List[ast.stmt]:
    if not body:
        return []
    first = body[0]
    if (
        isinstance(first, ast.Expr)
        and isinstance(first.value, ast.Constant)
        and isinstance(first.value.value, str)
    ):
        return list(body[1:])
    return list(body)


def normalized_func_fingerprint(func_node: ast.AST) -> Tuple[str, int, int]:
    """Return (sha256_hex16, ast_node_count, stmt_count) for a FunctionDef/AsyncFunctionDef."""
    if not isinstance(func_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        raise TypeError(f"Expected FunctionDef/AsyncFunctionDef, got {type(func_node).__name__}")
    stripped_body = _strip_docstring(func_node.body)
    stmt_count = sum(1 for stmt in stripped_body for n in ast.walk(stmt) if isinstance(n, ast.stmt))
    clone_func = ast.FunctionDef(
        name="FUNC",
        args=ast.arguments(
            posonlyargs=[ast.arg(arg=a.arg, annotation=None) for a in func_node.args.posonlyargs],
            args=[ast.arg(arg=a.arg, annotation=None) for a in func_node.args.args],
            vararg=ast.arg(arg=func_node.args.vararg.arg, annotation=None) if func_node.args.vararg else None,
            kwonlyargs=[ast.arg(arg=a.arg, annotation=None) for a in func_node.args.kwonlyargs],
            kw_defaults=[],
            kwarg=ast.arg(arg=func_node.args.kwarg.arg, annotation=None) if func_node.args.kwarg else None,
            defaults=[],
        ),
        body=[ast.parse(ast.unparse(s)).body[0] for s in stripped_body],
        decorator_list=[],
        returns=None,
    )
    local_names = _collect_bound_local_names(clone_func)
    normalizer = _AstNormalizer(local_names)
    norm_tree = normalizer.visit(clone_func)
    node_count = sum(1 for _ in ast.walk(norm_tree))
    dump = ast.dump(norm_tree, annotate_fields=True, include_attributes=False)
    digest = hashlib.sha256(dump.encode("utf-8")).hexdigest()[:16]
    return digest, node_count, stmt_count


def compute_cyclomatic_complexity(func_node: ast.AST) -> int:
    """Compute McCabe cyclomatic complexity for a function/method (ignoring nested defs)."""
    complexity = 1

    def walk_body(node: ast.AST) -> None:
        nonlocal complexity
        for child in ast.iter_child_nodes(node):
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
                complexity += max(len(child.values) - 1, 0)
            elif isinstance(child, ast.comprehension):
                complexity += 1 + len(child.ifs)
            elif hasattr(ast, "match_case") and isinstance(child, ast.match_case):
                complexity += 1
            walk_body(child)

    walk_body(func_node)
    return complexity


def load_policy(policy_path: Optional[Path]) -> Tuple[Dict[str, Set[str]], Optional[str]]:
    if policy_path is None:
        return {}, None
    if not policy_path.exists() or not policy_path.is_file():
        return {}, f"Policy file not found: {policy_path}"
    try:
        raw = json.loads(policy_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        return {}, f"Invalid policy JSON ({policy_path}): {exc}"
    if not isinstance(raw, dict):
        return {}, "Policy JSON root must be an object mapping layer -> allowed target layers"
    layers_obj = raw.get("layers", raw)
    if not isinstance(layers_obj, dict):
        return {}, "Policy 'layers' must be an object"
    parsed: Dict[str, Set[str]] = {}
    for layer, allowed in layers_obj.items():
        if not isinstance(layer, str) or not isinstance(allowed, list) or not all(isinstance(x, str) for x in allowed):
            return {}, f"Invalid layer entry for {layer!r}: expected list of strings"
        parsed[layer] = set(allowed)
    return parsed, None


def _is_type_checking_guard(test: ast.AST) -> bool:
    if isinstance(test, ast.Name) and test.id == "TYPE_CHECKING":
        return True
    if isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING":
        return True
    return False


def _iter_runtime_imports(tree: ast.AST) -> Iterable[ast.AST]:
    stack: List[ast.AST] = [tree]
    while stack:
        cur = stack.pop()
        if isinstance(cur, (ast.Import, ast.ImportFrom)):
            yield cur
            continue
        if isinstance(cur, ast.If) and _is_type_checking_guard(cur.test):
            for stmt in cur.orelse:
                stack.append(stmt)
            continue
        for child in ast.iter_child_nodes(cur):
            stack.append(child)


def _iter_qualified_functions(tree: ast.AST) -> Iterable[Tuple[str, ast.AST]]:
    """Yield (qualname, func_node) for module functions and class methods."""
    def walk_scope(node: ast.AST, prefix: str) -> Iterable[Tuple[str, ast.AST]]:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qname = f"{prefix}.{child.name}" if prefix else child.name
                yield qname, child
                yield from walk_scope(child, qname)
            elif isinstance(child, ast.ClassDef):
                c_prefix = f"{prefix}.{child.name}" if prefix else child.name
                yield from walk_scope(child, c_prefix)
            else:
                yield from walk_scope(child, prefix)

    yield from walk_scope(tree, "")


# ---------------------------------------------------------------------------
# JS / TypeScript comment stripping, runtime import resolution, CC & clones
# ---------------------------------------------------------------------------

_JSTS_IMPORT_EXPORT_RE = re.compile(
    r"""(?:^|[\n;])\s*(import|export)\s+(?!type\b)(?:([\s\S]*?)\s+from\s+)?['"]([^'"]+)['"]"""
)
_JSTS_REQUIRE_RE = re.compile(r"""\brequire\s*\(\s*['"]([^'"]+)['"]\s*\)""")
_JSTS_TOKEN_RE = re.compile(
    r"""(?P<STR>'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`)"""
    r"""|(?P<NUM>0[xXbBoO][0-9a-fA-F_]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)"""
    r"""|(?P<ID>[A-Za-z_$][\w$]*)"""
    r"""|(?P<OP>===|!==|==|!=|<=|>=|=>|&&|\|\||\?\?|\?\.|\+\+|--|\+=|-=|\*=|/=|\.\.\.|[{}()\[\];,:?+\-*/%<>=!&|^~])"""
)
_JSTS_NON_METHOD_KEYWORDS = {
    "if",
    "for",
    "while",
    "switch",
    "catch",
    "function",
    "return",
    "typeof",
    "delete",
    "await",
    "import",
    "export",
    "new",
    "super",
    "throw",
    "void",
}
_JSTS_CONTROL_STMT_KEYWORDS = {"if", "for", "while", "return", "try", "switch", "throw"}


def _strip_jsts_comments_preserve_lines(src: str) -> str:
    """Strip // and /* */ comments while preserving exact newline offsets for line reporting."""
    out: List[str] = []
    i = 0
    n = len(src)
    in_line = False
    in_block = False
    quote = ""
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if in_line:
            if ch == "\n":
                in_line = False
                out.append("\n")
            i += 1
            continue
        if in_block:
            if ch == "*" and nxt == "/":
                in_block = False
                i += 2
            else:
                if ch == "\n":
                    out.append("\n")
                i += 1
            continue
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == quote or (ch == "\n" and quote in ("'", '"')):
                quote = ""
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_line = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block = True
            i += 2
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _is_type_only_jsts_clause(clause: str) -> bool:
    s = clause.strip()
    if not s:
        return False
    if re.match(r"^type\b", s):
        return True
    if s.startswith("{") and s.endswith("}"):
        items = [it.strip() for it in s[1:-1].split(",") if it.strip()]
        if items and all(re.match(r"^type\s+", it) for it in items):
            return True
    return False


def _extract_jsts_runtime_imports(clean_src: str) -> List[Tuple[str, int]]:
    """Return [(specifier, lineno), ...] for runtime value imports/re-exports/requires."""
    results: List[Tuple[str, int]] = []
    for m in _JSTS_IMPORT_EXPORT_RE.finditer(clean_src):
        clause = (m.group(2) or "").strip()
        spec = m.group(3).strip()
        if _is_type_only_jsts_clause(clause):
            continue
        lineno = clean_src.count("\n", 0, m.start(1)) + 1
        results.append((spec, lineno))
    for m in _JSTS_REQUIRE_RE.finditer(clean_src):
        spec = m.group(1).strip()
        lineno = clean_src.count("\n", 0, m.start()) + 1
        results.append((spec, lineno))
    return results


def _resolve_jsts_specifier(
    spec: str,
    current_rel: str,
    no_ext_to_mod: Dict[str, str],
    pkg_dir_map: Dict[str, str],
    pkg_names_desc: Sequence[str],
) -> Optional[str]:
    def strip_known_ext(path_str: str) -> str:
        low = path_str.lower()
        for ext in JSTS_EXTENSIONS:
            if low.endswith(ext):
                return path_str[: -len(ext)]
        return path_str

    if spec.startswith("."):
        cur_dir = posixpath.dirname(current_rel)
        joined = posixpath.normpath(posixpath.join(cur_dir, spec)) if cur_dir else posixpath.normpath(spec)
        base = strip_known_ext(joined)
        for cand in (base, f"{base}/index" if base != "." else "index"):
            if cand in no_ext_to_mod:
                return no_ext_to_mod[cand]
        return None

    for pkg_name in pkg_names_desc:
        if spec == pkg_name or spec.startswith(pkg_name + "/"):
            pkg_dir = pkg_dir_map[pkg_name]
            sub = strip_known_ext(spec[len(pkg_name) :].lstrip("/"))
            prefix = f"{pkg_dir}/" if pkg_dir else ""
            cands: List[str] = []
            if sub:
                cands.extend([
                    f"{prefix}{sub}",
                    f"{prefix}src/{sub}",
                    f"{prefix}{sub}/index",
                    f"{prefix}src/{sub}/index",
                ])
            cands.extend([
                f"{prefix}src/index",
                f"{prefix}index",
                f"{prefix}src/lib/index",
            ])
            for cand in cands:
                if cand in no_ext_to_mod:
                    return no_ext_to_mod[cand]
            # Fallback to first module inside pkg_dir so layer DAG still resolves even on custom entrypoints
            dir_match_prefix = f"{pkg_dir}/" if pkg_dir else ""
            for no_ext_key, mod_val in no_ext_to_mod.items():
                if not dir_match_prefix or no_ext_key.startswith(dir_match_prefix):
                    return mod_val
            return None
    return None


def _tokenize_jsts(clean_src: str) -> List[Tuple[str, str, int]]:
    tokens: List[Tuple[str, str, int]] = []
    line = 1
    pos = 0
    for m in _JSTS_TOKEN_RE.finditer(clean_src):
        line += clean_src.count("\n", pos, m.start())
        kind = m.lastgroup or "OP"
        val = m.group()
        tokens.append((kind, val, line))
        line += val.count("\n")
        pos = m.end()
    return tokens


def _find_matching_delim(tokens: Sequence[Tuple[str, str, int]], open_idx: int, open_ch: str, close_ch: str) -> int:
    depth = 0
    for idx in range(open_idx, len(tokens)):
        val = tokens[idx][1]
        if val == open_ch:
            depth += 1
        elif val == close_ch:
            depth -= 1
            if depth == 0:
                return idx
    return -1


def _extract_param_names(param_tokens: Sequence[Tuple[str, str, int]]) -> Set[str]:
    """Extract parameter identifiers before ':' or '=' at top-level comma boundaries."""
    names: Set[str] = set()
    type_depth = 0
    destruct_brace_depth = 0
    in_type_or_default = False
    for idx, (kind, val, _) in enumerate(param_tokens):
        if not in_type_or_default and val == "{":
            destruct_brace_depth += 1
            continue
        if not in_type_or_default and destruct_brace_depth > 0 and val == "}":
            destruct_brace_depth -= 1
            continue
        if val in ("(", "[", "{", "<"):
            type_depth += 1
            continue
        if val in (")", "]", "}", ">"):
            type_depth = max(0, type_depth - 1)
            continue
        if type_depth == 0 and destruct_brace_depth == 0:
            if val == ",":
                in_type_or_default = False
                continue
            if val in (":", "="):
                in_type_or_default = True
                continue
        if not in_type_or_default and kind == "ID" and val not in ("readonly", "public", "private", "protected", "async"):
            nxt = param_tokens[idx + 1][1] if idx + 1 < len(param_tokens) else ""
            if destruct_brace_depth > 0 and nxt == ":":
                continue
            names.add(val)
    return names


def _analyze_jsts_functions(
    clean_src: str,
) -> List[Tuple[str, str, int, int, Optional[Tuple[str, int, int]]]]:
    """Return [(qualname, short_name, lineno, cc, (fp, node_count, stmt_count)|None), ...] for JS/TS file."""
    tokens = _tokenize_jsts(clean_src)
    n = len(tokens)
    # Locate function spans: (name, lineno, param_start, param_end, body_start, body_end, is_brace_body)
    spans: List[Tuple[str, int, int, int, int, int, bool]] = []
    claimed_body_opens: Set[int] = set()

    def try_arrow_at(start_idx: int) -> Optional[Tuple[int, int, int, int, bool]]:
        """Try matching `[async] [<T>] (params) [: Ret] => ({ body } | expr)` starting at start_idx."""
        k = start_idx
        if k < n and tokens[k][1] == "async":
            k += 1
        if k < n and tokens[k][1] == "<":
            g_end = _find_matching_delim(tokens, k, "<", ">")
            if g_end != -1:
                k = g_end + 1
        if k >= n or tokens[k][1] != "(":
            return None
        p_end = _find_matching_delim(tokens, k, "(", ")")
        if p_end == -1:
            return None
        m = p_end + 1
        d = 0
        while m < n:
            mv = tokens[m][1]
            if mv in ("(", "[", "{", "<"):
                d += 1
            elif mv in (")", "]", "}", ">"):
                if d == 0:
                    break
                d -= 1
            elif d == 0 and mv in ("=>", ";"):
                break
            m += 1
        if m >= n or tokens[m][1] != "=>":
            return None
        body_open = m + 1
        if body_open < n and tokens[body_open][1] == "{":
            b_end = _find_matching_delim(tokens, body_open, "{", "}")
            if b_end != -1:
                return (k + 1, p_end, body_open + 1, b_end, True)
            return None
        if body_open < n:
            edepth = 0
            e_end = body_open
            while e_end < n:
                ev = tokens[e_end][1]
                if ev in ("(", "[", "{"):
                    edepth += 1
                elif ev in (")", "]", "}"):
                    if edepth == 0:
                        break
                    edepth -= 1
                elif edepth == 0 and ev in (";", ","):
                    break
                e_end += 1
            return (k + 1, p_end, body_open, e_end, False)
        return None

    i = 0
    while i < n:
        kind, val, ln = tokens[i]
        # 1. `function foo(...)` or `function* foo(...)`
        if kind == "ID" and val == "function":
            j = i + 1
            if j < n and tokens[j][1] == "*":
                j += 1
            fname = "anon"
            if j < n and tokens[j][0] == "ID":
                fname = tokens[j][1]
                j += 1
            while j < n and tokens[j][1] != "(" and tokens[j][1] not in (";", "{", "}"):
                j += 1
            if j < n and tokens[j][1] == "(":
                p_end = _find_matching_delim(tokens, j, "(", ")")
                if p_end != -1:
                    k = p_end + 1
                    while k < n and tokens[k][1] not in ("{", ";"):
                        k += 1
                    if k < n and tokens[k][1] == "{":
                        b_end = _find_matching_delim(tokens, k, "{", "}")
                        if b_end != -1:
                            claimed_body_opens.add(k + 1)
                            spans.append((fname, ln, j + 1, p_end, k + 1, b_end, True))
                            i = k + 1
                            continue

        # 2. `const|let|var foo [: T] = [wrapper(] (...) => { ... | expr }` (handles React.useCallback/useMemo/useEffectEvent)
        if kind == "ID" and val in ("const", "let", "var") and i + 1 < n and tokens[i + 1][0] == "ID":
            vname = tokens[i + 1][1]
            vln = tokens[i + 1][2]
            j = i + 2
            depth = 0
            eq_idx = -1
            while j < n:
                tv = tokens[j][1]
                if tv in ("(", "[", "{", "<"):
                    depth += 1
                elif tv in (")", "]", "}", ">"):
                    depth = max(0, depth - 1)
                elif depth == 0 and tv == "=":
                    eq_idx = j
                    break
                elif depth == 0 and tv == ";":
                    break
                j += 1
            if eq_idx != -1:
                arr = try_arrow_at(eq_idx + 1)
                if arr is None:
                    # Check wrapper call `= React.useCallback<T>((...) => { ... }, deps)`
                    w = eq_idx + 1
                    while w < n and (tokens[w][0] == "ID" or tokens[w][1] == "."):
                        w += 1
                    if w < n and tokens[w][1] == "<":
                        wg_end = _find_matching_delim(tokens, w, "<", ">")
                        if wg_end != -1:
                            w = wg_end + 1
                    if w > eq_idx + 1 and w < n and tokens[w][1] == "(":
                        arr = try_arrow_at(w + 1)
                if arr is not None:
                    ps, pe, bs, be, is_br = arr
                    claimed_body_opens.add(bs)
                    spans.append((vname, vln, ps, pe, bs, be, is_br))
                    i = bs if is_br else (eq_idx + 2)
                    continue

        # 3. Anonymous brace-bodied arrow callbacks `(...) => { ... }` (e.g. inside useEffect / event listeners)
        if val == "(" or (kind == "ID" and val == "async"):
            arr_anon = try_arrow_at(i)
            if arr_anon is not None and arr_anon[4] and arr_anon[2] not in claimed_body_opens:
                ps, pe, bs, be, is_br = arr_anon
                claimed_body_opens.add(bs)
                spans.append((f"arrow_L{ln}", ln, ps, pe, bs, be, is_br))
                i = bs
                continue

        # 4. Object / class method shorthand `methodName(params) [: Ret] { ... }`
        if (
            kind == "ID"
            and val not in _JSTS_NON_METHOD_KEYWORDS
            and (i == 0 or tokens[i - 1][1] in ("{", "}", ",", ";", "async", "static", "public", "private", "protected", "get", "set"))
            and i + 1 < n
            and tokens[i + 1][1] in ("(", "<")
        ):
            mj = i + 1
            if tokens[mj][1] == "<":
                mg_end = _find_matching_delim(tokens, mj, "<", ">")
                if mg_end != -1:
                    mj = mg_end + 1
            if mj < n and tokens[mj][1] == "(":
                mp_end = _find_matching_delim(tokens, mj, "(", ")")
                if mp_end != -1:
                    mk = mp_end + 1
                    d = 0
                    while mk < n:
                        mkv = tokens[mk][1]
                        if mkv in ("(", "[", "<"):
                            d += 1
                        elif mkv in (")", "]", ">"):
                            if d == 0:
                                break
                            d -= 1
                        elif d == 0 and mkv in ("{", ";", "=", ","):
                            break
                        mk += 1
                    if mk < n and tokens[mk][1] == "{" and (mk + 1) not in claimed_body_opens:
                        mb_end = _find_matching_delim(tokens, mk, "{", "}")
                        if mb_end != -1:
                            claimed_body_opens.add(mk + 1)
                            spans.append((val, ln, mj + 1, mp_end, mk + 1, mb_end, True))
                            i = mk + 1
                            continue
        i += 1

    # Compute nested spans so outer function CC excludes inner function tokens
    results: List[Tuple[str, str, int, int, Optional[Tuple[str, int, int]]]] = []
    for idx_s, (fname, ln, p_start, p_end, b_start, b_end, is_brace) in enumerate(spans):
        parent_names: List[str] = []
        child_ranges: List[Tuple[int, int]] = []
        for idx_o, (oname, _, op_s, _, ob_s, ob_e, _) in enumerate(spans):
            if idx_o == idx_s:
                continue
            if ob_s <= p_start and b_end <= ob_e:
                parent_names.append(oname)
            elif b_start <= op_s and ob_e <= b_end:
                child_ranges.append((op_s - 2, ob_e + 1))

        def in_child(t_idx: int) -> bool:
            for cs, ce in child_ranges:
                if cs <= t_idx <= ce:
                    return True
            return False

        qualname = ".".join(parent_names + [fname]) if parent_names else fname
        cc = 1
        params = _extract_param_names(tokens[p_start:p_end])
        locals_bound: Set[str] = set(params)

        # First pass over own body tokens: CC + collect local const/let/var/catch names
        t_idx = b_start
        while t_idx < b_end:
            if in_child(t_idx):
                t_idx += 1
                continue
            tk, tv, _ = tokens[t_idx]
            if tk == "ID" and tv in ("if", "for", "while", "case", "catch"):
                cc += 1
            elif tk == "OP" and tv in ("&&", "||", "??"):
                cc += 1
            elif tk == "OP" and tv == "?":
                nxt_v = tokens[t_idx + 1][1] if t_idx + 1 < b_end else ""
                if nxt_v != ":":
                    cc += 1

            if tk == "ID" and tv in ("const", "let", "var") and t_idx + 1 < b_end and tokens[t_idx + 1][0] == "ID":
                locals_bound.add(tokens[t_idx + 1][1])
            elif tk == "ID" and tv == "catch" and t_idx + 2 < b_end and tokens[t_idx + 1][1] == "(" and tokens[t_idx + 2][0] == "ID":
                locals_bound.add(tokens[t_idx + 2][1])
            t_idx += 1

        # Second pass: build normalized structural token stream (stripping `: Type` after const/let/var id)
        var_map: Dict[str, str] = {}
        for p_name in sorted(params):
            # Deterministic seed order updated lazily below
            pass

        def canon(v: str) -> str:
            if v not in var_map:
                var_map[v] = f"V{len(var_map)}"
            return var_map[v]

        for pt_k, pt_v, _ in tokens[p_start:p_end]:
            if pt_k == "ID" and pt_v in params:
                canon(pt_v)

        norm_toks: List[str] = [f"ARITY:{len(params)}"]
        stmt_count = 0 if is_brace else 1
        t_idx = b_start
        while t_idx < b_end:
            tk, tv, _ = tokens[t_idx]
            prev_v = tokens[t_idx - 1][1] if t_idx > b_start else ""
            if tk == "ID" and tv in ("const", "let", "var"):
                norm_toks.append("DECL")
                if t_idx + 1 < b_end and tokens[t_idx + 1][0] == "ID":
                    v_id = tokens[t_idx + 1][1]
                    norm_toks.append(canon(v_id) if v_id in locals_bound else v_id)
                    # Skip optional `: Type` annotation up to `=`
                    if t_idx + 2 < b_end and tokens[t_idx + 2][1] == ":":
                        sk = t_idx + 3
                        d = 0
                        while sk < b_end:
                            sv = tokens[sk][1]
                            if sv in ("(", "[", "{", "<"):
                                d += 1
                            elif sv in (")", "]", "}", ">"):
                                d = max(0, d - 1)
                            elif d == 0 and sv in ("=", ";"):
                                break
                            sk += 1
                        t_idx = sk
                        continue
                    t_idx += 2
                    continue
            if tv == ";":
                stmt_count += 1
            elif tk == "ID" and tv in _JSTS_CONTROL_STMT_KEYWORDS:
                stmt_count += 1

            if tk == "ID" and tv in locals_bound and prev_v != ".":
                norm_toks.append(canon(tv))
            else:
                norm_toks.append(tv)
            t_idx += 1

        node_count = max(0, len(norm_toks) - 1)
        fp = hashlib.sha256(("JSTS:" + " ".join(norm_toks)).encode("utf-8")).hexdigest()[:16]
        results.append((qualname, fname, ln, cc, (fp, node_count, stmt_count)))
    return results


@dataclass
class _AnalyzedSnapshot:
    files_scanned: int
    functions_scanned: int
    max_observed_cc: int
    syntax_findings: List[Finding]
    layer_violations: Dict[Tuple[str, str, str], Finding]  # (rel, src_mod, dst_mod) -> Finding
    cycles: Dict[Tuple[str, ...], Finding]                 # tuple(comp) -> Finding
    func_cc: Dict[Tuple[str, str], Tuple[int, int, str]]   # (rel, qualname) -> (cc, lineno, short_name)
    clone_buckets: Dict[str, List[Tuple[str, int, str, str, int]]]  # fp -> [(rel, line, name, qualname, nodes)]


def _analyze_source_map(
    sources: Dict[str, str],
    layer_policy: Dict[str, Set[str]],
    min_clone_nodes: int,
    min_clone_stmts: int,
    pkg_dir_map: Optional[Dict[str, str]] = None,
) -> _AnalyzedSnapshot:
    known_layers = set(layer_policy.keys())
    pkg_map = pkg_dir_map or {}
    pkg_names_desc = sorted(pkg_map.keys(), key=len, reverse=True)
    mod_to_rel: Dict[str, str] = {}
    jsts_no_ext_to_mod: Dict[str, str] = {}
    file_trees: List[Tuple[str, str, bool, ast.AST]] = []
    jsts_files: List[Tuple[str, str, str]] = []
    syntax_findings: List[Finding] = []

    for rel in sorted(sources.keys()):
        raw_src = sources[rel]
        src = raw_src[1:] if raw_src.startswith("\ufeff") else raw_src
        mod = rel_path_to_module(rel)
        if mod:
            mod_to_rel[mod] = rel
        if _is_jsts_path(rel):
            low = rel.lower()
            no_ext = rel
            for ext in JSTS_EXTENSIONS:
                if low.endswith(ext):
                    no_ext = rel[: -len(ext)]
                    break
            if mod:
                jsts_no_ext_to_mod[no_ext] = mod
            jsts_files.append((rel, mod, _strip_jsts_comments_preserve_lines(src)))
            continue

        is_init = rel.endswith("/__init__.py") or rel == "__init__.py"
        try:
            tree = ast.parse(src, filename=rel)
            file_trees.append((rel, mod, is_init, tree))
        except SyntaxError as exc:
            syntax_findings.append(
                Finding(
                    rule_id="SYNTAX_ERROR",
                    severity="HIGH",
                    path=rel,
                    line=exc.lineno or 1,
                    message=f"Failed to parse Python file: {exc.msg}",
                    evidence=str(exc)[:120],
                )
            )

    known_modules = set(mod_to_rel.keys())
    dep_graph: Dict[str, Set[str]] = {m: set() for m in known_modules}
    layer_violations: Dict[Tuple[str, str, str], Finding] = {}
    clone_buckets: Dict[str, List[Tuple[str, int, str, str, int]]] = defaultdict(list)
    func_cc: Dict[Tuple[str, str], Tuple[int, int, str]] = {}
    func_count = 0
    max_observed_cc = 0

    for rel, mod, is_init, tree in file_trees:
        src_layer = infer_layer(mod, known_layers)
        for node in _iter_runtime_imports(tree):
            raw_targets = resolve_import_targets(node, mod, is_init, known_modules)
            for raw_t in raw_targets:
                internal = match_internal_module(raw_t, known_modules)
                if internal and mod and internal != mod:
                    dep_graph[mod].add(internal)
                    dst_layer = infer_layer(internal, known_layers)
                    if src_layer and dst_layer and src_layer != dst_layer:
                        allowed = layer_policy.get(src_layer, set())
                        if dst_layer not in allowed:
                            key = (rel, mod, internal)
                            if key not in layer_violations:
                                layer_violations[key] = Finding(
                                    rule_id="ILLEGAL_LAYER_IMPORT",
                                    severity="HIGH",
                                    path=rel,
                                    line=getattr(node, "lineno", 1),
                                    message=f"Layer '{src_layer}' must not import layer '{dst_layer}' (allowed: {sorted(allowed)})",
                                    evidence=f"{mod} -> {internal}",
                                )
                elif internal and mod and internal == mod and isinstance(node, ast.Import):
                    dep_graph[mod].add(internal)

        for qname, fnode in _iter_qualified_functions(tree):
            func_count += 1
            short_name = getattr(fnode, "name", qname)
            cc = compute_cyclomatic_complexity(fnode)
            if cc > max_observed_cc:
                max_observed_cc = cc
            prev = func_cc.get((rel, qname))
            if prev is None or cc > prev[0]:
                func_cc[(rel, qname)] = (cc, getattr(fnode, "lineno", 1), short_name)

            if short_name in TEST_LIFECYCLE_HOOKS:
                continue
            try:
                fp, n_nodes, n_stmts = normalized_func_fingerprint(fnode)
            except Exception:
                continue
            if n_nodes >= min_clone_nodes and n_stmts >= min_clone_stmts:
                clone_buckets[fp].append((rel, getattr(fnode, "lineno", 1), short_name, qname, n_nodes))

    for rel, mod, clean_js in jsts_files:
        src_layer = infer_layer(mod, known_layers)
        for spec, imp_line in _extract_jsts_runtime_imports(clean_js):
            internal = _resolve_jsts_specifier(spec, rel, jsts_no_ext_to_mod, pkg_map, pkg_names_desc)
            if internal and mod and internal != mod:
                dep_graph[mod].add(internal)
                dst_layer = infer_layer(internal, known_layers)
                if src_layer and dst_layer and src_layer != dst_layer:
                    allowed = layer_policy.get(src_layer, set())
                    if dst_layer not in allowed:
                        key = (rel, mod, internal)
                        if key not in layer_violations:
                            layer_violations[key] = Finding(
                                rule_id="ILLEGAL_LAYER_IMPORT",
                                severity="HIGH",
                                path=rel,
                                line=imp_line,
                                message=f"Layer '{src_layer}' must not import layer '{dst_layer}' (allowed: {sorted(allowed)})",
                                evidence=f"{mod} -> {internal} ({spec})",
                            )

        for qname, short_name, fline, cc, clone_meta in _analyze_jsts_functions(clean_js):
            func_count += 1
            if cc > max_observed_cc:
                max_observed_cc = cc
            prev = func_cc.get((rel, qname))
            if prev is None or cc > prev[0]:
                func_cc[(rel, qname)] = (cc, fline, short_name)
            if short_name in TEST_LIFECYCLE_HOOKS or clone_meta is None:
                continue
            fp, n_nodes, n_stmts = clone_meta
            if n_nodes >= min_clone_nodes and n_stmts >= min_clone_stmts:
                clone_buckets[fp].append((rel, fline, short_name, qname, n_nodes))

    sccs = tarjan_scc(dep_graph)
    cycles: Dict[Tuple[str, ...], Finding] = {}
    for comp in sccs:
        if len(comp) >= 2:
            key_c = tuple(comp)
            first_rel = mod_to_rel.get(comp[0], comp[0])
            cycles[key_c] = Finding(
                rule_id="CIRCULAR_DEPENDENCY",
                severity="HIGH",
                path=first_rel,
                line=1,
                message=f"Detected circular module dependency across {len(comp)} modules",
                evidence=" -> ".join(comp + [comp[0]]),
            )
        elif len(comp) == 1 and comp[0] in dep_graph.get(comp[0], set()):
            key_c = tuple(comp)
            first_rel = mod_to_rel.get(comp[0], comp[0])
            cycles[key_c] = Finding(
                rule_id="CIRCULAR_DEPENDENCY",
                severity="HIGH",
                path=first_rel,
                line=1,
                message=f"Detected self-import cycle in module '{comp[0]}'",
                evidence=f"{comp[0]} -> {comp[0]}",
            )

    return _AnalyzedSnapshot(
        files_scanned=len(sources),
        functions_scanned=func_count,
        max_observed_cc=max_observed_cc,
        syntax_findings=syntax_findings,
        layer_violations=layer_violations,
        cycles=cycles,
        func_cc=func_cc,
        clone_buckets=clone_buckets,
    )


def scan_repo(
    root: Path,
    layer_policy: Optional[Dict[str, Set[str]]] = None,
    max_complexity: int = 15,
    min_clone_nodes: int = 20,
    min_clone_stmts: int = 5,
    exclude_patterns: Optional[Sequence[str]] = None,
) -> Tuple[Dict[str, object], Optional[str]]:
    if not root.exists() or not root.is_dir():
        return {}, f"Directory not found: {root}"
    if max_complexity <= 0 or min_clone_nodes <= 0 or min_clone_stmts <= 0:
        return {}, "Thresholds (--max-complexity, --min-clone-nodes, --min-clone-stmts) must be positive integers"

def scan_repo(
    root: Path,
    layer_policy: Optional[Dict[str, Set[str]]] = None,
    max_complexity: int = 15,
    min_clone_nodes: int = 20,
    min_clone_stmts: int = 5,
    exclude_patterns: Optional[Sequence[str]] = None,
    allow_empty: bool = False,
) -> Tuple[Dict[str, object], Optional[str]]:
    if not root.exists() or not root.is_dir():
        return {}, f"Target directory not found: {root}"
    if max_complexity <= 0 or min_clone_nodes <= 0 or min_clone_stmts <= 0:
        return {}, "Thresholds (--max-complexity, --min-clone-nodes, --min-clone-stmts) must be positive integers"

    policy = layer_policy or {}
    py_files, escape_findings, pkg_dir_map = _collect_python_files(root, exclude_patterns=exclude_patterns)
    sources: Dict[str, str] = {}
    for full, rel in py_files:
        try:
            sources[rel] = full.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue

    snap = _analyze_source_map(
        sources,
        policy,
        min_clone_nodes=min_clone_nodes,
        min_clone_stmts=min_clone_stmts,
        pkg_dir_map=pkg_dir_map,
    )
    findings: List[Finding] = list(escape_findings) + list(snap.syntax_findings) + list(snap.layer_violations.values())
    if len(py_files) == 0 and not allow_empty and not escape_findings:
        findings.append(
            Finding(
                rule_id="NO_SOURCE_FILES_SCANNED",
                severity="HIGH",
                path=root.as_posix(),
                line=1,
                message="Zero Python/JS/TS source files found in target directory (pass --allow-empty to permit empty directories)",
                evidence="files_scanned=0",
            )
        )

    for (rel, _qname), (cc, lineno, short_name) in sorted(snap.func_cc.items()):
        if cc > max_complexity:
            findings.append(
                Finding(
                    rule_id="CYCLOMATIC_COMPLEXITY_SPIKE",
                    severity="HIGH",
                    path=rel,
                    line=lineno,
                    message=f"Function '{short_name}' cyclomatic complexity {cc} exceeds limit {max_complexity}",
                    evidence=f"cc={cc} > max={max_complexity}",
                )
            )

    for cyc_finding in snap.cycles.values():
        findings.append(cyc_finding)

    clone_group_count = 0
    for fp, members in sorted(snap.clone_buckets.items()):
        if len(members) >= 2:
            clone_group_count += 1
            locs = ", ".join(f"{r}:L{ln}:{fn}" for r, ln, fn, _, _ in members[:5])
            first_rel, first_ln, _, _, n_nodes = members[0]
            findings.append(
                Finding(
                    rule_id="LOGIC_CLONE_BLOCK",
                    severity="MEDIUM",
                    path=first_rel,
                    line=first_ln,
                    message=f"Detected {len(members)} structurally identical logic clones (ast_nodes={n_nodes}, hash={fp})",
                    evidence=locs,
                )
            )

    return {
        "mode": "scan-repo",
        "files_scanned": len(py_files),
        "functions_scanned": snap.functions_scanned,
        "max_observed_complexity": snap.max_observed_cc,
        "cycle_count": len(snap.cycles),
        "clone_group_count": clone_group_count,
        "finding_count": len(findings),
        "passed": len(findings) == 0,
        "findings": [asdict(f) for f in findings],
    }, None


def _load_git_tree_python_sources(
    repo_root: Path,
    rev: str,
    exclude_patterns: Optional[Sequence[str]] = None,
) -> Tuple[Dict[str, str], Dict[str, str], Optional[str]]:
    excludes = list(exclude_patterns or [])
    ver = subprocess.run(
        ["git", "rev-parse", "--verify", f"{rev}^{{commit}}"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if ver.returncode != 0:
        return {}, {}, f"Invalid git revision '{rev}' in {repo_root}: {ver.stderr.strip() or 'rev-parse failed'}"

    arch = subprocess.run(
        ["git", "archive", "--format=tar", rev],
        cwd=str(repo_root),
        capture_output=True,
    )
    if arch.returncode != 0:
        return {}, {}, f"git archive failed for '{rev}': {arch.stderr.decode('utf-8', errors='replace').strip()}"

    sources: Dict[str, str] = {}
    pkg_dir_map: Dict[str, str] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(arch.stdout), mode="r:*") as tf:
            for member in tf.getmembers():
                if not member.isfile():
                    continue
                rel = member.name.replace("\\", "/").lstrip("./")
                parts = rel.split("/")
                if any(p in SKIP_DIRS for p in parts[:-1]):
                    continue
                if parts[-1] == "package.json":
                    fobj_p = tf.extractfile(member)
                    if fobj_p is not None:
                        try:
                            pj = json.loads(fobj_p.read().decode("utf-8-sig", errors="replace"))
                            if isinstance(pj, dict) and isinstance(pj.get("name"), str) and pj["name"].strip():
                                pkg_dir_map[pj["name"].strip()] = "/".join(parts[:-1])
                        except json.JSONDecodeError:
                            pass
                    continue
                if not _is_supported_source_file(parts[-1]):
                    continue
                if excludes and (_matches_exclude(rel, parts[-1], excludes) or any(
                    _matches_exclude("/".join(parts[: idx + 1]), parts[idx], excludes) for idx in range(len(parts) - 1)
                )):
                    continue
                fobj = tf.extractfile(member)
                if fobj is None:
                    continue
                raw_bytes = fobj.read()
                sources[rel] = raw_bytes.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    except (tarfile.TarError, OSError) as exc:
        return {}, {}, f"Failed to read git archive for '{rev}': {exc}"
    return sources, pkg_dir_map, None


def scan_diff(
    repo_root: Path,
    base_rev: str,
    head_rev: str = "WORKTREE",
    layer_policy: Optional[Dict[str, Set[str]]] = None,
    max_complexity: int = 15,
    min_clone_nodes: int = 20,
    min_clone_stmts: int = 5,
    exclude_patterns: Optional[Sequence[str]] = None,
) -> Tuple[Dict[str, object], Optional[str]]:
    """Diff-scoped architectural fitness gate enforcing legacy CC ratchet ('新增<=15，遗留只降不升')."""
    if not repo_root.exists() or not repo_root.is_dir():
        return {}, f"Repository directory not found: {repo_root}"
    if max_complexity <= 0 or min_clone_nodes <= 0 or min_clone_stmts <= 0:
        return {}, "Thresholds (--max-complexity, --min-clone-nodes, --min-clone-stmts) must be positive integers"

    base_sources, base_pkg_map, b_err = _load_git_tree_python_sources(repo_root, base_rev, exclude_patterns=exclude_patterns)
    if b_err:
        return {}, b_err

    escape_findings: List[Finding] = []
    if head_rev == "WORKTREE":
        py_files, escape_findings, head_pkg_map = _collect_python_files(repo_root, exclude_patterns=exclude_patterns)
        head_sources: Dict[str, str] = {}
        for full, rel in py_files:
            try:
                head_sources[rel] = full.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
    else:
        head_sources, head_pkg_map, h_err = _load_git_tree_python_sources(repo_root, head_rev, exclude_patterns=exclude_patterns)
        if h_err:
            return {}, h_err

    policy = layer_policy or {}
    base_snap = _analyze_source_map(
        base_sources, policy, min_clone_nodes=min_clone_nodes, min_clone_stmts=min_clone_stmts, pkg_dir_map=base_pkg_map
    )
    head_snap = _analyze_source_map(
        head_sources, policy, min_clone_nodes=min_clone_nodes, min_clone_stmts=min_clone_stmts, pkg_dir_map=head_pkg_map
    )

    touched_files = sorted(
        rel
        for rel, src in head_sources.items()
        if (
            rel not in base_sources
            or base_sources[rel].replace("\r\n", "\n").replace("\r", "\n")
            != src.replace("\r\n", "\n").replace("\r", "\n")
        )
    )
    touched_set = set(touched_files)

    findings: List[Finding] = list(escape_findings)
    for sf in head_snap.syntax_findings:
        if sf.path in touched_set:
            findings.append(sf)

    # 1. Newly introduced illegal cross-layer imports in touched files
    for key, lf in sorted(head_snap.layer_violations.items()):
        if key[0] in touched_set and key not in base_snap.layer_violations:
            findings.append(lf)

    # 2. Newly introduced or expanded circular dependencies
    for cyc_key, cf in sorted(head_snap.cycles.items()):
        if cyc_key not in base_snap.cycles:
            findings.append(cf)

    # 3. Cyclomatic complexity: new function <= max_complexity; legacy function ratchet <= max(base_cc, max_complexity)
    for (rel, qname), (cc, lineno, short_name) in sorted(head_snap.func_cc.items()):
        if rel not in touched_set:
            continue
        base_entry = base_snap.func_cc.get((rel, qname))
        if base_entry is None:
            if cc > max_complexity:
                findings.append(
                    Finding(
                        rule_id="CYCLOMATIC_COMPLEXITY_SPIKE",
                        severity="HIGH",
                        path=rel,
                        line=lineno,
                        message=f"New function '{short_name}' cyclomatic complexity {cc} exceeds limit {max_complexity}",
                        evidence=f"new_cc={cc} > max={max_complexity}",
                    )
                )
        else:
            base_cc = base_entry[0]
            allowed_cc = max(base_cc, max_complexity)
            if cc > allowed_cc:
                findings.append(
                    Finding(
                        rule_id="CYCLOMATIC_COMPLEXITY_SPIKE",
                        severity="HIGH",
                        path=rel,
                        line=lineno,
                        message=(
                            f"Legacy function '{short_name}' cyclomatic complexity increased from {base_cc} to {cc} "
                            f"(ratchet limit {allowed_cc})"
                        ),
                        evidence=f"head_cc={cc} > base_cc={base_cc} (limit={allowed_cc})",
                    )
                )

    # 4. Newly introduced logic clone groups involving touched files
    base_clone_members: Set[Tuple[str, str, str]] = set()
    for b_fp, b_members in base_snap.clone_buckets.items():
        if len(b_members) >= 2:
            for b_rel, _, _, b_qname, _ in b_members:
                base_clone_members.add((b_fp, b_rel, b_qname))

    new_clone_groups = 0
    for fp, members in sorted(head_snap.clone_buckets.items()):
        if len(members) < 2:
            continue
        has_new_touched_member = any(
            (r in touched_set) and ((fp, r, qn) not in base_clone_members)
            for r, _, _, qn, _ in members
        )
        if has_new_touched_member:
            new_clone_groups += 1
            touched_first = next((m for m in members if m[0] in touched_set), members[0])
            locs = ", ".join(f"{r}:L{ln}:{fn}" for r, ln, fn, _, _ in members[:5])
            findings.append(
                Finding(
                    rule_id="LOGIC_CLONE_BLOCK",
                    severity="MEDIUM",
                    path=touched_first[0],
                    line=touched_first[1],
                    message=f"Diff introduces structurally identical logic clone across {len(members)} functions (ast_nodes={touched_first[4]}, hash={fp})",
                    evidence=locs,
                )
            )

    return {
        "mode": "scan-diff",
        "base_rev": base_rev,
        "head_rev": head_rev,
        "touched_source_files": len(touched_files),
        "touched_python_files": len(touched_files),
        "touched_paths": touched_files,
        "files_scanned": head_snap.files_scanned,
        "functions_scanned": head_snap.functions_scanned,
        "new_clone_group_count": new_clone_groups,
        "finding_count": len(findings),
        "passed": len(findings) == 0,
        "findings": [asdict(f) for f in findings],
    }, None


def _write_tree(base: Path, files: Dict[str, str]) -> None:
    for rel, content in files.items():
        target = base / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def run_demo_synthetic() -> Dict[str, object]:
    policy: Dict[str, Set[str]] = {
        "domain": set(),
        "application": {"domain"},
        "infra": {"domain", "application"},
        "api": {"application", "domain"},
    }
    healthy_files = {
        "domain/__init__.py": "",
        "domain/order.py": (
            "def calc_total(prices, tax_rate):\n"
            "    subtotal = sum(prices)\n"
            "    if subtotal <= 0:\n"
            "        return 0.0\n"
            "    return round(subtotal * (1.0 + tax_rate), 2)\n"
        ),
        "application/__init__.py": "",
        "application/checkout.py": (
            "from domain.order import calc_total\n"
            "def run_checkout(items, tax_rate):\n"
            "    return calc_total(items, tax_rate)\n"
        ),
        "infra/__init__.py": "",
        "infra/repo.py": (
            "from domain.order import calc_total\n"
            "def save_estimate(items):\n"
            "    return calc_total(items, 0.08)\n"
        ),
        "api/__init__.py": "",
        "api/handler.py": (
            "from application.checkout import run_checkout\n"
            "def post_order(payload):\n"
            "    return {'total': run_checkout(payload.get('items', []), 0.1)}\n"
        ),
    }

    eroded_files = {
        "domain/__init__.py": "",
        "domain/order.py": (
            "from infra.repo import fetch_tax\n"
            "def calc_order_a(items, rate, cap):\n"
            "    total = 0\n"
            "    for x in items:\n"
            "        if x > 0:\n"
            "            total += x\n"
            "    taxed = total * (1 + rate)\n"
            "    if taxed > cap:\n"
            "        return cap\n"
            "    return taxed\n"
        ),
        "application/__init__.py": "",
        "application/checkout.py": (
            "from infra.repo import fetch_tax\n"
            "def calc_order_b(vals, pct, limit):\n"
            "    acc = 0\n"
            "    for v in vals:\n"
            "        if v > 0:\n"
            "            acc += v\n"
            "    out = acc * (1 + pct)\n"
            "    if out > limit:\n"
            "        return limit\n"
            "    return out\n"
        ),
        "infra/__init__.py": "",
        "infra/repo.py": (
            "from application.checkout import calc_order_b\n"
            "def fetch_tax(region):\n"
            "    return 0.08 if region == 'US' else 0.2\n"
        ),
        "api/__init__.py": "",
        "api/handler.py": (
            "from application.checkout import calc_order_b\n"
            "def monster_router(a, b, c, d, e, f, g, h):\n"
            "    score = 0\n"
            "    if a > 1 and b > 1:\n"
            "        score += 1\n"
            "    if c > 1 or d > 1:\n"
            "        score += 2\n"
            "    if e > 1 and f > 1:\n"
            "        score += 3\n"
            "    if g > 1 or h > 1:\n"
            "        score += 4\n"
            "    for i in range(5):\n"
            "        if i % 2 == 0 and a > i:\n"
            "            score += i\n"
            "        elif b > i or c > i:\n"
            "            score -= i\n"
            "    if d > 10 and e > 10:\n"
            "        score += 10\n"
            "    return score\n"
        ),
    }

    with tempfile.TemporaryDirectory() as tmp:
        h_dir = Path(tmp) / "healthy"
        e_dir = Path(tmp) / "eroded"
        _write_tree(h_dir, healthy_files)
        _write_tree(e_dir, eroded_files)
        h_rep, _ = scan_repo(h_dir, layer_policy=policy, max_complexity=12, min_clone_nodes=20, min_clone_stmts=5)
        e_rep, _ = scan_repo(e_dir, layer_policy=policy, max_complexity=12, min_clone_nodes=20, min_clone_stmts=5)

    return {
        "mode": "demo-synthetic",
        "scenarios": [
            {
                "name": "healthy_layered_repo",
                "expected": "PASS",
                "actual": "PASS" if h_rep["passed"] else "BLOCK",
                "finding_count": h_rep["finding_count"],
                "rule_ids": sorted({f["rule_id"] for f in h_rep["findings"]}),
            },
            {
                "name": "ai_eroded_repo",
                "expected": "BLOCK",
                "actual": "PASS" if e_rep["passed"] else "BLOCK",
                "finding_count": e_rep["finding_count"],
                "rule_ids": sorted({f["rule_id"] for f in e_rep["findings"]}),
            },
        ],
    }


def _check(name: str, condition: bool, detail: str, failures: List[str]) -> None:
    if not condition:
        failures.append(f"FAIL [{name}]: {detail}")


def run_selftest() -> int:
    """Assert-free regression suite (safe under python -O). Covers normal, failure, and missing inputs."""
    failures: List[str] = []
    total = 0

    def case(name: str, condition: bool, detail: str) -> None:
        nonlocal total
        total += 1
        _check(name, condition, detail, failures)

    policy: Dict[str, Set[str]] = {
        "domain": set(),
        "application": {"domain"},
        "infra": {"domain", "application"},
    }

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # 1. Clean layered repo passes
        d1 = root / "c1"
        _write_tree(
            d1,
            {
                "domain/m.py": "def f(x):\n    return x + 1\n",
                "application/s.py": "from domain.m import f\ndef g(x):\n    return f(x)\n",
            },
        )
        r1, e1 = scan_repo(d1, layer_policy=policy)
        case("clean_layered_pass", e1 is None and r1["passed"], f"r1={r1} e1={e1}")

        # 2. Illegal cross-layer import blocked
        d2 = root / "c2"
        _write_tree(
            d2,
            {
                "domain/m.py": "from infra.db import query\ndef f():\n    return query()\n",
                "infra/db.py": "def query():\n    return 1\n",
            },
        )
        r2, _ = scan_repo(d2, layer_policy=policy)
        case(
            "illegal_layer_import_blocked",
            (not r2["passed"]) and any(f["rule_id"] == "ILLEGAL_LAYER_IMPORT" for f in r2["findings"]),
            f"r2={r2}",
        )

        # 3. Same-layer import allowed
        d3 = root / "c3"
        _write_tree(
            d3,
            {
                "domain/a.py": "from domain.b import helper\ndef f():\n    return helper()\n",
                "domain/b.py": "def helper():\n    return 42\n",
            },
        )
        r3, _ = scan_repo(d3, layer_policy=policy)
        case("same_layer_import_allowed", r3["passed"], f"r3={r3}")

        # 4. 2-node cycle detected by Tarjan SCC
        d4 = root / "c4"
        _write_tree(
            d4,
            {
                "a.py": "import b\ndef f():\n    return 1\n",
                "b.py": "import a\ndef g():\n    return 2\n",
            },
        )
        r4, _ = scan_repo(d4)
        case(
            "two_node_cycle_detected",
            r4["cycle_count"] == 1 and any(f["rule_id"] == "CIRCULAR_DEPENDENCY" for f in r4["findings"]),
            f"r4={r4}",
        )

        # 5. 3-node transitive cycle detected
        d5 = root / "c5"
        _write_tree(
            d5,
            {
                "a.py": "import b\n",
                "b.py": "import c\n",
                "c.py": "import a\n",
            },
        )
        r5, _ = scan_repo(d5)
        case("three_node_cycle_detected", r5["cycle_count"] == 1, f"r5={r5}")

        # 6. Relative import resolved & caught as illegal layer import
        d6 = root / "c6"
        _write_tree(
            d6,
            {
                "domain/__init__.py": "",
                "domain/m.py": "from ..infra import db\n",
                "infra/__init__.py": "",
                "infra/db.py": "X = 1\n",
            },
        )
        r6, _ = scan_repo(d6, layer_policy=policy)
        case(
            "relative_import_illegal_layer",
            any(f["rule_id"] == "ILLEGAL_LAYER_IMPORT" for f in r6["findings"]),
            f"r6={r6}",
        )

        # 7. Renamed-variable logic clone detected
        d7 = root / "c7"
        _write_tree(
            d7,
            {
                "p1.py": (
                    "def score_a(items, k):\n"
                    "    s = 0\n"
                    "    for x in items:\n"
                    "        if x > 0:\n"
                    "            s += x\n"
                    "    res = s * k\n"
                    "    if res > 100:\n"
                    "        return 100\n"
                    "    return res\n"
                ),
                "p2.py": (
                    "def score_b(values, mult):\n"
                    "    total = 0\n"
                    "    for item in values:\n"
                    "        if item > 0:\n"
                    "            total += item\n"
                    "    out = total * mult\n"
                    "    if out > 100:\n"
                    "        return 100\n"
                    "    return out\n"
                ),
            },
        )
        r7, _ = scan_repo(d7, min_clone_nodes=20, min_clone_stmts=5)
        case(
            "renamed_clone_detected",
            r7["clone_group_count"] == 1 and any(f["rule_id"] == "LOGIC_CLONE_BLOCK" for f in r7["findings"]),
            f"r7={r7}",
        )

        # 8. Distinct logic NOT false-flagged as clone
        d8 = root / "c8"
        _write_tree(
            d8,
            {
                "p1.py": (
                    "def f1(xs):\n"
                    "    s = 0\n"
                    "    for x in xs:\n"
                    "        if x > 0:\n"
                    "            s += x\n"
                    "    if s > 50:\n"
                    "        return 50\n"
                    "    return s\n"
                ),
                "p2.py": (
                    "def f2(xs):\n"
                    "    p = 1\n"
                    "    for x in xs:\n"
                    "        if x < 0:\n"
                    "            p *= x\n"
                    "    if p < -50:\n"
                    "        return -50\n"
                    "    return p\n"
                ),
            },
        )
        r8, _ = scan_repo(d8, min_clone_nodes=20, min_clone_stmts=5)
        case("distinct_logic_no_false_clone", r8["clone_group_count"] == 0, f"r8={r8}")

        # 9. Trivial short getters NOT false-flagged
        d9 = root / "c9"
        _write_tree(
            d9,
            {
                "g1.py": "def get_a(obj):\n    return obj.val\n",
                "g2.py": "def get_b(rec):\n    return rec.val\n",
            },
        )
        r9, _ = scan_repo(d9, min_clone_nodes=20, min_clone_stmts=5)
        case("trivial_getters_ignored", r9["clone_group_count"] == 0, f"r9={r9}")

        # 10. Cyclomatic complexity spike blocked
        d10 = root / "c10"
        _write_tree(
            d10,
            {
                "cc.py": (
                    "def branchy(a, b, c):\n"
                    "    if a:\n        return 1\n"
                    "    if b:\n        return 2\n"
                    "    if c:\n        return 3\n"
                    "    return 0\n"
                )
            },
        )
        r10, _ = scan_repo(d10, max_complexity=3)
        case(
            "complexity_spike_blocked",
            any(f["rule_id"] == "CYCLOMATIC_COMPLEXITY_SPIKE" for f in r10["findings"]),
            f"r10={r10}",
        )

        # 11. Exact complexity threshold passes (boundary)
        r11, _ = scan_repo(d10, max_complexity=4)
        case("complexity_exact_limit_passes", r11["passed"], f"r11={r11}")

        # 12. Syntax error handled gracefully
        d12 = root / "c12"
        _write_tree(d12, {"broken.py": "def oops(:\n    pass\n"})
        r12, e12 = scan_repo(d12)
        case(
            "syntax_error_reported_gracefully",
            e12 is None and any(f["rule_id"] == "SYNTAX_ERROR" for f in r12["findings"]),
            f"r12={r12} e12={e12}",
        )

        # 13. Missing directory returns clean error
        _, err_dir = scan_repo(root / "does-not-exist")
        case("missing_dir_error", err_dir is not None, f"err_dir={err_dir}")

        # 14. Missing & invalid policy JSON return clean errors
        _, err_p_miss = load_policy(root / "no-policy.json")
        bad_p = root / "bad.json"
        bad_p.write_text("{not valid json", encoding="utf-8")
        _, err_p_bad = load_policy(bad_p)
        case("missing_and_invalid_policy_error", (err_p_miss is not None) and (err_p_bad is not None), "policy err missing")

        # 15. Empty directory fails closed by default unless allow_empty=True
        d15 = root / "empty"
        d15.mkdir()
        r15_def, e15_def = scan_repo(d15)
        r15_allow, e15_allow = scan_repo(d15, allow_empty=True)
        case(
            "empty_dir_fail_closed_unless_allow_empty",
            e15_def is None
            and (not r15_def["passed"])
            and any(f["rule_id"] == "NO_SOURCE_FILES_SCANNED" for f in r15_def["findings"])
            and e15_allow is None
            and r15_allow["passed"]
            and r15_allow["files_scanned"] == 0,
            f"def={r15_def} allow={r15_allow}",
        )

        # 16. `if TYPE_CHECKING:` imports do not cause false cycle or false layer violation
        d17 = root / "type_checking_guard"
        _write_tree(
            d17,
            {
                "domain/__init__.py": "",
                "domain/order.py": (
                    "from typing import TYPE_CHECKING\n"
                    "if TYPE_CHECKING:\n"
                    "    from application.checkout import Checkout\n"
                    "def calc(x):\n"
                    "    return x + 1\n"
                ),
                "application/__init__.py": "",
                "application/checkout.py": (
                    "from domain.order import calc\n"
                    "class Checkout:\n"
                    "    def run(self, x):\n"
                    "        return calc(x)\n"
                ),
            },
        )
        r17, e17 = scan_repo(d17, layer_policy={"domain": set(), "application": {"domain"}})
        case("type_checking_guard_zero_fp", e17 is None and r17["passed"] and r17["finding_count"] == 0, f"r17={r17}")

        # 17. ExceptHandler variable rename clone caught
        d18 = root / "except_clone"
        _write_tree(
            d18,
            {
                "mod.py": (
                    "def f1(raw, fb):\n"
                    "    t = 0\n"
                    "    for x in raw:\n"
                    "        try:\n"
                    "            v = int(x)\n"
                    "            if v > 0:\n"
                    "                t += v\n"
                    "        except ValueError as err_a:\n"
                    "            t += len(str(err_a)) * 0 + fb\n"
                    "    return t\n\n"
                    "def f2(items, dval):\n"
                    "    a = 0\n"
                    "    for y in items:\n"
                    "        try:\n"
                    "            n = int(y)\n"
                    "            if n > 0:\n"
                    "                a += n\n"
                    "        except ValueError as err_b:\n"
                    "            a += len(str(err_b)) * 0 + dval\n"
                    "    return a\n"
                )
            },
        )
        r18, e18 = scan_repo(d18)
        r18_rules = {f["rule_id"] for f in r18.get("findings", [])}
        case("except_var_rename_clone_caught", e18 is None and "LOGIC_CLONE_BLOCK" in r18_rules, f"r18={r18}")

        # 18. --exclude skips legacy subdirectory cleanly
        d19 = root / "exclude_legacy"
        _write_tree(
            d19,
            {
                "core.py": "def ok(x):\n    return x + 1\n",
                "legacy/bad.py": "def bad(a,b,c,d,e,f,g,h):\n    return 1 if a and b and c and d and e and f and g and h else 0\n",
            },
        )
        r19, e19 = scan_repo(d19, max_complexity=5, exclude_patterns=["legacy"])
        case("exclude_skips_legacy_dir", e19 is None and r19["passed"] and r19["files_scanned"] == 1, f"r19={r19}")

        # 19. Non-positive thresholds fail cleanly
        _, e20a = scan_repo(d15, max_complexity=0)
        _, e20b = scan_repo(d15, min_clone_nodes=0)
        _, e20c = scan_repo(d15, min_clone_stmts=-1)
        case("invalid_thresholds_error", all(x is not None for x in (e20a, e20b, e20c)), "expected threshold errors")

        # 20. Intra-package `from . import util` with package `__init__.py` re-export causes zero fake cycle
        d21 = root / "pkg_submod_no_fake_cycle"
        _write_tree(
            d21,
            {
                "pkg/__init__.py": "from .core import Engine\n",
                "pkg/core.py": "from . import util\nclass Engine:\n    pass\n",
                "pkg/util.py": "CONST = 1\n",
            },
        )
        r21, e21 = scan_repo(d21)
        case("intra_package_from_dot_import_submod_no_fake_cycle", e21 is None and r21["cycle_count"] == 0, f"r21={r21}")

        # 21. Distinct external callable/class adapters (`ExtractorA` vs `ExtractorB`) not false-flagged as clones
        d22 = root / "distinct_external_adapters"
        _write_tree(
            d22,
            {
                "a.py": (
                    "from ext import ExtractorA\n"
                    "def run_a(self, lines):\n"
                    "    src = '\\n'.join(lines)\n"
                    "    p = ExtractorA(self.md)\n"
                    "    p.feed(src)\n"
                    "    p.close()\n"
                    "    return ''.join(p.cleandoc).split('\\n')\n"
                ),
                "b.py": (
                    "from ext import ExtractorB\n"
                    "def run_b(self, lines):\n"
                    "    src = '\\n'.join(lines)\n"
                    "    p = ExtractorB(self.md)\n"
                    "    p.feed(src)\n"
                    "    p.close()\n"
                    "    return ''.join(p.cleandoc).split('\\n')\n"
                ),
            },
        )
        r22, _ = scan_repo(d22, min_clone_nodes=20, min_clone_stmts=5)
        case("distinct_external_class_adapters_not_cloned", r22["clone_group_count"] == 0, f"r22={r22}")

        # 22. Large (>=35 AST nodes) unittest `setUpClass` fixture hooks exempted from false clone block
        d23 = root / "unittest_lifecycle_exempt"
        _write_tree(
            d23,
            {
                "t1.py": (
                    "class T1:\n"
                    "    @classmethod\n"
                    "    def setUpClass(cls):\n"
                    "        cls.buf = []\n"
                    "        for i in range(8):\n"
                    "            if i % 2 == 0:\n"
                    "                cls.buf.append(i * 3)\n"
                    "        cls.total = sum(cls.buf)\n"
                    "        if cls.total < 0:\n"
                    "            cls.total = 0\n"
                ),
                "t2.py": (
                    "class T2:\n"
                    "    @classmethod\n"
                    "    def setUpClass(cls):\n"
                    "        cls.arr = []\n"
                    "        for k in range(8):\n"
                    "            if k % 2 == 0:\n"
                    "                cls.arr.append(k * 3)\n"
                    "        cls.acc = sum(cls.arr)\n"
                    "        if cls.acc < 0:\n"
                    "            cls.acc = 0\n"
                ),
            },
        )
        r23, _ = scan_repo(d23, min_clone_nodes=20, min_clone_stmts=5)
        case("unittest_setupclass_exempt", r23["clone_group_count"] == 0, f"r23={r23}")

        # 23. UTF-8 BOM Python file & UTF-8 BOM policy JSON parsed without SYNTAX_ERROR
        d24 = root / "bom_support"
        (d24 / "domain").mkdir(parents=True)
        (d24 / "domain/calc.py").write_bytes("\ufeffdef add(a, b):\n    return a + b\n".encode("utf-8"))
        bom_pol = root / "bom_pol.json"
        bom_pol.write_bytes('\ufeff{"layers": {"domain": []}}'.encode("utf-8"))
        pol24, perr24 = load_policy(bom_pol)
        r24, e24 = scan_repo(d24, layer_policy=pol24)
        case("utf8_bom_source_and_policy_clean", perr24 is None and e24 is None and r24["passed"], f"perr={perr24} r24={r24}")

        # 24. Out-of-root directory symlink / NTFS junction blocked with SYMLINK_OR_JUNCTION_ESCAPE
        d25 = root / "junc_repo"
        d25.mkdir()
        (d25 / "clean.py").write_text("def c():\n    return 1\n", encoding="utf-8")
        ext25 = root / "outside_target"
        ext25.mkdir()
        (ext25 / "ext.py").write_text("def e():\n    return 2\n", encoding="utf-8")
        link25 = d25 / "escape"
        linked = False
        try:
            link25.symlink_to(ext25, target_is_directory=True)
            linked = True
        except OSError:
            if os.name == "nt":
                linked = subprocess.run(["cmd", "/c", "mklink", "/J", str(link25), str(ext25)], capture_output=True).returncode == 0
        r25, _ = scan_repo(d25)
        if linked:
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "rmdir", str(link25)], capture_output=True)
            else:
                link25.unlink(missing_ok=True)
        case(
            "out_of_root_junction_blocked",
            (not linked) or any(f["rule_id"] == "SYMLINK_OR_JUNCTION_ESCAPE" for f in r25["findings"]),
            f"linked={linked} r25={r25}",
        )

        # 25 & 26 & 27. `scan_diff` git ratchet: clean helper on legacy high-CC file passes; legacy CC increase blocks; invalid base rev errors
        g_repo = root / "git_ratchet"
        g_repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=str(g_repo), check=True)
        subprocess.run(["git", "config", "user.email", "t@example.org"], cwd=str(g_repo), check=True)
        subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(g_repo), check=True)
        legacy_fn = (
            "def legacy_monster(x):\n"
            + "".join(f"    if x == {i}:\n        return {i}\n" for i in range(8))
            + "    return -1\n"
        )
        (g_repo / "app.py").write_text(legacy_fn, encoding="utf-8")
        subprocess.run(["git", "add", "app.py"], cwd=str(g_repo), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init legacy"], cwd=str(g_repo), check=True)
        base_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(g_repo), capture_output=True, text=True, check=True).stdout.strip()

        # Touch app.py with a small new helper (CC=2 <= max_complexity=5), keeping legacy_monster at CC=9
        (g_repo / "app.py").write_text(legacy_fn + "\ndef small_helper(v):\n    return v if v > 0 else 0\n", encoding="utf-8")
        rd_ok, ed_ok = scan_diff(g_repo, base_rev=base_sha, max_complexity=5)
        case("scan_diff_legacy_ratchet_allows_untouched_debt", ed_ok is None and bool(rd_ok.get("passed")), f"rd_ok={rd_ok} ed={ed_ok}")

        # Now increase legacy_monster CC from 9 -> 11
        worse_legacy = legacy_fn.replace("    return -1\n", "    if x == 99:\n        return 99\n    if x == 100:\n        return 100\n    return -1\n")
        (g_repo / "app.py").write_text(worse_legacy, encoding="utf-8")
        rd_bad, ed_bad = scan_diff(g_repo, base_rev=base_sha, max_complexity=5)
        case(
            "scan_diff_legacy_ratchet_blocks_cc_increase",
            ed_bad is None and (not rd_bad.get("passed")) and any(f["rule_id"] == "CYCLOMATIC_COMPLEXITY_SPIKE" for f in rd_bad.get("findings", [])),
            f"rd_bad={rd_bad}",
        )

        _, ed_inv = scan_diff(g_repo, base_rev="deadbeef999999", max_complexity=5)
        case("scan_diff_invalid_base_rev_error", ed_inv is not None, f"ed_inv={ed_inv}")

        # 29 & 30. TypeScript monorepo workspace (@scope/pkg): JSDoc/import-type zero FP + 4 TS drift classes caught
        ts_clean = root / "ts_clean"
        _write_tree(
            ts_clean,
            {
                "packages/system/package.json": '{"name": "@demo/system"}\n',
                "packages/system/src/index.ts": (
                    "/**\n * Example JSDoc: import { Widget } from '@demo/react';\n */\n"
                    "import type { WidgetProps } from '@demo/react';\n"
                    "export function clampVal(v: number, lo: number, hi: number): number {\n"
                    "  return v < lo ? lo : v > hi ? hi : v;\n"
                    "}\n"
                    "export type ReExported = WidgetProps;\n"
                ),
                "packages/react/package.json": '{"name": "@demo/react"}\n',
                "packages/react/src/index.tsx": (
                    "import { clampVal } from '@demo/system';\n"
                    "export type WidgetProps = { value: number };\n"
                    "export const Widget = (p: WidgetProps) => clampVal(p.value, 0, 10);\n"
                ),
            },
        )
        ts_pol = {"system": set(), "react": {"system"}}
        r29, e29 = scan_repo(ts_clean, layer_policy=ts_pol)
        case(
            "ts_monorepo_jsdoc_and_import_type_zero_fp",
            e29 is None and r29["passed"] and r29["files_scanned"] == 2 and r29["finding_count"] == 0,
            f"r29={r29} e29={e29}",
        )

        ts_eroded = root / "ts_eroded"
        _write_tree(
            ts_eroded,
            {
                "packages/system/package.json": '{"name": "@demo/system"}\n',
                "packages/system/src/a.ts": (
                    "import { useWidget } from '@demo/react';\n"
                    "import { scoreTwo } from './b';\n"
                    "export const keep = [useWidget, scoreTwo];\n"
                    "export function scoreOne(arr: number[], k: number, cap: number): number {\n"
                    "  let acc = 0;\n"
                    "  for (let i = 0; i < arr.length; i++) {\n"
                    "    const v = arr[i];\n"
                    "    if (v > 0) { acc += v * k; }\n"
                    "  }\n"
                    "  if (acc > cap) { return cap; }\n"
                    "  return acc;\n"
                    "}\n"
                    "export function spikey(x: number, y: number): number {\n"
                    "  if (x === 1 && y > 1) return 1;\n"
                    "  if (x === 2 && y > 2) return 2;\n"
                    "  if (x === 3 || y > 3) return 3;\n"
                    "  return 0;\n"
                    "}\n"
                ),
                "packages/system/src/b.ts": (
                    "import { scoreOne } from './a';\n"
                    "export const back = scoreOne;\n"
                    "export function scoreTwo(nums: number[], mul: number, lim: number): number {\n"
                    "  let sum = 0;\n"
                    "  for (let p = 0; p < nums.length; p++) {\n"
                    "    const cur = nums[p];\n"
                    "    if (cur > 0) { sum += cur * mul; }\n"
                    "  }\n"
                    "  if (sum > lim) { return lim; }\n"
                    "  return sum;\n"
                    "}\n"
                ),
                "packages/react/package.json": '{"name": "@demo/react"}\n',
                "packages/react/src/index.ts": "export const useWidget = () => 1;\n",
            },
        )
        r30, e30 = scan_repo(ts_eroded, layer_policy=ts_pol, max_complexity=5, min_clone_nodes=20, min_clone_stmts=5)
        r30_rules = {f["rule_id"] for f in r30.get("findings", [])}
        case(
            "ts_monorepo_all_4_drift_classes_caught",
            e30 is None
            and (not r30["passed"])
            and {"ILLEGAL_LAYER_IMPORT", "CIRCULAR_DEPENDENCY", "CYCLOMATIC_COMPLEXITY_SPIKE", "LOGIC_CLONE_BLOCK"}.issubset(r30_rules),
            f"r30_rules={r30_rules} r30={r30}",
        )

        # 31. CRLF vs LF normalization in scan_diff (Windows autocrlf worktree must not mark untouched files touched)
        crlf_repo = root / "crlf_git"
        crlf_repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=str(crlf_repo), check=True)
        subprocess.run(["git", "config", "user.email", "t@example.org"], cwd=str(crlf_repo), check=True)
        subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(crlf_repo), check=True)
        (crlf_repo / "untouched.ts").write_bytes(b"export const a = 1;\r\nexport const b = 2;\r\n")
        (crlf_repo / "edited.ts").write_bytes(b"export const c = 3;\r\n")
        subprocess.run(["git", "add", "untouched.ts", "edited.ts"], cwd=str(crlf_repo), check=True)
        subprocess.run(["git", "-c", "core.autocrlf=false", "commit", "-q", "-m", "crlf init"], cwd=str(crlf_repo), check=True)
        (crlf_repo / "untouched.ts").write_bytes(b"export const a = 1;\nexport const b = 2;\n")
        (crlf_repo / "edited.ts").write_bytes(b"export const c = 3;\nexport const d = 4;\n")
        rd31, ed31 = scan_diff(crlf_repo, base_rev="HEAD", head_rev="WORKTREE")
        case(
            "scan_diff_crlf_vs_lf_only_counts_real_edits",
            ed31 is None and rd31.get("touched_source_files") == 1 and rd31.get("touched_paths") == ["edited.ts"],
            f"rd31={rd31} ed31={ed31}",
        )

    # 28. Synthetic demo verifies healthy PASS & eroded BLOCK across all 4 rule classes
    demo = run_demo_synthetic()
    sc = {s["name"]: s for s in demo["scenarios"]}
    eroded_rules = set(sc["ai_eroded_repo"]["rule_ids"])
    expected_4 = {
        "ILLEGAL_LAYER_IMPORT",
        "CIRCULAR_DEPENDENCY",
        "LOGIC_CLONE_BLOCK",
        "CYCLOMATIC_COMPLEXITY_SPIKE",
    }
    case(
        "demo_synthetic_all_4_rules",
        sc["healthy_layered_repo"]["actual"] == "PASS"
        and sc["ai_eroded_repo"]["actual"] == "BLOCK"
        and expected_4.issubset(eroded_rules),
        f"demo={demo}",
    )

    if failures:
        for line in failures:
            print(line, file=sys.stderr)
        print(f"SELFTEST FAILED: {total - len(failures)}/{total} passed", file=sys.stderr)
        return 1

    print(f"SELFTEST PASSED: {total}/{total} passed (optimize={sys.flags.optimize})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Offline Python AST gate for architectural drift, cycles, clones, and complexity."
    )
    parser.add_argument("--selftest", action="store_true", help="Run built-in assert-free regression suite")
    sub = parser.add_subparsers(dest="command")

    p_repo = sub.add_parser("scan-repo", help="Scan a Python directory/repository")
    p_repo.add_argument("root", help="Target directory")
    p_repo.add_argument("--policy", help="Optional JSON layer whitelist file")
    p_repo.add_argument("--max-complexity", type=int, default=15, help="Max allowed cyclomatic complexity (default: 15)")
    p_repo.add_argument("--min-clone-nodes", type=int, default=20, help="Min AST nodes for clone detection (default: 20)")
    p_repo.add_argument("--min-clone-stmts", type=int, default=5, help="Min statements for clone detection (default: 5)")
    p_repo.add_argument("--exclude", action="append", default=[], help="Exclude directory or glob pattern (repeatable)")
    p_repo.add_argument("--allow-empty", action="store_true", help="Permit 0 scanned source files without failing closed")
    p_repo.add_argument("--json", action="store_true", help="Emit JSON output")

    p_diff = sub.add_parser("scan-diff", help="Diff-scoped architectural fitness gate with legacy complexity ratchet")
    p_diff.add_argument("--repo", required=True, help="Git repository root directory")
    p_diff.add_argument("--base", required=True, help="Base git revision (e.g. HEAD or main)")
    p_diff.add_argument("--head", default="WORKTREE", help="Head git revision or WORKTREE (default: WORKTREE)")
    p_diff.add_argument("--policy", help="Optional JSON layer whitelist file")
    p_diff.add_argument("--max-complexity", type=int, default=15, help="Max allowed complexity for new functions (default: 15)")
    p_diff.add_argument("--min-clone-nodes", type=int, default=20, help="Min AST nodes for clone detection (default: 20)")
    p_diff.add_argument("--min-clone-stmts", type=int, default=5, help="Min statements for clone detection (default: 5)")
    p_diff.add_argument("--exclude", action="append", default=[], help="Exclude directory or glob pattern (repeatable)")
    p_diff.add_argument("--json", action="store_true", help="Emit JSON output")

    p_demo = sub.add_parser("demo-synthetic", help="Run synthetic healthy vs AI-eroded repo comparison")
    p_demo.add_argument("--json", action="store_true", help="Emit JSON output")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest()

    if args.command == "scan-repo":
        policy, p_err = load_policy(Path(args.policy) if args.policy else None)
        if p_err:
            print(f"ERROR: {p_err}", file=sys.stderr)
            return 1
        report, err = scan_repo(
            Path(args.root),
            layer_policy=policy,
            max_complexity=args.max_complexity,
            min_clone_nodes=args.min_clone_nodes,
            min_clone_stmts=args.min_clone_stmts,
            exclude_patterns=args.exclude,
            allow_empty=args.allow_empty,
        )
        if err:
            print(f"ERROR: {err}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            status = "PASS" if report["passed"] else "BLOCK"
            print(
                f"[{status}] scan-repo: files={report['files_scanned']} funcs={report['functions_scanned']} "
                f"max_cc={report['max_observed_complexity']} cycles={report['cycle_count']} "
                f"clone_groups={report['clone_group_count']} findings={report['finding_count']}"
            )
            for f in report["findings"]:
                print(f"  - {f['severity']} {f['rule_id']} {f['path']}:L{f['line']}: {f['message']} ({f['evidence']})")
        return 0 if report["passed"] else 2

    if args.command == "scan-diff":
        policy, p_err = load_policy(Path(args.policy) if args.policy else None)
        if p_err:
            print(f"ERROR: {p_err}", file=sys.stderr)
            return 1
        report, err = scan_diff(
            Path(args.repo),
            base_rev=args.base,
            head_rev=args.head,
            layer_policy=policy,
            max_complexity=args.max_complexity,
            min_clone_nodes=args.min_clone_nodes,
            min_clone_stmts=args.min_clone_stmts,
            exclude_patterns=args.exclude,
        )
        if err:
            print(f"ERROR: {err}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            status = "PASS" if report["passed"] else "BLOCK"
            print(
                f"[{status}] scan-diff ({report['base_rev']}..{report['head_rev']}): "
                f"touched={report['touched_python_files']} findings={report['finding_count']}"
            )
            for f in report["findings"]:
                print(f"  - {f['severity']} {f['rule_id']} {f['path']}:L{f['line']}: {f['message']} ({f['evidence']})")
        return 0 if report["passed"] else 2

    if args.command == "demo-synthetic":
        demo = run_demo_synthetic()
        if args.json:
            print(json.dumps(demo, ensure_ascii=False, indent=2))
        else:
            print("[demo-synthetic] AI Architecture Drift & Clone Gate comparison:")
            for s in demo["scenarios"]:
                rules_str = ", ".join(s["rule_ids"]) if s["rule_ids"] else "none"
                print(
                    f"  - {s['name']}: actual={s['actual']} (expected={s['expected']}) "
                    f"findings={s['finding_count']} rules=[{rules_str}]"
                )
        all_ok = all(s["actual"] == s["expected"] for s in demo["scenarios"])
        return 0 if all_ok else 1

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
