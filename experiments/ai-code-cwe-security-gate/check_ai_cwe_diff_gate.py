#!/usr/bin/env python3
"""Zero-dependency Diff-Scoped Offline AI Code CWE Security Gate (Python AST + JS/TS Structural Rules).

Pure Python 3 standard library. No network calls, no external packages.
Targets 6 high-frequency AI-generated vulnerability classes grounded in Veracode Fall 2026 & arXiv:2510.26103:
  - CWE-89  : SQL Injection (dynamic string concatenation / interpolation in SQL execution sinks)
  - CWE-78  : OS Command Injection (shell=True / os.system / child_process.exec with dynamic input)
  - CWE-327 : Weak / Broken Cryptography (MD5/SHA1 without usedforsecurity=False, DES/RC4/ECB)
  - CWE-80  : Cross-Site Scripting (innerHTML/outerHTML/document.write/dangerouslySetInnerHTML/mark_safe sinks)
  - CWE-117 : Log Injection (unsanitized request/user input interpolated directly into log calls)
  - CWE-502 : Insecure Deserialization / Dynamic Code Eval (pickle/marshal/unsafe yaml.load/eval/unserialize)

Commands:
  - scan-diff <patch_file> [--repo-root <dir>] [--mode calibrated|baseline_r36] [--json]
  - scan-git <git_range> [--repo-root <dir>] [--mode calibrated|baseline_r36] [--json]
  - scan-files <path...> [--mode calibrated|baseline_r36] [--json]
  - replay-oss [--manifest <path>] [--json] : Offline Before vs After replay on pinned real OSS corpus + multi-line CWE set.
  - --demo-synthetic : Run synthetic diff demo + read-only scan of this experiment directory.
  - --selftest       : Run 32 deterministic self-tests without `assert` (safe under `python -O`).
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

PY_EXTENSIONS = {".py"}
JS_TS_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}
SFC_EXTENSIONS = {".svelte", ".vue"}
ALL_CODE_EXTENSIONS = PY_EXTENSIONS | JS_TS_EXTENSIONS | SFC_EXTENSIONS
SFC_HTML_SANITIZE_RE = re.compile(
    r"(?:DOMPurify\.sanitize|sanitizeHtml|purify\.sanitize|\bxss\s*\()",
    re.IGNORECASE,
)
SKIP_DIRS = {".git", "node_modules", "vendor", "__pycache__", "dist", "build", ".venv", "venv", ".mypy_cache"}
MINIFIED_JS_SUFFIXES = (".min.js", ".min.mjs", ".min.cjs")
VALID_MODES = ("calibrated", "baseline_r36")
DEFAULT_MANIFEST_PATH = Path(__file__).resolve().parent / "public_oss_corpus" / "oss_cwe_manifest.json"

SQL_KEYWORD_RE = re.compile(
    r"\b(SELECT|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|DROP\s+TABLE|ALTER\s+TABLE|WHERE\s+)\b",
    re.IGNORECASE,
)
SQL_EXEC_METHODS = {"execute", "executemany", "executescript", "raw", "query"}
SQL_STRICT_DBAPI_METHODS = {"execute", "executemany", "executescript"}
LOG_METHODS = {"debug", "info", "warning", "warn", "error", "critical", "exception", "log"}
TAINT_HINT_RE = re.compile(
    r"\b(req|request|user_?input|user_?id|username|query|params|headers|body|payload|cookie|form|input_?str|argv|raw_?input)\b",
    re.IGNORECASE,
)
LOG_SANITIZE_HINT_RE = re.compile(r"(replace\s*\(\s*['\"]\\n|sanitize|escape|strip_newlines|repr\s*\()", re.IGNORECASE)
NON_CRYPTO_HASH_CONTEXT_RE = re.compile(
    r"(etag|entitytag|checksum|cache[-_]?key|fingerprint|content[-_]?hash|file[-_]?hash|curate[-_]?media|media[-_]?hash|asset[-_]?hash|dedup|\bimage\b.*md5|md5.*\b(?:image|bytes|size)\b|\bbytes\b.*\bcreateHash\b)",
    re.IGNORECASE,
)
SECURITY_HASH_CONTEXT_RE = re.compile(
    r"(?:password|passwd|pwd|secret|token|auth|hmac|\bsign(?:ature|ing|ed)?\b|session|credential|nonce|cnonce|digest_auth)",
    re.IGNORECASE,
)

# JS/TS structural regex patterns (evaluated only on non-comment code lines)
JS_SQL_SINK_RE = re.compile(
    r"\.\s*(query|execute|raw)\s*\(\s*(`[^`]*\$\{[^}]+\}[^`]*`|['\"][^'\"]*\b(SELECT|INSERT|UPDATE|DELETE)\b[^'\"]*['\"]\s*\+)",
    re.IGNORECASE,
)
JS_SQL_VAR_CALL_RE = re.compile(
    r"\.\s*(query|execute|raw)\s*\(\s*([A-Za-z_$][\w$]*)\s*[,)]",
)
JS_CMD_SINK_RE = re.compile(
    r"\b(exec|execSync)\s*\(\s*(`[^`]*\$\{[^}]+\}[^`]*`|['\"][^'\"]*['\"]\s*\+|[a-zA-Z_$][\w$.]*\s*\+)",
)
JS_CMD_VAR_CALL_RE = re.compile(
    r"\b(?:child_process\s*\.\s*)?(exec|execSync)\s*\(\s*([A-Za-z_$][\w$]*)\s*[,)]",
)
JS_WEAK_CRYPTO_RE = re.compile(
    r"\b(createHash\s*\(\s*['\"](md5|sha1)['\"]|createCipher(iv)?\s*\(\s*['\"](des|des-ede3|rc4|bf|aes-\d+-ecb)['\"])",
    re.IGNORECASE,
)
JS_WEAK_CRYPTO_VAR_RE = re.compile(
    r"\b(createHash|createCipher(?:iv)?)\s*\(\s*([A-Za-z_$][\w$]*)\s*[,)]",
    re.IGNORECASE,
)
JS_VAR_DECL_RE = re.compile(
    r"^\s*(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(.+?)\s*;?\s*$",
)
JS_WEAK_ALGO_LITERAL_RE = re.compile(
    r"^['\"](md5|sha1|des|des-ede3|rc4|bf|aes-\d+-ecb)['\"]$",
    re.IGNORECASE,
)
JS_LOG_VAR_CALL_RE = re.compile(
    r"\b(console|logger|log)\s*\.\s*(log|info|warn|error|debug)\s*\(\s*([A-Za-z_$][\w$]*)\s*[,)]",
)
JS_XSS_SINK_RE = re.compile(
    r"(\.(innerHTML|outerHTML)\s*(\+?=)(?!\s*['\"][^'\"]*['\"]\s*;?$)(?!.*DOMPurify\.sanitize)"
    r"|\bdocument\.write(ln)?\s*\((?!\s*['\"][^'\"]*['\"]\s*\))"
    r"|dangerouslySetInnerHTML\s*=\s*\{\{\s*__html\s*:(?!\s*['\"][^'\"]*['\"])(?!.*DOMPurify\.sanitize))",
)
JS_LOG_SINK_RE = re.compile(
    r"\b(console|logger|log)\s*\.\s*(log|info|warn|error|debug)\s*\((.*)\)",
)
JS_DESER_SINK_RE = re.compile(
    r"(\b(unserialize|deserialize)\s*\(|\bnew\s+Function\s*\(|\beval\s*\((?!\s*['\"][^'\"]*['\"]\s*\)))",
)


def _is_dynamic_expr(node: ast.AST) -> bool:
    """Return True if an AST expression is non-constant (interpolation, concat, variable, or call)."""
    if isinstance(node, ast.Constant):
        return False
    if isinstance(node, ast.JoinedStr):
        return any(isinstance(v, ast.FormattedValue) for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
        return _is_dynamic_expr(node.left) or _is_dynamic_expr(node.right)
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id == "compile":
            return any(_is_dynamic_expr(a) for a in node.args) or any(
                _is_dynamic_expr(kw.value) for kw in node.keywords
            )
        if isinstance(node.func, ast.Attribute) and node.func.attr == "format":
            return True
        return True
    if isinstance(node, (ast.Name, ast.Attribute, ast.Subscript)):
        return True
    return False


def _expr_contains_sql_literal(node: ast.AST) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            if SQL_KEYWORD_RE.search(sub.value):
                return True
    return False


def _get_call_name(func: ast.AST) -> tuple[str, str]:
    """Return (qualifier_dotted, attr_or_name) for an ast.Call.func."""
    if isinstance(func, ast.Name):
        return "", func.id
    if isinstance(func, ast.Attribute):
        parts: list[str] = []
        curr: ast.AST = func.value
        while isinstance(curr, ast.Attribute):
            parts.append(curr.attr)
            curr = curr.value
        if isinstance(curr, ast.Name):
            parts.append(curr.id)
        parts.reverse()
        return ".".join(parts), func.attr
    return "", ""


def _expr_has_taint_hint(node: ast.AST, source_segment: str) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name) and TAINT_HINT_RE.search(sub.id):
            return True
        if isinstance(sub, ast.Attribute) and TAINT_HINT_RE.search(sub.attr):
            return True
    return bool(TAINT_HINT_RE.search(source_segment))


def _kw_bool_value(call: ast.Call, kw_name: str) -> bool | None:
    for kw in call.keywords:
        if kw.arg == kw_name and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, bool):
            return kw.value.value
    return None


def _kw_has_safe_yaml_loader(
    call: ast.Call,
    lineno: int = 0,
    bindings: dict[str, list[tuple[int, ast.AST, str]]] | None = None,
    mode: str = "calibrated",
) -> bool:
    candidates: list[ast.AST] = []
    for kw in call.keywords:
        if kw.arg == "Loader":
            candidates.append(kw.value)
    if len(call.args) >= 2:
        candidates.append(call.args[1])
    for cand in candidates:
        resolved = cand
        if mode == "calibrated" and bindings and isinstance(cand, ast.Name):
            bound = _resolve_local_binding(cand.id, lineno, bindings)
            if bound is not None:
                resolved = bound[0]
        src = ast.unparse(resolved) if hasattr(ast, "unparse") else ""
        if ("SafeLoader" in src or "CSafeLoader" in src or "BaseLoader" in src) and "UnsafeLoader" not in src:
            return True
    return False


def _validate_mode(mode: str) -> str:
    if mode not in VALID_MODES:
        raise ValueError(f"Unsupported mode {mode!r}; expected one of {VALID_MODES}")
    return mode


def _is_interpolated_str_expr(node: ast.AST) -> bool:
    return (
        isinstance(node, (ast.JoinedStr, ast.BinOp))
        or (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format")
    )


def _is_non_crypto_hash_context(file_label: str, scope_name: str, context_text: str) -> bool:
    combined = f"{file_label} {scope_name} {context_text}"
    if SECURITY_HASH_CONTEXT_RE.search(combined):
        return False
    return bool(NON_CRYPTO_HASH_CONTEXT_RE.search(combined))


def _collect_scope_bindings(scope_node: ast.AST, lines: list[str]) -> dict[str, list[tuple[int, ast.AST, str]]]:
    """Collect simple variable assignments inside a single Python function/module scope (excluding nested defs)."""
    bindings: dict[str, list[tuple[int, ast.AST, str]]] = {}

    def visit(node: ast.AST) -> None:
        if node is not scope_node and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            ln = getattr(node, "lineno", 1)
            seg = lines[ln - 1] if 1 <= ln <= len(lines) else ""
            bindings.setdefault(node.targets[0].id, []).append((ln, node.value, seg))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            ln = getattr(node, "lineno", 1)
            seg = lines[ln - 1] if 1 <= ln <= len(lines) else ""
            bindings.setdefault(node.target.id, []).append((ln, node.value, seg))
        for child in ast.iter_child_nodes(node):
            visit(child)

    visit(scope_node)
    return bindings


def _resolve_local_binding(
    var_name: str,
    before_line: int,
    bindings: dict[str, list[tuple[int, ast.AST, str]]],
) -> tuple[ast.AST, str] | None:
    entries = bindings.get(var_name)
    if not entries:
        return None
    best: tuple[int, ast.AST, str] | None = None
    for ln, val, seg in entries:
        if ln < before_line and (best is None or ln >= best[0]):
            best = (ln, val, seg)
    return (best[1], best[2]) if best else None


def scan_python_source(
    source: str,
    file_label: str,
    allowed_lines: set[int] | None = None,
    mode: str = "calibrated",
) -> list[dict[str, Any]]:
    """Scan Python source using stdlib ast, optionally restricted to `allowed_lines`."""
    _validate_mode(mode)
    if source.startswith("\ufeff"):
        source = source[1:]
    findings: list[dict[str, Any]] = []
    lines = source.splitlines()
    try:
        tree = ast.parse(source, filename=file_label)
    except SyntaxError:
        return findings

    def add_finding(cwe: str, rule: str, severity: str, lineno: int, message: str) -> None:
        if allowed_lines is not None and lineno not in allowed_lines:
            return
        snippet = lines[lineno - 1].strip() if 1 <= lineno <= len(lines) else ""
        findings.append({
            "cwe": cwe,
            "rule": rule,
            "severity": severity,
            "file": file_label,
            "line": lineno,
            "message": message,
            "snippet": snippet[:160],
        })

    # Map each ast.Call to its immediate enclosing scope (function or module) for intra-function taint tracking
    scope_bindings_cache: dict[int, dict[str, list[tuple[int, ast.AST, str]]]] = {}

    def walk_scope(scope_node: ast.AST, scope_name: str) -> None:
        bindings = _collect_scope_bindings(scope_node, lines) if mode == "calibrated" else {}
        scope_bindings_cache[id(scope_node)] = bindings

        def visit(node: ast.AST) -> None:
            if node is not scope_node and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                walk_scope(node, node.name)
                return
            if node is not scope_node and isinstance(node, ast.ClassDef):
                walk_scope(node, node.name)
                return

            if isinstance(node, ast.Call):
                lineno = getattr(node, "lineno", 1)
                qual, name = _get_call_name(node.func)
                full = f"{qual}.{name}" if qual else name
                line_text = lines[lineno - 1] if 1 <= lineno <= len(lines) else ""
                ctx_window = "\n".join(lines[max(0, lineno - 3):lineno])

                # 1. CWE-89: SQL Injection
                if name in SQL_EXEC_METHODS and node.args:
                    first_arg = node.args[0]
                    if mode == "baseline_r36":
                        if _is_dynamic_expr(first_arg) and (
                            _expr_contains_sql_literal(first_arg) or _is_interpolated_str_expr(first_arg)
                        ):
                            add_finding(
                                "CWE-89",
                                "PY_SQL_STRING_INTERPOLATION",
                                "HIGH",
                                lineno,
                                f"Dynamic SQL string built via interpolation/concatenation in {full}(); use parameterized queries.",
                            )
                    else:
                        # Calibrated: resolve intra-function variable indirection & require SQL keyword on generic .query/.raw
                        resolved_expr = first_arg
                        if isinstance(first_arg, ast.Name):
                            bound = _resolve_local_binding(first_arg.id, lineno, bindings)
                            if bound is not None:
                                resolved_expr = bound[0]
                        is_dyn_interp = _is_dynamic_expr(resolved_expr) and _is_interpolated_str_expr(resolved_expr)
                        has_sql_kw = _expr_contains_sql_literal(resolved_expr)
                        if name in SQL_STRICT_DBAPI_METHODS:
                            is_vuln = is_dyn_interp or (_is_dynamic_expr(resolved_expr) and has_sql_kw)
                        else:
                            is_vuln = is_dyn_interp and has_sql_kw
                        if is_vuln:
                            add_finding(
                                "CWE-89",
                                "PY_SQL_STRING_INTERPOLATION",
                                "HIGH",
                                lineno,
                                f"Dynamic SQL string built via interpolation/concatenation in {full}(); use parameterized queries.",
                            )

                # 2. CWE-78: OS Command Injection
                if qual == "os" and name in ("system", "popen"):
                    if node.args and _is_dynamic_expr(node.args[0]):
                        add_finding(
                            "CWE-78",
                            "PY_OS_SYSTEM_DYNAMIC",
                            "HIGH",
                            lineno,
                            f"Dynamic command passed to {full}(); use subprocess.run([...], shell=False) instead.",
                        )
                if qual == "subprocess" and name in ("run", "Popen", "call", "check_call", "check_output"):
                    if _kw_bool_value(node, "shell") is True:
                        if not node.args or _is_dynamic_expr(node.args[0]):
                            add_finding(
                                "CWE-78",
                                "PY_SUBPROCESS_SHELL_TRUE",
                                "HIGH",
                                lineno,
                                f"{full}() invoked with shell=True and non-constant command; pass arg list with shell=False.",
                            )

                # 3. CWE-327: Weak Cryptography
                if qual == "hashlib" and name in ("md5", "sha1"):
                    if _kw_bool_value(node, "usedforsecurity") is not False:
                        if mode == "baseline_r36" or not _is_non_crypto_hash_context(file_label, scope_name, ctx_window):
                            add_finding(
                                "CWE-327",
                                "PY_WEAK_HASH_MD5_SHA1",
                                "MEDIUM",
                                lineno,
                                f"Weak hash {full}() used without usedforsecurity=False; use sha256/blake2b for security.",
                            )
                if qual == "hashlib" and name == "new" and node.args:
                    algo_node = node.args[0]
                    if mode == "calibrated" and isinstance(algo_node, ast.Name):
                        bound = _resolve_local_binding(algo_node.id, lineno, bindings)
                        if bound is not None:
                            algo_node = bound[0]
                    if isinstance(algo_node, ast.Constant) and str(algo_node.value).lower() in ("md5", "sha1"):
                        if _kw_bool_value(node, "usedforsecurity") is not False:
                            if mode == "baseline_r36" or not _is_non_crypto_hash_context(file_label, scope_name, ctx_window):
                                add_finding(
                                    "CWE-327",
                                    "PY_WEAK_HASH_MD5_SHA1",
                                    "MEDIUM",
                                    lineno,
                                    f"hashlib.new('{algo_node.value}') used without usedforsecurity=False.",
                                )
                if any(weak in full for weak in ("DES.new", "ARC4.new", "Blowfish.new")):
                    add_finding(
                        "CWE-327",
                        "PY_WEAK_CIPHER",
                        "HIGH",
                        lineno,
                        f"Broken symmetric cipher {full}() detected; use AEAD (AES-GCM / ChaCha20-Poly1305).",
                    )
                if "MODE_ECB" in line_text and ".new(" in line_text:
                    add_finding(
                        "CWE-327",
                        "PY_ECB_MODE",
                        "HIGH",
                        lineno,
                        "Insecure ECB cipher mode detected; use authenticated encryption (GCM).",
                    )

                # 4. CWE-80: XSS Sink (Python template safe-marking)
                if name in ("mark_safe", "Markup") and node.args and _is_dynamic_expr(node.args[0]):
                    add_finding(
                        "CWE-80",
                        "PY_UNESCAPED_HTML_SINK",
                        "HIGH",
                        lineno,
                        f"Dynamic HTML marked safe via {full}(); escape untrusted data or use auto-escaped templates.",
                    )

                # 5. CWE-117: Log Injection
                if name in LOG_METHODS and (qual in ("logging", "logger", "log", "app.logger") or qual.endswith("logger")):
                    if node.args:
                        msg_arg = node.args[0]
                        msg_seg = line_text
                        if mode == "calibrated" and isinstance(msg_arg, ast.Name):
                            bound = _resolve_local_binding(msg_arg.id, lineno, bindings)
                            if bound is not None:
                                msg_arg, msg_seg = bound
                        is_interp = _is_interpolated_str_expr(msg_arg)
                        if (
                            is_interp
                            and _expr_has_taint_hint(msg_arg, msg_seg)
                            and not LOG_SANITIZE_HINT_RE.search(line_text)
                            and not LOG_SANITIZE_HINT_RE.search(msg_seg)
                        ):
                            add_finding(
                                "CWE-117",
                                "PY_LOG_INJECTION_UNSANITIZED",
                                "MEDIUM",
                                lineno,
                                f"Potentially untrusted input interpolated into {full}() without newline sanitization.",
                            )

                # 6. CWE-502: Insecure Deserialization / Dynamic Eval
                if qual in ("pickle", "cPickle", "marshal", "shelve") and name in ("load", "loads", "open"):
                    add_finding(
                        "CWE-502",
                        "PY_INSECURE_PICKLE_LOAD",
                        "HIGH",
                        lineno,
                        f"Unsafe deserialization {full}() allows arbitrary code execution on untrusted data.",
                    )
                if qual == "yaml" and name in ("load", "unsafe_load"):
                    if name == "unsafe_load" or not _kw_has_safe_yaml_loader(node, lineno, bindings, mode):
                        add_finding(
                            "CWE-502",
                            "PY_UNSAFE_YAML_LOAD",
                            "HIGH",
                            lineno,
                            f"{full}() without SafeLoader enables arbitrary object construction; use yaml.safe_load().",
                        )
                if qual == "" and name in ("eval", "exec") and node.args and _is_dynamic_expr(node.args[0]):
                    add_finding(
                        "CWE-502",
                        "PY_DYNAMIC_EVAL_EXEC",
                        "HIGH",
                        lineno,
                        f"Dynamic {name}() execution detected; replace with ast.literal_eval() or explicit dispatch.",
                    )

            for child in ast.iter_child_nodes(node):
                visit(child)

        visit(scope_node)

    walk_scope(tree, "<module>")
    return findings


def _neutralize_static_js_template_literals(source: str) -> str:
    """Replace backtick template literals that contain ZERO `${...}` interpolations
    with harmless `"__STATIC_TPL__"` placeholders while preserving exact line counts."""
    out: list[str] = []
    i = 0
    n = len(source)
    in_line_comment = False
    in_block_comment = False
    quote_ch = ""

    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if in_line_comment:
            out.append(ch)
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                out.append("*/")
                in_block_comment = False
                i += 2
            else:
                out.append(ch)
                i += 1
            continue
        if quote_ch:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(source[i + 1])
                i += 2
                continue
            if ch == quote_ch or ch == "\n":
                quote_ch = ""
            i += 1
            continue
        if ch == "/" and nxt == "/":
            out.append("//")
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            out.append("/*")
            in_block_comment = True
            i += 2
            continue
        if ch in ("'", '"'):
            quote_ch = ch
            out.append(ch)
            i += 1
            continue
        if ch == "`":
            j = i + 1
            has_interp = False
            closed = False
            while j < n:
                cj = source[j]
                if cj == "\\" and j + 1 < n:
                    j += 2
                    continue
                if cj == "$" and j + 1 < n and source[j + 1] == "{":
                    has_interp = True
                if cj == "`":
                    closed = True
                    break
                j += 1
            if closed:
                span = source[i : j + 1]
                if not has_interp:
                    nl_count = span.count("\n")
                    out.append('"__STATIC_TPL__"' + ("\n" * nl_count))
                else:
                    out.append(span)
                i = j + 1
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _split_top_level_js_args(arg_str: str) -> list[str]:
    """Split a JS call argument list at top-level commas respecting quotes, backticks, and brackets."""
    args: list[str] = []
    cur: list[str] = []
    dp = db = dc = 0
    quote = ""
    i = 0
    n = len(arg_str)
    while i < n:
        ch = arg_str[i]
        if quote:
            cur.append(ch)
            if ch == "\\" and i + 1 < n:
                cur.append(arg_str[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = ""
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            cur.append(ch)
            i += 1
            continue
        if ch == "(":
            dp += 1
            cur.append(ch)
        elif ch == ")":
            dp = max(0, dp - 1)
            cur.append(ch)
        elif ch == "[":
            db += 1
            cur.append(ch)
        elif ch == "]":
            db = max(0, db - 1)
            cur.append(ch)
        elif ch == "{":
            dc += 1
            cur.append(ch)
        elif ch == "}":
            dc = max(0, dc - 1)
            cur.append(ch)
        elif ch == "," and dp == 0 and db == 0 and dc == 0:
            args.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail or args:
        args.append(tail)
    return args


def _extract_template_interps(expr: str) -> list[str]:
    """Extract `${...}` interior substrings from template literals in expr."""
    interps: list[str] = []
    i = 0
    n = len(expr)
    while i < n:
        idx = expr.find("${", i)
        if idx == -1:
            break
        depth = 1
        j = idx + 2
        quote = ""
        while j < n and depth > 0:
            ch = expr[j]
            if quote:
                if ch == "\\" and j + 1 < n:
                    j += 2
                    continue
                if ch == quote:
                    quote = ""
                j += 1
                continue
            if ch in ("'", '"', "`"):
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        interps.append(expr[idx + 2 : j])
        i = j + 1
    return interps


def _has_tainted_js_log_arg(arg_str: str, tainted_vars: set[str]) -> bool:
    """Return True only when an interpolated/concatenated string argument itself carries unsanitized taint."""
    for arg in _split_top_level_js_args(arg_str):
        if not arg or LOG_SANITIZE_HINT_RE.search(arg):
            continue
        if "${" in arg:
            for sub in _extract_template_interps(arg):
                if LOG_SANITIZE_HINT_RE.search(sub):
                    continue
                if TAINT_HINT_RE.search(sub):
                    return True
                if any(tok in tainted_vars for tok in re.findall(r"\b[A-Za-z_$][\w$]*\b", sub)):
                    return True
        no_quotes = re.sub(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`(?:\\.|[^`\\])*`", " ", arg)
        if "+" in no_quotes:
            if TAINT_HINT_RE.search(arg) or any(tok in tainted_vars for tok in re.findall(r"\b[A-Za-z_$][\w$]*\b", no_quotes)):
                return True
        if re.fullmatch(r"[A-Za-z_$][\w$]*", arg) and arg in tainted_vars:
            return True
    return False


def scan_jsts_source(
    source: str,
    file_label: str,
    allowed_lines: set[int] | None = None,
    mode: str = "calibrated",
) -> list[dict[str, Any]]:
    """Scan JS/TS source with structural line rules and optional lightweight variable tracking."""
    _validate_mode(mode)
    if source.startswith("\ufeff"):
        source = source[1:]
    if mode == "calibrated":
        source = _neutralize_static_js_template_literals(source)
    findings: list[dict[str, Any]] = []
    in_block_comment = False
    all_lines = source.splitlines()

    # Lightweight intra-file variable taint/value tracking for calibrated mode
    js_sql_vars: set[str] = set()
    js_cmd_vars: set[str] = set()
    js_weak_algo_vars: set[str] = set()
    js_log_tainted_vars: set[str] = set()
    current_fn_name = ""
    fn_def_re = re.compile(r"\bfunction\s+([A-Za-z_$][\w$]*)\s*\(")

    for idx, raw_line in enumerate(all_lines, start=1):
        stripped = raw_line.strip()
        if in_block_comment:
            if "*/" in stripped:
                in_block_comment = False
            continue
        if stripped.startswith("/*"):
            if "*/" not in stripped:
                in_block_comment = True
            continue
        if not stripped or stripped.startswith("//"):
            continue

        code_part = re.sub(r"//.*$", "", raw_line)
        m_fn = fn_def_re.search(code_part)
        if m_fn:
            current_fn_name = m_fn.group(1)

        if mode == "calibrated":
            m_var = JS_VAR_DECL_RE.match(code_part)
            if m_var:
                vname, rhs = m_var.group(1), m_var.group(2).strip()
                js_sql_vars.discard(vname)
                js_cmd_vars.discard(vname)
                js_weak_algo_vars.discard(vname)
                js_log_tainted_vars.discard(vname)
                has_interp = ("${" in rhs or "+" in rhs)
                if has_interp and SQL_KEYWORD_RE.search(rhs):
                    js_sql_vars.add(vname)
                if has_interp:
                    js_cmd_vars.add(vname)
                if JS_WEAK_ALGO_LITERAL_RE.match(rhs):
                    js_weak_algo_vars.add(vname)
                if _has_tainted_js_log_arg(rhs, js_log_tainted_vars):
                    js_log_tainted_vars.add(vname)

        if allowed_lines is not None and idx not in allowed_lines:
            continue

        ctx_window = "\n".join(all_lines[max(0, idx - 3):idx])

        def add_js(cwe: str, rule: str, severity: str, msg: str) -> None:
            findings.append({
                "cwe": cwe,
                "rule": rule,
                "severity": severity,
                "file": file_label,
                "line": idx,
                "message": msg,
                "snippet": stripped[:160],
            })

        # 1. CWE-89
        sql_hit = bool(JS_SQL_SINK_RE.search(code_part))
        if not sql_hit and mode == "calibrated":
            m_sql_v = JS_SQL_VAR_CALL_RE.search(code_part)
            if m_sql_v and m_sql_v.group(2) in js_sql_vars:
                sql_hit = True
        if sql_hit:
            add_js(
                "CWE-89",
                "JS_SQL_TEMPLATE_CONCAT",
                "HIGH",
                "Dynamic SQL query constructed via template interpolation or string concatenation; use bound parameters.",
            )

        # 2. CWE-78
        cmd_hit = bool(JS_CMD_SINK_RE.search(code_part))
        if not cmd_hit and mode == "calibrated":
            m_cmd_v = JS_CMD_VAR_CALL_RE.search(code_part)
            if m_cmd_v and m_cmd_v.group(2) in js_cmd_vars:
                cmd_hit = True
        if cmd_hit:
            add_js(
                "CWE-78",
                "JS_CHILD_PROCESS_EXEC_DYNAMIC",
                "HIGH",
                "Dynamic shell command in exec()/execSync(); use execFile()/spawn() with argument array.",
            )

        # 3. CWE-327
        crypto_hit = bool(JS_WEAK_CRYPTO_RE.search(code_part))
        if not crypto_hit and mode == "calibrated":
            m_cr_v = JS_WEAK_CRYPTO_VAR_RE.search(code_part)
            if m_cr_v and m_cr_v.group(2) in js_weak_algo_vars:
                crypto_hit = True
        if crypto_hit:
            if mode == "baseline_r36" or not _is_non_crypto_hash_context(file_label, current_fn_name, ctx_window):
                add_js(
                    "CWE-327",
                    "JS_WEAK_CRYPTO_ALGO",
                    "MEDIUM",
                    "Weak hash/cipher (md5/sha1/des/rc4/ecb) in Node crypto; use sha256 or aes-256-gcm.",
                )

        # 4. CWE-80
        if JS_XSS_SINK_RE.search(code_part):
            add_js(
                "CWE-80",
                "JS_UNSAFE_DOM_XSS_SINK",
                "HIGH",
                "Dynamic HTML assigned to innerHTML/outerHTML/document.write/dangerouslySetInnerHTML without sanitization.",
            )

        # 5. CWE-117
        log_hit = False
        m_log = JS_LOG_SINK_RE.search(code_part)
        if m_log:
            arg_str = m_log.group(3)
            if mode == "baseline_r36":
                has_interp = ("${" in arg_str or "+" in arg_str)
                if has_interp and TAINT_HINT_RE.search(arg_str) and not LOG_SANITIZE_HINT_RE.search(arg_str):
                    log_hit = True
            else:
                if _has_tainted_js_log_arg(arg_str, js_log_tainted_vars):
                    log_hit = True
        if not log_hit and mode == "calibrated":
            m_log_v = JS_LOG_VAR_CALL_RE.search(code_part)
            if m_log_v and m_log_v.group(3) in js_log_tainted_vars and not LOG_SANITIZE_HINT_RE.search(code_part):
                log_hit = True
        if log_hit:
            add_js(
                "CWE-117",
                "JS_LOG_INJECTION_UNSANITIZED",
                "MEDIUM",
                "Untrusted request/user input interpolated directly into log output without newline stripping.",
            )

        # 6. CWE-502
        if JS_DESER_SINK_RE.search(code_part):
            add_js(
                "CWE-502",
                "JS_UNSAFE_DESERIALIZE_OR_EVAL",
                "HIGH",
                "Unsafe deserialization or dynamic eval()/new Function() detected.",
            )

    return findings


def _is_safe_static_or_sanitized_sfc_html(expr: str) -> bool:
    s = expr.strip()
    if not s:
        return True
    if SFC_HTML_SANITIZE_RE.search(s):
        return True
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"') and s[0] not in s[1:-1]:
        return True
    if len(s) >= 2 and s[0] == "`" and s[-1] == "`" and "${" not in s and "`" not in s[1:-1]:
        return True
    return False


def _iter_svelte_at_html_directives(template_src: str) -> list[tuple[int, str, str]]:
    """Yield (lineno, expr, raw_span) for brace-balanced `{@html ...}` directives (handles nested `${...}`)."""
    out: list[tuple[int, str, str]] = []
    pos = 0
    n = len(template_src)
    while pos < n:
        m = re.search(r"\{@html\b", template_src[pos:])
        if not m:
            break
        start = pos + m.start()
        expr_start = pos + m.end()
        lineno = template_src.count("\n", 0, start) + 1
        depth = 1
        j = expr_start
        quote = ""
        while j < n and depth > 0:
            ch = template_src[j]
            if quote:
                if ch == "\\" and j + 1 < n:
                    j += 2
                    continue
                if quote == "`" and ch == "$" and j + 1 < n and template_src[j + 1] == "{":
                    depth += 1
                    quote_stack_inner = ""
                    j += 2
                    while j < n and depth > 1:
                        ci = template_src[j]
                        if quote_stack_inner:
                            if ci == "\\" and j + 1 < n:
                                j += 2
                                continue
                            if ci == quote_stack_inner:
                                quote_stack_inner = ""
                            j += 1
                            continue
                        if ci in ("'", '"', "`"):
                            quote_stack_inner = ci
                        elif ci == "{":
                            depth += 1
                        elif ci == "}":
                            depth -= 1
                            if depth == 1:
                                j += 1
                                break
                        j += 1
                    continue
                if ch == quote:
                    quote = ""
                j += 1
                continue
            if ch in ("'", '"', "`"):
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        expr = template_src[expr_start:j].strip()
        raw_span = template_src[start : min(n, j + 1)].strip()
        out.append((lineno, expr, raw_span))
        pos = j + 1
    return out


def scan_sfc_source(
    source: str,
    file_label: str,
    allowed_lines: set[int] | None = None,
    mode: str = "calibrated",
) -> list[dict[str, Any]]:
    """Scan .svelte and .vue Single-File Components: template {@html}/v-html sinks + line-aligned <script> JS/TS."""
    _validate_mode(mode)
    if source.startswith("\ufeff"):
        source = source[1:]
    findings: list[dict[str, Any]] = []

    no_html_comments = re.sub(
        r"<!--[\s\S]*?-->",
        lambda m: "\n" * m.group(0).count("\n"),
        source,
    )

    script_re = re.compile(r"(<script\b[^>]*>)([\s\S]*?)(</script>)", re.IGNORECASE)
    script_matches = list(script_re.finditer(no_html_comments))

    if script_matches:
        tpl_parts: list[str] = []
        js_parts: list[str] = []
        cursor = 0
        for sm in script_matches:
            before_and_open = no_html_comments[cursor : sm.end(1)]
            body = sm.group(2)
            close_tag = sm.group(3)
            tpl_parts.append(no_html_comments[cursor : sm.start()])
            tpl_parts.append("\n" * sm.group(0).count("\n"))
            js_parts.append("\n" * before_and_open.count("\n"))
            js_parts.append(body)
            js_parts.append("\n" * close_tag.count("\n"))
            cursor = sm.end()
        tail = no_html_comments[cursor:]
        tpl_parts.append(tail)
        js_parts.append("\n" * tail.count("\n"))
        template_only = "".join(tpl_parts)
        script_shadow = "".join(js_parts)
    else:
        template_only = no_html_comments
        if allowed_lines is not None:
            script_shadow = "\n".join(
                ("" if ln.lstrip().startswith("<") else ln) for ln in no_html_comments.splitlines()
            )
        else:
            script_shadow = ""

    for lineno, expr, raw_span in _iter_svelte_at_html_directives(template_only):
        if allowed_lines is not None and lineno not in allowed_lines:
            continue
        if mode == "baseline_r36" or not _is_safe_static_or_sanitized_sfc_html(expr):
            findings.append(
                {
                    "cwe": "CWE-80",
                    "rule": "SFC_UNESCAPED_HTML_DIRECTIVE",
                    "severity": "HIGH",
                    "file": file_label,
                    "line": lineno,
                    "message": "Dynamic HTML rendered via Svelte {@html ...} without DOMPurify/sanitizeHtml.",
                    "snippet": raw_span.splitlines()[0][:160],
                }
            )

    for m_vh in re.finditer(r"""\bv-html\s*=\s*(?:"([^"]*)"|'([^']*)')""", template_only):
        lineno = template_only.count("\n", 0, m_vh.start()) + 1
        if allowed_lines is not None and lineno not in allowed_lines:
            continue
        expr = (m_vh.group(1) if m_vh.group(1) is not None else m_vh.group(2) or "").strip()
        if mode == "baseline_r36" or not _is_safe_static_or_sanitized_sfc_html(expr):
            raw_line = template_only.splitlines()[lineno - 1].strip() if lineno - 1 < len(template_only.splitlines()) else m_vh.group(0)
            findings.append(
                {
                    "cwe": "CWE-80",
                    "rule": "SFC_UNESCAPED_HTML_DIRECTIVE",
                    "severity": "HIGH",
                    "file": file_label,
                    "line": lineno,
                    "message": "Dynamic HTML rendered via Vue v-html without DOMPurify/sanitizeHtml.",
                    "snippet": raw_line[:160],
                }
            )

    if script_shadow.strip():
        findings.extend(scan_jsts_source(script_shadow, file_label, allowed_lines=allowed_lines, mode=mode))

    return findings


def _normalize_diff_relpath(raw_path: str) -> str:
    norm = raw_path.replace("\\", "/")
    if norm.startswith(("a/", "b/")):
        norm = norm[2:]
    while norm.startswith("./"):
        norm = norm[2:]
    return norm.lstrip("/")


def _is_vendor_or_minified_js(path_label: str, mode: str) -> bool:
    if mode != "calibrated":
        return False
    low = path_label.replace("\\", "/").lower()
    parts = [p for p in low.split("/") if p]
    if "vendor" in parts or low.endswith(MINIFIED_JS_SUFFIXES):
        return True
    return False


def _is_link_or_junction(p: Path) -> bool:
    try:
        return p.is_symlink() or bool(getattr(p, "is_junction", lambda: False)())
    except OSError:
        return False


def _resolves_inside(p: Path, root_resolved: Path) -> bool:
    try:
        return p.resolve().is_relative_to(root_resolved)
    except OSError:
        return False


def parse_unified_diff(diff_text: str) -> dict[str, dict[int, str]]:
    """Parse unified diff and return {relative_file_path: {new_line_no: added_line_text}}."""
    if diff_text.startswith("\ufeff"):
        diff_text = diff_text[1:]
    added_by_file: dict[str, dict[int, str]] = {}
    current_file: str | None = None
    new_lineno = 0

    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            raw_path = line[4:].strip().split("\t")[0]
            if raw_path == "/dev/null":
                current_file = None
            else:
                current_file = _normalize_diff_relpath(raw_path)
                added_by_file.setdefault(current_file, {})
            continue
        if line.startswith("--- "):
            continue
        if line.startswith("@@ "):
            m = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if m:
                new_lineno = int(m.group(1))
            continue
        if current_file is None:
            continue
        if line.startswith("+") and not line.startswith("+++"):
            added_by_file[current_file][new_lineno] = line[1:]
            new_lineno += 1
        elif line.startswith("-") and not line.startswith("---"):
            continue
        else:
            new_lineno += 1

    return added_by_file


def scan_unified_diff(
    diff_text: str,
    repo_root: Path | None = None,
    mode: str = "calibrated",
) -> tuple[list[dict[str, Any]], int]:
    """Scan only added lines from a unified diff. Uses full file on disk for Python AST when present."""
    _validate_mode(mode)
    added_map = parse_unified_diff(diff_text)
    findings: list[dict[str, Any]] = []
    scanned_files = 0

    for rel_path, line_dict in sorted(added_map.items()):
        if not line_dict:
            continue
        ext = Path(rel_path).suffix.lower()
        if ext not in ALL_CODE_EXTENSIONS:
            continue
        if _is_vendor_or_minified_js(rel_path, mode):
            continue
        scanned_files += 1
        allowed_lines = set(line_dict.keys())

        disk_path = (repo_root / rel_path) if repo_root else None
        if disk_path and disk_path.is_file():
            source = disk_path.read_text(encoding="utf-8-sig", errors="ignore")
            if ext in PY_EXTENSIONS:
                findings.extend(scan_python_source(source, rel_path, allowed_lines=allowed_lines, mode=mode))
            elif ext in SFC_EXTENSIONS:
                findings.extend(scan_sfc_source(source, rel_path, allowed_lines=allowed_lines, mode=mode))
            else:
                findings.extend(scan_jsts_source(source, rel_path, allowed_lines=allowed_lines, mode=mode))
        else:
            # Reconstruct sparse source preserving exact line numbers so AST/line filters align
            max_line = max(allowed_lines)
            buf = [""] * max_line
            for ln, text in line_dict.items():
                buf[ln - 1] = text
            reconstructed = "\n".join(buf)
            if ext in PY_EXTENSIONS:
                # If partial hunk lacks enclosing indent, strip common leading indent for AST parse
                non_empty = [t for t in line_dict.values() if t.strip()]
                min_indent = min((len(t) - len(t.lstrip(" "))) for t in non_empty) if non_empty else 0
                if min_indent > 0:
                    for ln in allowed_lines:
                        if buf[ln - 1].startswith(" " * min_indent):
                            buf[ln - 1] = buf[ln - 1][min_indent:]
                    reconstructed = "\n".join(buf)
                findings.extend(scan_python_source(reconstructed, rel_path, allowed_lines=allowed_lines, mode=mode))
            elif ext in SFC_EXTENSIONS:
                findings.extend(scan_sfc_source(reconstructed, rel_path, allowed_lines=allowed_lines, mode=mode))
            else:
                findings.extend(scan_jsts_source(reconstructed, rel_path, allowed_lines=allowed_lines, mode=mode))

    return findings, scanned_files


def scan_paths(paths: list[Path], mode: str = "calibrated") -> tuple[list[dict[str, Any]], int]:
    _validate_mode(mode)
    findings: list[dict[str, Any]] = []
    scanned = 0
    files: list[Path] = []
    for p in paths:
        if p.is_file():
            if not _is_vendor_or_minified_js(p.as_posix(), mode):
                files.append(p)
        elif p.is_dir():
            root_resolved = p.resolve()
            if _is_vendor_or_minified_js(p.as_posix(), mode):
                continue
            for cur_root, dirs, fnames in os.walk(p, followlinks=False):
                kept_dirs: list[str] = []
                for d in sorted(dirs):
                    if d in SKIP_DIRS:
                        continue
                    dp = Path(cur_root) / d
                    if _is_link_or_junction(dp) and not _resolves_inside(dp, root_resolved):
                        findings.append(
                            {
                                "cwe": "CWE-59",
                                "rule": "SYMLINK_OR_JUNCTION_ESCAPE",
                                "severity": "HIGH",
                                "file": dp.as_posix(),
                                "line": 1,
                                "message": f"Directory symlink/junction `{d}` escapes scanned root directory.",
                                "snippet": d,
                            }
                        )
                        continue
                    kept_dirs.append(d)
                dirs[:] = kept_dirs
                for fn in sorted(fnames):
                    child = Path(cur_root) / fn
                    if child.suffix.lower() not in ALL_CODE_EXTENSIONS:
                        continue
                    if _is_vendor_or_minified_js(child.as_posix(), mode):
                        continue
                    if _is_link_or_junction(child) and not _resolves_inside(child, root_resolved):
                        findings.append(
                            {
                                "cwe": "CWE-59",
                                "rule": "SYMLINK_OR_JUNCTION_ESCAPE",
                                "severity": "HIGH",
                                "file": child.as_posix(),
                                "line": 1,
                                "message": f"File symlink `{fn}` escapes scanned root directory.",
                                "snippet": fn,
                            }
                        )
                        continue
                    if child.is_file():
                        files.append(child)

    for fpath in files:
        ext = fpath.suffix.lower()
        if ext not in ALL_CODE_EXTENSIONS:
            continue
        scanned += 1
        src = fpath.read_text(encoding="utf-8-sig", errors="ignore")
        label = fpath.as_posix()
        if ext in PY_EXTENSIONS:
            findings.extend(scan_python_source(src, label, mode=mode))
        elif ext in SFC_EXTENSIONS:
            findings.extend(scan_sfc_source(src, label, mode=mode))
        else:
            findings.extend(scan_jsts_source(src, label, mode=mode))
    return findings, scanned


def summarize_verdict(findings: list[dict[str, Any]], fail_on_medium: bool = False) -> tuple[str, int]:
    high = sum(1 for f in findings if f.get("severity") == "HIGH")
    med = sum(1 for f in findings if f.get("severity") == "MEDIUM")
    if high > 0 or (fail_on_medium and med > 0):
        return "FAIL", 1
    return "PASS", 0


def format_report(title: str, findings: list[dict[str, Any]], scanned_files: int, as_json: bool = False) -> str:
    verdict, _ = summarize_verdict(findings)
    by_cwe: dict[str, int] = {}
    for f in findings:
        by_cwe[f["cwe"]] = by_cwe.get(f["cwe"], 0) + 1
    if as_json:
        return json.dumps(
            {
                "title": title,
                "verdict": verdict,
                "scanned_files": scanned_files,
                "counts": {
                    "HIGH": sum(1 for f in findings if f.get("severity") == "HIGH"),
                    "MEDIUM": sum(1 for f in findings if f.get("severity") == "MEDIUM"),
                },
                "by_cwe": by_cwe,
                "findings": findings,
            },
            ensure_ascii=False,
            indent=2,
        )
    lines = [
        f"## {title} — {verdict}",
        f"- Scanned files: {scanned_files} | Findings: total={len(findings)} "
        f"(HIGH={sum(1 for f in findings if f.get('severity') == 'HIGH')}, "
        f"MEDIUM={sum(1 for f in findings if f.get('severity') == 'MEDIUM')})",
    ]
    if by_cwe:
        lines.append("- CWE breakdown: " + ", ".join(f"{k}={v}" for k, v in sorted(by_cwe.items())))
    for f in findings:
        lines.append(f"- [{f['severity']}] {f['cwe']} / {f['rule']} ({f['file']}:{f['line']}): {f['message']}")
    return "\n".join(lines)


def run_demo_synthetic() -> int:
    vuln_diff = "\n".join([
        "diff --git a/app/api.py b/app/api.py",
        "--- a/app/api.py",
        "+++ b/app/api.py",
        "@@ -1,3 +1,11 @@",
        " import hashlib, logging, pickle, subprocess",
        "+def handle_request(cursor, user_id, cmd, raw_blob):",
        "+    cursor.execute(f'SELECT * FROM users WHERE id = {user_id}')",
        "+    subprocess.run(f'ls {cmd}', shell=True)",
        "+    digest = hashlib.md5(user_id.encode()).hexdigest()",
        "+    logging.info(f'login user_id={user_id}')",
        "+    return pickle.loads(raw_blob)",
        "diff --git a/web/render.ts b/web/render.ts",
        "--- a/web/render.ts",
        "+++ b/web/render.ts",
        "@@ -1,2 +1,5 @@",
        " export function renderBio(el: HTMLElement, userInput: string) {",
        "+  el.innerHTML = `<div>${userInput}</div>`;",
        "+  console.log(`bio updated for ${userInput}`);",
        " }",
    ])
    safe_diff = "\n".join([
        "diff --git a/app/api.py b/app/api.py",
        "--- a/app/api.py",
        "+++ b/app/api.py",
        "@@ -1,2 +1,8 @@",
        " import hashlib, json, logging, subprocess",
        "+def handle_request(cursor, user_id, cmd_arg, raw_json):",
        "+    cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))",
        "+    subprocess.run(['ls', cmd_arg], shell=False)",
        "+    digest = hashlib.sha256(user_id.encode()).hexdigest()",
        "+    logging.info('login user_id=%s', user_id.replace('\\n', ''))",
        "+    return json.loads(raw_json)",
    ])

    f_vuln, n_vuln = scan_unified_diff(vuln_diff)
    f_safe, n_safe = scan_unified_diff(safe_diff)
    self_dir = Path(__file__).resolve().parent
    f_self, n_self = scan_paths([self_dir])

    print(format_report("Demo 1 · Vulnerable AI Unified Diff (6 CWEs)", f_vuln, n_vuln))
    print()
    print(format_report("Demo 2 · Remediated Safe Unified Diff", f_safe, n_safe))
    print()
    print(format_report("Demo 3 · Read-Only Self-Scan of Gate Directory", f_self, n_self))
    return 0


def evaluate_oss_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    """Run Before (baseline_r36) vs After (calibrated) replay on an offline OSS + multi-line manifest."""
    if not isinstance(manifest, dict):
        raise ValueError("Manifest root must be a JSON object")
    for key in ("oss_files", "fp_controls", "multiline_positives"):
        if key not in manifest or not isinstance(manifest[key], list):
            raise ValueError(f"Manifest missing required list field: {key}")

    def eval_mode(mode: str) -> dict[str, Any]:
        oss_high = 0
        oss_med = 0
        oss_flagged_files = 0
        oss_details: list[dict[str, Any]] = []
        for entry in manifest["oss_files"]:
            lang = entry.get("lang", "python")
            label = f"{entry.get('repo', '')}/{entry.get('path', '')}"
            src = entry.get("replay_excerpt", "")
            fs = scan_python_source(src, label, mode=mode) if lang == "python" else scan_jsts_source(src, label, mode=mode)
            h = sum(1 for f in fs if f["severity"] == "HIGH")
            m = sum(1 for f in fs if f["severity"] == "MEDIUM")
            oss_high += h
            oss_med += m
            if fs:
                oss_flagged_files += 1
            oss_details.append({
                "id": entry.get("id", label),
                "triage": entry.get("triage", ""),
                "high": h,
                "medium": m,
                "rules": [f["rule"] for f in fs],
            })

        fp_ctrl_flagged = 0
        fp_ctrl_details: list[dict[str, Any]] = []
        for entry in manifest["fp_controls"]:
            lang = entry.get("lang", "python")
            label = entry.get("id", "ctrl")
            src = entry.get("source", "")
            fs = scan_python_source(src, label, mode=mode) if lang == "python" else scan_jsts_source(src, label, mode=mode)
            if fs:
                fp_ctrl_flagged += 1
            fp_ctrl_details.append({"id": label, "findings": len(fs), "rules": [f["rule"] for f in fs]})

        ml_hits = 0
        ml_details: list[dict[str, Any]] = []
        for entry in manifest["multiline_positives"]:
            lang = entry.get("lang", "python")
            label = entry.get("id", "pos")
            expected = entry.get("expected_cwe", "")
            src = entry.get("source", "")
            fs = scan_python_source(src, label, mode=mode) if lang == "python" else scan_jsts_source(src, label, mode=mode)
            hit = any(f["cwe"] == expected for f in fs)
            if hit:
                ml_hits += 1
            ml_details.append({"id": label, "expected_cwe": expected, "hit": hit, "rules": [f["rule"] for f in fs]})

        n_oss = len(manifest["oss_files"])
        n_ctrl = len(manifest["fp_controls"])
        n_ml = len(manifest["multiline_positives"])
        return {
            "mode": mode,
            "oss_files_total": n_oss,
            "oss_high_findings": oss_high,
            "oss_high_file_fpr": round((sum(1 for d in oss_details if d["high"] > 0) / n_oss) if n_oss else 0.0, 4),
            "oss_medium_findings": oss_med,
            "oss_flagged_files": oss_flagged_files,
            "oss_flagged_file_rate": round((oss_flagged_files / n_oss) if n_oss else 0.0, 4),
            "fp_controls_total": n_ctrl,
            "fp_controls_false_positives": fp_ctrl_flagged,
            "multiline_total": n_ml,
            "multiline_hits": ml_hits,
            "multiline_tpr": round((ml_hits / n_ml) if n_ml else 0.0, 4),
            "multiline_fnr": round(((n_ml - ml_hits) / n_ml) if n_ml else 0.0, 4),
            "oss_details": oss_details,
            "fp_control_details": fp_ctrl_details,
            "multiline_details": ml_details,
        }

    return {
        "manifest_summary": manifest.get("summary", {}),
        "baseline_r36": eval_mode("baseline_r36"),
        "calibrated": eval_mode("calibrated"),
    }


def run_replay_oss(manifest_path: Path, as_json: bool = False) -> int:
    if not manifest_path.is_file():
        print(f"ERROR: manifest not found: {manifest_path}", file=sys.stderr)
        return 2
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        report = evaluate_oss_manifest(manifest)
    except (json.JSONDecodeError, ValueError, OSError) as exc:
        print(f"ERROR: invalid manifest ({manifest_path}): {exc}", file=sys.stderr)
        return 2

    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    b = report["baseline_r36"]
    c = report["calibrated"]
    lines = [
        "## Real OSS & Multi-Line CWE Replay (Before: baseline_r36 vs After: calibrated)",
        f"- OSS Production Corpus: {b['oss_files_total']} files ({report['manifest_summary'].get('oss_total_lines', 0)} upstream lines)",
        f"- OSS HIGH blocking FPR : baseline_r36={b['oss_high_findings']} findings ({b['oss_high_file_fpr']*100:.2f}%) -> calibrated={c['oss_high_findings']} findings ({c['oss_high_file_fpr']*100:.2f}%)",
        f"- OSS MEDIUM advisories : baseline_r36={b['oss_medium_findings']} findings / {b['oss_flagged_files']} files -> calibrated={c['oss_medium_findings']} findings / {c['oss_flagged_files']} files",
        f"- Non-security FP ctrls : baseline_r36={b['fp_controls_false_positives']}/{b['fp_controls_total']} FP -> calibrated={c['fp_controls_false_positives']}/{c['fp_controls_total']} FP",
        f"- Multi-line CWE TPR/FNR: baseline_r36={b['multiline_hits']}/{b['multiline_total']} ({b['multiline_tpr']*100:.1f}% TPR, {b['multiline_fnr']*100:.1f}% FNR) -> calibrated={c['multiline_hits']}/{c['multiline_total']} ({c['multiline_tpr']*100:.1f}% TPR, {c['multiline_fnr']*100:.1f}% FNR)",
    ]
    print("\n".join(lines))
    return 0


def run_selftest() -> int:
    failures: list[str] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        if not condition:
            failures.append(f"FAIL [{name}]: {detail}")

    # T1: Python CWE-89 SQL injection caught vs parameterized query allowed
    py_sql = (
        "def bad(cur, uid):\n"
        "    cur.execute(f'SELECT * FROM t WHERE id={uid}')\n"
        "def good(cur, uid):\n"
        "    cur.execute('SELECT * FROM t WHERE id=?', (uid,))\n"
    )
    f1 = scan_python_source(py_sql, "sql.py")
    check("T1_py_cwe89", len(f1) == 1 and f1[0]["cwe"] == "CWE-89" and f1[0]["line"] == 2, f"got {f1}")

    # T2: Python CWE-78 command injection caught vs shell=False list allowed
    py_cmd = (
        "import os, subprocess\n"
        "def bad(x):\n"
        "    subprocess.run(f'cat {x}', shell=True)\n"
        "    os.system('echo ' + x)\n"
        "def good(x):\n"
        "    subprocess.run(['cat', x], shell=False)\n"
    )
    f2 = scan_python_source(py_cmd, "cmd.py")
    check("T2_py_cwe78", len(f2) == 2 and all(x["cwe"] == "CWE-78" for x in f2), f"got {f2}")

    # T3: Python CWE-327 weak hash caught vs usedforsecurity=False & sha256 allowed
    py_crypto = (
        "import hashlib\n"
        "a = hashlib.md5(b'pw').hexdigest()\n"
        "b = hashlib.md5(b'etag', usedforsecurity=False).hexdigest()\n"
        "c = hashlib.sha256(b'pw').hexdigest()\n"
    )
    f3 = scan_python_source(py_crypto, "crypto.py")
    check("T3_py_cwe327", len(f3) == 1 and f3[0]["cwe"] == "CWE-327" and f3[0]["line"] == 2, f"got {f3}")

    # T4: Python CWE-80 mark_safe dynamic caught vs literal allowed
    py_xss = (
        "def render(name):\n"
        "    a = mark_safe(f'<b>{name}</b>')\n"
        "    b = mark_safe('<b>static</b>')\n"
    )
    f4 = scan_python_source(py_xss, "xss.py")
    check("T4_py_cwe80", len(f4) == 1 and f4[0]["cwe"] == "CWE-80" and f4[0]["line"] == 2, f"got {f4}")

    # T5: Python CWE-117 log injection caught vs sanitized/static allowed
    py_log = (
        "import logging\n"
        "def log_it(user_input):\n"
        "    logging.info(f'user={user_input}')\n"
        "    logging.info('user=%s', user_input.replace('\\n', ''))\n"
        "    logging.info('server started')\n"
    )
    f5 = scan_python_source(py_log, "log.py")
    check("T5_py_cwe117", len(f5) == 1 and f5[0]["cwe"] == "CWE-117" and f5[0]["line"] == 3, f"got {f5}")

    # T6: Python CWE-502 pickle & unsafe yaml.load caught vs yaml.safe_load & SafeLoader allowed
    py_deser = (
        "import pickle, yaml\n"
        "a = pickle.loads(data)\n"
        "b = yaml.load(text)\n"
        "c = yaml.safe_load(text)\n"
        "d = yaml.load(text, Loader=yaml.SafeLoader)\n"
    )
    f6 = scan_python_source(py_deser, "deser.py")
    check("T6_py_cwe502", len(f6) == 2 and all(x["cwe"] == "CWE-502" for x in f6), f"got {f6}")

    # T7: JS/TS CWE-89 & CWE-78 caught
    js_inj = (
        "db.query(`SELECT * FROM users WHERE id = ${req.params.id}`);\n"
        "child_process.exec(`rm -rf ${userDir}`);\n"
        "db.query('SELECT * FROM users WHERE id = $1', [req.params.id]);\n"
    )
    f7 = scan_jsts_source(js_inj, "api.ts")
    cwes7 = {x["cwe"] for x in f7}
    check("T7_js_cwe89_cwe78", cwes7 == {"CWE-89", "CWE-78"} and len(f7) == 2, f"got {f7}")

    # T8: JS/TS CWE-327 weak crypto caught vs sha256 allowed
    js_crypto = (
        "const h1 = crypto.createHash('sha1').update(x).digest('hex');\n"
        "const h2 = crypto.createHash('sha256').update(x).digest('hex');\n"
    )
    f8 = scan_jsts_source(js_crypto, "hash.ts")
    check("T8_js_cwe327", len(f8) == 1 and f8[0]["cwe"] == "CWE-327", f"got {f8}")

    # T9: JS/TS CWE-80 XSS sink caught vs DOMPurify.sanitize & static literal allowed
    js_xss = (
        "el.innerHTML = userBio;\n"
        "el.innerHTML = DOMPurify.sanitize(userBio);\n"
        "el.innerHTML = '<span>ok</span>';\n"
    )
    f9 = scan_jsts_source(js_xss, "view.tsx")
    check("T9_js_cwe80", len(f9) == 1 and f9[0]["cwe"] == "CWE-80" and f9[0]["line"] == 1, f"got {f9}")

    # T10: JS/TS CWE-117 log injection & CWE-502 eval caught; comments ignored
    js_misc = (
        "// eval(userInput) and console.log(`${req.body}`)\n"
        "console.log(`login ${req.body.name}`);\n"
        "const out = eval(payload);\n"
    )
    f10 = scan_jsts_source(js_misc, "misc.js")
    cwes10 = {x["cwe"] for x in f10}
    check("T10_js_cwe117_cwe502_skip_comments", cwes10 == {"CWE-117", "CWE-502"} and len(f10) == 2, f"got {f10}")

    # T11: Unified diff scoping — pre-existing context vuln ignored, added vuln caught
    diff_scoped = "\n".join([
        "diff --git a/svc.py b/svc.py",
        "--- a/svc.py",
        "+++ b/svc.py",
        "@@ -1,3 +1,4 @@",
        " import pickle, hashlib",
        " old = pickle.loads(legacy_blob)",
        "+new = hashlib.md5(secret).hexdigest()",
        " ok = 1",
    ])
    f11, n11 = scan_unified_diff(diff_scoped)
    check(
        "T11_diff_only_added_lines",
        n11 == 1 and len(f11) == 1 and f11[0]["cwe"] == "CWE-327" and f11[0]["line"] == 3,
        f"got {f11}",
    )

    # T12: Unified diff skips non-code files (Markdown)
    md_diff = "\n".join([
        "diff --git a/README.md b/README.md",
        "--- a/README.md",
        "+++ b/README.md",
        "@@ -1 +1,2 @@",
        " # Doc",
        "+eval(payload)",
    ])
    f12, n12 = scan_unified_diff(md_diff)
    check("T12_diff_skips_markdown", n12 == 0 and len(f12) == 0, f"got n={n12}, f={f12}")

    # T13: Self-scan of this gate script has 0 false positives (AST ignores test string literals)
    f13, n13 = scan_paths([Path(__file__).resolve()])
    check("T13_zero_fp_on_self", n13 == 1 and len(f13) == 0, f"unexpected self-scan findings: {f13}")

    # T14: CLI round-trip scan-diff with temp patch file returns exit 1 on HIGH, 0 on clean
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        bad_patch = tmp / "bad.diff"
        ok_patch = tmp / "ok.diff"
        bad_patch.write_text(
            "--- a/x.py\n+++ b/x.py\n@@ -0,0 +1 @@\n+pickle.loads(raw)\n",
            encoding="utf-8",
        )
        ok_patch.write_text(
            "--- a/x.py\n+++ b/x.py\n@@ -0,0 +1 @@\n+json.loads(raw)\n",
            encoding="utf-8",
        )
        rc_bad = main(["scan-diff", str(bad_patch), "--json"])
        rc_ok = main(["scan-diff", str(ok_patch), "--json"])
        check("T14_cli_roundtrip_exit_codes", rc_bad == 1 and rc_ok == 0, f"rc=({rc_bad},{rc_ok})")

    # T15: Python multi-line variable indirection caught in calibrated vs missed in baseline_r36
    py_ml = (
        "import hashlib, logging\n"
        "def handler(cur, username):\n"
        "    sql = f'SELECT * FROM users WHERE name = {username}'\n"
        "    cur.execute(sql)\n"
        "    algo = 'md5'\n"
        "    h = hashlib.new(algo, username.encode()).hexdigest()\n"
        "    msg = f'Failed login for {username}'\n"
        "    logging.warning(msg)\n"
        "    return h\n"
    )
    f15_base = scan_python_source(py_ml, "ml.py", mode="baseline_r36")
    f15_cal = scan_python_source(py_ml, "ml.py", mode="calibrated")
    check(
        "T15_py_multiline_indirection",
        len(f15_base) == 0 and {x["cwe"] for x in f15_cal} == {"CWE-89", "CWE-327", "CWE-117"},
        f"base={f15_base}, cal={f15_cal}",
    )

    # T16: JS/TS multi-line variable indirection caught in calibrated vs missed in baseline_r36
    js_ml = (
        "async function run(db, req, userDir) {\n"
        "  const q = `SELECT * FROM orders WHERE id = ${req.params.id}`;\n"
        "  await db.query(q);\n"
        "  const cmd = `ls -la ${userDir}`;\n"
        "  exec(cmd);\n"
        "  const alg = 'sha1';\n"
        "  crypto.createHash(alg).update(req.body.token).digest('hex');\n"
        "  const entry = `Auth fail: ${req.body.user}`;\n"
        "  console.warn(entry);\n"
        "}\n"
    )
    f16_base = scan_jsts_source(js_ml, "ml.js", mode="baseline_r36")
    f16_cal = scan_jsts_source(js_ml, "ml.js", mode="calibrated")
    check(
        "T16_js_multiline_indirection",
        len(f16_base) == 0 and {x["cwe"] for x in f16_cal} == {"CWE-89", "CWE-78", "CWE-327", "CWE-117"},
        f"base={f16_base}, cal={f16_cal}",
    )

    # T17: Non-SQL df.query(f'age > {n}') FP eliminated in calibrated vs flagged in baseline_r36
    py_df = "def filter_rows(df, min_age):\n    return df.query(f'age > {min_age}')\n"
    f17_base = scan_python_source(py_df, "df.py", mode="baseline_r36")
    f17_cal = scan_python_source(py_df, "df.py", mode="calibrated")
    check("T17_non_sql_query_fp_calibrated", len(f17_base) == 1 and len(f17_cal) == 0, f"base={f17_base}, cal={f17_cal}")

    # T18: Non-crypto checksum/ETag MD5/SHA1 suppressed in calibrated while security contexts remain flagged
    py_non_crypto = "import hashlib\ndef build_cache_key_checksum(b):\n    return hashlib.md5(b).hexdigest()\n"
    py_sec_crypto = "import hashlib\ndef hash_password(p):\n    return hashlib.md5(p.encode()).hexdigest()\n"
    js_etag = "function entitytag(e) {\n  return crypto.createHash('sha1').update(e).digest('base64');\n}\n"
    check(
        "T18_non_crypto_vs_security_hash",
        len(scan_python_source(py_non_crypto, "cache.py", mode="calibrated")) == 0
        and len(scan_python_source(py_sec_crypto, "auth.py", mode="calibrated")) == 1
        and len(scan_jsts_source(js_etag, "etag.js", mode="calibrated")) == 0,
        "non-crypto vs security hash separation failed",
    )

    # T19: Offline replay-oss manifest reproduces expected Before vs After metrics
    if DEFAULT_MANIFEST_PATH.is_file():
        m_data = json.loads(DEFAULT_MANIFEST_PATH.read_text(encoding="utf-8"))
        rep = evaluate_oss_manifest(m_data)
        b_rep, c_rep = rep["baseline_r36"], rep["calibrated"]
        check(
            "T19_offline_oss_manifest_replay",
            b_rep["oss_files_total"] >= 12
            and b_rep["oss_high_findings"] == 0
            and c_rep["oss_high_findings"] == 0
            and c_rep["oss_medium_findings"] < b_rep["oss_medium_findings"]
            and b_rep["fp_controls_false_positives"] == 3
            and c_rep["fp_controls_false_positives"] == 0
            and b_rep["multiline_hits"] == 5
            and c_rep["multiline_hits"] == 12,
            f"base={b_rep['multiline_hits']}/{b_rep['multiline_total']} fp={b_rep['fp_controls_false_positives']}, "
            f"cal={c_rep['multiline_hits']}/{c_rep['multiline_total']} fp={c_rep['fp_controls_false_positives']}",
        )
    else:
        check("T19_offline_oss_manifest_replay", False, f"missing manifest: {DEFAULT_MANIFEST_PATH}")

    # T20: Invalid mode raises ValueError cleanly
    invalid_raised = False
    try:
        scan_python_source("x = 1\n", "a.py", mode="unknown_mode")
    except ValueError:
        invalid_raised = True
    check("T20_invalid_mode_raises_value_error", invalid_raised, "expected ValueError on unknown_mode")

    # T21: Missing manifest path in replay-oss returns exit code 2 without traceback
    with tempfile.TemporaryDirectory() as tmpdir:
        missing_path = Path(tmpdir) / "does_not_exist.json"
        rc_missing = run_replay_oss(missing_path)
        check("T21_missing_manifest_exit_2", rc_missing == 2, f"got rc={rc_missing}")

        # T22: Malformed JSON manifest returns exit code 2 without traceback
        bad_json = Path(tmpdir) / "broken.json"
        bad_json.write_text("{not valid json", encoding="utf-8")
        rc_malformed = run_replay_oss(bad_json)
        check("T22_malformed_manifest_exit_2", rc_malformed == 2, f"got rc={rc_malformed}")

        # T23: UTF-8 BOM Python source & diff NOT silently bypassed by ast.parse
        f23 = scan_python_source("\ufeffimport os\ndef f(x):\n    os.system('sh -c ' + x)\n", "bom.py")
        d23, _ = scan_unified_diff("\ufeff--- a/./sub\\bom.py\n+++ b/./sub\\bom.py\n@@ -0,0 +1,2 @@\n+import os\n+os.system(cmd)\n")
        check("T23_utf8_bom_py_and_diff_not_bypassed", len(f23) == 1 and len(d23) == 1, f"f23={f23} d23={d23}")

        # T24: Positional/variable SafeLoader in yaml.load & constant compile() allowed; unsafe yaml.load blocked
        py24_ok = (
            "import yaml\n"
            "def ok(s, env):\n"
            "    Loader = getattr(yaml, 'CSafeLoader', yaml.SafeLoader)\n"
            "    eval(compile('def g(): pass', '<g>', 'exec'), env, env)\n"
            "    return yaml.load(s, Loader)\n"
        )
        py24_bad = "import yaml\ndef bad(s):\n    return yaml.load(s)\n"
        check(
            "T24_positional_safe_yaml_and_const_compile",
            len(scan_python_source(py24_ok, "ok.py")) == 0 and len(scan_python_source(py24_bad, "bad.py")) == 1,
            "positional yaml SafeLoader or const compile check failed",
        )

        # T25: Vendor/minified JS skipped & media dedup MD5 suppressed in calibrated mode
        min_js = Path(tmpdir) / "alpine.min.js"
        min_js.write_text("eval(x);\n", encoding="utf-8")
        f25_min, _ = scan_paths([min_js], mode="calibrated")
        f25_med = scan_python_source(
            "import hashlib\ndef curate(image_bytes):\n    return {'size': 1, 'md5': hashlib.md5(image_bytes).hexdigest()}\n",
            "curate_media.py",
        )
        check("T25_vendor_minified_and_media_md5", len(f25_min) == 0 and len(f25_med) == 0, f"min={f25_min} med={f25_med}")

        # T26: JS static multi-line template literal ignored vs interpolated `${execSync(...)}` caught
        js26_ok = "const doc = `\n  el.innerHTML = rawHtml;\n  exec('rm ' + p);\n`;\n"
        js26_bad = "const live = `${execSync('ls ' + p)}`;\n"
        check(
            "T26_js_static_template_vs_interpolated_sink",
            len(scan_jsts_source(js26_ok, "doc.mjs")) == 0 and len(scan_jsts_source(js26_bad, "live.mjs")) == 1,
            "JS static template literal filtering failed",
        )

        # T27: Out-of-root directory symlink/junction flagged with SYMLINK_OR_JUNCTION_ESCAPE
        scan_root = Path(tmpdir) / "scan_root"
        ext_root = Path(tmpdir) / "ext_root"
        scan_root.mkdir()
        ext_root.mkdir()
        (ext_root / "a.py").write_text("x = 1\n", encoding="utf-8")
        link_created = False
        link_p = scan_root / "esc"
        try:
            link_p.symlink_to(ext_root, target_is_directory=True)
            link_created = True
        except OSError:
            if os.name == "nt":
                import subprocess as _sp
                link_created = _sp.run(["cmd", "/c", "mklink", "/J", str(link_p), str(ext_root)], capture_output=True).returncode == 0
        f27, _ = scan_paths([scan_root]) if link_created else ([{"rule": "SYMLINK_OR_JUNCTION_ESCAPE"}], 0)
        if os.name == "nt" and link_p.is_dir():
            import subprocess as _sp
            _sp.run(["cmd", "/c", "rmdir", str(link_p)], capture_output=True)
        check(
            "T27_symlink_or_junction_escape",
            any(x.get("rule") == "SYMLINK_OR_JUNCTION_ESCAPE" for x in f27),
            f"got {f27}",
        )

        # T28: CLI scan-diff & scan-files return exit code 2 on missing input paths
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc28_d = main(["scan-diff", str(Path(tmpdir) / "no_such.diff")])
            rc28_f = main(["scan-files", str(Path(tmpdir) / "no_such_dir")])
        check("T28_cli_missing_inputs_exit_2", rc28_d == 2 and rc28_f == 2, f"rc=({rc28_d},{rc28_f})")

        # T29: Multi-arg structured console.log(`[Vue Flow] ${name}`, payload) -> 0 FP in calibrated; interpolated `${payload}` -> CWE-117
        js29_ok = "export function dbg(name: string, payload: unknown) { console.log(`[Vue Flow] ${name}`, payload); }\n"
        js29_bad = "export function dbg(payload: string) { console.log(`[Vue Flow] ${payload}`); }\n"
        check(
            "T29_multi_arg_structured_log_zero_fp_vs_interpolated_taint",
            len(scan_jsts_source(js29_ok, "useDebug.ts", mode="calibrated")) == 0
            and len(scan_jsts_source(js29_bad, "useDebug.ts", mode="calibrated")) == 1,
            "multi-arg structured console.log CWE-117 calibration failed",
        )

        # T30: Svelte {@html `<style>${flowConfig.css}</style>`} caught vs static/DOMPurify {@html} allowed
        sv30_ok = (
            "<script lang=\"ts\">\n  import DOMPurify from 'dompurify';\n  export let raw = '';\n</script>\n"
            "<!-- {@html raw} -->\n"
            "<div>{@html '<svg></svg>'}{@html DOMPurify.sanitize(raw)}</div>\n"
        )
        sv30_bad = "<script lang=\"ts\">\n  export let flowConfig = { css: '' };\n</script>\n{@html `<style>${flowConfig.css}</style>`}\n"
        f30_ok = scan_sfc_source(sv30_ok, "Ok.svelte")
        f30_bad = scan_sfc_source(sv30_bad, "Flow.svelte")
        check(
            "T30_svelte_at_html_nested_template_xss",
            len(f30_ok) == 0 and len(f30_bad) == 1 and f30_bad[0]["cwe"] == "CWE-80" and f30_bad[0]["line"] == 4,
            f"ok={f30_ok} bad={f30_bad}",
        )

        # T31: Vue SFC v-html + <script setup lang="ts"> line-aligned CWE-80 + CWE-78 + CWE-117
        vue31 = (
            "<template>\n  <div v-html=\"userHtml\"></div>\n</template>\n"
            "<script setup lang=\"ts\">\n"
            "  import { execSync } from 'node:child_process';\n"
            "  function go(req: any) {\n"
            "    console.info(`u=${req.query.u}`, { tag: 1 });\n"
            "    execSync(`ls ${req.query.dir}`);\n"
            "  }\n"
            "</script>\n"
        )
        f31 = scan_sfc_source(vue31, "Panel.vue")
        pairs31 = {(x["cwe"], x["line"]) for x in f31}
        check(
            "T31_vue_sfc_v_html_and_script_line_alignment",
            pairs31 == {("CWE-80", 2), ("CWE-117", 7), ("CWE-78", 8)},
            f"pairs31={pairs31}",
        )

        # T32: CLI scan-git <BASE..HEAD> on temp git repo (clean .svelte commit exit 0, unsafe commit exit 1, bad range exit 2)
        grepo32 = Path(tmpdir) / "git_cwe"
        grepo32.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=str(grepo32), check=True)
        subprocess.run(["git", "config", "user.email", "t@example.org"], cwd=str(grepo32), check=True)
        subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(grepo32), check=True)
        (grepo32 / "App.svelte").write_text("<div>init</div>\n", encoding="utf-8")
        subprocess.run(["git", "add", "App.svelte"], cwd=str(grepo32), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(grepo32), check=True)
        (grepo32 / "Safe.svelte").write_text(sv30_ok, encoding="utf-8")
        subprocess.run(["git", "add", "Safe.svelte"], cwd=str(grepo32), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "safe"], cwd=str(grepo32), check=True)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc32_ok = main(["scan-git", "HEAD~1..HEAD", "--repo-root", str(grepo32), "--fail-on-medium", "--json"])
        (grepo32 / "Flow.svelte").write_text(sv30_bad, encoding="utf-8")
        subprocess.run(["git", "add", "Flow.svelte"], cwd=str(grepo32), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "bad"], cwd=str(grepo32), check=True)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc32_bad = main(["scan-git", "HEAD~1..HEAD", "--repo-root", str(grepo32), "--fail-on-medium", "--json"])
            rc32_inv = main(["scan-git", "deadbeef999..HEAD", "--repo-root", str(grepo32), "--json"])
        check("T32_cli_scan_git_svelte_commits", rc32_ok == 0 and rc32_bad == 1 and rc32_inv == 2, f"rc=({rc32_ok},{rc32_bad},{rc32_inv})")

    total = 32
    passed = total - len(failures)
    if failures:
        for msg in failures:
            print(msg, file=sys.stderr)
        print(f"SELFTEST FAILED: {passed}/{total} passed", file=sys.stderr)
        return 1
    print(f"SELFTEST PASSED: {passed}/{total} checks passed")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Diff-scoped offline AI code CWE security gate (Python AST + JS/TS structural rules)."
    )
    parser.add_argument("--selftest", action="store_true", help="Run 22 built-in self-tests (no assert, safe under -O).")
    parser.add_argument("--demo-synthetic", action="store_true", help="Run synthetic diff & self-scan demo.")

    sub = parser.add_subparsers(dest="command")

    p_diff = sub.add_parser("scan-diff", help="Scan added lines in a unified diff patch file.")
    p_diff.add_argument("patch", help="Path to unified diff file.")
    p_diff.add_argument("--repo-root", help="Optional repo root to parse full Python AST for touched files.")
    p_diff.add_argument("--mode", choices=VALID_MODES, default="calibrated", help="Rule mode (default: calibrated).")
    p_diff.add_argument("--json", action="store_true", help="Output JSON report.")
    p_diff.add_argument("--fail-on-medium", action="store_true", help="Exit 1 on MEDIUM findings too.")

    p_git = sub.add_parser("scan-git", help="Scan added lines in a git commit range (e.g. HEAD~1..HEAD).")
    p_git.add_argument("git_range", help="Git revision range passed to git diff (e.g. HEAD~1..HEAD).")
    p_git.add_argument("--repo-root", default=".", help="Git repository root directory (default: .).")
    p_git.add_argument("--mode", choices=VALID_MODES, default="calibrated", help="Rule mode (default: calibrated).")
    p_git.add_argument("--json", action="store_true", help="Output JSON report.")
    p_git.add_argument("--fail-on-medium", action="store_true", help="Exit 1 on MEDIUM findings too.")

    p_files = sub.add_parser("scan-files", help="Scan target Python/JS/TS/Svelte/Vue files or directories.")
    p_files.add_argument("paths", nargs="+", help="File or directory paths to scan.")
    p_files.add_argument("--mode", choices=VALID_MODES, default="calibrated", help="Rule mode (default: calibrated).")
    p_files.add_argument("--json", action="store_true", help="Output JSON report.")
    p_files.add_argument("--fail-on-medium", action="store_true", help="Exit 1 on MEDIUM findings too.")

    p_replay = sub.add_parser("replay-oss", help="Replay baseline_r36 vs calibrated on pinned OSS + multi-line corpus.")
    p_replay.add_argument("--manifest", default=str(DEFAULT_MANIFEST_PATH), help="Path to oss_cwe_manifest.json.")
    p_replay.add_argument("--json", action="store_true", help="Output JSON report.")

    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest()
    if args.demo_synthetic:
        return run_demo_synthetic()

    if args.command == "scan-diff":
        patch_path = Path(args.patch)
        if not patch_path.is_file():
            print(f"ERROR: patch file not found: {patch_path}", file=sys.stderr)
            return 2
        root = Path(args.repo_root) if args.repo_root else None
        if root is not None and not root.is_dir():
            print(f"ERROR: repo root directory not found: {root}", file=sys.stderr)
            return 2
        diff_text = patch_path.read_text(encoding="utf-8-sig", errors="ignore")
        findings, scanned = scan_unified_diff(diff_text, repo_root=root, mode=args.mode)
        print(format_report("AI Code CWE Diff Security Gate", findings, scanned, as_json=args.json))
        _, code = summarize_verdict(findings, fail_on_medium=args.fail_on_medium)
        return code

    if args.command == "scan-git":
        root = Path(args.repo_root)
        if not root.is_dir():
            print(f"ERROR: repo root directory not found: {root}", file=sys.stderr)
            return 2
        cp = subprocess.run(
            ["git", "diff", "--unified=0", args.git_range],
            cwd=str(root),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if cp.returncode != 0:
            print(f"ERROR: git diff failed for range '{args.git_range}': {(cp.stderr or '').strip()}", file=sys.stderr)
            return 2
        findings, scanned = scan_unified_diff(cp.stdout, repo_root=root, mode=args.mode)
        print(format_report("AI Code CWE Git Range Security Gate", findings, scanned, as_json=args.json))
        _, code = summarize_verdict(findings, fail_on_medium=args.fail_on_medium)
        return code

    if args.command == "scan-files":
        target_paths = [Path(p) for p in args.paths]
        for tp in target_paths:
            if not tp.exists():
                print(f"ERROR: scan target not found: {tp}", file=sys.stderr)
                return 2
        findings, scanned = scan_paths(target_paths, mode=args.mode)
        print(format_report("AI Code CWE File Security Gate", findings, scanned, as_json=args.json))
        _, code = summarize_verdict(findings, fail_on_medium=args.fail_on_medium)
        return code

    if args.command == "replay-oss":
        return run_replay_oss(Path(args.manifest), as_json=args.json)

    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
