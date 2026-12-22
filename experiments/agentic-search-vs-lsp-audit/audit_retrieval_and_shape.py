#!/usr/bin/env python3
"""Offline benchmark & contract audit for Agentic Search (grep) vs AST/LSP & output shape.

Pure Python 3 stdlib, zero external dependencies. Grounded in:
  - Max Nardit (2026-11-22): actionable empty-result contract (exit 1 vs 2 + PAST_END)
  - Pengcheng Xu / AgentConnect (2026-08-12): clean vs noisy repo precision/token crossover,
    bare location (file:line:col) vs inline context output shape, and semantic subset textual.

Exit codes:
  0 - MATCH (in --search / --ast-refs), benchmark OK, or selftest 28/28 PASS
  1 - Honest NO_MATCH (in --search / --ast-refs) or selftest FAIL
  2 - CLI usage error, missing root, PATH_ESCAPE, or invalid regex (never disguised as NO_MATCH!)
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

FOLLOWUP_READ_OVERHEAD_TOKENS = 180  # simulated tool-call + file-slice round-trip cost per read
SKIP_DIRS = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    "dist",
    "build",
}
ESM_EXTS = (".mjs", ".mts", ".js", ".cjs", ".cts", ".ts", ".tsx", ".jsx")
ESM_PROBE_EXTS = (".ts", ".tsx", ".mts", ".mjs", ".js", ".jsx", ".cjs", ".cts")


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junc = getattr(os.path, "isjunction", None)
    return bool(is_junc and is_junc(str(path)))


def _iter_repo_files(
    root: Path,
    exts: tuple[str, ...] | None = None,
) -> tuple[list[tuple[Path, str]], str | None]:
    root_resolved = root.resolve()
    collected: list[tuple[Path, str]] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        cur = Path(dirpath)
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            if d in SKIP_DIRS:
                continue
            dp = cur / d
            if _is_link_or_junction(dp):
                try:
                    outside = not dp.resolve().is_relative_to(root_resolved)
                except OSError:
                    outside = True
                if outside:
                    rel = dp.relative_to(root).as_posix()
                    return [], f"directory symlink or NTFS junction escapes search root: {rel}"
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            if fname.endswith((".pyc", ".pyo")):
                continue
            if exts is not None and not fname.lower().endswith(exts):
                continue
            fp = cur / fname
            if _is_link_or_junction(fp):
                try:
                    outside = not fp.resolve().is_relative_to(root_resolved)
                except OSError:
                    outside = True
                if outside:
                    rel = fp.relative_to(root).as_posix()
                    return [], f"file symlink escapes search root: {rel}"
            if fp.is_file():
                collected.append((fp, fp.relative_to(root).as_posix()))
    collected.sort(key=lambda item: item[1])
    return collected, None


def est_tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / 4)) if text else 0


def build_clean_repo(root: Path) -> dict[str, Any]:
    """Synthetic clean repository (analogous to remeda): unique symbol name, grep precision = 1.0."""
    (root / "billing").mkdir(parents=True, exist_ok=True)
    (root / "billing" / "tax.py").write_text(
        "def compute_invoice_tax(amount: float, rate: float) -> float:\n"
        "    return round(amount * rate, 2)\n",
        encoding="utf-8",
    )
    (root / "billing" / "checkout.py").write_text(
        "from billing.tax import compute_invoice_tax\n\n"
        "def finalize(subtotal: float) -> float:\n"
        "    tax = compute_invoice_tax(subtotal, 0.08)\n"
        "    return subtotal + tax\n",
        encoding="utf-8",
    )
    (root / "billing" / "receipt.py").write_text(
        "from billing.tax import compute_invoice_tax\n\n"
        "def render_total(subtotal: float) -> str:\n"
        "    val = compute_invoice_tax(subtotal, 0.08)\n"
        "    return f'{subtotal + val:.2f}'\n",
        encoding="utf-8",
    )
    return {
        "repo_type": "clean",
        "target_symbol": "compute_invoice_tax",
        "target_module": "billing.tax",
        "true_code_refs": {
            "billing/tax.py:1",
            "billing/checkout.py:1",
            "billing/checkout.py:4",
            "billing/receipt.py:1",
            "billing/receipt.py:4",
        },
        "true_rename_sites": {
            "billing/tax.py:1",
            "billing/checkout.py:1",
            "billing/checkout.py:4",
            "billing/receipt.py:1",
            "billing/receipt.py:4",
        },
    }


def build_noisy_repo(root: Path) -> dict[str, Any]:
    """Synthetic high-collision repository (analogous to hono) + non-AST textual rename sites."""
    (root / "billing").mkdir(parents=True, exist_ok=True)
    (root / "cli").mkdir(parents=True, exist_ok=True)
    (root / "config").mkdir(parents=True, exist_ok=True)

    # Real target module
    (root / "billing" / "parser.py").write_text(
        '"""Invoice parser; call parse() for billing payloads."""\n'
        "def parse(raw: str) -> dict:\n"
        "    return {'raw': raw.strip()}\n",
        encoding="utf-8",
    )
    # Real caller 1 (plus comment & string literal referencing target)
    (root / "billing" / "ingest.py").write_text(
        "from billing.parser import parse\n\n"
        "# Always invoke parse before persisting invoice records\n"
        "ENTRYPOINT_NAME = 'billing.parser:parse'\n\n"
        "def ingest(blob: str) -> dict:\n"
        "    return parse(blob)\n",
        encoding="utf-8",
    )
    # Real caller 2
    (root / "billing" / "batch.py").write_text(
        "from billing.parser import parse\n\n"
        "def ingest_many(items: list[str]) -> list[dict]:\n"
        "    return [parse(x) for x in items]\n",
        encoding="utf-8",
    )
    # Unrelated noisy modules with colliding 'parse' methods/functions
    (root / "cli" / "args.py").write_text(
        "class ArgScanner:\n"
        "    def parse(self, argv: list[str]) -> dict:\n"
        "        return {'argv': argv}\n\n"
        "def run_cli(argv: list[str]) -> dict:\n"
        "    scanner = ArgScanner()\n"
        "    return scanner.parse(argv)\n",
        encoding="utf-8",
    )
    (root / "cli" / "yaml_loader.py").write_text(
        "class YamlMini:\n"
        "    def parse(self, text: str) -> dict:\n"
        "        return {'len': len(text)}\n\n"
        "def load_cfg(text: str) -> dict:\n"
        "    loader = YamlMini()\n"
        "    a = loader.parse(text)\n"
        "    b = loader.parse(text + ' ')\n"
        "    return a or b\n",
        encoding="utf-8",
    )
    # Config file referencing target symbol as string
    (root / "config" / "routes.json").write_text(
        '{\n  "invoice_handler": "billing.parser:parse"\n}\n',
        encoding="utf-8",
    )

    true_code_refs = {
        "billing/parser.py:2",
        "billing/ingest.py:1",
        "billing/ingest.py:7",
        "billing/batch.py:1",
        "billing/batch.py:4",
    }
    non_ast_rename_sites = {
        "billing/parser.py:1",  # docstring
        "billing/ingest.py:3",  # comment
        "billing/ingest.py:4",  # string literal
        "config/routes.json:2",  # JSON config
    }
    return {
        "repo_type": "noisy",
        "target_symbol": "parse",
        "target_module": "billing.parser",
        "true_code_refs": true_code_refs,
        "non_ast_rename_sites": non_ast_rename_sites,
        "true_rename_sites": true_code_refs | non_ast_rename_sites,
    }


def run_lexical_search(
    root: Path,
    pattern: str,
    offset: int = 0,
    limit: int = 50,
    context_lines: int = 1,
) -> tuple[int, dict[str, Any]]:
    """Contract-compliant lexical search separating MATCH (0), NO_MATCH (1), ERROR (2), and PAST_END."""
    if not root.is_dir():
        return 2, {
            "status": "ERROR",
            "code": "MISSING_ROOT",
            "exit_code": 2,
            "error": f"search root directory does not exist: {root.name}",
            "matches": [],
        }
    if offset < 0 or limit < 1:
        return 2, {
            "status": "ERROR",
            "code": "INVALID_PAGINATION",
            "exit_code": 2,
            "error": f"invalid pagination offset={offset}, limit={limit}",
            "matches": [],
        }
    try:
        regex = re.compile(pattern)
    except re.error as exc:
        return 2, {
            "status": "ERROR",
            "code": "INVALID_REGEX",
            "exit_code": 2,
            "error": f"invalid regex pattern: {exc}",
            "matches": [],
        }

    files, walk_err = _iter_repo_files(root)
    if walk_err is not None:
        return 2, {
            "status": "ERROR",
            "code": "PATH_ESCAPE",
            "exit_code": 2,
            "error": walk_err,
            "matches": [],
        }

    all_matches: list[dict[str, Any]] = []
    for path, rel in files:
        try:
            lines = path.read_text(encoding="utf-8-sig").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for idx, line in enumerate(lines, start=1):
            if regex.search(line):
                lo = max(1, idx - context_lines)
                hi = min(len(lines), idx + context_lines)
                snippet = "\n".join(f"{ln}: {lines[ln - 1]}" for ln in range(lo, hi + 1))
                all_matches.append(
                    {
                        "site": f"{rel}:{idx}",
                        "file": rel,
                        "line": idx,
                        "content": line,
                        "snippet": snippet,
                    }
                )

    total = len(all_matches)
    if total == 0:
        return 1, {
            "status": "NO_MATCH",
            "exit_code": 1,
            "total_matches": 0,
            "matches": [],
            "hint": "Pattern is valid; zero lines matched in searched files.",
        }
    if offset >= total:
        return 0, {
            "status": "PAST_END",
            "exit_code": 0,
            "total_matches": total,
            "offset": offset,
            "matches": [],
            "hint": f"Offset {offset} is past last match (total={total}); reset offset to 0 instead of assuming no matches.",
        }
    page = all_matches[offset : offset + limit]
    return 0, {
        "status": "MATCH",
        "exit_code": 0,
        "total_matches": total,
        "offset": offset,
        "matches": page,
    }


def _rel_py_to_module(rel_posix: str) -> tuple[str, list[str]]:
    clean = rel_posix[4:] if rel_posix.startswith("src/") else rel_posix
    stem = clean[:-3] if clean.endswith(".py") else clean
    parts = [p for p in stem.split("/") if p]
    if parts and parts[-1] == "__init__":
        pkg_parts = parts[:-1]
        return ".".join(pkg_parts), pkg_parts
    return ".".join(parts), parts[:-1]


def _resolve_import_from_module(cur_pkg: list[str], level: int, mod: str | None) -> str:
    if level == 0:
        return mod or ""
    up = level - 1
    if up > len(cur_pkg):
        base: list[str] = []
    else:
        base = cur_pkg[: len(cur_pkg) - up]
    if mod:
        base = base + mod.split(".")
    return ".".join(base)


def _strip_js_comments_and_strings(line: str) -> str:
    out: list[str] = []
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch == "/" and i + 1 < n and line[i + 1] == "/":
            break
        if ch in ("'", '"', "`"):
            q = ch
            out.append(" ")
            i += 1
            while i < n:
                if line[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if line[i] == q:
                    i += 1
                    break
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _strip_js_comments_keep_strings_and_lines(text: str) -> str:
    """Replace // and /* ... */ comments outside string/template quotes with spaces, keeping \\n intact."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_quote: str | None = None
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_quote is not None:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            in_quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and nxt == "/":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
            continue
        if ch == "/" and nxt == "*":
            out.append("  ")
            i += 2
            while i < n:
                if text[i] == "*" and i + 1 < n and text[i + 1] == "/":
                    out.append("  ")
                    i += 2
                    break
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _probe_esm_file_or_dir(cand: Path) -> Path | None:
    if cand.is_file() and cand.name.lower().endswith(ESM_EXTS):
        return cand.resolve()
    cand_str = str(cand)
    # Handle TypeScript ESM `.js`/`.mjs` specifiers pointing to `.ts`/`.tsx`/`.mts` sources
    if cand_str.endswith((".js", ".mjs", ".cjs")):
        stem = cand_str.rsplit(".", 1)[0]
        for ts_ext in (".ts", ".tsx", ".mts", ".cts"):
            tp = Path(stem + ts_ext)
            if tp.is_file():
                return tp.resolve()
    for ext in ESM_PROBE_EXTS:
        p = Path(cand_str + ext)
        if p.is_file():
            return p.resolve()
    if cand.is_dir():
        for ext in ESM_PROBE_EXTS:
            ip = cand / ("index" + ext)
            if ip.is_file():
                return ip.resolve()
    return None


def _collect_workspace_esm_packages(root: Path) -> dict[str, tuple[Path, Path | None]]:
    """Map workspace package.json `name` -> (pkg_dir_resolved, entry_source_path_or_None)."""
    json_files, err = _iter_repo_files(root, exts=(".json",))
    if err is not None:
        return {}
    pkgs: dict[str, tuple[Path, Path | None]] = {}
    for fp, rel in json_files:
        if Path(rel).name != "package.json":
            continue
        try:
            data = json.loads(fp.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        pkg_name = name.strip()
        pkg_dir = fp.parent.resolve()
        entry: Path | None = _probe_esm_file_or_dir(pkg_dir / "src") or _probe_esm_file_or_dir(pkg_dir)
        if entry is None:
            for field_key in ("source", "module", "types", "main"):
                raw_v = data.get(field_key)
                if isinstance(raw_v, str) and raw_v.strip():
                    rel_v = raw_v.strip().lstrip("./")
                    if not rel_v.startswith(("dist/", "build/")):
                        probed = _probe_esm_file_or_dir(pkg_dir / rel_v)
                        if probed is not None:
                            entry = probed
                            break
        pkgs[pkg_name] = (pkg_dir, entry)
    return pkgs


def _resolve_esm_specifier(
    importer_dir: Path,
    spec: str,
    root: Path,
    workspace_pkgs: dict[str, tuple[Path, Path | None]],
) -> Path | None:
    s = spec.strip()
    if not s:
        return None
    if s.startswith("."):
        return _probe_esm_file_or_dir(importer_dir / s)
    if s in workspace_pkgs:
        return workspace_pkgs[s][1]
    for pkg_name, (pkg_dir, _) in workspace_pkgs.items():
        if s.startswith(pkg_name + "/"):
            sub = s[len(pkg_name) + 1 :].lstrip("/")
            return _probe_esm_file_or_dir(pkg_dir / "src" / sub) or _probe_esm_file_or_dir(pkg_dir / sub)
    return _probe_esm_file_or_dir(root / s.lstrip("/"))


def _parse_brace_export_or_import_items(brace_inner: str) -> list[tuple[str, str]]:
    """Parse `{ a, type b as c, default as d }` -> list of (orig_name, local_or_exported_name)."""
    items: list[tuple[str, str]] = []
    for raw_item in brace_inner.split(","):
        tok = raw_item.strip()
        if not tok:
            continue
        if tok.startswith("type ") and len(tok) > 5 and (tok[5].isalpha() or tok[5] in ("_", "$", "{")):
            tok = tok[5:].strip()
        parts = [p.strip() for p in re.split(r"\s+as\s+", tok) if p.strip()]
        if not parts:
            continue
        orig = parts[0]
        bound = parts[1] if len(parts) > 1 else orig
        if orig.startswith("type "):
            orig = orig[5:].strip()
            if len(parts) == 1:
                bound = orig
        items.append((orig, bound))
    return items


def resolve_esm_symbol_refs(
    root: Path,
    target_module: str,
    target_symbol: str,
    files: list[tuple[Path, str]] | None = None,
) -> list[dict[str, Any]]:
    """Pure-stdlib ESM/JS/TS semantic resolver supporting TS types, barrel re-exports, and workspace packages."""
    if files is None:
        files, err = _iter_repo_files(root, exts=ESM_EXTS)
        if err is not None:
            return []

    workspace_pkgs = _collect_workspace_esm_packages(root)
    norm_target = target_module.strip().replace("\\", "/")
    if norm_target.startswith("./"):
        norm_target = norm_target[2:]

    if norm_target in workspace_pkgs and workspace_pkgs[norm_target][1] is not None:
        initial_target_abs = workspace_pkgs[norm_target][1]
    else:
        initial_target_abs = _resolve_esm_specifier(root, norm_target, root, workspace_pkgs) or _probe_esm_file_or_dir(root / norm_target)
    if initial_target_abs is None:
        return []

    reexport_star_re = re.compile(
        r"""\bexport\s+(?:type\s+)?\*\s*(?:as\s+([A-Za-z_$][A-Za-z0-9_$]*)\s+)?from\s*['"]([^'"]+)['"]""",
    )
    reexport_named_re = re.compile(
        r"""\bexport\s+(?:type\s+)?\{([^}]*)\}\s*from\s*['"]([^'"]+)['"]""",
        re.DOTALL,
    )
    local_export_list_re = re.compile(
        r"""\bexport\s+(?:type\s+)?\{([^}]*)\}(?!\s*from\b)""",
        re.DOTALL,
    )
    import_stmt_re = re.compile(
        r"""\bimport\s+(?:type\s+)?([\s\S]*?)\s+from\s*['"]([^'"]+)['"]""",
    )

    file_records: dict[Path, dict[str, Any]] = {}
    for path, rel in files:
        try:
            raw_text = path.read_text(encoding="utf-8-sig")
        except (UnicodeDecodeError, OSError):
            continue
        p_abs = path.resolve()
        lines = raw_text.splitlines()
        clean = _strip_js_comments_keep_strings_and_lines(raw_text)
        p_dir = path.parent

        stars: list[tuple[Path, int, str | None]] = []
        named_reexports: list[tuple[Path, str, str, int]] = []
        local_exports: list[tuple[str, str, int]] = []
        imports: list[tuple[Path, str, int, str]] = []

        if "export" in clean:
            for m in reexport_star_re.finditer(clean):
                ns_alias, spec = m.group(1), m.group(2)
                src_p = _resolve_esm_specifier(p_dir, spec, root, workspace_pkgs)
                if src_p is not None:
                    lno = clean.count("\n", 0, m.start()) + 1
                    stars.append((src_p, lno, ns_alias))
            for m in reexport_named_re.finditer(clean):
                brace_body, spec = m.group(1), m.group(2)
                src_p = _resolve_esm_specifier(p_dir, spec, root, workspace_pkgs)
                if src_p is not None:
                    base_lno = clean.count("\n", 0, m.start(1)) + 1
                    for orig, exp_name in _parse_brace_export_or_import_items(brace_body):
                        m_tok = re.search(rf"\b{re.escape(orig)}\b", brace_body)
                        item_lno = base_lno + (brace_body.count("\n", 0, m_tok.start()) if m_tok else 0)
                        named_reexports.append((src_p, orig, exp_name, item_lno))
            for m in local_export_list_re.finditer(clean):
                brace_body = m.group(1)
                base_lno = clean.count("\n", 0, m.start(1)) + 1
                for orig, exp_name in _parse_brace_export_or_import_items(brace_body):
                    m_tok = re.search(rf"\b{re.escape(orig)}\b", brace_body)
                    item_lno = base_lno + (brace_body.count("\n", 0, m_tok.start()) if m_tok else 0)
                    local_exports.append((orig, exp_name, item_lno))

        if "import" in clean:
            for m in import_stmt_re.finditer(clean):
                clause, spec = m.group(1), m.group(2)
                # Guard against spanning across an earlier side-effect `import 'x';`
                if ";" in clause:
                    clause = clause.rsplit(";", 1)[-1]
                    if "import" in clause:
                        clause = re.sub(r"^[\s\S]*?\bimport\s+(?:type\s+)?", "", clause)
                src_p = _resolve_esm_specifier(p_dir, spec, root, workspace_pkgs)
                if src_p is not None:
                    clause_offset = m.end(1) - len(clause)
                    clause_lno = clean.count("\n", 0, clause_offset) + 1
                    imports.append((src_p, clause, clause_lno, m.group(0)))

        file_records[p_abs] = {
            "path": path,
            "rel": rel,
            "lines": lines,
            "clean": clean,
            "stars": stars,
            "named_reexports": named_reexports,
            "local_exports": local_exports,
            "imports": imports,
        }

    if initial_target_abs not in file_records:
        return []

    def _find_direct_def_lines(rec: dict[str, Any], sym: str) -> list[int]:
        def_re = re.compile(
            rf"""^\s*export\s+(?:declare\s+)?(?:default\s+)?(?:async\s+)?(?:abstract\s+)?(?:function\s*\*?|const|let|var|class|type|interface|enum)\s+{re.escape(sym)}\b""",
            re.MULTILINE,
        )
        found_lines = [rec["clean"].count("\n", 0, m.start()) + 1 for m in def_re.finditer(rec["clean"])]
        for orig, exp_name, lno in rec["local_exports"]:
            if exp_name == sym or orig == sym:
                found_lines.append(lno)
        return sorted(set(found_lines))

    # Step 1: Downward barrel resolution (if target_module is a barrel/package entry like `@xyflow/system`)
    seed_defs: dict[Path, set[str]] = {}
    queue: list[tuple[Path, str]] = [(initial_target_abs, target_symbol)]
    visited_down: set[tuple[Path, str]] = set()
    while queue:
        cur_p, cur_sym = queue.pop(0)
        if (cur_p, cur_sym) in visited_down or cur_p not in file_records:
            continue
        visited_down.add((cur_p, cur_sym))
        rec = file_records[cur_p]
        if _find_direct_def_lines(rec, cur_sym):
            seed_defs.setdefault(cur_p, set()).add(cur_sym)
        for src_p, orig, exp_name, _ in rec["named_reexports"]:
            if exp_name == cur_sym:
                queue.append((src_p, orig))
        for src_p, _, ns_alias in rec["stars"]:
            if ns_alias is None:
                queue.append((src_p, cur_sym))

    if not seed_defs:
        # Symbol does not exist in target_module or any of its downward barrel re-exports
        return []

    # Step 2: Upward barrel propagation (`export * from` and `export { sym [as alias] } from`)
    provider_exports: dict[Path, set[str]] = {p: set(syms) for p, syms in seed_defs.items()}
    hits: list[dict[str, Any]] = []
    file_recorded_lines: dict[Path, set[int]] = {}

    changed = True
    while changed:
        changed = False
        for p_abs, rec in file_records.items():
            for src_p, _, ns_alias in rec["stars"]:
                if ns_alias is None and src_p in provider_exports:
                    cur_set = provider_exports.setdefault(p_abs, set())
                    before_n = len(cur_set)
                    cur_set.update(provider_exports[src_p])
                    if len(cur_set) > before_n:
                        changed = True
            for src_p, orig, exp_name, lno in rec["named_reexports"]:
                if src_p in provider_exports and orig in provider_exports[src_p]:
                    cur_set = provider_exports.setdefault(p_abs, set())
                    if exp_name not in cur_set:
                        cur_set.add(exp_name)
                        changed = True
                    rec_lines = file_recorded_lines.setdefault(p_abs, set())
                    if lno not in rec_lines and 1 <= lno <= len(rec["lines"]):
                        col = max(1, rec["lines"][lno - 1].find(orig) + 1)
                        hits.append(_make_ast_hit(rec["rel"], lno, col, rec["lines"]))
                        rec_lines.add(lno)

    # Step 3: Record definitions, imports, and code-only identifier / namespace usages
    for p_abs, rec in file_records.items():
        lines = rec["lines"]
        rel = rec["rel"]
        recorded_lines = file_recorded_lines.setdefault(p_abs, set())
        direct_names: set[str] = set()
        ns_pairs: set[tuple[str, str]] = set()

        if p_abs in seed_defs:
            for def_sym in seed_defs[p_abs]:
                direct_names.add(def_sym)
                for lno in _find_direct_def_lines(rec, def_sym):
                    if 1 <= lno <= len(lines) and lno not in recorded_lines:
                        col = max(1, lines[lno - 1].find(def_sym) + 1)
                        hits.append(_make_ast_hit(rel, lno, col, lines))
                        recorded_lines.add(lno)

        for src_p, clause, clause_lno, _ in rec["imports"]:
            if src_p not in provider_exports:
                continue
            avail = provider_exports[src_p]
            m_ns = re.search(r"\*\s+as\s+([A-Za-z_$][A-Za-z0-9_$]*)", clause)
            if m_ns:
                ns_ident = m_ns.group(1)
                for sym in avail:
                    ns_pairs.add((ns_ident, sym))
                ns_lno = clause_lno + clause.count("\n", 0, m_ns.start())
                if 1 <= ns_lno <= len(lines) and ns_lno not in recorded_lines:
                    hits.append(_make_ast_hit(rel, ns_lno, 1, lines))
                    recorded_lines.add(ns_lno)
            if "{" in clause and "}" in clause:
                b_start = clause.find("{") + 1
                b_end = clause.rfind("}")
                brace_inner = clause[b_start:b_end]
                brace_lno = clause_lno + clause.count("\n", 0, b_start)
                for orig, local_name in _parse_brace_export_or_import_items(brace_inner):
                    if orig in avail:
                        direct_names.add(local_name)
                        m_tok = re.search(rf"\b{re.escape(orig)}\b", brace_inner)
                        item_lno = brace_lno + (brace_inner.count("\n", 0, m_tok.start()) if m_tok else 0)
                        if 1 <= item_lno <= len(lines) and item_lno not in recorded_lines:
                            col = max(1, lines[item_lno - 1].find(orig) + 1)
                            hits.append(_make_ast_hit(rel, item_lno, col, lines))
                            recorded_lines.add(item_lno)

        if direct_names or ns_pairs:
            in_block_comment = False
            for idx, raw_line in enumerate(lines, start=1):
                if idx in recorded_lines:
                    continue
                work = raw_line
                if in_block_comment:
                    end_c = work.find("*/")
                    if end_c == -1:
                        continue
                    work = work[end_c + 2 :]
                    in_block_comment = False
                while "/*" in work:
                    s_c = work.find("/*")
                    e_c = work.find("*/", s_c + 2)
                    if e_c == -1:
                        work = work[:s_c]
                        in_block_comment = True
                        break
                    work = work[:s_c] + " " + work[e_c + 2 :]
                code_only = _strip_js_comments_and_strings(work)
                matched_col: int | None = None
                for dname in sorted(direct_names):
                    m_d = re.search(rf"\b{re.escape(dname)}\b", code_only)
                    if m_d:
                        matched_col = m_d.start() + 1
                        break
                if matched_col is None:
                    for ns_ident, sym in sorted(ns_pairs):
                        m_n = re.search(rf"\b{re.escape(ns_ident)}\s*\.\s*{re.escape(sym)}\b", code_only)
                        if m_n:
                            matched_col = m_n.start() + 1
                            break
                if matched_col is not None:
                    hits.append(_make_ast_hit(rel, idx, matched_col, lines))

    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for h in sorted(hits, key=lambda x: (x["file"], x["line"])):
        if h["site"] not in seen:
            seen.add(h["site"])
            unique.append(h)
    return unique


def resolve_ast_symbol_refs(root: Path, target_module: str, target_symbol: str) -> list[dict[str, Any]]:
    """Pure-stdlib Python AST & ESM/TS semantic reference resolver (scoped to target_module.target_symbol)."""
    norm_mod_str = target_module.strip().replace("\\", "/")
    if norm_mod_str.startswith("./"):
        norm_mod_str = norm_mod_str[2:]
    is_esm_target = (
        norm_mod_str.lower().endswith(ESM_EXTS)
        or norm_mod_str.startswith("@")
        or _probe_esm_file_or_dir(root / norm_mod_str) is not None
    )
    if not is_esm_target and not norm_mod_str.endswith(".py"):
        mod_rel_probe = norm_mod_str.strip(".").replace(".", "/")
        has_py = any(
            (root / c).is_file()
            for c in (
                f"{mod_rel_probe}.py",
                f"{mod_rel_probe}/__init__.py",
                f"src/{mod_rel_probe}.py",
                f"src/{mod_rel_probe}/__init__.py",
            )
        )
        if not has_py:
            ws_pkgs = _collect_workspace_esm_packages(root)
            if norm_mod_str in ws_pkgs:
                is_esm_target = True
    if is_esm_target:
        return resolve_esm_symbol_refs(root, norm_mod_str, target_symbol)

    if norm_mod_str.endswith(".py"):
        mod_dot, _ = _rel_py_to_module(norm_mod_str)
    else:
        mod_dot = norm_mod_str.strip(".")

    mod_rel = mod_dot.replace(".", "/")
    candidate_target_rels = {
        f"{mod_rel}.py",
        f"{mod_rel}/__init__.py",
        f"src/{mod_rel}.py",
        f"src/{mod_rel}/__init__.py",
    }

    py_files, walk_err = _iter_repo_files(root, exts=(".py",))
    if walk_err is not None:
        return []

    hits: list[dict[str, Any]] = []
    for path, rel in py_files:
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (UnicodeDecodeError, OSError):
            continue
        lines = text.splitlines()
        try:
            tree = ast.parse(text, filename=rel)
        except SyntaxError:
            continue

        cur_mod, cur_pkg = _rel_py_to_module(rel)
        is_target_file = rel in candidate_target_rels or cur_mod == mod_dot
        direct_aliases: set[str] = {target_symbol} if is_target_file else set()
        module_aliases: set[str] = set()
        def_or_imp_lines: set[int] = set()

        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                resolved_from = _resolve_import_from_module(cur_pkg, node.level, node.module)
                if resolved_from == mod_dot:
                    for alias in node.names:
                        if alias.name == target_symbol:
                            direct_aliases.add(alias.asname or alias.name)
                            hits.append(_make_ast_hit(rel, node.lineno, node.col_offset + 1, lines))
                            def_or_imp_lines.add(node.lineno)
                else:
                    for alias in node.names:
                        cand_sub = f"{resolved_from}.{alias.name}".strip(".") if resolved_from else alias.name
                        if cand_sub == mod_dot:
                            module_aliases.add(alias.asname or alias.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == mod_dot:
                        bound = alias.asname if alias.asname else alias.name.split(".")[0]
                        if alias.asname or "." not in mod_dot:
                            module_aliases.add(bound)

        if is_target_file:
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == target_symbol:
                    hits.append(_make_ast_hit(rel, node.lineno, node.col_offset + 1, lines))
                    def_or_imp_lines.add(node.lineno)
                elif isinstance(node, ast.Assign):
                    for tgt in node.targets:
                        if isinstance(tgt, ast.Name) and tgt.id == target_symbol:
                            hits.append(_make_ast_hit(rel, node.lineno, node.col_offset + 1, lines))
                            def_or_imp_lines.add(node.lineno)
                elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == target_symbol:
                    hits.append(_make_ast_hit(rel, node.lineno, node.col_offset + 1, lines))
                    def_or_imp_lines.add(node.lineno)

        if direct_aliases or module_aliases:
            for node in ast.walk(tree):
                lineno = getattr(node, "lineno", None)
                col_offset = getattr(node, "col_offset", 0)
                if lineno is None or lineno in def_or_imp_lines:
                    continue
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in direct_aliases:
                    hits.append(_make_ast_hit(rel, lineno, col_offset + 1, lines))
                elif (
                    isinstance(node, ast.Attribute)
                    and node.attr == target_symbol
                    and isinstance(node.value, ast.Name)
                    and node.value.id in module_aliases
                ):
                    hits.append(_make_ast_hit(rel, lineno, col_offset + 1, lines))

    # Deduplicate by (file, line) preserving order
    seen: set[str] = set()
    unique_hits: list[dict[str, Any]] = []
    for h in sorted(hits, key=lambda x: (x["file"], x["line"])):
        if h["site"] not in seen:
            seen.add(h["site"])
            unique_hits.append(h)
    return unique_hits


def run_ast_refs_query(root: Path, target_module: str, target_symbol: str) -> tuple[int, dict[str, Any]]:
    if not root.is_dir():
        return 2, {
            "mode": "ast-refs",
            "status": "ERROR",
            "code": "MISSING_ROOT",
            "exit_code": 2,
            "error": f"root directory does not exist: {root}",
            "hits": [],
        }
    if not target_module.strip() or not target_symbol.strip():
        return 2, {
            "mode": "ast-refs",
            "status": "ERROR",
            "code": "MISSING_TARGET",
            "exit_code": 2,
            "error": "--module and --symbol must be non-empty",
            "hits": [],
        }
    _, walk_err = _iter_repo_files(root)
    if walk_err is not None:
        return 2, {
            "mode": "ast-refs",
            "status": "ERROR",
            "code": "PATH_ESCAPE",
            "exit_code": 2,
            "error": walk_err,
            "hits": [],
        }
    hits = resolve_ast_symbol_refs(root, target_module, target_symbol)
    if not hits:
        return 1, {
            "mode": "ast-refs",
            "status": "NO_MATCH",
            "exit_code": 1,
            "module": target_module,
            "symbol": target_symbol,
            "total_hits": 0,
            "hits": [],
        }
    bare_payload = "\n".join(h["bare"] for h in hits)
    inline_payload = "\n---\n".join(h["inline"] for h in hits)
    bare_reads = len(hits)
    inline_reads = max(1, len({h["file"] for h in hits}) - 1)
    bare_tok = est_tokens(bare_payload) + bare_reads * FOLLOWUP_READ_OVERHEAD_TOKENS
    inline_tok = est_tokens(inline_payload) + inline_reads * FOLLOWUP_READ_OVERHEAD_TOKENS
    return 0, {
        "mode": "ast-refs",
        "status": "MATCH",
        "exit_code": 0,
        "module": target_module,
        "symbol": target_symbol,
        "total_hits": len(hits),
        "unique_files": len({h["file"] for h in hits}),
        "bare_followup_reads": bare_reads,
        "inline_followup_reads": inline_reads,
        "bare_est_tokens": bare_tok,
        "inline_est_tokens": inline_tok,
        "hits": hits,
    }


def run_compare_rename_query(root: Path, target_module: str, target_symbol: str) -> tuple[int, dict[str, Any]]:
    rc_ast, ast_rep = run_ast_refs_query(root, target_module, target_symbol)
    if rc_ast == 2:
        return 2, ast_rep
    rc_lex, lex_rep = run_lexical_search(root, rf"\b{re.escape(target_symbol)}\b", limit=5000)
    if rc_lex == 2:
        return 2, lex_rep
    ast_sites = {h["site"] for h in ast_rep.get("hits", [])}
    lex_sites = {m["site"] for m in lex_rep.get("matches", [])}
    non_code_sites = sorted(lex_sites - ast_sites)
    if not ast_sites and not lex_sites:
        return 1, {
            "mode": "compare-rename",
            "status": "NO_MATCH",
            "exit_code": 1,
            "module": target_module,
            "symbol": target_symbol,
            "ast_code_count": 0,
            "lexical_total_count": 0,
            "lexical_only_non_code_count": 0,
        }
    return 0, {
        "mode": "compare-rename",
        "status": "MATCH",
        "exit_code": 0,
        "module": target_module,
        "symbol": target_symbol,
        "ast_code_count": len(ast_sites),
        "lexical_total_count": len(lex_sites),
        "lexical_only_non_code_count": len(non_code_sites),
        "ast_code_sites": sorted(ast_sites),
        "lexical_only_sites": non_code_sites[:50],
    }


def _make_ast_hit(rel: str, lineno: int, col: int, lines: list[str], ctx: int = 2) -> dict[str, Any]:
    lo = max(1, lineno - ctx)
    hi = min(len(lines), lineno + ctx)
    snippet = "\n".join(f"{ln}: {lines[ln - 1]}" for ln in range(lo, hi + 1))
    return {
        "site": f"{rel}:{lineno}",
        "file": rel,
        "line": lineno,
        "col": col,
        "bare": f"{rel}:{lineno}:{col}",
        "inline": f"{rel}:{lineno}:{col}\n{snippet}",
    }


def score_prf(predicted: set[str], truth: set[str]) -> dict[str, float]:
    tp = len(predicted & truth)
    prec = tp / len(predicted) if predicted else 0.0
    rec = tp / len(truth) if truth else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    return {
        "tp": tp,
        "predicted": len(predicted),
        "truth": len(truth),
        "precision": round(prec, 3),
        "recall": round(rec, 3),
        "f1": round(f1, 3),
    }


def evaluate_repo_benchmark(builder_fn) -> dict[str, Any]:
    """Compare grep_inline vs ast_bare_loc vs ast_inline on a synthetic repo."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        meta = builder_fn(root)
        sym = meta["target_symbol"]
        mod = meta["target_module"]

        _, grep_res = run_lexical_search(root, rf"\b{re.escape(sym)}\b", context_lines=1)
        grep_sites = {m["site"] for m in grep_res["matches"]}
        grep_payload = "\n".join(f"{m['site']}: {m['content']}" for m in grep_res["matches"])
        grep_files = len({m["file"] for m in grep_res["matches"]})
        # With inline line content, agent only opens files with ambiguous/multi-line edits (approx 1 read per unique matched file)
        grep_followup_reads = grep_files
        grep_total_tokens = est_tokens(grep_payload) + grep_followup_reads * FOLLOWUP_READ_OVERHEAD_TOKENS

        ast_hits = resolve_ast_symbol_refs(root, mod, sym)
        ast_sites = {h["site"] for h in ast_hits}

        # Bare location shape: agent must open & inspect EVERY returned reference site
        bare_payload = "\n".join(h["bare"] for h in ast_hits)
        bare_followup_reads = len(ast_hits)
        bare_total_tokens = est_tokens(bare_payload) + bare_followup_reads * FOLLOWUP_READ_OVERHEAD_TOKENS

        # Inline context shape (+/-2 lines): eliminates exploratory reads, only opens files needing edits (approx half or <= unique files)
        inline_payload = "\n---\n".join(h["inline"] for h in ast_hits)
        inline_followup_reads = max(1, len({h["file"] for h in ast_hits}) - 1)
        inline_total_tokens = est_tokens(inline_payload) + inline_followup_reads * FOLLOWUP_READ_OVERHEAD_TOKENS

        code_grep = score_prf(grep_sites, meta["true_code_refs"])
        code_ast = score_prf(ast_sites, meta["true_code_refs"])
        rename_grep = score_prf(grep_sites, meta["true_rename_sites"])
        rename_ast = score_prf(ast_sites, meta["true_rename_sites"])

        return {
            "repo_type": meta["repo_type"],
            "target_symbol": sym,
            "code_callers_task": {
                "grep_inline": {**code_grep, "followup_reads": grep_followup_reads, "est_total_tokens": grep_total_tokens},
                "ast_bare_loc": {**code_ast, "followup_reads": bare_followup_reads, "est_total_tokens": bare_total_tokens},
                "ast_inline": {**code_ast, "followup_reads": inline_followup_reads, "est_total_tokens": inline_total_tokens},
                "delta_f1_ast_minus_grep": round(code_ast["f1"] - code_grep["f1"], 3),
                "inline_vs_bare_read_reduction": bare_followup_reads - inline_followup_reads,
                "inline_vs_bare_token_delta": inline_total_tokens - bare_total_tokens,
            },
            "text_wide_rename_task": {
                "grep_inline": rename_grep,
                "ast_only": rename_ast,
                "ast_missed_non_code_sites": sorted(meta["true_rename_sites"] - ast_sites),
            },
        }


def run_selftest() -> dict[str, Any]:
    """Run 12 deterministic positive, negative, and boundary self-tests."""
    cases: list[dict[str, Any]] = []

    def record(cid: str, desc: str, ok: bool, detail: Any = None) -> None:
        cases.append({"id": cid, "description": desc, "passed": bool(ok), "detail": detail})

    clean_bench = evaluate_repo_benchmark(build_clean_repo)
    noisy_bench = evaluate_repo_benchmark(build_noisy_repo)

    # T01: Clean repo — grep already has precision 1.00 & F1 1.00, AST adds 0.000 F1
    cg = clean_bench["code_callers_task"]["grep_inline"]
    ca = clean_bench["code_callers_task"]["ast_inline"]
    record(
        "T01_clean_repo_zero_delta_f1",
        "Clean repo (remeda regime): grep precision=1.00, AST delta F1 == 0.000",
        cg["precision"] == 1.0 and ca["f1"] == 1.0 and clean_bench["code_callers_task"]["delta_f1_ast_minus_grep"] == 0.0,
        {"grep_prec": cg["precision"], "delta_f1": clean_bench["code_callers_task"]["delta_f1_ast_minus_grep"]},
    )

    # T02: Clean repo — bare LSP location costs MORE total tokens & reads than grep_inline
    cb = clean_bench["code_callers_task"]["ast_bare_loc"]
    record(
        "T02_clean_repo_bare_lsp_overhead",
        "Clean repo: bare file:line:col AST triggers more follow-up reads and tokens than grep_inline",
        cb["followup_reads"] > cg["followup_reads"] and cb["est_total_tokens"] > cg["est_total_tokens"],
        {"grep_tokens": cg["est_total_tokens"], "bare_tokens": cb["est_total_tokens"]},
    )

    # T03: Noisy repo — lexical grep precision degrades sharply (<0.55)
    ng = noisy_bench["code_callers_task"]["grep_inline"]
    record(
        "T03_noisy_repo_grep_precision_drop",
        "Noisy repo (hono regime): lexical grep precision drops below 0.55 due to colliding identifiers",
        ng["precision"] < 0.55 and ng["recall"] == 1.0,
        {"grep_prec": ng["precision"], "grep_recall": ng["recall"]},
    )

    # T04: Noisy repo — AST semantic resolver restores precision=1.00 and yields large positive delta F1 (>+0.25)
    na = noisy_bench["code_callers_task"]["ast_inline"]
    df1 = noisy_bench["code_callers_task"]["delta_f1_ast_minus_grep"]
    record(
        "T04_noisy_repo_ast_f1_gain",
        "Noisy repo: AST symbol resolution restores precision=1.00 with delta F1 > +0.25",
        na["precision"] == 1.0 and df1 > 0.25,
        {"ast_prec": na["precision"], "delta_f1": df1},
    )

    # T05: Output shape effect — AST + inline context cuts follow-up reads & total tokens vs bare file:line:col
    nb = noisy_bench["code_callers_task"]["ast_bare_loc"]
    record(
        "T05_inline_shape_beats_bare_loc",
        "Same AST backend: attaching +/-2 inline lines cuts follow-up reads and total tokens vs bare file:line:col",
        na["followup_reads"] < nb["followup_reads"] and na["est_total_tokens"] < nb["est_total_tokens"],
        {"bare_reads": nb["followup_reads"], "inline_reads": na["followup_reads"], "bare_tok": nb["est_total_tokens"], "inline_tok": na["est_total_tokens"]},
    )

    # T06: Structural gap semantic subset textual — AST misses docstring/comment/string/JSON config on text-wide rename
    rn_ast = noisy_bench["text_wide_rename_task"]["ast_only"]
    missed = noisy_bench["text_wide_rename_task"]["ast_missed_non_code_sites"]
    record(
        "T06_semantic_subset_textual_blindspot",
        "Text-wide rename: AST misses docstring, comment, string literal, and JSON config (semantic subset textual)",
        rn_ast["recall"] < 0.70 and len(missed) == 4 and "config/routes.json:2" in missed,
        {"ast_rename_recall": rn_ast["recall"], "missed_count": len(missed)},
    )

    # T07: Lexical grep catches 100% of text-wide rename sites (including config/comments/strings)
    rn_grep = noisy_bench["text_wide_rename_task"]["grep_inline"]
    record(
        "T07_grep_full_rename_recall",
        "Text-wide rename: lexical grep achieves 1.000 recall across code, comments, strings, and config",
        rn_grep["recall"] == 1.0,
        {"grep_rename_recall": rn_grep["recall"]},
    )

    # T08–T12: Actionable empty-result & error contract (Max Nardit / GNU grep exit 0/1/2 + PAST_END)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        build_clean_repo(root)

        # T08: Valid match -> exit 0, status MATCH
        rc0, r0 = run_lexical_search(root, r"compute_invoice_tax")
        record("T08_search_match_exit_0", "Valid matching pattern returns exit 0 and status=MATCH", rc0 == 0 and r0["status"] == "MATCH" and r0["total_matches"] == 5)

        # T09: Honest no match -> exit 1, status NO_MATCH
        rc1, r1 = run_lexical_search(root, r"nonexistent_symbol_xyz")
        record("T09_search_empty_exit_1", "Valid non-matching pattern returns exit 1 and status=NO_MATCH", rc1 == 1 and r1["status"] == "NO_MATCH" and r1["total_matches"] == 0)

        # T10: Malformed regex -> exit 2, status ERROR (never disguised as NO_MATCH, pre-v2.1.208 bug)
        rc2, r2 = run_lexical_search(root, r"[unclosed_regex(")
        record("T10_invalid_regex_exit_2", "Malformed regex returns exit 2 and status=ERROR (never NO_MATCH)", rc2 == 2 and r2["status"] == "ERROR")

        # T11: Missing directory -> exit 2, status ERROR
        rc_miss, r_miss = run_lexical_search(root / "does-not-exist", r"foo")
        record("T11_missing_dir_exit_2", "Missing search root returns exit 2 and status=ERROR", rc_miss == 2 and r_miss["status"] == "ERROR")

        # T12: Pagination past last match -> status PAST_END with reset hint (never NO_MATCH)
        rc_pe, r_pe = run_lexical_search(root, r"compute_invoice_tax", offset=99)
        record("T12_pagination_past_end", "Offset past last match returns status=PAST_END with reset hint", rc_pe == 0 and r_pe["status"] == "PAST_END" and r_pe["total_matches"] == 5)

        # T13: .git/ and __pycache__/ excluded from lexical search
        (root / ".git").mkdir(exist_ok=True)
        (root / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        (root / "__pycache__").mkdir(exist_ok=True)
        (root / "__pycache__" / "junk.txt").write_text("ref: refs/heads/main\n", encoding="utf-8")
        rc13, r13 = run_lexical_search(root, r"ref: refs/heads/")
        record("T13_git_and_pycache_excluded", ".git and __pycache__ files never pollute lexical search", rc13 == 1 and r13["status"] == "NO_MATCH")

        # T14: UTF-8 BOM file line-1 ^ anchor search & AST parse
        (root / "billing" / "bom_caller.py").write_text(
            "from billing.tax import compute_invoice_tax\nX = compute_invoice_tax(10.0, 0.1)\n",
            encoding="utf-8-sig",
        )
        rc14, r14 = run_lexical_search(root, r"^from billing\.tax import compute_invoice_tax$")
        hits14 = resolve_ast_symbol_refs(root, "billing.tax", "compute_invoice_tax")
        record(
            "T14_utf8_bom_search_and_ast",
            "UTF-8 BOM files match ^ anchor in lexical search and parse cleanly in AST resolver",
            rc14 == 0
            and any(m["file"] == "billing/bom_caller.py" for m in r14["matches"])
            and any(h["file"] == "billing/bom_caller.py" for h in hits14),
        )

        # T15: Negative offset or zero limit returns exit 2 ERROR
        rc15a, r15a = run_lexical_search(root, r"compute_invoice_tax", offset=-1)
        rc15b, r15b = run_lexical_search(root, r"compute_invoice_tax", limit=0)
        record(
            "T15_invalid_pagination_exit_2",
            "Negative offset or non-positive limit returns exit 2 status=ERROR",
            rc15a == 2 and r15a["status"] == "ERROR" and rc15b == 2 and r15b["status"] == "ERROR",
        )

        # T16: Relative imports (`from . import pkg_mod` & `from .pkg_mod import Sym`) resolved in package hierarchy
        pkg_root = root / "pkg_demo"
        (pkg_root / "mdpkg").mkdir(parents=True)
        (pkg_root / "mdpkg" / "__init__.py").write_text("from . import util\nR0 = util.Registry()\n", encoding="utf-8")
        (pkg_root / "mdpkg" / "util.py").write_text("class Registry:\n    pass\n", encoding="utf-8")
        (pkg_root / "mdpkg" / "sub.py").write_text("from .util import Registry as Reg\nclass Child(Reg):\n    pass\n", encoding="utf-8")
        rc16, rep16 = run_ast_refs_query(pkg_root, "mdpkg.util", "Registry")
        f16 = {h["file"] for h in rep16.get("hits", [])}
        record(
            "T16_relative_imports_and_subclass_refs",
            "Package relative imports, module.Symbol attr access, alias, and subclass refs resolved",
            rc16 == 0 and {"mdpkg/__init__.py", "mdpkg/util.py", "mdpkg/sub.py"}.issubset(f16),
            sorted(f16),
        )

        # T17: Direct `import mod; mod.func()` and `src/` layout package resolution (bystander `import mod` without symbol use ignored)
        src_demo = root / "src_demo"
        (src_demo / "src" / "corelib").mkdir(parents=True)
        (src_demo / "src" / "corelib" / "esc.py").write_text("def html_escape(s: str) -> str:\n    return s\n", encoding="utf-8")
        (src_demo / "use.py").write_text("import corelib.esc as ce\nY = ce.html_escape('<x>')\n", encoding="utf-8")
        (src_demo / "bystander.py").write_text("import corelib.esc as ce\nZ = 123\n", encoding="utf-8")
        rc17, rep17 = run_ast_refs_query(src_demo, "corelib.esc", "html_escape")
        record(
            "T17_src_layout_and_import_as_attr",
            "src/ layout and `import a.b as alias; alias.sym()` resolved while ignoring unused module imports",
            rc17 == 0 and {h["file"] for h in rep17["hits"]} == {"src/corelib/esc.py", "use.py"},
        )

        # T18: Decorator and top-level constant symbol references resolved
        dec_demo = root / "dec_demo"
        dec_demo.mkdir()
        (dec_demo / "deco.py").write_text("DEFAULT_TAG = 'v1'\ndef route(fn):\n    return fn\n", encoding="utf-8")
        (dec_demo / "app.py").write_text("from deco import DEFAULT_TAG, route\n@route\ndef index():\n    return DEFAULT_TAG\n", encoding="utf-8")
        rc18a, rep18a = run_ast_refs_query(dec_demo, "deco", "route")
        rc18b, rep18b = run_ast_refs_query(dec_demo, "deco", "DEFAULT_TAG")
        record(
            "T18_decorator_and_constant_refs",
            "Decorator @route and top-level constant DEFAULT_TAG references resolved",
            rc18a == 0 and rep18a["total_hits"] == 3 and rc18b == 0 and rep18b["total_hits"] == 3,
        )

        # T19: Node.js ESM `.mjs` export, named/aliased/namespace import & comment-stripping resolution
        esm_demo = root / "esm_demo"
        (esm_demo / "lib").mkdir(parents=True)
        (esm_demo / "tests").mkdir(parents=True)
        (esm_demo / "lib" / "spring.mjs").write_text(
            "// spring comment\nexport const PRESETS = { snap: 1 };\nexport function spring(cfg) {\n  return cfg;\n}\n",
            encoding="utf-8-sig",
        )
        (esm_demo / "tests" / "a.test.mjs").write_text(
            "import { PRESETS, spring as runSpring } from '../lib/spring.mjs';\n// spring in comment ignored\nconst out = runSpring(PRESETS.snap);\n",
            encoding="utf-8",
        )
        (esm_demo / "tests" / "b.test.mjs").write_text(
            "import * as sp from '../lib/spring.mjs';\nconst v = sp.spring(1);\n",
            encoding="utf-8",
        )
        rc19, rep19 = run_ast_refs_query(esm_demo, "lib/spring.mjs", "spring")
        f19 = {h["file"] for h in rep19.get("hits", [])}
        record(
            "T19_esm_mjs_symbol_resolution",
            "Node.js ESM export + named/aliased/namespace imports resolved while ignoring comments",
            rc19 == 0 and f19 == {"lib/spring.mjs", "tests/a.test.mjs", "tests/b.test.mjs"} and rep19["total_hits"] == 5,
            rep19.get("hits"),
        )

        # T20: `--ast-refs` NO_MATCH returns exit 1, missing root/target returns exit 2
        rc20_no, rep20_no = run_ast_refs_query(dec_demo, "deco", "NoSuchSymbol")
        rc20_er, rep20_er = run_ast_refs_query(root / "missing_dir_xyz", "deco", "route")
        rc20_em, rep20_em = run_ast_refs_query(dec_demo, "", "route")
        record(
            "T20_ast_refs_exit_1_and_2_contract",
            "ast-refs separates NO_MATCH (exit 1) from missing root/module ERROR (exit 2)",
            rc20_no == 1
            and rep20_no["status"] == "NO_MATCH"
            and rc20_er == 2
            and rep20_er["status"] == "ERROR"
            and rc20_em == 2
            and rep20_em["status"] == "ERROR",
        )

        # T21: `--compare-rename` quantifies AST code sites vs lexical non-code sites
        noisy_dir = root / "noisy_cmp"
        build_noisy_repo(noisy_dir)
        rc21, rep21 = run_compare_rename_query(noisy_dir, "billing.parser", "parse")
        record(
            "T21_compare_rename_semantic_subset_textual",
            "compare-rename identifies AST code refs and non-code/colliding lexical sites",
            rc21 == 0 and rep21["ast_code_count"] == 5 and rep21["lexical_only_non_code_count"] >= 4,
            rep21,
        )

        # T22: Out-of-root directory symlink / NTFS junction blocked (`exit 2`, `PATH_ESCAPE`) in both `--search` and `--ast-refs`
        outside_dir = root / "outside_secret"
        outside_dir.mkdir()
        (outside_dir / "sec.py").write_text("OUTSIDE_TOKEN = 1\n", encoding="utf-8")
        guarded_dir = root / "guarded_repo"
        guarded_dir.mkdir()
        (guarded_dir / "ok.py").write_text("X = 1\n", encoding="utf-8")
        j_link = guarded_dir / "escape_link"
        linked_ok = False
        if os.name == "nt":
            cp = subprocess.run(["cmd", "/c", "mklink", "/J", str(j_link), str(outside_dir)], capture_output=True)
            linked_ok = cp.returncode == 0
        else:
            os.symlink(str(outside_dir), str(j_link), target_is_directory=True)
            linked_ok = True
        rc22_s, rep22_s = run_lexical_search(guarded_dir, "OUTSIDE_TOKEN")
        rc22_a, rep22_a = run_ast_refs_query(guarded_dir, "ok", "X")
        if os.name == "nt" and j_link.exists():
            subprocess.run(["cmd", "/c", "rmdir", str(j_link)], capture_output=True)
        elif j_link.is_symlink():
            j_link.unlink()
        record(
            "T22_symlink_and_ntfs_junction_escape_blocked",
            "Out-of-root symlink/NTFS junction returns exit 2 PATH_ESCAPE without leaking external files",
            linked_ok
            and rc22_s == 2
            and rep22_s.get("code") == "PATH_ESCAPE"
            and rc22_a == 2
            and rep22_a.get("code") == "PATH_ESCAPE",
        )

        def _quiet_main(cli_args: list[str]) -> int:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return main(cli_args)

        # T23: CLI `main` zero-args returns exit 2
        rc23 = _quiet_main([])
        record("T23_cli_zero_args_exit_2", "CLI with no action arguments returns exit 2", rc23 == 2)

        # T24: CLI `--ast-refs` without `--module` or `--symbol` returns exit 2
        rc24 = _quiet_main(["--ast-refs", "--root", str(dec_demo)])
        record("T24_cli_ast_refs_missing_params_exit_2", "CLI --ast-refs missing --module/--symbol returns exit 2", rc24 == 2)

        # T25: CLI `--ast-refs` & `--json-out` end-to-end roundtrip
        out25 = root / "out25.json"
        rc25 = _quiet_main(["--ast-refs", "--root", str(dec_demo), "--module", "deco", "--symbol", "route", "--json-out", str(out25)])
        j25 = json.loads(out25.read_text(encoding="utf-8")) if out25.is_file() else {}
        record("T25_cli_ast_refs_json_out", "CLI --ast-refs writes valid JSON report and returns 0", rc25 == 0 and j25.get("total_hits") == 3)

        # T26: CLI `--compare-rename` end-to-end roundtrip
        out26 = root / "out26.json"
        rc26 = _quiet_main(["--compare-rename", "--root", str(noisy_dir), "--module", "billing.parser", "--symbol", "parse", "--json-out", str(out26)])
        j26 = json.loads(out26.read_text(encoding="utf-8")) if out26.is_file() else {}
        record("T26_cli_compare_rename_json_out", "CLI --compare-rename writes valid JSON report", rc26 == 0 and j26.get("ast_code_count") == 5)

        # T27: Binary file inside workspace skipped gracefully without crashing `--search`
        (dec_demo / "logo.bin").write_bytes(b"\xff\xfe\x00\x81\x99binary")
        rc27, rep27 = run_lexical_search(dec_demo, r"def route")
        record("T27_binary_files_skipped_cleanly", "Binary files do not crash lexical search", rc27 == 0 and rep27["total_matches"] == 1)

        # T28: Multi-hit token budget invariant (`inline_est_tokens < bare_est_tokens` when >=3 hits in 2 files)
        record(
            "T28_inline_vs_bare_token_budget_saving",
            "Inline +/-2 snippet shape saves follow-up reads and tokens vs bare file:line:col on multi-hit queries",
            j25.get("inline_est_tokens", 9999) < j25.get("bare_est_tokens", 0),
        )

        # T29..T31: TypeScript export type/interface + barrel re-exports + monorepo workspace package resolution
        ts_mono = root / "ts_monorepo"
        (ts_mono / "packages" / "system" / "src" / "types").mkdir(parents=True, exist_ok=True)
        (ts_mono / "packages" / "react" / "src").mkdir(parents=True, exist_ok=True)
        (ts_mono / "packages" / "system" / "package.json").write_text(
            json.dumps({"name": "@demo/system", "version": "1.0.0"}), encoding="utf-8"
        )
        (ts_mono / "packages" / "system" / "src" / "types" / "general.ts").write_text(
            "export type FitParams<T = unknown> = {\n  nodes: T[];\n  padding?: number;\n};\n",
            encoding="utf-8",
        )
        (ts_mono / "packages" / "system" / "src" / "types" / "index.ts").write_text(
            "export * from './general';\n",
            encoding="utf-8",
        )
        (ts_mono / "packages" / "system" / "src" / "index.ts").write_text(
            "export * from './types';\nexport { computeBounds } from './bounds';\n",
            encoding="utf-8",
        )
        (ts_mono / "packages" / "system" / "src" / "bounds.ts").write_text(
            "import {\n  type FitParams,\n} from './types';\n"
            "export function computeBounds(p: FitParams): number {\n  return p.nodes.length;\n}\n",
            encoding="utf-8",
        )
        (ts_mono / "packages" / "react" / "package.json").write_text(
            json.dumps({"name": "@demo/react", "dependencies": {"@demo/system": "workspace:*"}}), encoding="utf-8"
        )
        (ts_mono / "packages" / "react" / "src" / "view.tsx").write_text(
            "// FitParams mentioned in comment only should be ignored on this line\n"
            "import type {\n  FitParams as ReactFitParams,\n} from '@demo/system';\n"
            "import { computeBounds as calc } from '@demo/system';\n"
            "export function useFit(cfg: ReactFitParams): number {\n  return calc(cfg);\n}\n",
            encoding="utf-8",
        )
        rc29, rep29 = run_ast_refs_query(ts_mono, "packages/system/src/types/general.ts", "FitParams")
        sites29 = {h["site"] for h in rep29.get("hits", [])}
        record(
            "T29_ts_type_and_multiline_import_resolution",
            "TypeScript export type + multiline type imports + directory barrel ('./types') resolved accurately",
            rc29 == 0
            and {
                "packages/system/src/types/general.ts:1",
                "packages/system/src/bounds.ts:2",
                "packages/system/src/bounds.ts:4",
                "packages/react/src/view.tsx:3",
                "packages/react/src/view.tsx:6",
            }.issubset(sites29)
            and "packages/react/src/view.tsx:1" not in sites29,
            sorted(sites29),
        )

        rc30, rep30 = run_ast_refs_query(ts_mono, "packages/system/src/bounds.ts", "computeBounds")
        sites30 = {h["site"] for h in rep30.get("hits", [])}
        record(
            "T30_ts_barrel_reexport_named_and_alias_chain",
            "Named barrel re-export (export { computeBounds } from './bounds') + cross-package aliased caller resolved",
            rc30 == 0
            and {
                "packages/system/src/bounds.ts:4",
                "packages/system/src/index.ts:2",
                "packages/react/src/view.tsx:5",
                "packages/react/src/view.tsx:7",
            }.issubset(sites30),
            sorted(sites30),
        )

        rc31_ok, rep31_ok = run_ast_refs_query(ts_mono, "@demo/system", "FitParams")
        rc31_no, rep31_no = run_ast_refs_query(ts_mono, "@demo/system", "NonExistentType")
        record(
            "T31_monorepo_workspace_package_symbol_resolution",
            "Workspace package target (--module @demo/system) resolves barrel leaf defs & returns exit 1 NO_MATCH on missing symbol",
            rc31_ok == 0 and rep31_ok.get("total_hits") == rep29.get("total_hits") and rc31_no == 1 and rep31_no.get("status") == "NO_MATCH",
            {"ok_hits": rep31_ok.get("total_hits"), "no_rc": rc31_no},
        )

    passed = sum(1 for c in cases if c["passed"])
    return {
        "mode": "selftest",
        "total": len(cases),
        "passed": passed,
        "failed": len(cases) - passed,
        "all_passed": passed == len(cases),
        "benchmark_summary": {
            "clean_repo": clean_bench,
            "noisy_repo": noisy_bench,
        },
        "cases": cases,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline benchmark & contract audit for Agentic Search (grep) vs AST/LSP & output shape."
    )
    parser.add_argument("--selftest", action="store_true", help="Run 31 deterministic self-tests.")
    parser.add_argument("--benchmark", action="store_true", help="Run clean vs noisy repo retrieval & shape benchmark.")
    parser.add_argument("--search", type=str, help="Run contract-compliant lexical search for regex pattern.")
    parser.add_argument("--ast-refs", action="store_true", help="Resolve scoped Python AST / Node ESM symbol references.")
    parser.add_argument("--compare-rename", action="store_true", help="Compare AST code references vs lexical occurrences for rename planning.")
    parser.add_argument("--module", type=str, default="", help="Target dotted Python module or relative file path for --ast-refs / --compare-rename.")
    parser.add_argument("--symbol", type=str, default="", help="Target symbol name for --ast-refs / --compare-rename.")
    parser.add_argument("--root", type=str, default=".", help="Root directory for --search / --ast-refs / --compare-rename.")
    parser.add_argument("--offset", type=int, default=0, help="Pagination offset for --search.")
    parser.add_argument("--limit", type=int, default=50, help="Pagination limit for --search.")
    parser.add_argument("--json", action="store_true", help="Output JSON to stdout (default format).")
    parser.add_argument("--json-out", type=str, help="Write JSON output to file.")
    args = parser.parse_args(argv)

    if not (args.selftest or args.benchmark or args.search is not None or args.ast_refs or args.compare_rename):
        parser.print_usage(sys.stderr)
        return 2

    if args.selftest:
        report = run_selftest()
        exit_code = 0 if report["all_passed"] else 1
    elif args.benchmark:
        report = {
            "mode": "benchmark",
            "clean_repo": evaluate_repo_benchmark(build_clean_repo),
            "noisy_repo": evaluate_repo_benchmark(build_noisy_repo),
        }
        exit_code = 0
    elif args.ast_refs:
        exit_code, report = run_ast_refs_query(Path(args.root), args.module, args.symbol)
    elif args.compare_rename:
        exit_code, report = run_compare_rename_query(Path(args.root), args.module, args.symbol)
    else:
        exit_code, report = run_lexical_search(
            Path(args.root), args.search, offset=args.offset, limit=args.limit
        )

    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
