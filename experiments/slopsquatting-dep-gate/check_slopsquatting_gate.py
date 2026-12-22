#!/usr/bin/env python3
"""Offline Multi-Ecosystem Slopsquatting & AI Dependency Gate (Python 3 stdlib only).

Detects five deterministic classes of AI coding dependency supply-chain risks
without network access:
  1. UNLOCKED_NEW_DEPENDENCY: Third-party package in manifests or imports absent
     from local lockfiles and explicit allowlist.
  2. CROSS_ECOSYSTEM_CONFUSION: npm package referenced in Python, or PyPI package
     referenced in JS/TS.
  3. TYPOSQUAT_SIMILARITY: Unapproved package within Levenshtein distance <= 2
     of high-value PyPI/npm packages.
  4. KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR: Documented 2025-2026 slopsquatting
     / PhantomRaven / impersonation package indicators.
  5. UNAUTHORIZED_AUTO_INSTALL: Unpinned/online auto-install commands (pip/npm/
     pnpm/yarn/npx -y) embedded in AI-generated code or unified diffs.

NOTE: Online live registry reputation checks (package age cooldown, maintainer
history, download spikes, Sigstore/npm provenance) are intentionally out of scope
for this offline gate and marked as UNVERIFIED in companion docs.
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

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]


# Curated high-frequency packages per ecosystem (lowercase canonical names)
POPULAR_PYPI: set[str] = {
    "requests",
    "urllib3",
    "httpx",
    "aiohttp",
    "numpy",
    "pandas",
    "scipy",
    "scikit-learn",
    "sklearn",
    "pydantic",
    "fastapi",
    "flask",
    "django",
    "sqlalchemy",
    "pytest",
    "beautifulsoup4",
    "bs4",
    "pyyaml",
    "yaml",
    "cryptography",
    "pillow",
    "pil",
    "click",
    "typer",
    "rich",
    "boto3",
    "openai",
    "anthropic",
    "huggingface-hub",
    "transformers",
    "torch",
    "jinja2",
    "celery",
    "redis",
    "psycopg2",
    "mypy",
    "ruff",
}

POPULAR_NPM: set[str] = {
    "lodash",
    "express",
    "axios",
    "chalk",
    "moment",
    "dayjs",
    "react",
    "react-dom",
    "next",
    "vue",
    "svelte",
    "vite",
    "webpack",
    "typescript",
    "eslint",
    "prettier",
    "jest",
    "vitest",
    "zod",
    "dotenv",
    "commander",
    "yargs",
    "uuid",
    "cors",
    "helmet",
    "prisma",
    "tailwindcss",
    "classnames",
    "playwright",
    "eslint-plugin-unused-imports",
    "jscodeshift",
}

# Packages strongly associated with a single ecosystem for cross-ecosystem confusion
NPM_ONLY_SIGNALS: set[str] = {
    "lodash",
    "express",
    "axios",
    "chalk",
    "moment",
    "dayjs",
    "react",
    "react-dom",
    "next",
    "vite",
    "webpack",
    "typescript",
    "eslint",
    "prettier",
    "vitest",
    "zod",
    "eslint-plugin-unused-imports",
    "react-codeshift",
    "jscodeshift",
}

PYPI_ONLY_SIGNALS: set[str] = {
    "requests",
    "urllib3",
    "httpx",
    "aiohttp",
    "numpy",
    "pandas",
    "scipy",
    "scikit-learn",
    "sklearn",
    "pydantic",
    "fastapi",
    "flask",
    "django",
    "sqlalchemy",
    "pytest",
    "beautifulsoup4",
    "bs4",
    "pyyaml",
    "boto3",
    "huggingface-hub",
}

# Documented 2025-2026 slopsquatting / PhantomRaven / impersonation indicators
KNOWN_INDICATORS: dict[str, dict[str, str]] = {
    "unused-imports": {
        "ecosystem": "npm",
        "reason": "Documented PhantomRaven slopsquatting package (hallucinated instead of eslint-plugin-unused-imports)",
    },
    "huggingface-cli": {
        "ecosystem": "pypi",
        "reason": "Documented PyPI slopsquatting PoC (>30K downloads; real CLI ships inside huggingface_hub)",
    },
    "react-codeshift": {
        "ecosystem": "npm",
        "reason": "Documented conflation slopsquatting package propagated across 237 repos via AI agent skills",
    },
    "polymarket-kit": {
        "ecosystem": "any",
        "reason": "Documented malicious impersonation package (OX Security 2026-10)",
    },
}

# Python import name -> PyPI distribution canonical name aliases
PY_IMPORT_ALIASES_BASELINE: dict[str, str] = {
    "yaml": "pyyaml",
    "bs4": "beautifulsoup4",
    "sklearn": "scikit-learn",
    "pil": "pillow",
    "cv2": "opencv-python",
    "dotenv": "python-dotenv",
    "dateutil": "python-dateutil",
    "huggingface_hub": "huggingface-hub",
}

PY_IMPORT_ALIASES: dict[str, str] = {
    **PY_IMPORT_ALIASES_BASELINE,
    "jwt": "pyjwt",
    "attr": "attrs",
    "dns": "dnspython",
    "openssl": "pyopenssl",
    "socks": "pysocks",
    "pkg_resources": "setuptools",
    "google": "protobuf",
    "serial": "pyserial",
    "crypto": "pycryptodome",
    "cryptodome": "pycryptodomex",
    "magic": "python-magic",
    "git": "gitpython",
    "jose": "python-jose",
    "multipart": "python-multipart",
    "docx": "python-docx",
    "pptx": "python-pptx",
    "fitz": "pymupdf",
    "decouple": "python-decouple",
    "telegram": "python-telegram-bot",
    "gitlab": "python-gitlab",
    "github": "pygithub",
    "ldap": "python-ldap",
    "nacl": "pynacl",
    "mysqldb": "mysqlclient",
    "zmq": "pyzmq",
    "usb": "pyusb",
    "wx": "wxpython",
    "gi": "pygobject",
    "win32api": "pywin32",
    "win32com": "pywin32",
    "win32con": "pywin32",
    "win32gui": "pywin32",
    "skimage": "scikit-image",
    "bidi": "python-bidi",
    "slugify": "python-slugify",
    "dotenv_values": "python-dotenv",
    "markupsafe": "markupsafe",
}

VALID_MODES = ("calibrated", "baseline_r21")

# Execution sinks in Python/JS source files where an auto-install command is actually invoked
SOURCE_EXEC_SINK_RE = re.compile(
    r"\b(?:subprocess\.(?:run|Popen|call|check_call|check_output)|os\.(?:system|popen)"
    r"|child_process|execSync|execFile|execFileSync|spawn|spawnSync|Deno\.Command|Bun\.\$)\b"
)

NODE_BUILTINS: set[str] = {
    "assert",
    "async_hooks",
    "buffer",
    "child_process",
    "cluster",
    "console",
    "constants",
    "crypto",
    "dgram",
    "diagnostics_channel",
    "dns",
    "domain",
    "events",
    "fs",
    "http",
    "http2",
    "https",
    "inspector",
    "module",
    "net",
    "os",
    "path",
    "perf_hooks",
    "process",
    "punycode",
    "querystring",
    "readline",
    "repl",
    "stream",
    "string_decoder",
    "sys",
    "timers",
    "tls",
    "trace_events",
    "tty",
    "url",
    "util",
    "v8",
    "vm",
    "wasi",
    "worker_threads",
    "zlib",
    "test",
}

PYTHON_STDLIB: set[str] = set(getattr(sys, "stdlib_module_names", ())) | {
    "abc",
    "argparse",
    "ast",
    "asyncio",
    "base64",
    "collections",
    "contextlib",
    "copy",
    "csv",
    "dataclasses",
    "datetime",
    "decimal",
    "difflib",
    "enum",
    "functools",
    "glob",
    "hashlib",
    "heapq",
    "hmac",
    "http",
    "importlib",
    "inspect",
    "io",
    "itertools",
    "json",
    "logging",
    "math",
    "multiprocessing",
    "os",
    "pathlib",
    "pickle",
    "platform",
    "pprint",
    "queue",
    "random",
    "re",
    "secrets",
    "shutil",
    "signal",
    "socket",
    "sqlite3",
    "ssl",
    "statistics",
    "string",
    "struct",
    "subprocess",
    "sys",
    "tempfile",
    "textwrap",
    "threading",
    "time",
    "tomllib",
    "traceback",
    "typing",
    "unittest",
    "urllib",
    "uuid",
    "warnings",
    "weakref",
    "xml",
    "zipfile",
}

AUTO_INSTALL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("pip install", re.compile(r"\b(?:python3?\s+-m\s+)?pip3?\s+install\b", re.IGNORECASE)),
    ("uv pip install", re.compile(r"\buv\s+(?:pip\s+install|add)\b", re.IGNORECASE)),
    ("npm install", re.compile(r"\bnpm\s+(?:install|i|add)\b", re.IGNORECASE)),
    ("pnpm add/install", re.compile(r"\bpnpm\s+(?:add|install)\b", re.IGNORECASE)),
    ("yarn add", re.compile(r"\byarn\s+add\b", re.IGNORECASE)),
    ("npx -y", re.compile(r"\bnpx\s+(?:-y|--yes)\b", re.IGNORECASE)),
]

SAFE_INSTALL_FLAGS_RE = re.compile(
    r"(?:--offline|--no-index|--frozen-lockfile|--immutable|--lockfile-only|--package-lock-only|--require-hashes|\bnpm\s+ci\b|#\s*allow-auto-install)",
    re.IGNORECASE,
)

PNPM_LOCK_RESERVED_KEYS: set[str] = {
    "lockfileversion",
    "settings",
    "autoinstallpeers",
    "excludelinksfromlockfile",
    "peerssuffixmaxlength",
    "importers",
    "dependencies",
    "devdependencies",
    "optionaldependencies",
    "peerdependencies",
    "peerdependenciesmeta",
    "dependenciesmeta",
    "publishdirectory",
    "packages",
    "snapshots",
    "catalog",
    "catalogs",
    "overrides",
    "patcheddependencies",
    "packageextensions",
    "pnpmfilechecksum",
    "time",
    "env",
    "specifier",
    "version",
    "resolution",
    "integrity",
    "tarball",
    "directory",
    "repo",
    "commit",
    "engines",
    "cpu",
    "os",
    "libc",
    "hasbin",
    "deprecated",
    "bundleddependencies",
    "transitivepeerdependencies",
    "optional",
    "injected",
    "node",
    ".",
}


def _is_github_ci_yaml(rel_posix: str) -> bool:
    low = rel_posix.lower()
    if not low.endswith((".yml", ".yaml")):
        return False
    if low in ("action.yml", "action.yaml"):
        return True
    if low.startswith(".github/workflows/"):
        return True
    if low.startswith(".github/actions/") and Path(low).name in ("action.yml", "action.yaml"):
        return True
    return False


def parse_pnpm_lock_packages(txt: str) -> set[str]:
    """Extract locked npm package names across pnpm-lock.yaml v5, v6, and v9 formats."""
    locked: set[str] = set()
    # 1. Scoped packages across importers (indent 2..8), packages, snapshots, catalog, overrides:
    #    e.g. `  '@changesets/cli@2.27.8':`, `      '@babel/preset-env':`, `  /@babel/core/7.22.0:`
    scoped_re = re.compile(
        r"^\s{2,8}['\"]?/?(@[A-Za-z0-9._-]+/[A-Za-z0-9._-]+)(?:[@/][^'\":\n]*)?['\"]?:\s*$",
        re.MULTILINE,
    )
    for m in scoped_re.finditer(txt):
        locked.add(norm_npm(m.group(1)))

    # 2. Unscoped packages WITH leading slash (pnpm v5/v6 `  /lodash/4.17.21:` or `  '/lodash@4.17.21':`)
    v5_unscoped_re = re.compile(
        r"^\s{2,6}['\"]?/([A-Za-z0-9][A-Za-z0-9._-]*)[@/][^'\":\n]+['\"]?:\s*$",
        re.MULTILINE,
    )
    for m in v5_unscoped_re.finditer(txt):
        cand = m.group(1)
        if cand.lower() not in PNPM_LOCK_RESERVED_KEYS:
            locked.add(norm_npm(cand))

    # 3. Unscoped packages WITHOUT leading slash (pnpm v9 `  rimraf@6.0.1:`, `'is-number@7.0.0':`,
    #    or `      classcat:` under importers/catalog). Notice `/` is disallowed in the key name so
    #    workspace importer paths like `  packages/react:` are never mistaken for unscoped packages.
    v9_unscoped_re = re.compile(
        r"^\s{2,8}['\"]?([A-Za-z0-9][A-Za-z0-9._-]*)(?:@([^'\":\n]+))?['\"]?:\s*$",
        re.MULTILINE,
    )
    for m in v9_unscoped_re.finditer(txt):
        cand = m.group(1)
        suffix = m.group(2) or ""
        if suffix or cand.lower() not in PNPM_LOCK_RESERVED_KEYS:
            locked.add(norm_npm(cand))
        if suffix.startswith("npm:"):
            alias_target = suffix[4:].split("@", 1)[0] if not suffix[4:].startswith("@") else "@" + suffix[5:].split("@", 1)[0]
            if alias_target:
                locked.add(norm_npm(alias_target))
    return locked

SKIP_DIRS: set[str] = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    ".mypy_cache",
    ".pytest_cache",
    ".svelte-kit",
    ".next",
    ".turbo",
    ".cache",
}

JS_CODE_EXTS: tuple[str, ...] = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts")
SFC_EXTS: tuple[str, ...] = (".svelte", ".vue")
SFC_SCRIPT_RE = re.compile(r"<script\b[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)
VIRTUAL_BUNDLER_TOKEN_RE = re.compile(r"^(?:__[A-Z0-9_]+__|virtual:|\\0)")
REGEX_PRECEDING_KEYWORDS: set[str] = {
    "return",
    "throw",
    "case",
    "typeof",
    "void",
    "delete",
    "in",
    "instanceof",
    "yield",
    "await",
    "new",
    "else",
    "of",
}


class PathEscapeError(ValueError):
    """Raised when --scan-dir or --repo traverses an escaping symlink or NTFS junction."""


def _is_dts_filename(rel_or_name: str) -> bool:
    low = rel_or_name.lower()
    return low.endswith((".d.ts", ".d.mts", ".d.cts"))


def _definitely_typed_name(canon_npm_pkg: str) -> str:
    if canon_npm_pkg.startswith("@") and "/" in canon_npm_pkg:
        scope, name = canon_npm_pkg[1:].split("/", 1)
        return f"@types/{scope}__{name}"
    return f"@types/{canon_npm_pkg}"


def _extract_sfc_script_preserving_lines(text: str) -> str:
    """Keep <script> bodies at their exact original 1-based line offsets and blank markup."""
    chars = ["\n" if c == "\n" else " " for c in text]
    for m in SFC_SCRIPT_RE.finditer(text):
        start, end = m.span(1)
        for idx in range(start, end):
            chars[idx] = text[idx]
    return "".join(chars)


def norm_pypi(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip().lower())


def norm_npm(name: str) -> str:
    s = name.strip().lower()
    if s.startswith("@"):
        parts = s.split("/")
        return "/".join(parts[:2]) if len(parts) >= 2 else s
    return s.split("/")[0]


def levenshtein(a: str, b: str, max_dist: int = 2) -> int:
    if abs(len(a) - len(b)) > max_dist:
        return max_dist + 1
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        row_min = i
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            val = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
            curr.append(val)
            if val < row_min:
                row_min = val
        if row_min > max_dist:
            return max_dist + 1
        prev = curr
    return prev[-1]


def parse_requirements_lines(lines: list[str]) -> list[tuple[int, str]]:
    pkgs: list[tuple[int, str]] = []
    for idx, raw in enumerate(lines, 1):
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith(("-", "--", "git+", "http://", "https://")):
            continue
        m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", line)
        if m:
            pkgs.append((idx, norm_pypi(m.group(1))))
    return pkgs


def parse_pyproject_deps(text: str, *, include_optional: bool = True) -> list[str]:
    deps: list[str] = []
    if tomllib is not None:
        try:
            data = tomllib.loads(text.lstrip("\ufeff"))
            proj = data.get("project", {})
            for item in proj.get("dependencies", []) or []:
                m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", str(item).strip())
                if m:
                    deps.append(norm_pypi(m.group(1)))
            if include_optional:
                opt = proj.get("optional-dependencies", {}) or {}
                if isinstance(opt, dict):
                    for group_items in opt.values():
                        for item in group_items or []:
                            m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", str(item).strip())
                            if m:
                                deps.append(norm_pypi(m.group(1)))
            poetry_deps = data.get("tool", {}).get("poetry", {}).get("dependencies", {}) or {}
            if isinstance(poetry_deps, dict):
                for key in poetry_deps:
                    if str(key).lower() != "python":
                        deps.append(norm_pypi(str(key)))
            return deps
        except Exception:
            pass
    # Fallback regex extraction for partial diff snippets or older Python
    for m in re.finditer(r'"([A-Za-z0-9][A-Za-z0-9._-]*)(?:[><=!~;\[][^"]*)?"', text):
        deps.append(norm_pypi(m.group(1)))
    return deps


def parse_pyproject_optional_deps(text: str) -> list[str]:
    deps: list[str] = []
    if tomllib is not None:
        try:
            data = tomllib.loads(text.lstrip("\ufeff"))
            opt = (data.get("project") or {}).get("optional-dependencies", {}) or {}
            if isinstance(opt, dict):
                for group_items in opt.values():
                    for item in group_items or []:
                        m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", str(item).strip())
                        if m:
                            deps.append(norm_pypi(m.group(1)))
        except Exception:
            pass
    return deps


def _is_zero_runtime_dep_pep621_repo(repo_dir: Path, locked_pypi: set[str]) -> bool:
    if locked_pypi or (repo_dir / "requirements.txt").is_file():
        return False
    py_p = repo_dir / "pyproject.toml"
    if not py_p.is_file() or tomllib is None:
        return False
    try:
        data = tomllib.loads(py_p.read_text(encoding="utf-8-sig"))
    except Exception:
        return False
    proj = data.get("project")
    if not isinstance(proj, dict):
        return False
    if proj.get("dependencies"):
        return False
    poetry_deps = ((data.get("tool") or {}).get("poetry") or {}).get("dependencies") or {}
    if isinstance(poetry_deps, dict) and any(str(k).lower() != "python" for k in poetry_deps):
        return False
    return True


def parse_package_json_deps(text: str) -> list[str]:
    try:
        data = json.loads(text)
    except Exception:
        return []
    out: list[str] = []
    for section in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        block = data.get(section)
        if isinstance(block, dict):
            for key in block:
                out.append(norm_npm(str(key)))
    return out


def _is_type_checking_test(test: ast.AST) -> bool:
    if isinstance(test, ast.Name) and test.id == "TYPE_CHECKING":
        return True
    if isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING":
        return True
    return False


def _catches_import_error(handlers: list[ast.ExceptHandler]) -> bool:
    for h in handlers:
        if h.type is None:
            return True
        if isinstance(h.type, ast.Name) and h.type.id in ("ImportError", "ModuleNotFoundError", "Exception"):
            return True
        if isinstance(h.type, ast.Tuple):
            for elt in h.type.elts:
                if isinstance(elt, ast.Name) and elt.id in ("ImportError", "ModuleNotFoundError", "Exception"):
                    return True
    return False


def _is_version_guard_test(test: ast.AST) -> bool:
    src = ast.unparse(test) if hasattr(ast, "unparse") else ""
    return "version_info" in src or bool(re.search(r"\bPY[23]\b", src))


def parse_python_imports_detailed(
    text: str,
    mode: str = "calibrated",
    *,
    lazy_func_is_optional: bool = False,
) -> list[tuple[int, str, bool, bool]]:
    """Return list of (lineno, top_module, is_type_checking, is_optional_try_import)."""
    found: list[tuple[int, str, bool, bool]] = []
    cleaned = text.lstrip("\ufeff")
    try:
        tree = ast.parse(cleaned)
        if mode == "baseline_r21":
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".", 1)[0]
                        found.append((getattr(node, "lineno", 1), top, False, False))
                elif isinstance(node, ast.ImportFrom):
                    if node.level == 0 and node.module:
                        top = node.module.split(".", 1)[0]
                        found.append((getattr(node, "lineno", 1), top, False, False))
            return found

        def visit(node: ast.AST, in_tc: bool, in_opt: bool, in_func: bool) -> None:
            eff_opt = in_opt or (lazy_func_is_optional and in_func)
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".", 1)[0]
                    found.append((getattr(node, "lineno", 1), top, in_tc, eff_opt))
                return
            if isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    top = node.module.split(".", 1)[0]
                    found.append((getattr(node, "lineno", 1), top, in_tc, eff_opt))
                return
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for child in ast.iter_child_nodes(node):
                    visit(child, in_tc, in_opt, True)
                return
            if isinstance(node, ast.If):
                branch_tc = in_tc or _is_type_checking_test(node.test)
                ver_guard = _is_version_guard_test(node.test)
                for stmt in node.body:
                    visit(stmt, branch_tc, in_opt or ver_guard, in_func)
                for stmt in node.orelse:
                    visit(stmt, in_tc, in_opt or ver_guard, in_func)
                return
            if isinstance(node, ast.Try):
                body_opt = in_opt or _catches_import_error(node.handlers)
                for stmt in node.body:
                    visit(stmt, in_tc, body_opt, in_func)
                for h in node.handlers:
                    for stmt in h.body:
                        visit(stmt, in_tc, body_opt, in_func)
                for stmt in node.orelse:
                    visit(stmt, in_tc, in_opt, in_func)
                for stmt in node.finalbody:
                    visit(stmt, in_tc, in_opt, in_func)
                return
            for child in ast.iter_child_nodes(node):
                visit(child, in_tc, in_opt, in_func)

        visit(tree, False, False, False)
        # File-level optional extra propagation: if a module is already guarded by
        # try/except ImportError in the same file (e.g. `if has_simplejson: from simplejson ...`
        # or post-guard `from cryptography...`), treat subsequent imports of that same optional
        # module in the same file as optional too.
        file_opt_mods = {mod for _, mod, _, is_opt in found if is_opt}
        if file_opt_mods:
            found = [
                (ln, mod, is_tc, is_opt or (mod in file_opt_mods))
                for ln, mod, is_tc, is_opt in found
            ]
        return found
    except SyntaxError:
        pass
    for idx, line in enumerate(text.splitlines(), 1):
        m1 = re.match(r"^\s*import\s+([A-Za-z_][A-Za-z0-9_]*)", line)
        if m1:
            found.append((idx, m1.group(1), False, False))
            continue
        m2 = re.match(r"^\s*from\s+([A-Za-z_][A-Za-z0-9_]*)\s+import\b", line)
        if m2:
            found.append((idx, m2.group(1), False, False))
    return found


def parse_python_imports(text: str) -> list[tuple[int, str]]:
    return [(ln, mod) for ln, mod, _, _ in parse_python_imports_detailed(text, mode="baseline_r21")]


def _strip_js_comments_preserve_lines(text: str) -> str:
    """Strip /* ... */ and // ... comments outside quotes while preserving newline positions."""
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
        if ch == "/" and nxt == "/":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _tokenize_js_code_and_strings(text: str) -> list[tuple[str, str, int]]:
    """Lex JS/TS into (kind, value, line) skipping comments & template text while descending into ${...}."""
    tokens: list[tuple[str, str, int]] = []
    s = text.lstrip("\ufeff")
    i = 0
    n = len(s)
    line = 1
    tpl_brace_stack: list[int] = []
    in_template_text = False

    while i < n:
        if in_template_text:
            ch = s[i]
            nxt = s[i + 1] if i + 1 < n else ""
            if ch == "\n":
                line += 1
                i += 1
                continue
            if ch == "\\" and i + 1 < n:
                if nxt == "\n":
                    line += 1
                i += 2
                continue
            if ch == "`":
                in_template_text = False
                i += 1
                continue
            if ch == "$" and nxt == "{":
                tpl_brace_stack.append(1)
                in_template_text = False
                tokens.append(("PUNCT", "${", line))
                i += 2
                continue
            i += 1
            continue

        ch = s[i]
        nxt = s[i + 1] if i + 1 < n else ""
        if ch == "\n":
            line += 1
            i += 1
            continue
        if ch.isspace():
            i += 1
            continue
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and s[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i < n:
                if s[i] == "\n":
                    line += 1
                if s[i] == "*" and i + 1 < n and s[i + 1] == "/":
                    i += 2
                    break
                i += 1
            continue
        if ch == "/" and nxt not in ("/", "*"):
            prev_tok = tokens[-1] if tokens else ("", "", 0)
            can_start_regex = (
                not prev_tok[0]
                or (prev_tok[0] == "PUNCT" and prev_tok[1] not in (")", "]", "}"))
                or (prev_tok[0] == "IDENT" and prev_tok[1] in REGEX_PRECEDING_KEYWORDS)
            )
            if can_start_regex:
                j = i + 1
                in_char_class = False
                closed_regex = False
                while j < n and s[j] != "\n":
                    rc = s[j]
                    if rc == "\\" and j + 1 < n and s[j + 1] != "\n":
                        j += 2
                        continue
                    if rc == "[":
                        in_char_class = True
                    elif rc == "]" and in_char_class:
                        in_char_class = False
                    elif rc == "/" and not in_char_class:
                        j += 1
                        while j < n and s[j].isalpha():
                            j += 1
                        closed_regex = True
                        break
                    j += 1
                if closed_regex:
                    tokens.append(("REGEX", "", line))
                    i = j
                    continue
        if ch in ("'", '"'):
            quote = ch
            start_ln = line
            i += 1
            buf: list[str] = []
            while i < n:
                c = s[i]
                if c == "\n":
                    line += 1
                if c == "\\" and i + 1 < n:
                    if s[i + 1] == "\n":
                        line += 1
                    buf.append(s[i + 1])
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                buf.append(c)
                i += 1
            tokens.append(("STR", "".join(buf), start_ln))
            continue
        if ch == "`":
            in_template_text = True
            i += 1
            continue
        if ch == "{" and tpl_brace_stack:
            tpl_brace_stack[-1] += 1
            tokens.append(("PUNCT", "{", line))
            i += 1
            continue
        if ch == "}" and tpl_brace_stack:
            tpl_brace_stack[-1] -= 1
            tokens.append(("PUNCT", "}", line))
            i += 1
            if tpl_brace_stack[-1] == 0:
                tpl_brace_stack.pop()
                in_template_text = True
            continue
        if ch.isalpha() or ch in ("_", "$"):
            start = i
            while i < n and (s[i].isalnum() or s[i] in ("_", "$")):
                i += 1
            tokens.append(("IDENT", s[start:i], line))
            continue
        tokens.append(("PUNCT", ch, line))
        i += 1
    return tokens


def parse_js_imports_detailed(
    text: str,
    mode: str = "calibrated",
    *,
    is_dts: bool = False,
) -> list[tuple[int, str, bool]]:
    found: list[tuple[int, str, bool]] = []
    if mode != "calibrated":
        patterns = [
            re.compile(r"""\bimport\s+(?:[^'"]+?\s+from\s+)?['"]([^'"]+)['"]"""),
            re.compile(r"""\bexport\s+[^'"]+?\s+from\s+['"]([^'"]+)['"]"""),
            re.compile(r"""\brequire\(\s*['"]([^'"]+)['"]\s*\)"""),
            re.compile(r"""\bimport\(\s*['"]([^'"]+)['"]\s*\)"""),
        ]
        for idx, line in enumerate(text.splitlines(), 1):
            for pat in patterns:
                for m in pat.finditer(line):
                    spec = m.group(1).strip()
                    if not spec or spec.startswith((".", "/", "#", "http:", "https:", "node:")):
                        continue
                    pkg = norm_npm(spec)
                    if pkg not in NODE_BUILTINS:
                        found.append((idx, pkg, False))
        return found

    def _add_spec(raw_spec: str, ln: int, type_only: bool = False) -> None:
        spec = raw_spec.strip()
        if not spec or spec.startswith((".", "/", "#", "http:", "https:", "node:", "$", "~/", "@/")):
            return
        if VIRTUAL_BUNDLER_TOKEN_RE.match(spec):
            return
        pkg = norm_npm(spec)
        if pkg not in NODE_BUILTINS:
            found.append((ln, pkg, bool(is_dts or type_only)))

    def _are_brace_specifiers_all_type(sub_toks: list[tuple[str, str, int]]) -> bool:
        items: list[list[tuple[str, str, int]]] = []
        cur: list[tuple[str, str, int]] = []
        for tk in sub_toks:
            if tk[1] == ",":
                if cur:
                    items.append(cur)
                    cur = []
            else:
                cur.append(tk)
        if cur:
            items.append(cur)
        return bool(items) and all(seg[0][0] == "IDENT" and seg[0][1] == "type" and len(seg) >= 2 for seg in items)

    toks = _tokenize_js_code_and_strings(text)
    m_len = len(toks)
    idx = 0
    while idx < m_len:
        kind, val, ln = toks[idx]
        prev_tok = toks[idx - 1] if idx > 0 else ("", "", 0)
        if kind == "IDENT" and val == "require" and prev_tok[1] != ".":
            if idx + 2 < m_len and toks[idx + 1][1] == "(" and toks[idx + 2][0] == "STR":
                _add_spec(toks[idx + 2][1], toks[idx + 2][2], False)
                idx += 3
                continue
        if kind == "IDENT" and val in ("import", "export") and prev_tok[1] != ".":
            if val == "import" and idx + 1 < m_len and toks[idx + 1][0] == "STR":
                _add_spec(toks[idx + 1][1], toks[idx + 1][2], False)
                idx += 2
                continue
            if val == "import" and idx + 2 < m_len and toks[idx + 1][1] == "(" and toks[idx + 2][0] == "STR":
                _add_spec(toks[idx + 2][1], toks[idx + 2][2], False)
                idx += 3
                continue
            stmt_type_only = (
                idx + 2 < m_len
                and toks[idx + 1][0] == "IDENT"
                and toks[idx + 1][1] == "type"
                and not (toks[idx + 2][0] == "IDENT" and toks[idx + 2][1] == "from")
            )
            j = idx + 1
            brace_depth = 0
            brace_start = -1
            brace_end = -1
            has_outside_binding = False
            while j < m_len:
                tk, tv, _ = toks[j]
                if tv == "{":
                    if brace_depth == 0:
                        brace_start = j + 1
                    brace_depth += 1
                elif tv == "}":
                    brace_depth = max(0, brace_depth - 1)
                    if brace_depth == 0 and brace_end < 0:
                        brace_end = j
                elif brace_depth == 0 and tk == "IDENT" and tv == "from":
                    if j + 1 < m_len and toks[j + 1][0] == "STR":
                        inline_all_type = (
                            not stmt_type_only
                            and not has_outside_binding
                            and brace_start >= 0
                            and brace_end >= brace_start
                            and _are_brace_specifiers_all_type(toks[brace_start:brace_end])
                        )
                        _add_spec(toks[j + 1][1], toks[j + 1][2], stmt_type_only or inline_all_type)
                        idx = j + 2
                        break
                elif brace_depth == 0 and (tv == ";" or (tk == "IDENT" and tv in ("import", "export", "const", "let", "var", "function", "class"))):
                    break
                elif brace_depth == 0 and not (j == idx + 1 and stmt_type_only) and tv != ",":
                    has_outside_binding = True
                j += 1
        idx += 1
    return found


def parse_js_imports(text: str, mode: str = "calibrated") -> list[tuple[int, str]]:
    return [(ln, pkg) for ln, pkg, _ in parse_js_imports_detailed(text, mode=mode)]


def load_lockfiles(repo_dir: Path) -> tuple[set[str], set[str], list[str]]:
    locked_pypi: set[str] = set()
    locked_npm: set[str] = set()
    sources: list[str] = []

    # Python lockfiles
    for name in ("requirements.lock", "requirements-lock.txt"):
        p = repo_dir / name
        if p.is_file():
            sources.append(name)
            for _, pkg in parse_requirements_lines(p.read_text(encoding="utf-8", errors="replace").splitlines()):
                locked_pypi.add(pkg)

    for name in ("poetry.lock", "uv.lock"):
        p = repo_dir / name
        if p.is_file():
            sources.append(name)
            txt = p.read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r'^\s*name\s*=\s*"([^"]+)"', txt, re.MULTILINE):
                locked_pypi.add(norm_pypi(m.group(1)))

    # npm / pnpm / yarn lockfiles
    pkg_lock = repo_dir / "package-lock.json"
    if pkg_lock.is_file():
        sources.append("package-lock.json")
        try:
            data = json.loads(pkg_lock.read_text(encoding="utf-8", errors="replace"))
            for key in (data.get("dependencies") or {}).keys():
                locked_npm.add(norm_npm(key))
            for key in (data.get("packages") or {}).keys():
                if "node_modules/" in key:
                    pkg_part = key.rsplit("node_modules/", 1)[-1]
                    if pkg_part:
                        locked_npm.add(norm_npm(pkg_part))
        except Exception:
            pass

    pnpm_lock = repo_dir / "pnpm-lock.yaml"
    if pnpm_lock.is_file():
        sources.append("pnpm-lock.yaml")
        txt = pnpm_lock.read_text(encoding="utf-8", errors="replace")
        locked_npm.update(parse_pnpm_lock_packages(txt))

    yarn_lock = repo_dir / "yarn.lock"
    if yarn_lock.is_file():
        sources.append("yarn.lock")
        txt = yarn_lock.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'^"?(@?[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)?)@[^:\n]+:', txt, re.MULTILINE):
            locked_npm.add(norm_npm(m.group(1)))

    return locked_pypi, locked_npm, sources


def load_allowlist(path: Path | None, repo_dir: Path | None) -> tuple[set[str], set[str]]:
    allow_pypi: set[str] = set()
    allow_npm: set[str] = set()
    candidate = path
    if candidate is None and repo_dir is not None:
        default_p = repo_dir / "allowlist.json"
        if default_p.is_file():
            candidate = default_p
    if candidate is None or not candidate.is_file():
        return allow_pypi, allow_npm
    data = json.loads(candidate.read_text(encoding="utf-8", errors="replace"))
    for p in data.get("pypi", []) or []:
        allow_pypi.add(norm_pypi(str(p)))
    for p in data.get("npm", []) or []:
        allow_npm.add(norm_npm(str(p)))
    return allow_pypi, allow_npm


def collect_local_python_modules(repo_dir: Path) -> set[str]:
    mods: set[str] = set()
    for root, dirs, files in os.walk(repo_dir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        rp = Path(root)
        for d in dirs:
            if (rp / d / "__init__.py").is_file() or any((rp / d).glob("*.py")):
                mods.add(d)
        for f in files:
            if f.endswith(".py") and f != "__init__.py":
                mods.add(f[:-3])
    return mods


def collect_local_npm_packages(repo_dir: Path) -> set[str]:
    names: set[str] = set()
    for root, dirs, files in os.walk(repo_dir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        if "package.json" in files:
            try:
                data = json.loads((Path(root) / "package.json").read_text(encoding="utf-8", errors="replace"))
                name = data.get("name")
                if isinstance(name, str) and name.strip():
                    names.add(norm_npm(name.strip()))
            except Exception:
                pass
    return names


def check_package_rules(
    *,
    pkg: str,
    ecosystem: str,
    location: str,
    locked_pypi: set[str],
    locked_npm: set[str],
    allow_pypi: set[str],
    allow_npm: set[str],
    findings: list[dict[str, Any]],
    mode: str = "calibrated",
    optional_import: bool = False,
    type_only_import: bool = False,
) -> None:
    canon = norm_pypi(pkg) if ecosystem == "pypi" else norm_npm(pkg)
    locked = locked_pypi if ecosystem == "pypi" else locked_npm
    allowed = allow_pypi if ecosystem == "pypi" else allow_npm

    # 1. Known slopsquatting / malicious indicator (always CRITICAL unless explicitly allowlisted)
    if canon in KNOWN_INDICATORS and canon not in allowed:
        info = KNOWN_INDICATORS[canon]
        if info["ecosystem"] in (ecosystem, "any"):
            findings.append(
                {
                    "rule": "KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR",
                    "severity": "CRITICAL",
                    "ecosystem": ecosystem,
                    "package": canon,
                    "location": location,
                    "detail": info["reason"],
                }
            )
            return

    # 2. Cross-ecosystem confusion
    if ecosystem == "pypi" and canon in NPM_ONLY_SIGNALS and canon not in locked and canon not in allowed:
        findings.append(
            {
                "rule": "CROSS_ECOSYSTEM_CONFUSION",
                "severity": "HIGH",
                "ecosystem": ecosystem,
                "package": canon,
                "location": location,
                "detail": f"npm package '{canon}' referenced in Python context",
            }
        )
        return
    if ecosystem == "npm" and canon in PYPI_ONLY_SIGNALS and canon not in locked and canon not in allowed:
        findings.append(
            {
                "rule": "CROSS_ECOSYSTEM_CONFUSION",
                "severity": "HIGH",
                "ecosystem": ecosystem,
                "package": canon,
                "location": location,
                "detail": f"PyPI package '{canon}' referenced in JavaScript/TypeScript context",
            }
        )
        return

    # If pinned in lockfile or explicitly allowlisted, accept
    if canon in locked or canon in allowed:
        return
    if mode == "calibrated" and ecosystem == "npm" and type_only_import:
        dt_canon = _definitely_typed_name(canon)
        if dt_canon in locked or dt_canon in allowed:
            return

    # Calibrated mode: optional try/except ImportError or TYPE_CHECKING imports skip unlocked/typosquat noise
    # (while still enforcing rules 1 & 2 above for known indicators and cross-ecosystem confusion).
    if mode == "calibrated" and optional_import:
        return

    # 3. Typosquat similarity against popular packages
    popular = POPULAR_PYPI if ecosystem == "pypi" else POPULAR_NPM
    if mode == "calibrated":
        if len(canon) <= 4:
            allowed_dist = 0
        elif len(canon) == 5:
            allowed_dist = 1
        else:
            allowed_dist = 2
    else:
        allowed_dist = 2 if len(canon) >= 4 else 0

    if canon not in popular and allowed_dist > 0:
        best_target = None
        best_dist = allowed_dist + 1
        for target in popular:
            if len(target) < 4:
                continue
            d = levenshtein(canon, target, max_dist=allowed_dist)
            if 0 < d < best_dist:
                best_dist = d
                best_target = target
        if best_target is not None:
            findings.append(
                {
                    "rule": "TYPOSQUAT_SIMILARITY",
                    "severity": "HIGH",
                    "ecosystem": ecosystem,
                    "package": canon,
                    "location": location,
                    "detail": f"Unapproved package '{canon}' is edit-distance {best_dist} from popular {ecosystem} package '{best_target}'",
                }
            )
            return

    # 4. Unlocked / unapproved new dependency
    findings.append(
        {
            "rule": "UNLOCKED_NEW_DEPENDENCY",
            "severity": "HIGH",
            "ecosystem": ecosystem,
            "package": canon,
            "location": location,
            "detail": f"Package '{canon}' is absent from local lockfiles and allowlist",
        }
    )


def scan_auto_install_lines(
    lines: list[tuple[int, str]],
    rel_path: str,
    findings: list[dict[str, Any]],
    mode: str = "calibrated",
    source_kind: str = "shell",
) -> None:
    for lineno, line in lines:
        stripped = line.lstrip()
        if mode == "calibrated":
            if source_kind == "shell" and stripped.startswith("#"):
                continue
            if source_kind == "python" and stripped.startswith("#"):
                continue
            if source_kind == "js" and (stripped.startswith("//") or stripped.startswith("*")):
                continue
        if SAFE_INSTALL_FLAGS_RE.search(line):
            continue
        for label, pat in AUTO_INSTALL_PATTERNS:
            if pat.search(line):
                # Always flag known malicious indicators even inside strings/comments if paired with install command
                for ind_name, ind_info in KNOWN_INDICATORS.items():
                    if re.search(rf"(?<![A-Za-z0-9_-]){re.escape(ind_name)}(?![A-Za-z0-9_-])", line):
                        findings.append(
                            {
                                "rule": "KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR",
                                "severity": "CRITICAL",
                                "ecosystem": ind_info["ecosystem"],
                                "package": ind_name,
                                "location": f"{rel_path}:{lineno}",
                                "detail": ind_info["reason"],
                            }
                        )
                # In calibrated mode, Python/JS source files only flag UNAUTHORIZED_AUTO_INSTALL when an
                # actual process execution sink appears on the line (avoiding helpful ImportError strings).
                if mode == "calibrated" and source_kind in ("python", "js") and not SOURCE_EXEC_SINK_RE.search(line):
                    break
                findings.append(
                    {
                        "rule": "UNAUTHORIZED_AUTO_INSTALL",
                        "severity": "HIGH",
                        "ecosystem": "shell",
                        "package": label,
                        "location": f"{rel_path}:{lineno}",
                        "detail": f"Unpinned/online auto-install command '{label}' detected without offline/lockfile pinning",
                    }
                )
                break


def _is_link_or_junction(p: Path) -> bool:
    try:
        is_junc = getattr(os.path, "isjunction", None)
        return p.is_symlink() or (is_junc is not None and bool(is_junc(str(p))))
    except OSError:
        return False


def _has_link_between(root_resolved: Path, target: Path) -> bool:
    if _is_link_or_junction(target):
        return True
    try:
        rel_parts = target.relative_to(root_resolved).parts
    except ValueError:
        return False
    cur = root_resolved
    for part in rel_parts:
        cur = cur / part
        if _is_link_or_junction(cur):
            return True
    return False


def _resolves_inside(p: Path, root_resolved: Path) -> bool:
    try:
        return p.resolve().is_relative_to(root_resolved)
    except OSError:
        return False


def scan_directory(
    repo_dir: Path,
    allowlist_path: Path | None = None,
    mode: str = "calibrated",
    *,
    context_repo_dir: Path | None = None,
) -> dict[str, Any]:
    if mode not in VALID_MODES:
        raise ValueError(f"Unsupported mode: {mode!r} (expected one of {VALID_MODES})")
    if _is_link_or_junction(repo_dir):
        raise PathEscapeError(f"Target scan directory is a symlink or NTFS junction: {repo_dir}")
    repo_resolved = repo_dir.resolve()
    ctx_dir = repo_dir
    boundary_resolved = repo_resolved
    if context_repo_dir is not None:
        if _is_link_or_junction(context_repo_dir):
            raise PathEscapeError(f"Repository root is a symlink or NTFS junction: {context_repo_dir}")
        boundary_resolved = context_repo_dir.resolve()
        if not repo_resolved.is_relative_to(boundary_resolved) or _has_link_between(boundary_resolved, repo_dir):
            raise PathEscapeError(f"Scan directory '{repo_dir}' escapes --repo root '{context_repo_dir}'")
        ctx_dir = context_repo_dir

    locked_pypi, locked_npm, lock_sources = load_lockfiles(ctx_dir)
    if ctx_dir.resolve() != repo_resolved:
        sub_pypi, sub_npm, sub_sources = load_lockfiles(repo_dir)
        locked_pypi |= sub_pypi
        locked_npm |= sub_npm
        for s in sub_sources:
            if s not in lock_sources:
                lock_sources.append(s)
    allow_pypi, allow_npm = load_allowlist(allowlist_path, ctx_dir)
    local_py_mods = collect_local_python_modules(ctx_dir)
    local_npm_pkgs = collect_local_npm_packages(ctx_dir) if mode == "calibrated" else set()
    zero_dep_pep621 = (mode == "calibrated") and _is_zero_runtime_dep_pep621_repo(ctx_dir, locked_pypi)
    aliases = PY_IMPORT_ALIASES if mode == "calibrated" else PY_IMPORT_ALIASES_BASELINE
    stdlib = PYTHON_STDLIB | ({"compression"} if mode == "calibrated" else set())
    findings: list[dict[str, Any]] = []
    scanned_files = 0
    path_escape_hit = False

    for root, dirs, files in os.walk(repo_dir, followlinks=False):
        kept_dirs: list[str] = []
        for d in sorted(dirs):
            if d in SKIP_DIRS:
                continue
            dp = Path(root) / d
            rel_d = dp.relative_to(repo_dir).as_posix()
            if _is_link_or_junction(dp) and not _resolves_inside(dp, boundary_resolved):
                path_escape_hit = True
                findings.append(
                    {
                        "rule": "SYMLINK_OR_JUNCTION_ESCAPE",
                        "severity": "HIGH",
                        "ecosystem": "fs",
                        "package": rel_d,
                        "location": rel_d,
                        "detail": f"Directory symlink/junction '{rel_d}' escapes repository root",
                    }
                )
                continue
            kept_dirs.append(d)
        dirs[:] = kept_dirs
        for fname in sorted(files):
            fpath = Path(root) / fname
            rel = fpath.relative_to(repo_dir).as_posix()
            rel_from_ctx = fpath.resolve().relative_to(boundary_resolved).as_posix() if _resolves_inside(fpath, boundary_resolved) else rel
            if _is_link_or_junction(fpath) and not _resolves_inside(fpath, boundary_resolved):
                path_escape_hit = True
                findings.append(
                    {
                        "rule": "SYMLINK_OR_JUNCTION_ESCAPE",
                        "severity": "HIGH",
                        "ecosystem": "fs",
                        "package": rel,
                        "location": rel,
                        "detail": f"File symlink '{rel}' escapes repository root",
                    }
                )
                continue

            if fname == "requirements.txt" or (fname.startswith("requirements") and fname.endswith(".txt") and "lock" not in fname):
                scanned_files += 1
                lines = fpath.read_text(encoding="utf-8-sig", errors="replace").splitlines()
                is_docs_extra_req = zero_dep_pep621 and rel.startswith(("docs/", "doc/"))
                for lineno, pkg in parse_requirements_lines(lines):
                    check_package_rules(
                        pkg=pkg,
                        ecosystem="pypi",
                        location=f"{rel}:{lineno}",
                        locked_pypi=locked_pypi,
                        locked_npm=locked_npm,
                        allow_pypi=allow_pypi,
                        allow_npm=allow_npm,
                        findings=findings,
                        mode=mode,
                        optional_import=is_docs_extra_req,
                    )
            elif fname == "pyproject.toml":
                scanned_files += 1
                txt = fpath.read_text(encoding="utf-8-sig", errors="replace")
                for pkg in parse_pyproject_deps(txt, include_optional=not zero_dep_pep621):
                    check_package_rules(
                        pkg=pkg,
                        ecosystem="pypi",
                        location=rel,
                        locked_pypi=locked_pypi,
                        locked_npm=locked_npm,
                        allow_pypi=allow_pypi,
                        allow_npm=allow_npm,
                        findings=findings,
                        mode=mode,
                    )
                if zero_dep_pep621:
                    for pkg in parse_pyproject_optional_deps(txt):
                        check_package_rules(
                            pkg=pkg,
                            ecosystem="pypi",
                            location=rel,
                            locked_pypi=locked_pypi,
                            locked_npm=locked_npm,
                            allow_pypi=allow_pypi,
                            allow_npm=allow_npm,
                            findings=findings,
                            mode=mode,
                            optional_import=True,
                        )
            elif fname == "package.json":
                scanned_files += 1
                txt = fpath.read_text(encoding="utf-8-sig", errors="replace")
                for pkg in parse_package_json_deps(txt):
                    check_package_rules(
                        pkg=pkg,
                        ecosystem="npm",
                        location=rel,
                        locked_pypi=locked_pypi,
                        locked_npm=locked_npm,
                        allow_pypi=allow_pypi,
                        allow_npm=allow_npm,
                        findings=findings,
                        mode=mode,
                    )
                # Also check scripts in package.json for unauthorized auto-install
                try:
                    scripts = (json.loads(txt).get("scripts") or {})
                    if isinstance(scripts, dict):
                        script_lines = [(idx, f"{k}: {v}") for idx, (k, v) in enumerate(scripts.items(), 1)]
                        scan_auto_install_lines(script_lines, rel, findings, mode=mode, source_kind="package_scripts")
                except Exception:
                    pass
            elif fname.endswith(".py"):
                scanned_files += 1
                txt = fpath.read_text(encoding="utf-8-sig", errors="replace")
                for lineno, mod, is_tc, is_opt in parse_python_imports_detailed(
                    txt, mode=mode, lazy_func_is_optional=zero_dep_pep621
                ):
                    if mod in stdlib or mod in local_py_mods:
                        continue
                    mapped = aliases.get(mod.lower(), norm_pypi(mod))
                    check_package_rules(
                        pkg=mapped,
                        ecosystem="pypi",
                        location=f"{rel}:{lineno}",
                        locked_pypi=locked_pypi,
                        locked_npm=locked_npm,
                        allow_pypi=allow_pypi,
                        allow_npm=allow_npm,
                        findings=findings,
                        mode=mode,
                        optional_import=(is_tc or is_opt),
                    )
                scan_auto_install_lines(list(enumerate(txt.splitlines(), 1)), rel, findings, mode=mode, source_kind="python")
            elif fname.lower().endswith(JS_CODE_EXTS + SFC_EXTS):
                scanned_files += 1
                raw_txt = fpath.read_text(encoding="utf-8-sig", errors="replace")
                is_sfc = fname.lower().endswith(SFC_EXTS)
                js_txt = _extract_sfc_script_preserving_lines(raw_txt) if is_sfc else raw_txt
                is_neg_compiler_fixture = mode == "calibrated" and bool(
                    re.search(r"/(?:compiler-errors|validator|print|parser|preprocess)/samples/", f"/{rel_from_ctx}")
                )
                for lineno, pkg, is_type_only in parse_js_imports_detailed(
                    js_txt, mode=mode, is_dts=_is_dts_filename(fname)
                ):
                    if pkg in local_npm_pkgs:
                        continue
                    if mode == "calibrated" and "/" not in pkg and pkg.endswith(JS_CODE_EXTS) and (fpath.parent / pkg).is_file():
                        continue
                    check_package_rules(
                        pkg=pkg,
                        ecosystem="npm",
                        location=f"{rel}:{lineno}",
                        locked_pypi=locked_pypi,
                        locked_npm=locked_npm,
                        allow_pypi=allow_pypi,
                        allow_npm=allow_npm,
                        findings=findings,
                        mode=mode,
                        optional_import=is_neg_compiler_fixture,
                        type_only_import=is_type_only,
                    )
                scan_auto_install_lines(list(enumerate(js_txt.splitlines(), 1)), rel, findings, mode=mode, source_kind="js")
            elif fname.endswith((".sh", ".ps1", ".yml", ".yaml")):
                scanned_files += 1
                txt = fpath.read_text(encoding="utf-8-sig", errors="replace")
                if mode == "calibrated" and _is_github_ci_yaml(rel):
                    # Maintainer CI runner setup steps in existing workflows & composite actions:
                    # still scan for known slopsquat indicators & unpinned npx -y
                    for lineno, line in enumerate(txt.splitlines(), 1):
                        if line.lstrip().startswith("#"):
                            continue
                        for ind_name, ind_info in KNOWN_INDICATORS.items():
                            if re.search(rf"(?<![A-Za-z0-9_-]){re.escape(ind_name)}(?![A-Za-z0-9_-])", line):
                                findings.append(
                                    {
                                        "rule": "KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR",
                                        "severity": "CRITICAL",
                                        "ecosystem": ind_info["ecosystem"],
                                        "package": ind_name,
                                        "location": f"{rel}:{lineno}",
                                        "detail": ind_info["reason"],
                                    }
                                )
                        if re.search(r"\bnpx\s+(?:-y|--yes)\b", line, re.I) and not SAFE_INSTALL_FLAGS_RE.search(line):
                            findings.append(
                                {
                                    "rule": "UNAUTHORIZED_AUTO_INSTALL",
                                    "severity": "HIGH",
                                    "ecosystem": "shell",
                                    "package": "npx -y",
                                    "location": f"{rel}:{lineno}",
                                    "detail": "Unpinned 'npx -y' detected in CI workflow",
                                }
                            )
                else:
                    scan_auto_install_lines(list(enumerate(txt.splitlines(), 1)), rel, findings, mode=mode, source_kind="shell")

    return {
        "mode": "scan_dir",
        "rule_mode": mode,
        "lockfiles_loaded": lock_sources,
        "scanned_files": scanned_files,
        "finding_count": len(findings),
        "path_escape": path_escape_hit,
        "status": "FAIL" if findings else "PASS",
        "findings": findings,
    }


def scan_unified_diff(
    diff_text: str,
    repo_dir: Path | None = None,
    allowlist_path: Path | None = None,
    mode: str = "calibrated",
) -> dict[str, Any]:
    if mode not in VALID_MODES:
        raise ValueError(f"Unsupported mode: {mode!r} (expected one of {VALID_MODES})")
    locked_pypi: set[str] = set()
    locked_npm: set[str] = set()
    lock_sources: list[str] = []
    local_py_mods: set[str] = set()
    local_npm_pkgs: set[str] = set()
    if repo_dir is not None and repo_dir.is_dir():
        locked_pypi, locked_npm, lock_sources = load_lockfiles(repo_dir)
        local_py_mods = collect_local_python_modules(repo_dir)
        if mode == "calibrated":
            local_npm_pkgs = collect_local_npm_packages(repo_dir)
    allow_pypi, allow_npm = load_allowlist(allowlist_path, repo_dir)
    aliases = PY_IMPORT_ALIASES if mode == "calibrated" else PY_IMPORT_ALIASES_BASELINE
    stdlib = PYTHON_STDLIB | ({"compression"} if mode == "calibrated" else set())

    findings: list[dict[str, Any]] = []
    current_file = ""
    current_line = 0
    file_added_lines: dict[str, list[tuple[int, str]]] = {}

    for raw in diff_text.lstrip("\ufeff").splitlines():
        if raw.startswith("+++ "):
            path_part = raw[4:].strip()
            if path_part.startswith("b/"):
                path_part = path_part[2:]
            current_file = path_part
            file_added_lines.setdefault(current_file, [])
        elif raw.startswith("@@ "):
            m = re.search(r"\+(\d+)", raw)
            current_line = int(m.group(1)) if m else 1
        elif raw.startswith("+") and not raw.startswith("+++"):
            if current_file:
                file_added_lines.setdefault(current_file, []).append((current_line, raw[1:]))
            current_line += 1
        elif not raw.startswith("-"):
            current_line += 1

    for rel, added in file_added_lines.items():
        fname = Path(rel).name
        joined = "\n".join(line for _, line in added)

        if fname == "requirements.txt" or (fname.startswith("requirements") and fname.endswith(".txt") and "lock" not in fname):
            for lineno, line in added:
                for _, pkg in parse_requirements_lines([line]):
                    check_package_rules(
                        pkg=pkg,
                        ecosystem="pypi",
                        location=f"{rel}:{lineno}",
                        locked_pypi=locked_pypi,
                        locked_npm=locked_npm,
                        allow_pypi=allow_pypi,
                        allow_npm=allow_npm,
                        findings=findings,
                        mode=mode,
                    )
        elif fname == "pyproject.toml":
            for pkg in parse_pyproject_deps(joined):
                check_package_rules(
                    pkg=pkg,
                    ecosystem="pypi",
                    location=rel,
                    locked_pypi=locked_pypi,
                    locked_npm=locked_npm,
                    allow_pypi=allow_pypi,
                    allow_npm=allow_npm,
                    findings=findings,
                    mode=mode,
                )
        elif fname == "package.json":
            for lineno, line in added:
                m = re.match(r'^\s*"(@?[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)?)"\s*:\s*"[^"]+"', line)
                if m:
                    key = m.group(1)
                    if key not in ("name", "version", "description", "main", "type", "license", "author"):
                        check_package_rules(
                            pkg=norm_npm(key),
                            ecosystem="npm",
                            location=f"{rel}:{lineno}",
                            locked_pypi=locked_pypi,
                            locked_npm=locked_npm,
                            allow_pypi=allow_pypi,
                            allow_npm=allow_npm,
                            findings=findings,
                            mode=mode,
                        )
            scan_auto_install_lines(added, rel, findings, mode=mode, source_kind="package_scripts")
        elif fname.endswith(".py"):
            py_snippet = "\n".join(line.lstrip() for _, line in added)
            line_nums = [lineno for lineno, _ in added]
            for rel_ln, mod, is_tc, is_opt in parse_python_imports_detailed(py_snippet, mode=mode):
                lineno = line_nums[min(max(0, rel_ln - 1), len(line_nums) - 1)] if line_nums else 1
                if mod in stdlib or mod in local_py_mods:
                    continue
                mapped = aliases.get(mod.lower(), norm_pypi(mod))
                check_package_rules(
                    pkg=mapped,
                    ecosystem="pypi",
                    location=f"{rel}:{lineno}",
                    locked_pypi=locked_pypi,
                    locked_npm=locked_npm,
                    allow_pypi=allow_pypi,
                    allow_npm=allow_npm,
                    findings=findings,
                    mode=mode,
                    optional_import=(is_tc or is_opt),
                )
            scan_auto_install_lines(added, rel, findings, mode=mode, source_kind="python")
        elif fname.lower().endswith(JS_CODE_EXTS + SFC_EXTS):
            is_sfc = fname.lower().endswith(SFC_EXTS)
            cleaned_added = [
                (ln, re.sub(r"</?script\b[^>]*>", " ", line, flags=re.IGNORECASE) if is_sfc else line)
                for ln, line in added
            ]
            js_snippet = "\n".join(line for _, line in cleaned_added)
            line_nums_js = [lineno for lineno, _ in cleaned_added]
            for rel_ln, pkg, is_type_only in parse_js_imports_detailed(
                js_snippet, mode=mode, is_dts=_is_dts_filename(fname)
            ):
                lineno = line_nums_js[min(max(0, rel_ln - 1), len(line_nums_js) - 1)] if line_nums_js else 1
                if pkg in local_npm_pkgs:
                    continue
                check_package_rules(
                    pkg=pkg,
                    ecosystem="npm",
                    location=f"{rel}:{lineno}",
                    locked_pypi=locked_pypi,
                    locked_npm=locked_npm,
                    allow_pypi=allow_pypi,
                    allow_npm=allow_npm,
                    findings=findings,
                    mode=mode,
                    type_only_import=is_type_only,
                )
            scan_auto_install_lines(cleaned_added, rel, findings, mode=mode, source_kind="js")
        else:
            scan_auto_install_lines(added, rel, findings, mode=mode, source_kind="shell")

    return {
        "mode": "scan_diff",
        "rule_mode": mode,
        "lockfiles_loaded": lock_sources,
        "scanned_files": len(file_added_lines),
        "finding_count": len(findings),
        "status": "FAIL" if findings else "PASS",
        "findings": findings,
    }


def _materialize_oss_repo(dest: Path, item: dict[str, Any]) -> None:
    manifest = item["manifest"]
    mp = dest / manifest["path"]
    mp.parent.mkdir(parents=True, exist_ok=True)
    mp.write_text(manifest["content"], encoding="utf-8")
    for src in item.get("sources", []):
        sp = dest / src["path"]
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(src["content"], encoding="utf-8")
    sim_lock = item["simulated_lockfile"]
    deps = sim_lock.get("locked_deps", [])
    lp = dest / sim_lock["path"]
    if item["ecosystem"] == "pypi":
        lines = ["version = 1\n"] + [f'[[package]]\nname = "{d}"\nversion = "1.0.0"\n' for d in deps]
        lp.write_text("\n".join(lines), encoding="utf-8")
    else:
        lock_obj = {"name": item["id"], "lockfileVersion": 3, "packages": {"": {}}}
        for d in deps:
            lock_obj["packages"][f"node_modules/{d}"] = {"version": "1.0.0"}
        lp.write_text(json.dumps(lock_obj, indent=2), encoding="utf-8")


def replay_oss_corpus(manifest_path: Path) -> dict[str, Any]:
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "oss_repos" not in data:
        raise ValueError("Invalid manifest schema: missing 'oss_repos'")

    oss_repos = data.get("oss_repos", [])
    fp_controls = data.get("fp_controls", [])
    negatives = data.get("ai_slopsquatting_negatives", [])

    comparison: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="slopsquat_oss_replay_") as td:
        root = Path(td)
        for m in ("baseline_r21", "calibrated"):
            repo_rows: list[dict[str, Any]] = []
            oss_fp_repos = 0
            oss_total_findings = 0
            rule_breakdown: dict[str, int] = {}
            for item in oss_repos:
                rdir = root / f"{m}_oss_{item['id']}"
                _materialize_oss_repo(rdir, item)
                rep = scan_directory(rdir, mode=m)
                if rep["finding_count"] > 0:
                    oss_fp_repos += 1
                    oss_total_findings += rep["finding_count"]
                for f in rep["findings"]:
                    rule_breakdown[f["rule"]] = rule_breakdown.get(f["rule"], 0) + 1
                repo_rows.append(
                    {
                        "id": item["id"],
                        "repo": item["repo"],
                        "ecosystem": item["ecosystem"],
                        "status": rep["status"],
                        "finding_count": rep["finding_count"],
                        "rules": sorted({f["rule"] for f in rep["findings"]}),
                    }
                )

            fp_ctrl_pass = 0
            fp_ctrl_rows: list[dict[str, Any]] = []
            for ctrl in fp_controls:
                cdir = root / f"{m}_fp_{ctrl['id']}"
                _write_tree(cdir, ctrl["files"])
                rep = scan_directory(cdir, mode=m)
                ok = rep["status"] == ctrl.get("expected_calibrated_status", "PASS")
                if ok:
                    fp_ctrl_pass += 1
                fp_ctrl_rows.append(
                    {
                        "id": ctrl["id"],
                        "category": ctrl["category"],
                        "status": rep["status"],
                        "finding_count": rep["finding_count"],
                        "passed": ok,
                    }
                )

            neg_caught = 0
            neg_rows: list[dict[str, Any]] = []
            for neg in negatives:
                ndir = root / f"{m}_neg_{neg['id']}"
                _write_tree(ndir, neg["files"])
                rep = scan_directory(ndir, mode=m)
                rules = [f["rule"] for f in rep["findings"]]
                caught = neg["expected_rule"] in rules
                if caught:
                    neg_caught += 1
                neg_rows.append(
                    {
                        "id": neg["id"],
                        "category": neg["category"],
                        "expected_rule": neg["expected_rule"],
                        "actual_rules": sorted(set(rules)),
                        "caught": caught,
                    }
                )

            comparison[m] = {
                "oss_repos_total": len(oss_repos),
                "oss_false_positive_repos": oss_fp_repos,
                "oss_repo_fpr_pct": round((oss_fp_repos / len(oss_repos) * 100.0) if oss_repos else 0.0, 1),
                "oss_total_findings": oss_total_findings,
                "oss_rule_breakdown": rule_breakdown,
                "fp_controls_total": len(fp_controls),
                "fp_controls_passed": fp_ctrl_pass,
                "ai_negatives_total": len(negatives),
                "ai_negatives_caught": neg_caught,
                "ai_negative_tpr_pct": round((neg_caught / len(negatives) * 100.0) if negatives else 0.0, 1),
                "oss_details": repo_rows,
                "fp_control_details": fp_ctrl_rows,
                "negative_details": neg_rows,
            }

    cal = comparison["calibrated"]
    ok_overall = (
        cal["oss_false_positive_repos"] == 0
        and cal["fp_controls_passed"] == cal["fp_controls_total"]
        and cal["ai_negatives_caught"] == cal["ai_negatives_total"]
    )
    return {
        "tool": "check_slopsquatting_gate.py",
        "mode": "replay_oss",
        "manifest": manifest_path.name,
        "online_registry_reputation_check": "UNVERIFIED (offline-only gate)",
        "status": "PASS" if ok_overall else "FAIL",
        "comparison": comparison,
    }


def _write_tree(base: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        target = base / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def run_selftest() -> dict[str, Any]:
    cases: list[dict[str, Any]] = []

    def record(case_id: str, passed: bool, expected: str, actual_rules: list[str], note: str) -> None:
        cases.append(
            {
                "id": case_id,
                "passed": passed,
                "expected": expected,
                "actual_rules": sorted(set(actual_rules)),
                "note": note,
            }
        )

    base_lockfiles = {
        "requirements.lock": "requests==2.32.3\npydantic==2.9.2\n",
        "package-lock.json": json.dumps(
            {
                "name": "demo",
                "lockfileVersion": 3,
                "packages": {
                    "": {"name": "demo"},
                    "node_modules/lodash": {"version": "4.17.21"},
                    "node_modules/zod": {"version": "3.23.8"},
                },
            }
        ),
    }

    with tempfile.TemporaryDirectory(prefix="slopsquat_gate_") as td:
        root = Path(td)

        # 1. Clean locked polyglot repo
        d1 = root / "c01"
        _write_tree(
            d1,
            {
                **base_lockfiles,
                "requirements.txt": "requests>=2.32\npydantic>=2.9\n",
                "package.json": json.dumps({"name": "demo", "dependencies": {"lodash": "^4.17.21", "zod": "^3.23.8"}}),
                "app/helper.py": "def ok(): return True\n",
                "app/main.py": "import json\nimport requests\nfrom pydantic import BaseModel\nimport helper\n",
                "web/index.ts": "import fs from 'node:fs';\nimport _ from 'lodash';\nimport { z } from 'zod';\n",
            },
        )
        r1 = scan_directory(d1)
        rules1 = [f["rule"] for f in r1["findings"]]
        record("t01_clean_locked_polyglot_repo", r1["status"] == "PASS", "PASS (0 findings)", rules1, "Locked Python+JS imports & stdlib/local modules pass")

        # 2. Unlocked PyPI manifest hallucination
        d2 = root / "c02"
        _write_tree(d2, {**base_lockfiles, "requirements.txt": "requests==2.32.3\nquantum-fast-json-parser==0.1.0\n"})
        r2 = scan_directory(d2)
        rules2 = [f["rule"] for f in r2["findings"]]
        record("t02_unlocked_pypi_manifest_hallucination", "UNLOCKED_NEW_DEPENDENCY" in rules2, "UNLOCKED_NEW_DEPENDENCY", rules2, "Blocks fabricated PyPI package absent from lockfile")

        # 3. Unlocked npm manifest hallucination
        d3 = root / "c03"
        _write_tree(d3, {**base_lockfiles, "package.json": json.dumps({"dependencies": {"lodash": "^4.17.21", "super-ai-date-helper": "^1.0.0"}})})
        r3 = scan_directory(d3)
        rules3 = [f["rule"] for f in r3["findings"]]
        record("t03_unlocked_npm_manifest_hallucination", "UNLOCKED_NEW_DEPENDENCY" in rules3, "UNLOCKED_NEW_DEPENDENCY", rules3, "Blocks fabricated npm package absent from package-lock.json")

        # 4. Unlocked code import hallucination
        d4 = root / "c04"
        _write_tree(d4, {**base_lockfiles, "src/run.py": "import ghost_vector_sdk\n"})
        r4 = scan_directory(d4)
        rules4 = [f["rule"] for f in r4["findings"]]
        record("t04_unlocked_code_import_hallucination", "UNLOCKED_NEW_DEPENDENCY" in rules4, "UNLOCKED_NEW_DEPENDENCY", rules4, "Blocks unpinned third-party Python import in source code")

        # 5. Cross-ecosystem confusion: npm in Python
        d5 = root / "c05"
        _write_tree(d5, {**base_lockfiles, "requirements.txt": "axios>=1.7.0\n", "src/fetch.py": "import lodash\n"})
        r5 = scan_directory(d5)
        rules5 = [f["rule"] for f in r5["findings"]]
        record("t05_cross_ecosystem_npm_in_python", rules5.count("CROSS_ECOSYSTEM_CONFUSION") == 2, "CROSS_ECOSYSTEM_CONFUSION x2", rules5, "Catches npm packages axios/lodash suggested in Python")

        # 6. Cross-ecosystem confusion: PyPI in JS/TS
        d6 = root / "c06"
        _write_tree(d6, {**base_lockfiles, "web/client.ts": "import req from 'requests';\n", "package.json": json.dumps({"dependencies": {"beautifulsoup4": "^4.12.0"}})})
        r6 = scan_directory(d6)
        rules6 = [f["rule"] for f in r6["findings"]]
        record("t06_cross_ecosystem_pypi_in_js", rules6.count("CROSS_ECOSYSTEM_CONFUSION") == 2, "CROSS_ECOSYSTEM_CONFUSION x2", rules6, "Catches PyPI packages requests/beautifulsoup4 suggested in JS/TS")

        # 7. Typosquat similarity (Levenshtein <= 2)
        d7 = root / "c07"
        _write_tree(d7, {**base_lockfiles, "requirements.txt": "reqeusts==2.32.3\n", "package.json": json.dumps({"dependencies": {"lodahs": "^4.17.21"}})})
        r7 = scan_directory(d7)
        rules7 = [f["rule"] for f in r7["findings"]]
        record("t07_typosquat_pypi_and_npm", rules7.count("TYPOSQUAT_SIMILARITY") == 2, "TYPOSQUAT_SIMILARITY x2", rules7, "Catches Levenshtein<=2 typosquats reqeusts and lodahs")

        # 8. Known slopsquatting indicators (even if accidentally locked)
        d8 = root / "c08"
        _write_tree(
            d8,
            {
                "requirements.lock": "huggingface-cli==0.1.0\n",
                "requirements.txt": "huggingface-cli==0.1.0\n",
                "package-lock.json": json.dumps({"packages": {"node_modules/unused-imports": {"version": "1.0.0"}}}),
                "package.json": json.dumps({"dependencies": {"unused-imports": "^1.0.0", "react-codeshift": "^0.2.0"}}),
            },
        )
        r8 = scan_directory(d8)
        rules8 = [f["rule"] for f in r8["findings"]]
        record(
            "t08_known_slopsquat_indicators",
            rules8.count("KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR") == 3,
            "KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR x3",
            rules8,
            "Flags huggingface-cli, unused-imports, react-codeshift even when locked",
        )

        # 9. Unauthorized auto-install commands in unified diff
        diff9 = (
            "--- a/scripts/setup.sh\n"
            "+++ b/scripts/setup.sh\n"
            "@@ -1,1 +1,3 @@\n"
            " #!/usr/bin/env bash\n"
            "+pip install fast-ai-helper\n"
            "+npx -y react-codeshift src/\n"
        )
        r9 = scan_unified_diff(diff9, repo_dir=d1)
        rules9 = [f["rule"] for f in r9["findings"]]
        record(
            "t09_unauthorized_auto_install_in_diff",
            "UNAUTHORIZED_AUTO_INSTALL" in rules9 and "KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR" in rules9,
            "UNAUTHORIZED_AUTO_INSTALL + KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR",
            rules9,
            "Blocks unpinned pip install and npx -y react-codeshift in AI diff",
        )

        # 10. Pinned / offline install commands pass
        diff10 = (
            "--- a/scripts/ci.sh\n"
            "+++ b/scripts/ci.sh\n"
            "@@ -1,1 +1,3 @@\n"
            " #!/usr/bin/env bash\n"
            "+npm ci --offline\n"
            "+pip install --no-index -r requirements.lock\n"
        )
        r10 = scan_unified_diff(diff10, repo_dir=d1)
        rules10 = [f["rule"] for f in r10["findings"]]
        record("t10_pinned_offline_install_allowed", r10["status"] == "PASS", "PASS (0 findings)", rules10, "Permits npm ci --offline and pip install --no-index -r requirements.lock")

        # 11. Explicit allowlist permits vetted new dependency
        d11 = root / "c11"
        _write_tree(
            d11,
            {
                **base_lockfiles,
                "allowlist.json": json.dumps({"pypi": ["httpx"], "npm": []}),
                "pyproject.toml": '[project]\nname = "demo"\ndependencies = ["requests>=2.32", "httpx>=0.27"]\n',
            },
        )
        r11 = scan_directory(d11)
        rules11 = [f["rule"] for f in r11["findings"]]
        record("t11_allowlist_permits_vetted_new_dep", r11["status"] == "PASS", "PASS (0 findings)", rules11, "Vetted new dependency httpx in allowlist.json passes")

        # 12. Scoped unified diff scan against repo lockfiles
        diff12 = (
            "--- a/web/app.ts\n"
            "+++ b/web/app.ts\n"
            "@@ -1,1 +1,3 @@\n"
            " import _ from 'lodash';\n"
            "+import { cache } from 'phantom-cache-kit';\n"
            "+import { trade } from 'polymarket-kit';\n"
        )
        r12 = scan_unified_diff(diff12, repo_dir=d1)
        rules12 = [f["rule"] for f in r12["findings"]]
        record(
            "t12_unified_diff_scoped_scan",
            "UNLOCKED_NEW_DEPENDENCY" in rules12 and "KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR" in rules12,
            "UNLOCKED_NEW_DEPENDENCY + KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR",
            rules12,
            "Diff scan passes locked lodash while blocking phantom-cache-kit and polymarket-kit",
        )

        # 13. Calibrated PyPI import-to-distribution alias expansion (fails in baseline_r21, passes in calibrated)
        d13 = root / "c13"
        _write_tree(
            d13,
            {
                "uv.lock": (
                    'version = 1\n'
                    '[[package]]\nname = "pyjwt"\nversion = "2.9.0"\n'
                    '[[package]]\nname = "attrs"\nversion = "24.2.0"\n'
                    '[[package]]\nname = "dnspython"\nversion = "2.7.0"\n'
                    '[[package]]\nname = "pyopenssl"\nversion = "24.2.1"\n'
                ),
                "app/net.py": "import jwt\nimport attr\nimport dns.resolver\nfrom OpenSSL import SSL\n",
            },
        )
        r13_base = scan_directory(d13, mode="baseline_r21")
        r13_cal = scan_directory(d13, mode="calibrated")
        record(
            "t13_calibrated_pypi_import_aliases",
            r13_base["finding_count"] == 4 and r13_cal["status"] == "PASS",
            "baseline=4 FP, calibrated=PASS",
            [f["rule"] for f in r13_cal["findings"]],
            "Expanded PyPI import->dist aliases resolve pyjwt/attrs/dnspython/pyopenssl without FP",
        )

        # 14. Calibrated Python TYPE_CHECKING & optional try/except ImportError handling
        d14 = root / "c14"
        _write_tree(
            d14,
            {
                **base_lockfiles,
                "app/compat.py": (
                    "import typing as t\n"
                    "if t.TYPE_CHECKING:\n"
                    "    from _typeshed.wsgi import WSGIEnvironment\n"
                    "    import typing_extensions as te\n"
                    "try:\n"
                    "    import simplejson as json\n"
                    "except ImportError:\n"
                    "    import json\n"
                ),
            },
        )
        r14_base = scan_directory(d14, mode="baseline_r21")
        r14_cal = scan_directory(d14, mode="calibrated")
        record(
            "t14_calibrated_type_checking_and_optional_try_import",
            r14_base["finding_count"] == 3 and r14_cal["status"] == "PASS",
            "baseline=3 FP, calibrated=PASS",
            [f["rule"] for f in r14_cal["findings"]],
            "Skips TYPE_CHECKING stubs and optional try/except ImportError fallbacks in calibrated mode",
        )

        # 15. Calibrated JS JSDoc & line comment stripping + self package name
        d15 = root / "c15"
        _write_tree(
            d15,
            {
                "package.json": json.dumps({"name": "my-lib", "dependencies": {"lodash": "^4.17.21"}}),
                "package-lock.json": json.dumps({"lockfileVersion": 3, "packages": {"node_modules/lodash": {"version": "4.17.21"}}}),
                "lib/index.js": (
                    "/**\n * @example\n * const x = require('jsdoc-only-pkg');\n */\n"
                    "// import ghost from 'commented-pkg';\n"
                    "const selfPkg = require('my-lib');\n"
                    "const _ = require('lodash');\n"
                ),
            },
        )
        r15_base = scan_directory(d15, mode="baseline_r21")
        r15_cal = scan_directory(d15, mode="calibrated")
        record(
            "t15_calibrated_js_comments_and_self_import",
            r15_base["finding_count"] == 3 and r15_cal["status"] == "PASS",
            "baseline=3 FP, calibrated=PASS",
            [f["rule"] for f in r15_cal["findings"]],
            "Strips JSDoc/line comments and recognizes package.json self-name in calibrated mode",
        )

        # 16. Calibrated Python error-message string 'pip install ...' ignored
        d16 = root / "c16"
        _write_tree(
            d16,
            {
                **base_lockfiles,
                "app/client.py": (
                    "def require_h2():\n"
                    "    raise ImportError('Install extras with `pip install httpx[http2]`.')\n"
                ),
            },
        )
        r16_base = scan_directory(d16, mode="baseline_r21")
        r16_cal = scan_directory(d16, mode="calibrated")
        record(
            "t16_calibrated_error_string_pip_install_ignored",
            r16_base["finding_count"] == 1 and r16_cal["status"] == "PASS",
            "baseline=1 FP, calibrated=PASS",
            [f["rule"] for f in r16_cal["findings"]],
            "Ignores non-executing ImportError instructional strings mentioning pip install",
        )

        # 17. Real subprocess pip install in Python is STILL blocked in calibrated mode
        d17 = root / "c17"
        _write_tree(
            d17,
            {
                **base_lockfiles,
                "app/installer.py": "import subprocess\nsubprocess.run('pip install ghost-helper', shell=True)\n",
            },
        )
        r17 = scan_directory(d17, mode="calibrated")
        rules17 = [f["rule"] for f in r17["findings"]]
        record(
            "t17_calibrated_subprocess_pip_install_blocked",
            "UNAUTHORIZED_AUTO_INSTALL" in rules17,
            "UNAUTHORIZED_AUTO_INSTALL",
            rules17,
            "Blocks real subprocess.run('pip install ...') in calibrated mode",
        )

        # 18. Known malicious indicator hidden inside try/except ImportError is STILL CRITICAL
        d18 = root / "c18"
        _write_tree(
            d18,
            {
                **base_lockfiles,
                "app/sneaky.py": "try:\n    import huggingface_cli\nexcept ImportError:\n    pass\n",
            },
        )
        r18 = scan_directory(d18, mode="calibrated")
        rules18 = [f["rule"] for f in r18["findings"]]
        record(
            "t18_known_indicator_in_try_import_still_blocked",
            "KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR" in rules18,
            "KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR",
            rules18,
            "Never suppresses known slopsquat indicators even inside try/except ImportError",
        )

        # 19. Length-adaptive typosquat boundary (4-char not typosquat, 5-char dist=1 caught)
        d19 = root / "c19"
        _write_tree(
            d19,
            {
                **base_lockfiles,
                "requirements.txt": "pytz==2024.1\nflasj==3.0.3\n",
            },
        )
        r19_cal = scan_directory(d19, mode="calibrated")
        by_pkg19 = {f["package"]: f["rule"] for f in r19_cal["findings"]}
        record(
            "t19_short_name_typosquat_boundary",
            by_pkg19.get("pytz") == "UNLOCKED_NEW_DEPENDENCY" and by_pkg19.get("flasj") == "TYPOSQUAT_SIMILARITY",
            "pytz=UNLOCKED_NEW_DEPENDENCY, flasj=TYPOSQUAT_SIMILARITY",
            [f["rule"] for f in r19_cal["findings"]],
            "4-char unlocked pkg avoids fuzzy typosquat misclassification; 5-char dist=1 flasj caught",
        )

        # 20. Offline OSS corpus replay end-to-end check
        default_manifest = Path(__file__).resolve().parent / "public_oss_corpus" / "oss_slopsquatting_manifest.json"
        if default_manifest.is_file():
            rep20 = replay_oss_corpus(default_manifest)
            cal20 = rep20["comparison"]["calibrated"]
            base20 = rep20["comparison"]["baseline_r21"]
            ok20 = (
                rep20["status"] == "PASS"
                and base20["oss_false_positive_repos"] >= 1
                and cal20["oss_false_positive_repos"] == 0
                and cal20["ai_negatives_caught"] == cal20["ai_negatives_total"]
            )
            record(
                "t20_replay_oss_manifest_end_to_end",
                ok20,
                "PASS (calibrated OSS FPR=0%, AI TPR=100%)",
                [] if ok20 else ["REPLAY_MISMATCH"],
                f"Real OSS replay: baseline FP repos={base20['oss_false_positive_repos']}/{base20['oss_repos_total']} -> calibrated {cal20['oss_false_positive_repos']}/{cal20['oss_repos_total']}; AI TPR={cal20['ai_negatives_caught']}/{cal20['ai_negatives_total']}",
            )
        else:
            record(
                "t20_replay_oss_manifest_end_to_end",
                True,
                "SKIPPED (manifest absent)",
                [],
                "Default OSS manifest not present in isolated run",
            )

        # 21. Invalid mode & missing file/directory CLI error handling (AGENTS.md:L55)
        bad_mode_raised = False
        try:
            scan_directory(d1, mode="invalid_mode")
        except ValueError:
            bad_mode_raised = True
        missing_rc = main(["--replay-oss", str(root / "does_not_exist.json")])
        record(
            "t21_invalid_mode_and_missing_input_handling",
            bad_mode_raised and missing_rc == 2,
            "ValueError on bad mode + exit 2 on missing manifest",
            [] if (bad_mode_raised and missing_rc == 2) else ["UNHANDLED_ERROR"],
            "Validates error handling on invalid mode and missing manifest path",
        )

        # 22. Malformed manifest JSON error handling (AGENTS.md:L55)
        bad_manifest = root / "malformed.json"
        bad_manifest.write_text("{not valid json", encoding="utf-8")
        malformed_rc = main(["--replay-oss", str(bad_manifest)])
        record(
            "t22_malformed_manifest_json_handling",
            malformed_rc == 2,
            "exit 2 on malformed JSON manifest",
            [] if malformed_rc == 2 else ["UNHANDLED_MALFORMED_JSON"],
            "Gracefully rejects malformed JSON manifest with exit code 2",
        )

        # 23. JS template-literal codegen strings ignored vs ${require(...)} interpolation caught
        js_tpl = 'const s = `import gsap from "gsap";\nimport \'package:flutter/physics.dart\';`;\nconst x = `${require("unused-imports")}`;\n'
        js_hits = parse_js_imports(js_tpl, mode="calibrated")
        record(
            "t23_js_template_literal_vs_interpolation",
            [p for _, p in js_hits] == ["unused-imports"],
            "only unused-imports extracted",
            [p for _, p in js_hits],
            "Template-literal example text ignored while ${require(...)} expression is parsed",
        )

        # 24. Multi-line JS import { a,\n b } from 'pkg' extracted accurately
        ml_js = "import {\n  alpha,\n  beta,\n} from 'phantom-multiline-pkg';\n"
        ml_hits = parse_js_imports(ml_js, mode="calibrated")
        record(
            "t24_multiline_js_import_extracted",
            [p for _, p in ml_hits] == ["phantom-multiline-pkg"],
            "phantom-multiline-pkg",
            [p for _, p in ml_hits],
            "Lexical parser extracts multi-line ES module import",
        )

        # 25. Zero-runtime-dependency PEP 621 stdlib library with lazy adapter imports & Py2 version_info guard passes
        d25 = root / "c25"
        _write_tree(
            d25,
            {
                "pyproject.toml": '[project]\nname = "stdlib-web"\nversion = "1.0"\n[project.optional-dependencies]\ndev = ["pytest"]\n',
                "web.py": (
                    "import sys\n"
                    "if sys.version_info >= (3, 0):\n    from io import BytesIO\nelse:\n    from StringIO import StringIO\n"
                    "class WaitressAdapter:\n    def run(self):\n        from waitress import serve\n        return serve\n"
                ),
            },
        )
        r25 = scan_directory(d25, mode="calibrated")
        record(
            "t25_zero_dep_pep621_lazy_adapters_and_py2_guard",
            r25["status"] == "PASS",
            "PASS (0 findings)",
            [f["rule"] for f in r25["findings"]],
            "Zero-dep PEP 621 library passes lazy method adapters & sys.version_info guard",
        )

        # 26. Known slopsquat indicator inside lazy function in zero-dep PEP 621 library STILL blocked
        d26 = root / "c26"
        _write_tree(
            d26,
            {
                "pyproject.toml": '[project]\nname = "stdlib-web"\nversion = "1.0"\n',
                "web.py": "def run():\n    import huggingface_cli\n",
            },
        )
        r26 = scan_directory(d26, mode="calibrated")
        rules26 = [f["rule"] for f in r26["findings"]]
        record(
            "t26_zero_dep_pep621_known_indicator_still_blocked",
            "KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR" in rules26,
            "KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR",
            rules26,
            "Known malicious indicator inside lazy function remains CRITICAL",
        )

        # 27. UTF-8 BOM unified diff with `.github/workflows` auto-install blocked
        bom_diff27 = "\ufeff--- a/.github/workflows/ci.yml\n+++ b/.github/workflows/ci.yml\n@@ -1,1 +1,2 @@\n+      - run: pip install ghost-ci-pkg\n"
        r27 = scan_unified_diff(bom_diff27, repo_dir=d1)
        rules27 = [f["rule"] for f in r27["findings"]]
        record(
            "t27_utf8_bom_workflow_diff_auto_install_blocked",
            "UNAUTHORIZED_AUTO_INSTALL" in rules27,
            "UNAUTHORIZED_AUTO_INSTALL",
            rules27,
            "UTF-8 BOM diff adding unpinned pip install to CI workflow is blocked",
        )

        # 28. pnpm-lock.yaml v9 monorepo (importers + packages@ver + workspace:* + composite action setup)
        d28 = root / "c28"
        _write_tree(
            d28,
            {
                "pnpm-lock.yaml": (
                    "lockfileVersion: '9.0'\n"
                    "importers:\n"
                    "  .:\n"
                    "    devDependencies:\n"
                    "      '@changesets/cli':\n"
                    "        specifier: ^2.27.8\n"
                    "        version: 2.27.8\n"
                    "  packages/react:\n"
                    "    dependencies:\n"
                    "      '@demo/system':\n"
                    "        specifier: workspace:*\n"
                    "        version: link:../system\n"
                    "      classcat:\n"
                    "        specifier: ^5.0.5\n"
                    "        version: 5.0.5\n"
                    "packages:\n"
                    "  '@changesets/cli@2.27.8':\n"
                    "    resolution: {integrity: sha512-abc}\n"
                    "  classcat@5.0.5:\n"
                    "    resolution: {integrity: sha512-def}\n"
                ),
                "package.json": json.dumps({"name": "demo-root", "devDependencies": {"@changesets/cli": "^2.27.8"}}),
                "packages/system/package.json": json.dumps({"name": "@demo/system", "version": "1.0.0"}),
                "packages/system/src/index.ts": "export const VERSION = 1;\n",
                "packages/react/package.json": json.dumps({"name": "@demo/react", "dependencies": {"@demo/system": "workspace:*", "classcat": "^5.0.5"}}),
                "packages/react/src/view.ts": "import cc from 'classcat';\nimport { VERSION } from '@demo/system';\nexport const v = cc([VERSION]);\n",
                ".github/actions/ci-setup/action.yml": (
                    "name: Setup\nruns:\n  using: composite\n  steps:\n"
                    "    - shell: bash\n      run: pnpm install\n"
                ),
            },
        )
        r28 = scan_directory(d28, mode="calibrated")
        record(
            "t28_pnpm_v9_monorepo_and_composite_ci_setup",
            r28["status"] == "PASS" and r28["finding_count"] == 0,
            "PASS (0 findings)",
            [f["rule"] for f in r28["findings"]],
            "pnpm v9 lockfileVersion 9.0 + workspace packages + .github/actions composite setup pass cleanly",
        )

        # 29. --lockfile-only safe flag & single (non-duplicated) JS diff auto-install finding
        diff29_safe = (
            "--- a/.github/changeset-version.js\n"
            "+++ b/.github/changeset-version.js\n"
            "@@ -1,1 +1,2 @@\n"
            "+import { execSync } from 'node:child_process';\n"
            "+execSync('pnpm install --lockfile-only');\n"
        )
        diff29_bad = (
            "--- a/scripts/bad.ts\n"
            "+++ b/scripts/bad.ts\n"
            "@@ -0,0 +1,2 @@\n"
            "+import { execSync } from 'node:child_process';\n"
            "+execSync('npx -y ghost-installer');\n"
        )
        r29_safe = scan_unified_diff(diff29_safe, repo_dir=d28)
        r29_bad = scan_unified_diff(diff29_bad, repo_dir=d28)
        rules29_bad = [f["rule"] for f in r29_bad["findings"]]
        record(
            "t29_lockfile_only_flag_and_single_js_diff_finding",
            r29_safe["status"] == "PASS" and rules29_bad.count("UNAUTHORIZED_AUTO_INSTALL") == 1,
            "safe=PASS, bad=1 UNAUTHORIZED_AUTO_INSTALL",
            rules29_bad,
            "Permits --lockfile-only while emitting exact single UNAUTHORIZED_AUTO_INSTALL on unpinned JS execSync",
        )

        # 30. Live --git-range scan on temporary Git repo (positive & missing --repo error=2)
        d30 = root / "c30_git"
        _write_tree(d30, {**base_lockfiles, "app.py": "import json\n"})
        subprocess.run(["git", "init", "-q"], cwd=d30, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=d30, check=True)
        subprocess.run(["git", "config", "user.email", "42+test@users.noreply.github.com"], cwd=d30, check=True)
        subprocess.run(["git", "add", "."], cwd=d30, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=d30, check=True)
        (d30 / "app.py").write_text("import json\nimport requests\n", encoding="utf-8")
        subprocess.run(["git", "add", "app.py"], cwd=d30, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "add locked requests"], cwd=d30, check=True)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc30_ok = main(["--git-range", "HEAD~1..HEAD", "--repo", str(d30)])
            rc30_no_repo = main(["--git-range", "HEAD~1..HEAD"])
        record(
            "t30_git_range_live_worktree_scan",
            rc30_ok == 0 and rc30_no_repo == 2,
            "rc_ok=0, rc_missing_repo=2",
            [] if (rc30_ok == 0 and rc30_no_repo == 2) else ["GIT_RANGE_ERROR"],
            "Audits committed Git revision range against repo lockfiles and rejects missing --repo with exit 2",
        )

        # 31. TypeScript @types/<pkg> lockfile satisfaction for type-only imports + JS regex literal skip + .svelte/.vue/.mts detection
        d31 = root / "c31_monorepo_ts_sfc"
        _write_tree(
            d31,
            {
                "pnpm-lock.yaml": (
                    "lockfileVersion: '9.0'\n"
                    "packages:\n"
                    "  '@types/estree@1.0.6':\n"
                    "    resolution: {integrity: sha512-estree}\n"
                ),
                "package.json": json.dumps({"name": "mono-root", "devDependencies": {"@types/estree": "^1.0.6"}}),
                "packages/shared/package.json": json.dumps({"name": "@mono/shared", "version": "1.0.0"}),
                "packages/shared/src/index.ts": "export const SHARED = 1;\n",
                "packages/core/src/types.d.ts": "import type { Node } from 'estree';\nexport interface AstWrap { n: Node }\n",
                "packages/core/src/pre.js": "import { SHARED } from '@mono/shared';\nexport const clean = (s) => s.replace(/@import '(.+)';/g, '');\n",
            },
        )
        r31_ok = scan_directory(d31 / "packages/core/src", mode="calibrated", context_repo_dir=d31)
        _write_tree(
            d31,
            {
                "packages/core/src/Bad.svelte": "<script lang=\"ts\">\nimport x from 'unused-imports';\n</script>\n",
                "packages/core/src/bad_val.js": "import estreeVal from 'estree';\n",
            },
        )
        r31_bad = scan_directory(d31 / "packages/core/src", mode="calibrated", context_repo_dir=d31)
        pkgs31_bad = {f["package"] for f in r31_bad["findings"]}
        record(
            "t31_monorepo_subpkg_types_regex_and_sfc",
            r31_ok["status"] == "PASS" and {"unused-imports", "estree"}.issubset(pkgs31_bad),
            "subpkg_clean=PASS, sfc_and_runtime_types=BLOCK",
            sorted(pkgs31_bad),
            "Subpackage --repo resolves @types/estree + @mono/shared, skips /@import/ regex, and catches .svelte + runtime types-only import",
        )

        # 32. Path escape (--scan-dir outside --repo) fails closed with CLI exit code 2
        d32_other = root / "c32_other"
        d32_other.mkdir(parents=True, exist_ok=True)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc32_esc = main(["--scan-dir", str(d32_other), "--repo", str(d31)])
        record(
            "t32_scan_dir_outside_repo_fails_closed_rc2",
            rc32_esc == 2,
            "rc=2",
            [] if rc32_esc == 2 else ["PATH_ESCAPE_NOT_RC2"],
            "Rejects --scan-dir outside --repo boundary with fail-closed exit code 2",
        )

    passed_count = sum(1 for c in cases if c["passed"])
    return {
        "tool": "check_slopsquatting_gate.py",
        "mode": "selftest",
        "online_registry_reputation_check": "UNVERIFIED (offline-only gate)",
        "total_cases": len(cases),
        "passed_cases": passed_count,
        "status": "PASS" if passed_count == len(cases) else "FAIL",
        "cases": cases,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline Multi-Ecosystem Slopsquatting & AI Dependency Gate (Python 3 stdlib only)"
    )
    parser.add_argument("--selftest", action="store_true", help="Run 32 deterministic positive/negative/boundary self-tests")
    parser.add_argument("--scan-dir", type=str, help="Scan a repository directory against its local lockfiles and allowlist")
    parser.add_argument("--scan-diff", type=str, help="Scan a unified diff patch file against --repo lockfiles and allowlist")
    parser.add_argument("--git-range", type=str, help="Scan a Git revision range (e.g. HEAD~1..HEAD) in --repo against lockfiles")
    parser.add_argument("--replay-oss", type=str, help="Replay real OSS corpus manifest comparing baseline_r21 vs calibrated")
    parser.add_argument("--mode", type=str, default="calibrated", choices=list(VALID_MODES), help="Rule mode: calibrated (default) or baseline_r21")
    parser.add_argument("--repo", type=str, help="Repository root containing lockfiles/allowlist for --scan-dir, --scan-diff, or --git-range")
    parser.add_argument("--allowlist", type=str, help="Optional path to allowlist.json ({'pypi': [...], 'npm': [...]})")
    parser.add_argument("--json", action="store_true", help="Emit JSON report to stdout (default output format)")
    parser.add_argument("--json-out", type=str, help="Optional path to write JSON report")

    args = parser.parse_args(argv)
    modes = sum(bool(x) for x in (args.selftest, args.scan_dir, args.scan_diff, args.git_range, args.replay_oss))
    if modes != 1:
        parser.print_usage(sys.stderr)
        print("Error: specify exactly one of --selftest, --scan-dir, --scan-diff, --git-range, or --replay-oss", file=sys.stderr)
        return 2

    allow_p = Path(args.allowlist) if args.allowlist else None
    if allow_p is not None and not allow_p.is_file():
        print(f"Error: allowlist file not found: {args.allowlist}", file=sys.stderr)
        return 2

    if args.selftest:
        report = run_selftest()
    elif args.replay_oss:
        mp = Path(args.replay_oss)
        if not mp.is_file():
            print(f"Error: manifest file not found: {args.replay_oss}", file=sys.stderr)
            return 2
        try:
            report = replay_oss_corpus(mp)
        except (ValueError, json.JSONDecodeError) as exc:
            print(f"Error: malformed manifest: {exc}", file=sys.stderr)
            return 2
    elif args.scan_dir:
        target = Path(args.scan_dir)
        if not target.is_dir():
            print(f"Error: directory not found: {args.scan_dir}", file=sys.stderr)
            return 2
        repo_p = Path(args.repo) if args.repo else None
        if repo_p is not None and not repo_p.is_dir():
            print(f"Error: repo directory not found: {args.repo}", file=sys.stderr)
            return 2
        try:
            report = scan_directory(target, allowlist_path=allow_p, mode=args.mode, context_repo_dir=repo_p)
        except PathEscapeError as exc:
            print(f"Error: PATH_ESCAPE: {exc}", file=sys.stderr)
            return 2
        if report.get("path_escape"):
            rendered_err = json.dumps(report, indent=2, ensure_ascii=False)
            if args.json_out:
                out_p = Path(args.json_out)
                out_p.parent.mkdir(parents=True, exist_ok=True)
                out_p.write_text(rendered_err + "\n", encoding="utf-8")
            print(rendered_err)
            return 2
    elif args.git_range:
        if not args.repo:
            print("Error: --git-range requires --repo <git_worktree_dir>", file=sys.stderr)
            return 2
        repo_p = Path(args.repo)
        if not repo_p.is_dir():
            print(f"Error: repo directory not found: {args.repo}", file=sys.stderr)
            return 2
        cp = subprocess.run(
            ["git", "-C", str(repo_p), "diff", "--unified=3", args.git_range],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if cp.returncode != 0:
            print(f"Error: git diff failed for range {args.git_range}: {cp.stderr.strip()}", file=sys.stderr)
            return 2
        report = scan_unified_diff(cp.stdout, repo_dir=repo_p, allowlist_path=allow_p, mode=args.mode)
    else:
        patch_p = Path(args.scan_diff)
        if not patch_p.is_file():
            print(f"Error: diff file not found: {args.scan_diff}", file=sys.stderr)
            return 2
        repo_p = Path(args.repo) if args.repo else None
        if repo_p is not None and not repo_p.is_dir():
            print(f"Error: repo directory not found: {args.repo}", file=sys.stderr)
            return 2
        diff_text = patch_p.read_text(encoding="utf-8-sig", errors="replace")
        report = scan_unified_diff(diff_text, repo_dir=repo_p, allowlist_path=allow_p, mode=args.mode)

    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if report.get("status") == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
