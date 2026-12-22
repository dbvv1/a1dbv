#!/usr/bin/env python3
"""Offline repository readiness & evidence-first async PR handoff gate.

Pure Python 3 standard library implementation (zero external dependencies).

Part A (--check-repo <dir>): Audits repository readiness for background/async
coding agents across 4 rules:
  1. REPO_MISSING_DETERMINISTIC_LOCKFILE
  2. REPO_MISSING_NONINTERACTIVE_TEST_ENTRY
  3. REPO_AGENTS_MD_BLOAT (16 KiB cross-tool safe cap for Devin 16 KiB / Codex 32 KiB)
  4. REPO_CREDENTIAL_EXPOSURE

Part B (--check-handoff <json>): Audits an async agent PR handoff packet across
5 rules:
  1. HANDOFF_MISSING_PRE_FIX_REPRO
  2. HANDOFF_INVALID_TEST_EVIDENCE
  3. HANDOFF_PR_SIZE_BLOAT (counters Faros AI +154% PR size bloat)
  4. HANDOFF_MISSING_UNTOUCHED_BOUNDARY
  5. HANDOFF_SELF_APPROVAL_OR_BOT_LOOPHOLE
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MAX_AGENTS_MD_BYTES = 16384  # Devin auto-injection cap (16 KiB); Codex defaults to 32 KiB
DEFAULT_MAX_CHANGED_LINES = 400
DEFAULT_MAX_CHANGED_FILES = 15

MANIFEST_FILES = {
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "Cargo.toml",
    "go.mod",
    "Gemfile",
    "composer.json",
}

LOCK_OR_SNAPSHOT_FILES = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "bun.lockb",
    "poetry.lock",
    "uv.lock",
    "Pipfile.lock",
    "requirements.lock",
    "Cargo.lock",
    "go.sum",
    "Gemfile.lock",
    "composer.lock",
    "flake.lock",
    "Dockerfile",
    "devcontainer.json",
    ".devcontainer/devcontainer.json",
    ".cursor/environment.json",
    ".openhands/setup.sh",
    ".agents/setup",
    ".github/workflows/copilot-setup-steps.yml",
}

INTERACTIVE_TEST_RE = re.compile(
    r"(--watch\b|--watchAll\b|\bvitest\s*$|\bvitest\b.*\s--ui\b|\bread\s+-p\b|\bpause\b)",
    re.I,
)

ENV_PLACEHOLDER_RE = re.compile(
    r"^\$(?:\{(?:(?:env|input):[A-Za-z0-9_.-]+|[A-Za-z_][A-Za-z0-9_]*)\}|[A-Za-z_][A-Za-z0-9_]*)$"
)


def _is_strict_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def _is_interactive_test_cmd(cmd: str) -> bool:
    if INTERACTIVE_TEST_RE.search(cmd):
        return True
    if re.search(r"\bvitest\b", cmd, re.I) and not re.search(r"\bvitest\b.*\brun\b", cmd, re.I):
        return True
    return False

SENSITIVE_KEY_RE = re.compile(
    r"(API_KEY|SECRET|TOKEN|PASSWORD|PRIVATE_KEY|ACCESS_KEY|CREDENTIAL)",
    re.I,
)

SECRET_VALUE_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{16,}|gho_[A-Za-z0-9]{16,}|"
    r"glpat-[A-Za-z0-9_-]{20,}|npm_[A-Za-z0-9]{30,}|pypi-[A-Za-z0-9_-]{20,}|"
    r"AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,})"
)


@dataclass
class Finding:
    rule: str
    severity: str
    target: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule,
            "severity": self.severity,
            "target": self.target,
            "message": self.message,
        }


def _strip_jsonc(text: str) -> str:
    """Strip // and /* */ comments and trailing commas from JSONC outside strings."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str = False
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and text[i] not in ("\n", "\r"):
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def _is_link_or_junction(p: Path) -> bool:
    try:
        is_junc = getattr(os.path, "isjunction", None)
        return p.is_symlink() or bool(getattr(p, "is_junction", lambda: False)()) or bool(is_junc and is_junc(p))
    except OSError:
        return False


def _has_workspace_declaration(cand: Path) -> bool:
    if (cand / "pnpm-workspace.yaml").is_file() or (cand / "pnpm-workspace.yml").is_file():
        return True
    if any((cand / m).is_file() for m in ("turbo.json", "nx.json", "lerna.json")):
        return True
    pkg_p = cand / "package.json"
    if pkg_p.is_file() and not _is_link_or_junction(pkg_p):
        try:
            pkg_obj = json.loads(pkg_p.read_text(encoding="utf-8-sig"))
            if isinstance(pkg_obj, dict) and pkg_obj.get("workspaces"):
                return True
        except Exception:
            pass
    py_p = cand / "pyproject.toml"
    if py_p.is_file() and not _is_link_or_junction(py_p):
        try:
            py_obj = tomllib.loads(py_p.read_text(encoding="utf-8-sig"))
            tool_obj = py_obj.get("tool") if isinstance(py_obj, dict) else None
            uv_obj = tool_obj.get("uv") if isinstance(tool_obj, dict) else None
            if isinstance(uv_obj, dict) and uv_obj.get("workspace"):
                return True
        except Exception:
            pass
    return False


def _discover_workspace_root(repo_dir: Path, explicit_root: Path | None = None) -> tuple[Path, list[Finding]]:
    findings: list[Finding] = []
    if explicit_root is not None:
        if _is_link_or_junction(explicit_root):
            findings.append(
                Finding(
                    rule="REPO_SYMLINK_ESCAPE",
                    severity="error",
                    target=explicit_root.name or str(explicit_root),
                    message="Explicit `--repo` root cannot be a symlink or NTFS junction.",
                )
            )
            return repo_dir, findings
        ws_res = explicit_root.resolve()
        tgt_res = repo_dir.resolve()
        if not tgt_res.is_relative_to(ws_res):
            findings.append(
                Finding(
                    rule="REPO_SYMLINK_ESCAPE",
                    severity="error",
                    target=repo_dir.name or str(repo_dir),
                    message="`--check-repo` directory escapes explicit `--repo` workspace root.",
                )
            )
            return repo_dir, findings
        cur = ws_res
        for seg in tgt_res.relative_to(ws_res).parts:
            cur = cur / seg
            if _is_link_or_junction(cur):
                findings.append(
                    Finding(
                        rule="REPO_SYMLINK_ESCAPE",
                        severity="error",
                        target=seg,
                        message=f"Subpackage path traverses symlink/junction `{seg}` inside workspace.",
                    )
                )
                return repo_dir, findings
        return ws_res, findings

    cur = repo_dir.resolve()
    for _ in range(6):
        parent = cur.parent
        if parent == cur or _is_link_or_junction(parent):
            break
        if _has_workspace_declaration(parent):
            return parent, findings
        if ((parent / ".git").is_dir() or (parent / ".git").is_file()) and any(
            (parent / lf).is_file() for lf in LOCK_OR_SNAPSHOT_FILES
        ):
            return parent, findings
        if (cur / ".git").is_dir() or (cur / ".git").is_file():
            break
        cur = parent
    return repo_dir.resolve(), findings


def _check_link_containment(repo_root: Path, rel_path: str) -> list[Finding]:
    """Reject symlinks / NTFS junctions or paths resolving outside repo_root."""
    findings: list[Finding] = []
    root_resolved = repo_root.resolve()
    cur = repo_root
    for part in Path(rel_path).parts:
        cur = cur / part
        if _is_link_or_junction(cur):
            try:
                resolved = cur.resolve()
                inside = resolved.is_relative_to(root_resolved)
            except OSError:
                inside = False
            if not inside:
                findings.append(
                    Finding(
                        rule="REPO_SYMLINK_ESCAPE",
                        severity="error",
                        target=rel_path,
                        message=f"`{rel_path}` traverses symlink/junction `{cur.name}` escaping repository root.",
                    )
                )
            return findings
    if cur.exists():
        try:
            if not cur.resolve().is_relative_to(root_resolved):
                findings.append(
                    Finding(
                        rule="REPO_SYMLINK_ESCAPE",
                        severity="error",
                        target=rel_path,
                        message=f"`{rel_path}` resolves outside repository root.",
                    )
                )
        except OSError:
            pass
    return findings


def _check_structured_secrets(cfg_path: Path, rel_label: str) -> list[Finding]:
    findings: list[Finding] = []
    try:
        raw_text = cfg_path.read_text(encoding="utf-8-sig")
        if cfg_path.suffix.lower() == ".toml":
            data = tomllib.loads(raw_text)
        else:
            data = json.loads(_strip_jsonc(raw_text))
    except Exception:
        return findings

    def walk(obj: Any, path_prefix: str) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                cur = f"{path_prefix}.{k}" if path_prefix else str(k)
                if isinstance(v, str):
                    v_strip = v.strip()
                    if not v_strip:
                        continue
                    if SECRET_VALUE_RE.search(v_strip):
                        findings.append(
                            Finding(
                                rule="REPO_CREDENTIAL_EXPOSURE",
                                severity="error",
                                target=rel_label,
                                message=f"Plaintext secret pattern detected at `{cur}`; use proxy/env indirection.",
                            )
                        )
                    elif SENSITIVE_KEY_RE.search(str(k)) and not ENV_PLACEHOLDER_RE.match(v_strip):
                        if not v_strip.startswith("<") and v_strip.lower() not in ("changeme", "example", "dummy"):
                            findings.append(
                                Finding(
                                    rule="REPO_CREDENTIAL_EXPOSURE",
                                    severity="error",
                                    target=rel_label,
                                    message=f"Sensitive key `{cur}` uses literal value instead of `${{ENV_VAR}}` placeholder.",
                                )
                            )
                else:
                    walk(v, cur)
        elif isinstance(obj, list):
            for idx, item in enumerate(obj):
                walk(item, f"{path_prefix}[{idx}]")

    walk(data, "")
    return findings


def _check_env_file_secrets(env_path: Path, rel_label: str) -> list[Finding]:
    findings: list[Finding] = []
    for raw in env_path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if not v or ENV_PLACEHOLDER_RE.match(v):
            continue
        if SECRET_VALUE_RE.search(v) or (
            SENSITIVE_KEY_RE.search(k)
            and v.lower() not in ("", "changeme", "example", "replace_me", "your_key_here")
        ):
            findings.append(
                Finding(
                    rule="REPO_CREDENTIAL_EXPOSURE",
                    severity="error",
                    target=rel_label,
                    message=f"Plaintext credential `{k}` stored in `{rel_label}`; isolate via egress proxy or runtime secrets.",
                )
            )
    return findings


def _manifest_requires_lockfile(repo_dir: Path) -> bool:
    """Return True if repo declares third-party dependencies requiring a deterministic lockfile."""
    non_pyproject_manifests = MANIFEST_FILES - {"pyproject.toml"}
    if any((repo_dir / m).is_file() for m in non_pyproject_manifests):
        return True
    py_path = repo_dir / "pyproject.toml"
    if not py_path.is_file():
        return False
    try:
        py_data = tomllib.loads(py_path.read_text(encoding="utf-8-sig"))
    except Exception:
        return True
    project_tbl = py_data.get("project")
    tool_tbl = py_data.get("tool") if isinstance(py_data.get("tool"), dict) else {}
    for mgr in ("poetry", "pdm"):
        mgr_tbl = tool_tbl.get(mgr) if isinstance(tool_tbl, dict) else None
        if isinstance(mgr_tbl, dict):
            deps_tbl = mgr_tbl.get("dependencies")
            if isinstance(deps_tbl, dict) and any(str(k).lower() != "python" for k in deps_tbl):
                return True
            if isinstance(deps_tbl, list) and len(deps_tbl) > 0:
                return True
    if isinstance(project_tbl, dict):
        deps = project_tbl.get("dependencies")
        if isinstance(deps, list) and len(deps) > 0:
            return True
        # PEP 621 stdlib-only package with zero runtime dependencies (e.g. bottlepy/bottle)
        return False
    return True


def _dir_has_test_entry(d: Path, findings: list[Finding], check_interactive: bool = True) -> bool:
    found = False
    pkg_path = d / "package.json"
    if pkg_path.is_file() and not _is_link_or_junction(pkg_path):
        try:
            pkg = json.loads(pkg_path.read_text(encoding="utf-8-sig"))
            scripts = pkg.get("scripts") or {}
            test_cmd = scripts.get("test")
            if isinstance(test_cmd, str) and test_cmd.strip():
                if _is_interactive_test_cmd(test_cmd.strip()):
                    if check_interactive:
                        findings.append(
                            Finding(
                                rule="REPO_MISSING_NONINTERACTIVE_TEST_ENTRY",
                                severity="error",
                                target="package.json",
                                message=f"`scripts.test` (`{test_cmd.strip()}`) appears interactive/watch-mode; use a non-interactive command.",
                            )
                        )
                else:
                    found = True
        except Exception as exc:
            if check_interactive:
                findings.append(
                    Finding(
                        rule="REPO_MISSING_NONINTERACTIVE_TEST_ENTRY",
                        severity="error",
                        target="package.json",
                        message=f"Malformed `package.json` could not be parsed for `scripts.test` ({exc}).",
                    )
                )
    pyproject_path = d / "pyproject.toml"
    if pyproject_path.is_file() and not _is_link_or_junction(pyproject_path):
        py_txt = pyproject_path.read_text(encoding="utf-8-sig", errors="replace")
        if "[tool.pytest" in py_txt or "[tool.unittest" in py_txt:
            found = True
    for candidate in ("Makefile", "justfile", "Justfile", "Taskfile.yml", "vitest.config.ts", "vitest.config.mts", "vitest.config.js"):
        if (d / candidate).is_file():
            found = True
    scripts_dir = d / "scripts"
    if scripts_dir.is_dir() and not _is_link_or_junction(scripts_dir):
        for f in scripts_dir.iterdir():
            if f.is_file() and re.match(r"^(check|test|verify).*\.(py|sh|mjs|js)$", f.name, re.I):
                found = True
    wf_dir = d / ".github" / "workflows"
    if wf_dir.is_dir() and not _is_link_or_junction(wf_dir) and any(wf_dir.glob("*.y*ml")):
        found = True
    return found


def audit_repo_readiness(
    repo_dir: Path,
    label: str = "<repo>",
    workspace_root: Path | None = None,
) -> dict[str, Any]:
    """Audit a repository (or Monorepo subpackage slice) directory for async coding-agent readiness."""
    findings: list[Finding] = []
    if _is_link_or_junction(repo_dir):
        findings.append(
            Finding(
                rule="REPO_SYMLINK_ESCAPE",
                severity="error",
                target=label,
                message="Repository root directory cannot be a symlink or NTFS junction.",
            )
        )
        return {
            "mode": "repo_readiness",
            "target": label,
            "workspace_root_resolved": False,
            "error_code": "PATH_ESCAPE",
            "status": "FAIL",
            "violation_count": len(findings),
            "rules_triggered": ["REPO_SYMLINK_ESCAPE"],
            "findings": [f.to_dict() for f in findings],
        }

    ws_root, ws_findings = _discover_workspace_root(repo_dir, workspace_root)
    if ws_findings:
        return {
            "mode": "repo_readiness",
            "target": label,
            "workspace_root_resolved": False,
            "error_code": "PATH_ESCAPE",
            "status": "FAIL",
            "violation_count": len(ws_findings),
            "rules_triggered": sorted({f.rule for f in ws_findings}),
            "findings": [f.to_dict() for f in ws_findings],
        }

    tgt_res = repo_dir.resolve()
    ws_resolved = ws_root != tgt_res
    chain: list[Path] = [ws_root]
    if ws_resolved:
        cur = ws_root
        for part in tgt_res.relative_to(ws_root).parts:
            cur = cur / part
            chain.append(cur)

    needs_lock = _manifest_requires_lockfile(tgt_res) or (ws_resolved and _manifest_requires_lockfile(ws_root))
    lock_search_dirs = (tgt_res, ws_root) if ws_resolved else (tgt_res,)
    has_lock_or_snapshot = any((d / lf).is_file() for d in lock_search_dirs for lf in LOCK_OR_SNAPSHOT_FILES)

    # Rule A1: deterministic lockfile or env snapshot
    if needs_lock and not has_lock_or_snapshot:
        findings.append(
            Finding(
                rule="REPO_MISSING_DETERMINISTIC_LOCKFILE",
                severity="error",
                target=label,
                message=(
                    "Dependency manifest found without a lockfile or deterministic setup snapshot "
                    "(e.g., pnpm-lock.yaml, uv.lock, .openhands/setup.sh, .cursor/environment.json)."
                ),
            )
        )

    # Rule A2: non-interactive build/test entry (subpackage or ancestor workspace orchestrator)
    has_test_entry = _dir_has_test_entry(tgt_res, findings, check_interactive=True)
    if not has_test_entry and ws_resolved and not any(
        f.rule == "REPO_MISSING_NONINTERACTIVE_TEST_ENTRY" for f in findings
    ):
        has_test_entry = _dir_has_test_entry(ws_root, findings, check_interactive=True)

    if not has_test_entry and not any(
        f.rule == "REPO_MISSING_NONINTERACTIVE_TEST_ENTRY" for f in findings
    ):
        findings.append(
            Finding(
                rule="REPO_MISSING_NONINTERACTIVE_TEST_ENTRY",
                severity="error",
                target=label,
                message="No non-interactive test/verification entry found (package.json scripts.test, pytest config, Makefile, scripts/check*, or CI workflow).",
            )
        )

    # Rule A3: AGENTS.md / CLAUDE.md bloat (>16 KiB cumulative safe cross-tool cap) & symlink containment
    for instr_name in ("AGENTS.md", "CLAUDE.md"):
        cum_bytes = 0
        for d in chain:
            rel_prefix = "" if d == ws_root else d.relative_to(ws_root).as_posix() + "/"
            rel_label = f"{rel_prefix}{instr_name}" if ws_resolved else instr_name
            esc = _check_link_containment(ws_root, f"{rel_prefix}{instr_name}")
            if esc:
                findings.extend(esc)
                continue
            p = d / instr_name
            if p.is_file():
                cum_bytes += p.stat().st_size
                if p.stat().st_size > MAX_AGENTS_MD_BYTES:
                    findings.append(
                        Finding(
                            rule="REPO_AGENTS_MD_BLOAT",
                            severity="error",
                            target=rel_label,
                            message=(
                                f"`{rel_label}` is {p.stat().st_size} bytes (> {MAX_AGENTS_MD_BYTES} B Devin 16 KiB auto-injection cap; "
                                "keep instructions concise and move details to automated checks)."
                            ),
                        )
                    )
        if ws_resolved and cum_bytes > MAX_AGENTS_MD_BYTES and not any(
            f.rule == "REPO_AGENTS_MD_BLOAT" for f in findings
        ):
            findings.append(
                Finding(
                    rule="REPO_AGENTS_MD_BLOAT",
                    severity="error",
                    target=instr_name,
                    message=(
                        f"Cumulative ancestor+subpackage `{instr_name}` chain is {cum_bytes} bytes "
                        f"(> {MAX_AGENTS_MD_BYTES} B 16 KiB cap)."
                    ),
                )
            )

    # Rule A4: symlink/junction containment + credential exposure across multi-client configs (root & target)
    scan_dirs = [ws_root, tgt_res] if ws_resolved else [tgt_res]
    for base_d in scan_dirs:
        rel_base = "" if base_d == ws_root else base_d.relative_to(ws_root).as_posix() + "/"
        escaped_dirs: set[str] = set()
        for dir_rel in (".claude", ".codex", ".vscode", ".cursor", ".gemini", ".agents", ".openhands", ".devcontainer"):
            esc = _check_link_containment(ws_root, f"{rel_base}{dir_rel}")
            if esc:
                findings.extend(esc)
                escaped_dirs.add(dir_rel)

        for env_name in (".env", ".env.local", ".env.production"):
            lbl = f"{rel_base}{env_name}" if ws_resolved else env_name
            esc = _check_link_containment(ws_root, f"{rel_base}{env_name}")
            if esc:
                findings.extend(esc)
                continue
            ep = base_d / env_name
            if ep.is_file():
                findings.extend(_check_env_file_secrets(ep, lbl))

        structured_cfgs = (
            ".mcp.json",
            ".vscode/mcp.json",
            ".cursor/mcp.json",
            ".cursor/environment.json",
            ".claude/settings.json",
            ".claude/settings.local.json",
            ".gemini/settings.json",
            ".codex/config.toml",
            ".codex/hooks.json",
        )
        for cfg_rel in structured_cfgs:
            top_seg = cfg_rel.split("/", 1)[0]
            if top_seg in escaped_dirs:
                continue
            lbl = f"{rel_base}{cfg_rel}" if ws_resolved else cfg_rel
            esc = _check_link_containment(ws_root, f"{rel_base}{cfg_rel}")
            if esc:
                findings.extend(esc)
                continue
            cp = base_d / cfg_rel
            if cp.is_file():
                findings.extend(_check_structured_secrets(cp, lbl))

        codex_agents = base_d / ".codex" / "agents"
        if ".codex" not in escaped_dirs and codex_agents.is_dir() and not _is_link_or_junction(codex_agents):
            for tp in sorted(codex_agents.glob("*.toml")):
                rel_t = f".codex/agents/{tp.name}"
                lbl_t = f"{rel_base}{rel_t}" if ws_resolved else rel_t
                esc = _check_link_containment(ws_root, f"{rel_base}{rel_t}")
                if esc:
                    findings.extend(esc)
                elif tp.is_file():
                    findings.extend(_check_structured_secrets(tp, lbl_t))

    return {
        "mode": "repo_readiness",
        "target": label,
        "workspace_root_resolved": ws_resolved,
        "status": "FAIL" if findings else "PASS",
        "violation_count": len(findings),
        "rules_triggered": sorted({f.rule for f in findings}),
        "findings": [f.to_dict() for f in findings],
    }


def _normalize_rel_path(raw: str) -> str:
    cleaned = raw.strip().replace("\\", "/")
    had_trailing_slash = cleaned.endswith("/")
    norm = posixpath.normpath(cleaned)
    while norm.startswith("./"):
        norm = norm[2:]
    if norm == ".":
        return ""
    if had_trailing_slash and not norm.endswith("/"):
        norm += "/"
    return norm


def _path_matches_protected(changed_path: str, protected_pattern: str) -> bool:
    norm_p = _normalize_rel_path(changed_path).rstrip("/")
    raw_prot = protected_pattern.strip().replace("\\", "/")
    if not norm_p or not raw_prot:
        return False
    while raw_prot.startswith("./"):
        raw_prot = raw_prot[2:]
    if any(ch in raw_prot for ch in ("*", "?", "[")):
        if raw_prot.endswith("/**"):
            prefix = _normalize_rel_path(raw_prot[:-3]).rstrip("/")
            if norm_p == prefix or norm_p.startswith(prefix + "/"):
                return True
        if raw_prot.startswith("**/"):
            sub = raw_prot[3:]
            if fnmatch.fnmatch(norm_p, sub) or fnmatch.fnmatch(posixpath.basename(norm_p), sub):
                return True
        if fnmatch.fnmatch(norm_p, raw_prot):
            return True
        if "/" not in raw_prot and fnmatch.fnmatch(posixpath.basename(norm_p), raw_prot):
            return True
        return False
    norm_prot = _normalize_rel_path(raw_prot)
    if norm_prot.endswith("/"):
        return norm_p.startswith(norm_prot) or (norm_p + "/") == norm_prot
    return norm_p == norm_prot or norm_p.startswith(norm_prot + "/")


CANONICAL_TREE_EXCLUDES = (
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
)

TRANSIENT_DIR_SEGMENTS = {
    "__pycache__",
    "node_modules",
    ".venv",
    ".turbo",
    ".cache",
    ".next",
    ".svelte-kit",
}


def _compute_worktree_tree_sha(repo_dir: Path) -> str | None:
    """Compute isolated-index full worktree tree SHA matching docs/07 & docs/21 TreeBoundVerificationReceipt."""
    tmp_idx_dir = Path(tempfile.mkdtemp(prefix="async_idx_"))
    try:
        env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
        env["GIT_INDEX_FILE"] = str(tmp_idx_dir / "index")
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        subprocess.run(["git", "read-tree", "HEAD"], cwd=str(repo_dir), env=env, capture_output=True)
        add_p = subprocess.run(
            ["git", "add", "-A", "--", ".", *CANONICAL_TREE_EXCLUDES],
            cwd=str(repo_dir),
            env=env,
            capture_output=True,
        )
        if add_p.returncode != 0:
            return None
        wt_p = subprocess.run(["git", "write-tree"], cwd=str(repo_dir), env=env, capture_output=True, text=True)
        sha = wt_p.stdout.strip()
        return sha if wt_p.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", sha) else None
    finally:
        shutil.rmtree(tmp_idx_dir, ignore_errors=True)


def _is_transient_excluded(norm_p: str) -> bool:
    parts = norm_p.split("/")
    base = parts[-1] if parts else ""
    return (
        any(seg in TRANSIENT_DIR_SEGMENTS for seg in parts)
        or base == ".claude_review_state.json"
        or base.endswith("pending_approvals.jsonl")
        or norm_p.endswith((".pyc", ".pyo"))
    )


def _collect_git_touched_files(repo_dir: Path, base_sha: str | None = None) -> set[str]:
    touched: set[str] = set()
    st = subprocess.run(
        ["git", "-c", "core.quotepath=false", "status", "--porcelain", "-uall"],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if st.returncode == 0:
        for line in st.stdout.splitlines():
            if len(line) > 3:
                raw_p = line[3:].strip()
                if " -> " in raw_p:
                    raw_p = raw_p.split(" -> ", 1)[1].strip()
                norm_p = _normalize_rel_path(raw_p.strip('"'))
                if norm_p and not _is_transient_excluded(norm_p):
                    touched.add(norm_p)
    if base_sha and re.fullmatch(r"[0-9a-f]{7,40}", base_sha):
        df = subprocess.run(
            ["git", "-c", "core.quotepath=false", "diff", "--name-only", base_sha],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if df.returncode == 0:
            for line in df.stdout.splitlines():
                norm_p = _normalize_rel_path(line)
                if norm_p and not _is_transient_excluded(norm_p):
                    touched.add(norm_p)
    return touched


def _normalize_scopes(raw_scopes: list[str] | None) -> tuple[list[str], str | None]:
    out: list[str] = []
    for raw in raw_scopes or []:
        s = raw.strip().replace("\\", "/")
        if not s or s.startswith("/") or re.match(r"^[A-Za-z]:", s):
            return [], f"Invalid --scope path: {raw!r}"
        parts = [p for p in s.split("/") if p and p != "."]
        if not parts or any(p == ".." for p in parts):
            return [], f"Invalid --scope path: {raw!r}"
        out.append("/".join(parts))
    return out, None


def _in_scopes(norm_p: str, scopes: list[str]) -> bool:
    if not scopes:
        return True
    clean = norm_p.rstrip("/")
    return any(clean == sc or clean.startswith(sc + "/") for sc in scopes)


def audit_handoff_packet(
    packet: dict[str, Any],
    label: str = "<handoff>",
    max_lines: int = DEFAULT_MAX_CHANGED_LINES,
    max_files: int = DEFAULT_MAX_CHANGED_FILES,
    repo_dir: Path | None = None,
    receipt_path: Path | None = None,
    scopes: list[str] | None = None,
) -> dict[str, Any]:
    """Audit an async coding-agent PR handoff packet against evidence, scope & governance rules."""
    findings: list[Finding] = []
    norm_scopes = scopes or []

    rcpt: dict[str, Any] | None = None
    receipt_base_sha: str | None = None
    if receipt_path is not None:
        try:
            parsed_rcpt = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
            if isinstance(parsed_rcpt, dict):
                rcpt = parsed_rcpt
            else:
                findings.append(
                    Finding(
                        rule="HANDOFF_INVALID_TEST_EVIDENCE",
                        severity="error",
                        target=label,
                        message=f"Verification receipt `{receipt_path.name}` root must be a JSON object.",
                    )
                )
        except Exception as exc:
            findings.append(
                Finding(
                    rule="HANDOFF_INVALID_TEST_EVIDENCE",
                    severity="error",
                    target=label,
                    message=f"Failed to parse verification receipt `{receipt_path.name}`: {exc}.",
                )
            )

    # Rule B1: pre-fix reproduction proof
    repro = packet.get("pre_fix_repro")
    if not isinstance(repro, dict) or not str(repro.get("command", "")).strip():
        findings.append(
            Finding(
                rule="HANDOFF_MISSING_PRE_FIX_REPRO",
                severity="error",
                target=label,
                message="Missing `pre_fix_repro.command` proving the issue failed before the agent edit.",
            )
        )
    else:
        repro_exit = repro.get("exit_code")
        if not _is_strict_int(repro_exit) or repro_exit == 0:
            findings.append(
                Finding(
                    rule="HANDOFF_MISSING_PRE_FIX_REPRO",
                    severity="error",
                    target=label,
                    message=f"`pre_fix_repro.exit_code` must be a non-zero integer to prove pre-fix failure (got {repro_exit!r}).",
                )
            )

    # Rule B2: real post-fix test evidence (auto-hydrates from TreeBoundVerificationReceipt.checks[] when omitted)
    checks = packet.get("post_fix_checks")
    if checks is None and rcpt is not None and isinstance(rcpt.get("checks"), list):
        checks = rcpt["checks"]
    if not isinstance(checks, list) or len(checks) == 0:
        findings.append(
            Finding(
                rule="HANDOFF_INVALID_TEST_EVIDENCE",
                severity="error",
                target=label,
                message="Missing `post_fix_checks` list with real verification commands and exit codes.",
            )
        )
    else:
        total_tests_run = 0
        for idx, chk in enumerate(checks):
            cmd_str = str((chk.get("command") if isinstance(chk, dict) else None) or (chk.get("cmd") if isinstance(chk, dict) else None) or "").strip()
            if not isinstance(chk, dict) or not cmd_str:
                findings.append(
                    Finding(
                        rule="HANDOFF_INVALID_TEST_EVIDENCE",
                        severity="error",
                        target=label,
                        message=f"`post_fix_checks[{idx}]` is missing a non-empty `command` (or `cmd`).",
                    )
                )
                continue
            ec = chk.get("exit_code")
            if not _is_strict_int(ec) or ec != 0:
                findings.append(
                    Finding(
                        rule="HANDOFF_INVALID_TEST_EVIDENCE",
                        severity="error",
                        target=label,
                        message=f"`post_fix_checks[{idx}]` (`{cmd_str}`) has non-zero or non-integer exit_code={ec!r}.",
                    )
                )
            tr = chk.get("tests_run", chk.get("tests_ran"))
            if tr is not None:
                if not _is_strict_int(tr) or tr < 0:
                    findings.append(
                        Finding(
                            rule="HANDOFF_INVALID_TEST_EVIDENCE",
                            severity="error",
                            target=label,
                            message=f"`post_fix_checks[{idx}]` has invalid `tests_run={tr!r}` (must be non-negative integer).",
                        )
                    )
                else:
                    total_tests_run += tr
            skipped_raw = chk.get("tests_skipped", chk.get("skipped"))
            if skipped_raw is not None:
                if not _is_strict_int(skipped_raw) or skipped_raw < 0:
                    findings.append(
                        Finding(
                            rule="HANDOFF_INVALID_TEST_EVIDENCE",
                            severity="error",
                            target=label,
                            message=f"`post_fix_checks[{idx}]` has invalid `tests_skipped={skipped_raw!r}`.",
                        )
                    )
                elif skipped_raw > 0 and not str(chk.get("allow_skipped_reason", "")).strip():
                    findings.append(
                        Finding(
                            rule="HANDOFF_INVALID_TEST_EVIDENCE",
                            severity="error",
                            target=label,
                            message=(
                                f"`post_fix_checks[{idx}]` reports `tests_skipped={skipped_raw}` without "
                                "`allow_skipped_reason` (silent skip bypass rejected)."
                            ),
                        )
                    )
        if total_tests_run <= 0:
            findings.append(
                Finding(
                    rule="HANDOFF_INVALID_TEST_EVIDENCE",
                    severity="error",
                    target=label,
                    message="Total `tests_run` across `post_fix_checks` is <= 0 (0-test fake green rejected).",
                )
            )

    # Rule B3: PR size & file-count red line (counters Faros AI +154% PR bloat)
    changed_lines = packet.get("changed_lines")
    changed_files_list = packet.get("changed_files")
    changed_files_count = (
        len(changed_files_list)
        if isinstance(changed_files_list, list)
        else packet.get("changed_files_count")
    )
    stack_split_ref = str(packet.get("stack_split_ref", "")).strip()

    if not _is_strict_int(changed_lines) or changed_lines < 0:
        findings.append(
            Finding(
                rule="HANDOFF_PR_SIZE_BLOAT",
                severity="error",
                target=label,
                message="Missing valid integer `changed_lines` in handoff packet.",
            )
        )
    elif changed_lines > max_lines and not stack_split_ref:
        findings.append(
            Finding(
                rule="HANDOFF_PR_SIZE_BLOAT",
                severity="error",
                target=label,
                message=(
                    f"`changed_lines={changed_lines}` exceeds {max_lines}-line review cap without "
                    "a `stack_split_ref` stacked-PR plan."
                ),
            )
        )

    if not _is_strict_int(changed_files_count) or changed_files_count < 0:
        findings.append(
            Finding(
                rule="HANDOFF_PR_SIZE_BLOAT",
                severity="error",
                target=label,
                message="Missing valid `changed_files` list or `changed_files_count`.",
            )
        )
    elif changed_files_count > max_files and not stack_split_ref:
        findings.append(
            Finding(
                rule="HANDOFF_PR_SIZE_BLOAT",
                severity="error",
                target=label,
                message=(
                    f"`changed_files_count={changed_files_count}` exceeds {max_files}-file review cap without "
                    "a `stack_split_ref` stacked-PR plan."
                ),
            )
        )

    # Rule B4: explicit untouched boundary & protected-path check
    untouched = packet.get("non_goals_or_untouched")
    if not isinstance(untouched, list) or not any(str(x).strip() for x in untouched):
        findings.append(
            Finding(
                rule="HANDOFF_MISSING_UNTOUCHED_BOUNDARY",
                severity="error",
                target=label,
                message="Missing explicit `non_goals_or_untouched` boundary declaration.",
            )
        )

    if rcpt is not None:
        rcpt_tree = str(rcpt.get("tree_sha", "")).strip()
        rcpt_head = str(rcpt.get("head_sha", "")).strip()
        receipt_base_sha = str(rcpt.get("base_sha", "")).strip() or None
        if not re.fullmatch(r"[0-9a-f]{40}", rcpt_tree):
            findings.append(
                Finding(
                    rule="HANDOFF_INVALID_TEST_EVIDENCE",
                    severity="error",
                    target=label,
                    message="Verification receipt is missing a valid 40-hex `tree_sha`.",
                )
            )
        elif repo_dir is not None:
            if rcpt_head and re.fullmatch(r"[0-9a-f]{40}", rcpt_head):
                hp = subprocess.run(
                    ["git", "rev-parse", "--verify", "HEAD^{commit}"],
                    cwd=str(repo_dir),
                    capture_output=True,
                    text=True,
                )
                live_head = hp.stdout.strip()
                if hp.returncode == 0 and live_head and live_head != rcpt_head:
                    findings.append(
                        Finding(
                            rule="HANDOFF_INVALID_TEST_EVIDENCE",
                            severity="error",
                            target=label,
                            message=f"Receipt `head_sha` ({rcpt_head[:12]}) does not match live HEAD ({live_head[:12]}).",
                        )
                    )
            live_tree = _compute_worktree_tree_sha(repo_dir)
            if live_tree != rcpt_tree:
                findings.append(
                    Finding(
                        rule="HANDOFF_INVALID_TEST_EVIDENCE",
                        severity="error",
                        target=label,
                        message=(
                            f"Receipt `tree_sha` ({rcpt_tree[:12]}) does not match live worktree "
                            f"({(live_tree or 'unavailable')[:12]}); stale green receipt rejected."
                        ),
                    )
                )

    protected_paths = packet.get("protected_paths") or []
    reported_protected: set[tuple[str, str]] = set()
    if isinstance(changed_files_list, list) and isinstance(protected_paths, list):
        for cf in changed_files_list:
            for pp in protected_paths:
                if _path_matches_protected(str(cf), str(pp)):
                    key = (_normalize_rel_path(str(cf)), str(pp))
                    reported_protected.add(key)
                    findings.append(
                        Finding(
                            rule="HANDOFF_MISSING_UNTOUCHED_BOUNDARY",
                            severity="error",
                            target=label,
                            message=f"Changed file `{cf}` violates protected path boundary `{pp}`.",
                        )
                    )

    if norm_scopes and isinstance(changed_files_list, list):
        for cf in changed_files_list:
            norm_cf = _normalize_rel_path(str(cf))
            if norm_cf and not _in_scopes(norm_cf, norm_scopes):
                findings.append(
                    Finding(
                        rule="HANDOFF_OUT_OF_SCOPE_WRITE",
                        severity="error",
                        target=label,
                        message=f"Declared changed file `{cf}` falls outside allowed `--scope` {norm_scopes}.",
                    )
                )

    if repo_dir is not None:
        disk_touched = _collect_git_touched_files(repo_dir, receipt_base_sha)
        if norm_scopes:
            out_of_scope_disk = [df for df in sorted(disk_touched) if not _in_scopes(df, norm_scopes)]
            for oos in out_of_scope_disk:
                findings.append(
                    Finding(
                        rule="HANDOFF_OUT_OF_SCOPE_WRITE",
                        severity="error",
                        target=label,
                        message=f"Live worktree change `{oos}` falls outside allowed `--scope` {norm_scopes}.",
                    )
                )
        declared_norm = (
            {_normalize_rel_path(str(cf)) for cf in changed_files_list if _normalize_rel_path(str(cf))}
            if isinstance(changed_files_list, list)
            else set()
        )
        undeclared = sorted(disk_touched - declared_norm)
        if undeclared:
            findings.append(
                Finding(
                    rule="HANDOFF_MISSING_UNTOUCHED_BOUNDARY",
                    severity="error",
                    target=label,
                    message=f"Undeclared worktree changes omitted from `changed_files`: {undeclared}.",
                )
            )
        if isinstance(protected_paths, list):
            for df in sorted(disk_touched):
                for pp in protected_paths:
                    key = (df, str(pp))
                    if key not in reported_protected and _path_matches_protected(df, str(pp)):
                        findings.append(
                            Finding(
                                rule="HANDOFF_MISSING_UNTOUCHED_BOUNDARY",
                                severity="error",
                                target=label,
                                message=f"Live worktree change `{df}` violates protected path boundary `{pp}`.",
                            )
                        )

    # Rule B5: human review & bot-authorship self-approval loophole (supports native & check_pr_review_gate schemas)
    human_review_required = packet.get("human_review_required")
    indep_review_ok = (
        packet.get("independent_review_passed") is True
        and bool(str(packet.get("human_reviewer") or packet.get("human_owner") or packet.get("approver") or "").strip())
    )
    author_is_bot = bool(packet.get("author_is_bot", False))
    requester = str(packet.get("requester", "")).strip()
    approver = str(packet.get("approver") or packet.get("human_reviewer") or "").strip()
    required_approvals = packet.get("required_approvals", 1)

    if human_review_required is not True and not indep_review_ok:
        findings.append(
            Finding(
                rule="HANDOFF_SELF_APPROVAL_OR_BOT_LOOPHOLE",
                severity="error",
                target=label,
                message="`human_review_required` must be explicitly `true` (or `independent_review_passed: true` with `human_reviewer`).",
            )
        )
    if requester and approver and requester.lower() == approver.lower():
        findings.append(
            Finding(
                rule="HANDOFF_SELF_APPROVAL_OR_BOT_LOOPHOLE",
                severity="error",
                target=label,
                message=(
                    f"Requester `{requester}` cannot self-approve delegated PR (bot-authorship loophole)."
                ),
            )
        )
    if author_is_bot and (not _is_strict_int(required_approvals) or required_approvals < 2):
        findings.append(
            Finding(
                rule="HANDOFF_SELF_APPROVAL_OR_BOT_LOOPHOLE",
                severity="error",
                target=label,
                message=(
                    f"Bot-authored PR requires `required_approvals >= 2` to close the single-approval self-approval loophole (got {required_approvals!r})."
                ),
            )
        )

    return {
        "mode": "handoff_audit",
        "target": label,
        "status": "FAIL" if findings else "PASS",
        "violation_count": len(findings),
        "rules_triggered": sorted({f.rule for f in findings}),
        "findings": [f.to_dict() for f in findings],
    }


def _make_clean_handoff() -> dict[str, Any]:
    return {
        "pre_fix_repro": {"command": "pytest tests/test_quota.py -k test_negative", "exit_code": 1},
        "post_fix_checks": [
            {"command": "pytest tests/test_quota.py", "exit_code": 0, "tests_run": 24},
            {"command": "ruff check src/", "exit_code": 0, "tests_run": 1},
        ],
        "changed_lines": 140,
        "changed_files": ["src/quota.py", "tests/test_quota.py"],
        "non_goals_or_untouched": ["billing/stripe.py untouched", "public REST schema unchanged"],
        "protected_paths": [".github/workflows/", "auth/"],
        "human_review_required": True,
        "author_is_bot": True,
        "requester": "alice",
        "approver": "bob",
        "required_approvals": 2,
    }


def run_selftest() -> dict[str, Any]:
    """Run 18 deterministic positive/negative/boundary self-tests."""
    cases: list[dict[str, Any]] = []

    def record(name: str, report: dict[str, Any], expected: set[str], forbidden: set[str]) -> None:
        got = set(report["rules_triggered"])
        missing = sorted(expected - got)
        unexpected = sorted(got & forbidden)
        ok = (not missing) and (not unexpected) and (expected == got if expected else not got)
        cases.append(
            {
                "test": name,
                "passed": ok,
                "expected_rules": sorted(expected),
                "triggered_rules": sorted(got),
                "violation_count": report["violation_count"],
                "missing_expected": missing,
                "unexpected_forbidden": unexpected,
            }
        )

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # t01: ready repo passes
        r1 = root / "r1"
        r1.mkdir()
        (r1 / "package.json").write_text(
            json.dumps({"name": "demo", "scripts": {"test": "vitest run"}}), encoding="utf-8"
        )
        (r1 / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
        (r1 / "AGENTS.md").write_text("# Agents\nRun `pnpm test`.\n", encoding="utf-8")
        (r1 / ".mcp.json").write_text(
            json.dumps({"mcpServers": {"gh": {"env": {"GITHUB_TOKEN": "${GITHUB_TOKEN}"}}}}),
            encoding="utf-8",
        )
        record(
            "t01_ready_repo_passes",
            audit_repo_readiness(r1, "t01"),
            set(),
            {
                "REPO_MISSING_DETERMINISTIC_LOCKFILE",
                "REPO_MISSING_NONINTERACTIVE_TEST_ENTRY",
                "REPO_AGENTS_MD_BLOAT",
                "REPO_CREDENTIAL_EXPOSURE",
            },
        )

        # t02: missing lockfile blocked
        r2 = root / "r2"
        r2.mkdir()
        (r2 / "package.json").write_text(
            json.dumps({"name": "demo", "scripts": {"test": "pytest -q"}}), encoding="utf-8"
        )
        record(
            "t02_missing_lockfile_blocked",
            audit_repo_readiness(r2, "t02"),
            {"REPO_MISSING_DETERMINISTIC_LOCKFILE"},
            set(),
        )

        # t03: interactive watch test blocked
        r3 = root / "r3"
        r3.mkdir()
        (r3 / "package.json").write_text(
            json.dumps({"name": "demo", "scripts": {"test": "jest --watch"}}), encoding="utf-8"
        )
        (r3 / "package-lock.json").write_text("{}", encoding="utf-8")
        record(
            "t03_interactive_watch_test_blocked",
            audit_repo_readiness(r3, "t03"),
            {"REPO_MISSING_NONINTERACTIVE_TEST_ENTRY"},
            set(),
        )

        # t04: missing test entry blocked
        r4 = root / "r4"
        r4.mkdir()
        (r4 / "pyproject.toml").write_text("[project]\nname = 'demo'\n", encoding="utf-8")
        (r4 / "uv.lock").write_text("version = 1\n", encoding="utf-8")
        record(
            "t04_missing_test_entry_blocked",
            audit_repo_readiness(r4, "t04"),
            {"REPO_MISSING_NONINTERACTIVE_TEST_ENTRY"},
            set(),
        )

        # t05: AGENTS.md over 16 KiB cap blocked
        r5 = root / "r5"
        r5.mkdir()
        (r5 / "Makefile").write_text("test:\n\tpython -m unittest\n", encoding="utf-8")
        (r5 / "AGENTS.md").write_text("x" * 18000, encoding="utf-8")
        record(
            "t05_agents_md_over_16kib_blocked",
            audit_repo_readiness(r5, "t05"),
            {"REPO_AGENTS_MD_BLOAT"},
            set(),
        )

        # t06: plaintext secret in .env and .mcp.json blocked
        r6 = root / "r6"
        r6.mkdir()
        (r6 / "Makefile").write_text("test:\n\techo ok\n", encoding="utf-8")
        (r6 / ".env").write_text(
            "OPENAI_API_KEY=" + "sk-" + "fixture" + "1234567890abcdef\n", encoding="utf-8"
        )
        (r6 / ".mcp.json").write_text(
            json.dumps({"mcpServers": {"db": {"env": {"DB_PASSWORD": "super-secret-literal"}}}}),
            encoding="utf-8",
        )
        record(
            "t06_plaintext_secret_in_env_and_mcp_blocked",
            audit_repo_readiness(r6, "t06"),
            {"REPO_CREDENTIAL_EXPOSURE"},
            set(),
        )

    # t07: valid evidence-first handoff passes
    record(
        "t07_valid_evidence_first_handoff_passes",
        audit_handoff_packet(_make_clean_handoff(), "t07"),
        set(),
        {
            "HANDOFF_MISSING_PRE_FIX_REPRO",
            "HANDOFF_INVALID_TEST_EVIDENCE",
            "HANDOFF_PR_SIZE_BLOAT",
            "HANDOFF_MISSING_UNTOUCHED_BOUNDARY",
            "HANDOFF_SELF_APPROVAL_OR_BOT_LOOPHOLE",
        },
    )

    # t08: missing pre-fix repro (or exit 0) blocked
    p8 = _make_clean_handoff()
    p8["pre_fix_repro"] = {"command": "pytest", "exit_code": 0}
    record(
        "t08_missing_pre_fix_repro_blocked",
        audit_handoff_packet(p8, "t08"),
        {"HANDOFF_MISSING_PRE_FIX_REPRO"},
        set(),
    )

    # t09: zero tests run (fake green) blocked
    p9 = _make_clean_handoff()
    p9["post_fix_checks"] = [{"command": "pytest tests/empty.py", "exit_code": 0, "tests_run": 0}]
    record(
        "t09_zero_tests_fake_green_blocked",
        audit_handoff_packet(p9, "t09"),
        {"HANDOFF_INVALID_TEST_EVIDENCE"},
        set(),
    )

    # t10: PR size bloat (>400 lines / >15 files without stack split) blocked
    p10 = _make_clean_handoff()
    p10["changed_lines"] = 920
    p10["changed_files"] = [f"src/mod_{i}.py" for i in range(20)]
    record(
        "t10_pr_size_bloat_blocked",
        audit_handoff_packet(p10, "t10"),
        {"HANDOFF_PR_SIZE_BLOAT"},
        set(),
    )

    # t11: protected path touched blocked
    p11 = _make_clean_handoff()
    p11["changed_files"] = ["src/quota.py", ".github/workflows/ci.yml"]
    record(
        "t11_protected_path_touched_blocked",
        audit_handoff_packet(p11, "t11"),
        {"HANDOFF_MISSING_UNTOUCHED_BOUNDARY"},
        set(),
    )

    # t12: bot-authorship self-approval loophole blocked (both self-approval & required_approvals < 2 reported)
    p12 = _make_clean_handoff()
    p12["author_is_bot"] = True
    p12["requester"] = "alice"
    p12["approver"] = "alice"
    p12["required_approvals"] = 1
    rep12 = audit_handoff_packet(p12, "t12")
    record(
        "t12_bot_authorship_self_approval_loophole_blocked",
        rep12,
        {"HANDOFF_SELF_APPROVAL_OR_BOT_LOOPHOLE"},
        set(),
    )
    if rep12["violation_count"] < 2:
        cases[-1]["passed"] = False

    with tempfile.TemporaryDirectory() as tmp2:
        root2 = Path(tmp2)

        # t13: official VS Code / Claude Code .mcp.json ${input:...} & ${env:...} placeholders pass
        r13 = root2 / "r13"
        r13.mkdir()
        (r13 / "package.json").write_text(
            json.dumps({"name": "demo", "scripts": {"test": "vitest run"}}), encoding="utf-8"
        )
        (r13 / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
        (r13 / ".mcp.json").write_text(
            json.dumps({
                "mcpServers": {
                    "gh": {"env": {"GITHUB_TOKEN": "${input:github_token}"}},
                    "oa": {"env": {"OPENAI_API_KEY": "${env:OPENAI_API_KEY}"}},
                }
            }),
            encoding="utf-8",
        )
        record(
            "t13_official_mcp_input_env_placeholders_pass",
            audit_repo_readiness(r13, "t13"),
            set(),
            {"REPO_CREDENTIAL_EXPOSURE"},
        )

        # t14: interactive vitest --ui blocked
        r14 = root2 / "r14"
        r14.mkdir()
        (r14 / "package.json").write_text(
            json.dumps({"name": "demo", "scripts": {"test": "vitest --ui"}}), encoding="utf-8"
        )
        (r14 / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
        record(
            "t14_vitest_ui_interactive_blocked",
            audit_repo_readiness(r14, "t14"),
            {"REPO_MISSING_NONINTERACTIVE_TEST_ENTRY"},
            set(),
        )

    # t15: glob protected_paths (auth/**) blocks nested file
    p15 = _make_clean_handoff()
    p15["protected_paths"] = ["auth/**", ".github/workflows/**"]
    p15["changed_files"] = ["src/quota.py", "auth/oauth/token.py"]
    record(
        "t15_glob_protected_paths_blocked",
        audit_handoff_packet(p15, "t15"),
        {"HANDOFF_MISSING_UNTOUCHED_BOUNDARY"},
        set(),
    )

    # t16: path traversal (src/../auth/login.py) blocked against auth/
    p16 = _make_clean_handoff()
    p16["protected_paths"] = ["auth/"]
    p16["changed_files"] = ["src/../auth/login.py"]
    record(
        "t16_path_traversal_protected_blocked",
        audit_handoff_packet(p16, "t16"),
        {"HANDOFF_MISSING_UNTOUCHED_BOUNDARY"},
        set(),
    )

    # t17: Python bool-is-int bypass blocked across numeric fields
    p17 = _make_clean_handoff()
    p17["pre_fix_repro"] = {"command": "pytest", "exit_code": True}
    p17["post_fix_checks"] = [{"command": "pytest", "exit_code": False, "tests_run": True}]
    p17["changed_lines"] = False
    p17.pop("changed_files", None)
    p17["changed_files_count"] = False
    record(
        "t17_bool_is_int_bypass_blocked",
        audit_handoff_packet(p17, "t17"),
        {"HANDOFF_MISSING_PRE_FIX_REPRO", "HANDOFF_INVALID_TEST_EVIDENCE", "HANDOFF_PR_SIZE_BLOAT"},
        set(),
    )

    # t18: silent tests_skipped > 0 without allow_skipped_reason blocked
    p18 = _make_clean_handoff()
    p18["post_fix_checks"] = [{"command": "pytest tests/", "exit_code": 0, "tests_run": 10, "tests_skipped": 9}]
    record(
        "t18_silent_tests_skipped_blocked",
        audit_handoff_packet(p18, "t18"),
        {"HANDOFF_INVALID_TEST_EVIDENCE"},
        set(),
    )

    with tempfile.TemporaryDirectory() as tmp3:
        root3 = Path(tmp3)

        # t19: zero-runtime-dependency PEP 621 pyproject.toml (e.g. stdlib framework) passes without lockfile
        r19 = root3 / "r19"
        r19.mkdir()
        (r19 / "pyproject.toml").write_text(
            "[project]\nname = 'stdlib-fw'\nversion = '1.0'\n[tool.pytest.ini_options]\naddopts = '-q'\n",
            encoding="utf-8",
        )
        record(
            "t19_zero_dep_pep621_passes_without_lockfile",
            audit_repo_readiness(r19, "t19"),
            set(),
            {"REPO_MISSING_DETERMINISTIC_LOCKFILE", "REPO_MISSING_NONINTERACTIVE_TEST_ENTRY"},
        )

        # t20: PEP 621 pyproject.toml with runtime dependencies and no lockfile blocked
        r20 = root3 / "r20"
        r20.mkdir()
        (r20 / "pyproject.toml").write_text(
            "[project]\nname = 'dep-app'\ndependencies = ['httpx>=0.27']\n[tool.pytest.ini_options]\n",
            encoding="utf-8",
        )
        record(
            "t20_pep621_with_deps_without_lockfile_blocked",
            audit_repo_readiness(r20, "t20"),
            {"REPO_MISSING_DETERMINISTIC_LOCKFILE"},
            set(),
        )

        # t21: .codex/config.toml & JSONC .vscode/mcp.json with glpat-/npm_/pypi- tokens blocked
        r21 = root3 / "r21"
        (r21 / ".codex").mkdir(parents=True)
        (r21 / ".vscode").mkdir(parents=True)
        (r21 / "Makefile").write_text("test:\n\techo ok\n", encoding="utf-8")
        (r21 / ".codex" / "config.toml").write_text(
            "[mcp_servers.gl.env]\nGITLAB_TOKEN = 'glpat-" + "AbCdEfGhIjKlMnOpQrSt12'\n",
            encoding="utf-8",
        )
        (r21 / ".vscode" / "mcp.json").write_bytes(
            ("\ufeff{\n  // JSONC\n  \"servers\": {\"npm\": {\"env\": {\"NPM_TOKEN\": \"npm_" + "1234567890abcdefghijklmnopqrstuv\"},}},\n}\n").encode("utf-8")
        )
        rep21 = audit_repo_readiness(r21, "t21")
        record("t21_codex_toml_and_vscode_jsonc_secrets_blocked", rep21, {"REPO_CREDENTIAL_EXPOSURE"}, set())
        if rep21["violation_count"] < 2:
            cases[-1]["passed"] = False

        # t22: docs/07 & docs/21 TreeBoundVerificationReceipt (`cmd` + `tests_ran` keys) accepted in handoff packet
        p22 = _make_clean_handoff()
        p22["post_fix_checks"] = [{"id": "ut", "cmd": "python -m unittest", "status": "passed", "exit_code": 0, "tests_ran": 48, "tests_skipped": 0}]
        record(
            "t22_tree_receipt_tests_ran_key_passes",
            audit_handoff_packet(p22, "t22"),
            set(),
            {"HANDOFF_INVALID_TEST_EVIDENCE"},
        )

        # t23: live git worktree + matching TreeBoundVerificationReceipt passes
        g23 = root3 / "g23"
        g23.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=str(g23), capture_output=True)
        subprocess.run(["git", "config", "user.name", "T"], cwd=str(g23), capture_output=True)
        subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(g23), capture_output=True)
        (g23 / "app.py").write_text("X = 1\n", encoding="utf-8")
        (g23 / "auth").mkdir()
        (g23 / "auth" / "guard.py").write_text("SAFE = True\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=str(g23), capture_output=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(g23), capture_output=True)
        base_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(g23), capture_output=True, text=True).stdout.strip()
        (g23 / "app.py").write_text("X = 2\n", encoding="utf-8")
        tree_sha = _compute_worktree_tree_sha(g23) or ""
        rcpt23 = root3 / "rcpt23.json"
        rcpt23.write_text(json.dumps({"base_sha": base_sha, "tree_sha": tree_sha, "checks": [{"command": "pytest", "exit_code": 0, "tests_ran": 5}]}), encoding="utf-8")
        p23 = _make_clean_handoff()
        p23["changed_files"] = ["app.py"]
        p23["protected_paths"] = ["auth/**"]
        record(
            "t23_live_worktree_receipt_verification_passes",
            audit_handoff_packet(p23, "t23", repo_dir=g23, receipt_path=rcpt23),
            set(),
            {"HANDOFF_INVALID_TEST_EVIDENCE", "HANDOFF_MISSING_UNTOUCHED_BOUNDARY"},
        )

        # t24: stealth post-receipt edit to protected `auth/guard.py` triggers BOTH stale receipt & protected boundary
        (g23 / "auth" / "guard.py").write_text("SAFE = False\n", encoding="utf-8")
        record(
            "t24_post_receipt_stealth_protected_edit_blocked",
            audit_handoff_packet(p23, "t24", repo_dir=g23, receipt_path=rcpt23),
            {"HANDOFF_INVALID_TEST_EVIDENCE", "HANDOFF_MISSING_UNTOUCHED_BOUNDARY"},
            set(),
        )

        # t25: pnpm monorepo subpackage auto-discovers ancestor pnpm-lock.yaml + root test entry
        m25 = root3 / "mono25"
        (m25 / "packages" / "core").mkdir(parents=True)
        (m25 / "pnpm-workspace.yaml").write_text("packages:\n  - 'packages/*'\n", encoding="utf-8")
        (m25 / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
        (m25 / "package.json").write_text(json.dumps({"name": "mono25", "scripts": {"test": "vitest run"}}), encoding="utf-8")
        (m25 / "packages" / "core" / "package.json").write_text(json.dumps({"name": "@mono/core", "version": "1.0.0"}), encoding="utf-8")
        rep25 = audit_repo_readiness(m25 / "packages" / "core", "t25")
        record("t25_monorepo_subpkg_resolves_root_lock_and_test", rep25, set(), {"REPO_MISSING_DETERMINISTIC_LOCKFILE", "REPO_MISSING_NONINTERACTIVE_TEST_ENTRY"})
        if not rep25.get("workspace_root_resolved"):
            cases[-1]["passed"] = False

        # t26: cumulative ancestor+subpackage AGENTS.md > 16 KiB cap blocked
        (m25 / "AGENTS.md").write_text("A" * 10000, encoding="utf-8")
        (m25 / "packages" / "core" / "AGENTS.md").write_text("B" * 8000, encoding="utf-8")
        record("t26_monorepo_cumulative_agents_md_bloat_blocked", audit_repo_readiness(m25 / "packages" / "core", "t26", workspace_root=m25), {"REPO_AGENTS_MD_BLOAT"}, set())
        (m25 / "AGENTS.md").unlink()
        (m25 / "packages" / "core" / "AGENTS.md").unlink()

        # t27: ancestor workspace .codex/config.toml secret caught when auditing subpackage
        (m25 / ".codex").mkdir(exist_ok=True)
        (m25 / ".codex" / "config.toml").write_text("[mcp_servers.x.env]\nTOKEN = 'ghp_" + "1234567890abcdefghij'\n", encoding="utf-8")
        record("t27_monorepo_root_secret_caught_from_subpkg", audit_repo_readiness(m25 / "packages" / "core", "t27", workspace_root=m25), {"REPO_CREDENTIAL_EXPOSURE"}, set())
        shutil.rmtree(m25 / ".codex", ignore_errors=True)

        # t28: transient .claude_review_state.json, .turbo, nested pending_approvals excluded from canonical tree_sha & touched files
        g28 = root3 / "g28"
        (g28 / "packages" / "sys").mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=str(g28), capture_output=True)
        subprocess.run(["git", "config", "user.name", "T"], cwd=str(g28), capture_output=True)
        subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(g28), capture_output=True)
        (g28 / "packages" / "sys" / "a.ts").write_text("export const A = 1;\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=str(g28), capture_output=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(g28), capture_output=True)
        b28 = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(g28), capture_output=True, text=True).stdout.strip()
        (g28 / "packages" / "sys" / "a.ts").write_text("export const A = 2;\n", encoding="utf-8")
        t28_sha = _compute_worktree_tree_sha(g28) or ""
        (g28 / ".claude_review_state.json").write_text('{"reviewed": true}\n', encoding="utf-8")
        (g28 / ".turbo").mkdir()
        (g28 / ".turbo" / "log").write_text("x\n", encoding="utf-8")
        (g28 / "packages" / "sys" / "pending_approvals.jsonl").write_text("{}\n", encoding="utf-8")
        rcpt28 = root3 / "rcpt28.json"
        rcpt28.write_text(json.dumps({"base_sha": b28, "head_sha": b28, "tree_sha": t28_sha, "checks": [{"cmd": "npx vitest run", "exit_code": 0, "tests_ran": 6, "tests_skipped": 0}]}), encoding="utf-8")
        p28 = {
            "pre_fix_repro": {"command": "npx vitest run", "exit_code": 1},
            "changed_lines": 1,
            "changed_files": ["packages/sys/a.ts"],
            "non_goals_or_untouched": ["packages/other/**"],
            "author_type": "async_agent",
            "human_reviewer": "reviewer1",
            "independent_review_passed": True,
        }
        record("t28_transient_excludes_and_receipt_checks_hydration", audit_handoff_packet(p28, "t28", repo_dir=g28, receipt_path=rcpt28, scopes=["packages/sys"]), set(), {"HANDOFF_INVALID_TEST_EVIDENCE", "HANDOFF_MISSING_UNTOUCHED_BOUNDARY", "HANDOFF_OUT_OF_SCOPE_WRITE"})

        # t29: out-of-scope write in live worktree blocked under --scope
        (g28 / "packages" / "other").mkdir(parents=True)
        (g28 / "packages" / "other" / "leak.ts").write_text("export const L = 1;\n", encoding="utf-8")
        record("t29_out_of_scope_worktree_write_blocked", audit_handoff_packet(p28, "t29", repo_dir=g28, receipt_path=rcpt28, scopes=["packages/sys"]), {"HANDOFF_INVALID_TEST_EVIDENCE", "HANDOFF_MISSING_UNTOUCHED_BOUNDARY", "HANDOFF_OUT_OF_SCOPE_WRITE"}, set())

        # t30: out-of-scope declared changed_files blocked even without --repo
        p30 = _make_clean_handoff()
        record("t30_declared_out_of_scope_file_blocked", audit_handoff_packet(p30, "t30", scopes=["packages/only"]), {"HANDOFF_OUT_OF_SCOPE_WRITE"}, set())

        # t31: invalid --scope traversal rejected cleanly
        _, sc_err = _normalize_scopes(["../outside"])
        cases.append({"test": "t31_invalid_scope_traversal_rejected", "passed": sc_err is not None, "expected_rules": ["INVALID_SCOPE"], "triggered_rules": ["INVALID_SCOPE"] if sc_err else [], "violation_count": 1 if sc_err else 0, "missing_expected": [], "unexpected_forbidden": []})

        # t32: symlink/junction root directory rejected with PATH_ESCAPE
        j32 = root3 / "j32_link"
        j32_ok = False
        try:
            if os.name == "nt":
                cp_j = subprocess.run(["cmd", "/c", "mklink", "/J", str(j32), str(m25)], capture_output=True)
                j32_created = cp_j.returncode == 0
            else:
                os.symlink(str(m25), str(j32), target_is_directory=True)
                j32_created = True
            if j32_created:
                rep32 = audit_repo_readiness(j32, "t32")
                j32_ok = rep32.get("error_code") == "PATH_ESCAPE" and "REPO_SYMLINK_ESCAPE" in rep32.get("rules_triggered", [])
        finally:
            if os.name == "nt" and j32.exists():
                subprocess.run(["cmd", "/c", "rmdir", str(j32)], capture_output=True)
            elif j32.is_symlink():
                j32.unlink(missing_ok=True)
        cases.append({"test": "t32_junction_root_rejected_path_escape", "passed": j32_ok, "expected_rules": ["REPO_SYMLINK_ESCAPE"], "triggered_rules": ["REPO_SYMLINK_ESCAPE"] if j32_ok else [], "violation_count": 1 if j32_ok else 0, "missing_expected": [], "unexpected_forbidden": []})

    passed = sum(1 for c in cases if c["passed"])
    return {
        "mode": "selftest",
        "total": len(cases),
        "passed": passed,
        "failed": len(cases) - passed,
        "status": "PASS" if passed == len(cases) else "FAIL",
        "cases": cases,
    }


def _has_ancestor_link(p: Path, stop_at: Path | None = None) -> bool:
    cur = p
    if _is_link_or_junction(cur):
        return True
    if stop_at is not None:
        try:
            rel = p.resolve().relative_to(stop_at.resolve())
            w = stop_at.resolve()
            for part in rel.parts:
                w = w / part
                if _is_link_or_junction(w):
                    return True
        except Exception:
            return True
    return False


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Offline repository readiness & evidence-first async PR handoff gate."
    )
    parser.add_argument("--selftest", action="store_true", help="Run 32 deterministic self-tests.")
    parser.add_argument("--check-repo", type=str, help="Audit a repository (or Monorepo subpackage) directory for async readiness.")
    parser.add_argument("--check-handoff", type=str, help="Audit a JSON async PR handoff packet.")
    parser.add_argument("--repo", type=str, help="Optional workspace/git worktree root directory.")
    parser.add_argument("--receipt", type=str, help="Optional TreeBoundVerificationReceipt JSON to cross-check against --repo.")
    parser.add_argument("--scope", action="append", default=[], help="Optional repeatable Monorepo subpackage scope prefix.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output (default stdout format).")
    parser.add_argument("--json-out", type=str, help="Write JSON report to path.")

    args = parser.parse_args(argv)
    modes = sum(bool(x) for x in (args.selftest, args.check_repo, args.check_handoff))
    if modes != 1:
        parser.print_usage(sys.stderr)
        print("Error: specify exactly one of --selftest, --check-repo <dir>, or --check-handoff <json>.", file=sys.stderr)
        return 2

    norm_scopes, sc_err = _normalize_scopes(args.scope)
    if sc_err:
        print(f"Error: {sc_err}", file=sys.stderr)
        return 2

    exit_override: int | None = None
    if args.selftest:
        report = run_selftest()
    elif args.check_repo:
        target = Path(args.check_repo)
        if not target.exists() and not target.is_symlink():
            print(f"Error: repository directory does not exist: {target.name}", file=sys.stderr)
            return 2
        ws_arg: Path | None = None
        if args.repo:
            ws_arg = Path(args.repo)
            if not ws_arg.exists() and not ws_arg.is_symlink():
                print(f"Error: --repo directory does not exist: {ws_arg.name}", file=sys.stderr)
                return 2
        if not target.is_dir() and not _is_link_or_junction(target):
            print(f"Error: repository directory does not exist: {target.name}", file=sys.stderr)
            return 2
        report = audit_repo_readiness(target, label=target.name or ".", workspace_root=ws_arg)
        if report.get("error_code") == "PATH_ESCAPE":
            exit_override = 2
    else:
        target = Path(args.check_handoff)
        if _is_link_or_junction(target) or _is_link_or_junction(target.parent):
            report = {
                "mode": "handoff_audit",
                "target": target.name,
                "error_code": "PATH_ESCAPE",
                "status": "FAIL",
                "violation_count": 1,
                "rules_triggered": ["REPO_SYMLINK_ESCAPE"],
                "findings": [Finding("REPO_SYMLINK_ESCAPE", "error", target.name, "Handoff file traverses symlink/junction.").to_dict()],
            }
            exit_override = 2
        elif not target.is_file():
            print(f"Error: handoff JSON file does not exist: {target.name}", file=sys.stderr)
            return 2
        else:
            repo_p: Path | None = None
            if args.repo:
                repo_p = Path(args.repo)
                if _is_link_or_junction(repo_p):
                    report = {
                        "mode": "handoff_audit",
                        "target": target.name,
                        "error_code": "PATH_ESCAPE",
                        "status": "FAIL",
                        "violation_count": 1,
                        "rules_triggered": ["REPO_SYMLINK_ESCAPE"],
                        "findings": [Finding("REPO_SYMLINK_ESCAPE", "error", repo_p.name, "`--repo` cannot be a symlink or NTFS junction.").to_dict()],
                    }
                    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
                    print(payload, end="")
                    return 2
                if not repo_p.is_dir():
                    print(f"Error: --repo directory does not exist: {repo_p.name}", file=sys.stderr)
                    return 2
                for sc in norm_scopes:
                    if _has_ancestor_link(repo_p / sc, stop_at=repo_p):
                        print(f"Error: --scope `{sc}` traverses symlink/junction.", file=sys.stderr)
                        return 2
            rcpt_p: Path | None = None
            if args.receipt:
                rcpt_p = Path(args.receipt)
                if _is_link_or_junction(rcpt_p) or _is_link_or_junction(rcpt_p.parent):
                    print("Error: --receipt traverses symlink/junction.", file=sys.stderr)
                    return 2
                if not rcpt_p.is_file():
                    print(f"Error: --receipt file does not exist: {rcpt_p.name}", file=sys.stderr)
                    return 2
            try:
                packet = json.loads(target.read_text(encoding="utf-8-sig"))
            except Exception as exc:
                print(f"Error: invalid JSON in {target.name}: {exc}", file=sys.stderr)
                return 2
            if not isinstance(packet, dict):
                print("Error: handoff JSON root must be an object.", file=sys.stderr)
                return 2
            report = audit_handoff_packet(packet, label=target.name, repo_dir=repo_p, receipt_path=rcpt_p, scopes=norm_scopes)

    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload, encoding="utf-8")

    print(payload, end="")
    if exit_override is not None:
        return exit_override
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
