#!/usr/bin/env python3
"""Offline audit gate for coding-agent cross-session memory rot, 200-line/25KB silent truncation,
secret leakage, dead workspace path references, and contradictory rules.

Zero third-party dependencies (Python 3.11+ stdlib only).
Works identically under normal `python` and `python -O` (no `assert` used for checks).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

DEFAULT_MAX_LINES = 200
DEFAULT_MAX_BYTES = 25_600  # 25 KB (Claude Code MEMORY.md startup cap)
SOFT_WARNING_RATIO = 0.85

SECRET_PATTERNS = (
    ("Anthropic API key", re.compile(r"sk-ant-[A-Za-z0-9_\-]{12,}")),
    ("OpenAI/API key", re.compile(r"sk-(?:proj-|live-|test-)?[A-Za-z0-9_\-]{16,}")),
    ("GitHub token", re.compile(r"gh[pousr]_[A-Za-z0-9]{16,}")),
    ("AWS Access Key ID", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("Slack token", re.compile(r"xox[baprs]-[A-Za-z0-9\-]{12,}")),
    ("Google API key", re.compile(r"AIza[0-9A-Za-z_\-]{20,}")),
    ("GitLab token", re.compile(r"glpat-[A-Za-z0-9_\-=]{20,}")),
    ("npm access token", re.compile(r"npm_[A-Za-z0-9]{30,}")),
    ("PyPI API token", re.compile(r"pypi-[A-Za-z0-9_\-]{20,}")),
    ("Private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("Inline secret assignment", re.compile(r"(?:password|passwd|api_key|secret_key|access_token)\s*[:=]\s*['\"]?[A-Za-z0-9_\-!@#$%^&*]{12,}['\"]?", re.IGNORECASE)),
)

PLACEHOLDER_IGNORE_RE = re.compile(
    r"(?:proxy-managed|placeholder|example|dummy|redacted|<[^>]+>|\$\{(?:(?:env|input):[A-Za-z0-9_.\-]+|[A-Z0-9_]+)\})",
    re.IGNORECASE,
)

FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
INLINE_CODE_RE = re.compile(r"(`+)([^`]*?)\1")
DOUBLE_BACKTICK_RE = re.compile(r"(`{2,}).*?\1")

MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
MD_LINK_LABEL_STRIP_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]*)\)")

SKIP_MEMORY_DIRS = frozenset({
    ".git",
    "node_modules",
    ".svelte-kit",
    "dist",
    "build",
    ".next",
    ".nuxt",
    ".turbo",
    ".cache",
    ".output",
    "coverage",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
})

AGENT_DOC_FILENAMES = frozenset({
    "MEMORY.md",
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "COPILOT.md",
    "SKILL.md",
})

AGENT_DOC_PREFIXES = (
    ".agents/",
    ".claude/",
    ".codex/",
    ".cursor/",
    ".gemini/",
)

BACKTICK_PATH_RE = re.compile(
    r"`((?:[A-Za-z0-9_.\-]+|\.\.)(?:/(?:[A-Za-z0-9_.\-]+|\.\.))*\.(?:py|ts|tsx|js|jsx|mjs|cjs|go|rs|java|kt|rb|php|sh|ps1|json|yaml|yml|toml|md|sql|css|html))"
    r"(?::L?(\d+)(?:-\d+)?)?(?:#([A-Za-z_$][A-Za-z0-9_$]*))?`"
)

DIRECTIVE_SUBJECT_POS_RE = re.compile(
    r"(?:\balways\s+use\b|\bmust\s+use\b|\bprefer\s+using\b|\bprefer\b|\buse\s+only\b|始终使用|必须使用|优先使用|统一使用)\s*[:：]?\s*`([A-Za-z0-9_.\-/]{2,64})`",
    re.IGNORECASE,
)

DIRECTIVE_SUBJECT_NEG_RE = re.compile(
    r"(?:\bnever\s+use\b|\bdo\s+not\s+use\b|\bdon't\s+use\b|\bavoid\s+using\b|\bavoid\b|\bforbid\b|\bdeprecated\b|禁止使用|不要使用|禁用|严禁使用|弃用)\s*[:：]?\s*`([A-Za-z0-9_.\-/]{2,64})`",
    re.IGNORECASE,
)

BLOCKING_SEVERITIES = frozenset({"CRITICAL", "HIGH"})


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str  # CRITICAL | HIGH | MEDIUM | INFO
    location: str
    message: str
    action: str


def _is_link_or_junction(path: Path) -> bool:
    is_junc = getattr(os.path, "isjunction", None)
    return path.is_symlink() or (is_junc is not None and bool(is_junc(path)))


def _has_link_component(root: Path, candidate: Path) -> bool:
    cur = root
    try:
        rel_parts = candidate.relative_to(root).parts
    except ValueError:
        return True
    for part in rel_parts:
        cur = cur / part
        if _is_link_or_junction(cur):
            return True
    return False


def _is_agent_doc_rel(rel_posix: str) -> bool:
    name = Path(rel_posix).name
    if name in AGENT_DOC_FILENAMES:
        return True
    if rel_posix.startswith(AGENT_DOC_PREFIXES):
        return True
    if rel_posix.startswith(".github/"):
        low = name.lower()
        if "copilot-instructions" in low or "template" in low or "agent" in low:
            return True
    return False


def _rel_escapes_root_lexically(rel_posix: str) -> bool:
    depth = 0
    for part in rel_posix.replace("\\", "/").split("/"):
        if not part or part == ".":
            continue
        if part == "..":
            depth -= 1
            if depth < 0:
                return True
        else:
            depth += 1
    return False


def _iter_memory_markdown_files(
    memory_dir: Path,
    escape_findings: list[Finding] | None = None,
    exclude_dirs: tuple[str, ...] = (),
    agent_docs_only: bool = False,
) -> list[Path]:
    mem_root = memory_dir.resolve()
    norm_excludes = tuple(x.strip().strip("/").replace("\\", "/") for x in exclude_dirs if x.strip())
    files: list[Path] = []
    seen_dirs: list[Path] = [memory_dir]
    while seen_dirs:
        cur_dir = seen_dirs.pop(0)
        try:
            entries = sorted(cur_dir.iterdir(), key=lambda x: x.name)
        except OSError:
            continue
        for entry in entries:
            if entry.name in SKIP_MEMORY_DIRS:
                continue
            rel_loc = entry.relative_to(memory_dir).as_posix()
            if any(rel_loc == ex or rel_loc.startswith(ex + "/") for ex in norm_excludes):
                continue
            if _is_link_or_junction(entry):
                if escape_findings is not None:
                    escape_findings.append(
                        Finding(
                            rule_id="MEMORY_PATH_ESCAPE",
                            severity="CRITICAL",
                            location=rel_loc,
                            message=f"Symlink or directory junction '{rel_loc}' is prohibited inside memory directory.",
                            action=f"Remove symlink/junction '{rel_loc}' and store plain markdown files inside memory directory.",
                        )
                    )
                continue
            try:
                resolved = entry.resolve()
            except OSError:
                continue
            if not resolved.is_relative_to(mem_root):
                if escape_findings is not None:
                    escape_findings.append(
                        Finding(
                            rule_id="MEMORY_PATH_ESCAPE",
                            severity="CRITICAL",
                            location=rel_loc,
                            message=f"Entry '{rel_loc}' resolves outside memory directory boundary.",
                            action=f"Remove external path reference '{rel_loc}'.",
                        )
                    )
                continue
            if entry.is_dir():
                seen_dirs.append(entry)
            elif entry.is_file() and entry.suffix.lower() == ".md":
                if not agent_docs_only or _is_agent_doc_rel(rel_loc):
                    files.append(entry)
    return sorted(files)


def _index_repo_files(repo_root_resolved: Path) -> list[tuple[str, Path]]:
    indexed: list[tuple[str, Path]] = []
    for cur, dirs, filenames in os.walk(repo_root_resolved, followlinks=False):
        cur_p = Path(cur)
        dirs[:] = sorted(
            d for d in dirs
            if d not in SKIP_MEMORY_DIRS and not _is_link_or_junction(cur_p / d)
        )
        for fn in sorted(filenames):
            fp = cur_p / fn
            if _is_link_or_junction(fp):
                continue
            try:
                rel = fp.relative_to(repo_root_resolved).as_posix()
            except ValueError:
                continue
            indexed.append((rel, fp))
    return indexed


def audit_memory_dir(
    memory_dir: Path,
    repo_root: Path | None = None,
    max_lines: int = DEFAULT_MAX_LINES,
    max_bytes: int = DEFAULT_MAX_BYTES,
    exclude_dirs: tuple[str, ...] = (),
    agent_docs_only: bool = False,
) -> dict[str, Any]:
    findings: list[Finding] = []
    pruning_actions: list[str] = []

    index_path = memory_dir / "MEMORY.md"
    index_lines = 0
    index_bytes = 0

    if index_path.is_file() and not _is_link_or_junction(index_path):
        raw_bytes = index_path.read_bytes()
        index_bytes = len(raw_bytes)
        text = raw_bytes.decode("utf-8-sig", errors="replace")
        lines = text.splitlines()
        index_lines = len(lines)

        # 1. Line truncation check
        if index_lines > max_lines:
            dropped = index_lines - max_lines
            action = f"Move {dropped}+ trailing/low-priority lines from MEMORY.md into on-demand topic files and order remaining index entries by cost-if-lost."
            findings.append(
                Finding(
                    rule_id="MEMORY_INDEX_LINE_TRUNCATION",
                    severity="CRITICAL",
                    location="MEMORY.md",
                    message=f"MEMORY.md has {index_lines} lines (limit: {max_lines}); {dropped} trailing line(s) — typically the NEWEST rules — will be silently dropped at session start.",
                    action=action,
                )
            )
            pruning_actions.append(action)
        elif index_lines >= int(max_lines * SOFT_WARNING_RATIO):
            findings.append(
                Finding(
                    rule_id="MEMORY_INDEX_NEAR_LIMIT",
                    severity="MEDIUM",
                    location="MEMORY.md",
                    message=f"MEMORY.md is at {index_lines}/{max_lines} lines (>=85% of silent truncation cap).",
                    action="Prune stale entries or archive details into topic files before hitting the 200-line cap.",
                )
            )

        # 2. Byte truncation check
        if index_bytes > max_bytes:
            overflow = index_bytes - max_bytes
            action = f"Trim at least {overflow} bytes from MEMORY.md (currently {index_bytes} B > {max_bytes} B limit) by moving verbose prose to linked topic files."
            findings.append(
                Finding(
                    rule_id="MEMORY_INDEX_BYTE_TRUNCATION",
                    severity="CRITICAL",
                    location="MEMORY.md",
                    message=f"MEMORY.md is {index_bytes} bytes (limit: {max_bytes} bytes / 25KB); {overflow} trailing bytes will be silently truncated.",
                    action=action,
                )
            )
            pruning_actions.append(action)
        elif index_bytes >= int(max_bytes * SOFT_WARNING_RATIO):
            findings.append(
                Finding(
                    rule_id="MEMORY_INDEX_NEAR_LIMIT",
                    severity="MEDIUM",
                    location="MEMORY.md",
                    message=f"MEMORY.md is at {index_bytes}/{max_bytes} bytes (>=85% of 25KB silent truncation cap).",
                    action="Shorten verbose index entries into 1-line pointers to topic files.",
                )
            )

    # Scan all markdown files in memory_dir for secrets, dead topic links, stale workspace paths, and rule contradictions
    mem_root = memory_dir.resolve()
    repo_root_resolved = repo_root.resolve() if repo_root is not None else None
    repo_indexed: list[tuple[str, Path]] | None = None
    escape_findings: list[Finding] = []
    md_files = _iter_memory_markdown_files(
        memory_dir,
        escape_findings=escape_findings,
        exclude_dirs=exclude_dirs,
        agent_docs_only=agent_docs_only,
    )
    for ef in escape_findings:
        findings.append(ef)
        pruning_actions.append(ef.action)
    # Track rules per normalized subject token: token -> list of (polarity, location, snippet)
    rule_records: dict[str, list[tuple[str, str, str]]] = {}

    for md_file in md_files:
        rel_name = md_file.relative_to(memory_dir).as_posix()
        content = md_file.read_text(encoding="utf-8-sig", errors="replace")
        in_fence = False
        fence_char = ""
        fence_len = 0
        for lineno, line in enumerate(content.splitlines(), start=1):
            loc = f"{rel_name}:{lineno}"

            # Track fenced code blocks (still scan fences for real secrets, but skip prose/link/rule heuristics)
            fmatch = FENCE_RE.match(line)
            if fmatch:
                marker = fmatch.group(1)
                if not in_fence:
                    in_fence = True
                    fence_char = marker[0]
                    fence_len = len(marker)
                elif marker[0] == fence_char and len(marker) >= fence_len:
                    in_fence = False
                    fence_char = ""
                    fence_len = 0

            # 3. Secret leakage check (check matched value itself; deduplicate overlapping spans while reporting distinct tokens on the same line)
            reported_spans: list[tuple[int, int]] = []
            for label, pat in SECRET_PATTERNS:
                for smatch in pat.finditer(line):
                    matched_val = smatch.group(0)
                    if PLACEHOLDER_IGNORE_RE.search(matched_val):
                        continue
                    s_start, s_end = smatch.span()
                    if any(not (s_end <= rs or s_start >= re_) for rs, re_ in reported_spans):
                        continue
                    reported_spans.append((s_start, s_end))
                    action = f"Redact leaked {label} at {loc} and rotate the credential if real."
                    findings.append(
                        Finding(
                            rule_id="MEMORY_SECRET_LEAK",
                            severity="CRITICAL",
                            location=loc,
                            message=f"Possible {label} found in persistent memory file.",
                            action=action,
                        )
                    )
                    pruning_actions.append(action)

            if in_fence or fmatch:
                continue

            # 4. Dead relative / repo-root topic links across MEMORY.md and all topic .md files
            line_for_links = INLINE_CODE_RE.sub("CODE", line)
            for match in MD_LINK_RE.finditer(line_for_links):
                target = match.group(1).strip().strip("<>")
                if target.startswith(("http://", "https://", "mailto:", "tel:", "data:", "#")):
                    continue
                rel_target = target.split("#", 1)[0].split("?", 1)[0]
                if not rel_target:
                    continue
                if rel_target.startswith("/"):
                    slash_root = repo_root_resolved if repo_root_resolved is not None else mem_root
                    rel_stripped = rel_target.lstrip("/")
                    if _rel_escapes_root_lexically(rel_stripped):
                        escaped_link = True
                        resolved = slash_root
                    else:
                        resolved = (slash_root / rel_stripped).resolve()
                        escaped_link = not resolved.is_relative_to(slash_root) or _has_link_component(slash_root, resolved)
                else:
                    raw_candidate = md_file.parent / rel_target
                    resolved = raw_candidate.resolve()
                    in_mem = resolved.is_relative_to(mem_root) and not _has_link_component(mem_root, resolved)
                    in_repo = (
                        repo_root_resolved is not None
                        and md_file.resolve().is_relative_to(repo_root_resolved)
                        and resolved.is_relative_to(repo_root_resolved)
                        and not _has_link_component(repo_root_resolved, resolved)
                    )
                    escaped_link = not (in_mem or in_repo)

                if escaped_link:
                    action = f"Remove out-of-directory memory link '{rel_target}' at {loc}."
                    findings.append(
                        Finding(
                            rule_id="MEMORY_PATH_ESCAPE",
                            severity="CRITICAL",
                            location=loc,
                            message=f"Memory topic link '{rel_target}' escapes memory directory boundary.",
                            action=action,
                        )
                    )
                    pruning_actions.append(action)
                elif not resolved.exists():
                    action = f"Remove or repair dead topic link '{rel_target}' at {loc}."
                    findings.append(
                        Finding(
                            rule_id="MEMORY_DEAD_TOPIC_LINK",
                            severity="HIGH",
                            location=loc,
                            message=f"Broken memory topic link '{rel_target}' does not exist in memory directory.",
                            action=action,
                        )
                    )
                    pruning_actions.append(action)

            # 5. Stale workspace path check (when repo_root is provided; skip historical CHANGELOG*.md)
            if repo_root_resolved is not None and not md_file.name.upper().startswith("CHANGELOG"):
                line_for_paths = MD_LINK_LABEL_STRIP_RE.sub(r"(\1)", line)
                is_agent_doc = _is_agent_doc_rel(rel_name)
                for pmatch in BACKTICK_PATH_RE.finditer(line_for_paths):
                    ref_path = pmatch.group(1).strip()
                    line_str = pmatch.group(2)
                    if ref_path.startswith(("http://", "https://", "/")):
                        continue
                    if ".." in Path(ref_path).parts:
                        action = f"Remove path-traversal reference `{ref_path}` at {loc}."
                        findings.append(
                            Finding(
                                rule_id="MEMORY_PATH_ESCAPE",
                                severity="CRITICAL",
                                location=loc,
                                message=f"Backtick path `{ref_path}` contains '..' traversal segments.",
                                action=action,
                            )
                        )
                        pruning_actions.append(action)
                        continue
                    cand_repo = (repo_root_resolved / ref_path).resolve()
                    cand_mem = (mem_root / ref_path).resolve()
                    cand_parent = (md_file.parent / ref_path).resolve()
                    repo_ok = cand_repo.is_relative_to(repo_root_resolved) and not _has_link_component(repo_root_resolved, cand_repo) and cand_repo.is_file()
                    mem_ok = cand_mem.is_relative_to(mem_root) and not _has_link_component(mem_root, cand_mem) and cand_mem.is_file()
                    parent_ok = (
                        md_file.resolve().is_relative_to(repo_root_resolved)
                        and cand_parent.is_relative_to(repo_root_resolved)
                        and not _has_link_component(repo_root_resolved, cand_parent)
                        and cand_parent.is_file()
                    )
                    target_f: Path | None = cand_repo if repo_ok else (cand_mem if mem_ok else (cand_parent if parent_ok else None))
                    runtime_dot_output = False
                    if target_f is None and "/" in ref_path:
                        parts = ref_path.split("/")
                        dot_idx = next((i for i, seg in enumerate(parts[:-1]) if seg.startswith(".") and i > 0), -1)
                        if dot_idx > 0:
                            prefix_dir = (repo_root_resolved / "/".join(parts[:dot_idx])).resolve()
                            if prefix_dir.is_relative_to(repo_root_resolved) and prefix_dir.is_dir():
                                runtime_dot_output = True
                    if target_f is None and not runtime_dot_output and is_agent_doc and not ref_path.startswith(("src/", "app/", "lib/", "packages/", "tests/", "test/")):
                        if repo_indexed is None:
                            repo_indexed = _index_repo_files(repo_root_resolved)
                        suffix_pat = "/" + ref_path
                        for idx_rel, idx_fp in repo_indexed:
                            if idx_rel == ref_path or idx_rel.endswith(suffix_pat):
                                target_f = idx_fp
                                break
                    if target_f is None and not runtime_dot_output:
                        action = f"Prune or update stale path reference `{ref_path}` at {loc} (not found in repo)."
                        findings.append(
                            Finding(
                                rule_id="MEMORY_STALE_WORKSPACE_PATH",
                                severity="HIGH",
                                location=loc,
                                message=f"Memory references `{ref_path}`, which does not exist in the repository (memory rot).",
                                action=action,
                            )
                        )
                        pruning_actions.append(action)
                    elif target_f is not None and line_str is not None:
                        total_ln = len(target_f.read_text(encoding="utf-8-sig", errors="replace").splitlines())
                        ln_no = int(line_str)
                        if ln_no < 1 or ln_no > max(total_ln, 1):
                            action = f"Update out-of-bounds line anchor `{ref_path}:{ln_no}` at {loc} (file has {total_ln} lines)."
                            findings.append(
                                Finding(
                                    rule_id="MEMORY_STALE_WORKSPACE_PATH",
                                    severity="HIGH",
                                    location=loc,
                                    message=f"Memory anchor `{ref_path}:{ln_no}` exceeds actual file length ({total_ln} lines).",
                                    action=action,
                                )
                            )
                            pruning_actions.append(action)

            # 6. Collect explicit positive/negative directives bound directly to their governed backtick subject
            line_for_rules = DOUBLE_BACKTICK_RE.sub("", line)
            for sm in DIRECTIVE_SUBJECT_POS_RE.finditer(line_for_rules):
                subject = sm.group(1).strip().lower()
                if len(subject) >= 2:
                    rule_records.setdefault(subject, []).append(("POSITIVE", loc, line.strip()[:120]))
            for sm in DIRECTIVE_SUBJECT_NEG_RE.finditer(line_for_rules):
                subject = sm.group(1).strip().lower()
                if len(subject) >= 2:
                    rule_records.setdefault(subject, []).append(("NEGATIVE", loc, line.strip()[:120]))

    # Evaluate rule contradictions across collected directives
    for subject, entries in sorted(rule_records.items()):
        pos_entries = [e for e in entries if e[0] == "POSITIVE"]
        neg_entries = [e for e in entries if e[0] == "NEGATIVE"]
        if pos_entries and neg_entries:
            p_loc = pos_entries[0][1]
            n_loc = neg_entries[0][1]
            action = f"Resolve contradiction on `{subject}` between {p_loc} (positive) and {n_loc} (negative); delete the superseded rule."
            findings.append(
                Finding(
                    rule_id="MEMORY_RULE_CONTRADICTION",
                    severity="HIGH",
                    location=f"{p_loc} <-> {n_loc}",
                    message=f"Contradictory directives found for `{subject}`: positive at {p_loc} vs negative at {n_loc}.",
                    action=action,
                )
            )
            pruning_actions.append(action)

    blocking = [f for f in findings if f.severity in BLOCKING_SEVERITIES]
    counts: dict[str, int] = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "INFO": 0}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1

    return {
        "verdict": "FAIL" if blocking else "PASS",
        "memory_files_scanned": len(md_files),
        "index_present": index_path.is_file(),
        "index_lines": index_lines,
        "index_bytes": index_bytes,
        "max_lines": max_lines,
        "max_bytes": max_bytes,
        "blocking_count": len(blocking),
        "total_findings": len(findings),
        "severity_counts": counts,
        "findings": [asdict(f) for f in findings],
        "pruning_actions": pruning_actions,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Agent Memory Rot & Truncation Gate Report: **{report['verdict']}**",
        "",
        f"- Scanned markdown files: `{report['memory_files_scanned']}`",
        f"- `MEMORY.md` footprint: `{report['index_lines']}/{report['max_lines']} lines`, "
        f"`{report['index_bytes']}/{report['max_bytes']} bytes`",
        f"- Blocking findings (CRITICAL/HIGH): `{report['blocking_count']}` (total `{report['total_findings']}`)",
        "",
    ]
    if not report["findings"]:
        lines.append("No silent truncation, secret leak, dead path, or rule contradiction detected.")
        return "\n".join(lines) + "\n"

    lines.extend([
        "## Findings",
        "",
        "| Severity | Rule ID | Location | Message |",
        "| :--- | :--- | :--- | :--- |",
    ])
    for item in report["findings"]:
        msg = item["message"].replace("|", "\\|")
        lines.append(f"| {item['severity']} | `{item['rule_id']}` | `{item['location']}` | {msg} |")

    if report["pruning_actions"]:
        lines.extend(["", "## Pruning Checklist", ""])
        for act in report["pruning_actions"]:
            lines.append(f"- [ ] {act}")

    return "\n".join(lines) + "\n"


def _check(condition: bool, label: str) -> None:
    if not condition:
        raise RuntimeError(f"SELFTEST FAILED: {label}")


def run_selftest() -> int:
    passed = 0
    with tempfile.TemporaryDirectory(prefix="memory_rot_gate_test_") as tmp:
        root = Path(tmp)
        repo = root / "repo"
        (repo / "src").mkdir(parents=True)
        (repo / "src" / "app.py").write_text("print('ok')\n", encoding="utf-8")

        # T01: Clean memory pack -> PASS
        m1 = root / "m01_clean"
        m1.mkdir()
        (m1 / "debugging.md").write_text("# Debugging\nCheck `src/app.py` first.\n", encoding="utf-8")
        (m1 / "MEMORY.md").write_text(
            "# Memory Index\n- [Debugging](debugging.md)\n- Always use `pytest` for unit tests.\n",
            encoding="utf-8",
        )
        r1 = audit_memory_dir(m1, repo_root=repo)
        _check(r1["verdict"] == "PASS" and r1["total_findings"] == 0, "T01 clean memory pack")
        passed += 1

        # T02: >200 lines -> FAIL CRITICAL MEMORY_INDEX_LINE_TRUNCATION
        m2 = root / "m02_lines"
        m2.mkdir()
        (m2 / "MEMORY.md").write_text("\n".join(f"- entry {i}" for i in range(215)) + "\n", encoding="utf-8")
        r2 = audit_memory_dir(m2)
        _check(
            r2["verdict"] == "FAIL"
            and any(f["rule_id"] == "MEMORY_INDEX_LINE_TRUNCATION" and "15 trailing" in f["message"] for f in r2["findings"]),
            "T02 >200 lines silent truncation caught",
        )
        passed += 1

        # T03: 185 lines (>=85% soft cap) -> PASS with MEDIUM warning
        m3 = root / "m03_near"
        m3.mkdir()
        (m3 / "MEMORY.md").write_text("\n".join(f"- entry {i}" for i in range(185)) + "\n", encoding="utf-8")
        r3 = audit_memory_dir(m3)
        _check(
            r3["verdict"] == "PASS" and any(f["rule_id"] == "MEMORY_INDEX_NEAR_LIMIT" for f in r3["findings"]),
            "T03 >=85% soft warning without false fail",
        )
        passed += 1

        # T04: <200 lines but >25KB bytes -> FAIL CRITICAL MEMORY_INDEX_BYTE_TRUNCATION
        m4 = root / "m04_bytes"
        m4.mkdir()
        long_line = "- " + ("x" * 700)
        (m4 / "MEMORY.md").write_text("\n".join(long_line for _ in range(45)) + "\n", encoding="utf-8")
        r4 = audit_memory_dir(m4)
        _check(
            r4["verdict"] == "FAIL"
            and any(f["rule_id"] == "MEMORY_INDEX_BYTE_TRUNCATION" for f in r4["findings"]),
            "T04 >25KB byte truncation caught even under 200 lines",
        )
        passed += 1

        # T05: Secret API key in MEMORY.md -> FAIL CRITICAL MEMORY_SECRET_LEAK
        m5 = root / "m05_secret_index"
        m5.mkdir()
        (m5 / "MEMORY.md").write_text("Remember key " + "sk-" + "ant-" + "api03-synthetic1234567890\n", encoding="utf-8")
        r5 = audit_memory_dir(m5)
        _check(
            r5["verdict"] == "FAIL" and any(f["rule_id"] == "MEMORY_SECRET_LEAK" for f in r5["findings"]),
            "T05 secret in MEMORY.md caught",
        )
        passed += 1

        # T06: Secret token in linked topic file -> FAIL CRITICAL MEMORY_SECRET_LEAK
        m6 = root / "m06_secret_topic"
        m6.mkdir()
        (m6 / "MEMORY.md").write_text("- [Deploy](deploy.md)\n", encoding="utf-8")
        (m6 / "deploy.md").write_text("Use token " + "ghp_" + "1234567890abcdef123456\n", encoding="utf-8")
        r6 = audit_memory_dir(m6)
        _check(
            r6["verdict"] == "FAIL"
            and any(f["rule_id"] == "MEMORY_SECRET_LEAK" and "deploy.md" in f["location"] for f in r6["findings"]),
            "T06 secret in topic file caught",
        )
        passed += 1

        # T07: Placeholder value in memory doc -> PASS (no false positive)
        m7 = root / "m07_placeholder"
        m7.mkdir()
        (m7 / "MEMORY.md").write_text("Set ANTHROPIC_API_KEY=proxy-managed in sandbox.\n", encoding="utf-8")
        r7 = audit_memory_dir(m7)
        _check(r7["verdict"] == "PASS" and r7["total_findings"] == 0, "T07 placeholder does not trigger secret leak")
        passed += 1

        # T08: Dead relative topic link -> FAIL HIGH MEMORY_DEAD_TOPIC_LINK
        m8 = root / "m08_deadlink"
        m8.mkdir()
        (m8 / "MEMORY.md").write_text("- [Missing](nonexistent_topic.md)\n", encoding="utf-8")
        r8 = audit_memory_dir(m8)
        _check(
            r8["verdict"] == "FAIL" and any(f["rule_id"] == "MEMORY_DEAD_TOPIC_LINK" for f in r8["findings"]),
            "T08 dead topic link caught",
        )
        passed += 1

        # T09: Stale workspace path -> FAIL HIGH MEMORY_STALE_WORKSPACE_PATH
        m9 = root / "m09_stale_path"
        m9.mkdir()
        (m9 / "MEMORY.md").write_text("Always check `src/deleted_auth.py` before deploying.\n", encoding="utf-8")
        r9 = audit_memory_dir(m9, repo_root=repo)
        _check(
            r9["verdict"] == "FAIL" and any(f["rule_id"] == "MEMORY_STALE_WORKSPACE_PATH" for f in r9["findings"]),
            "T09 stale workspace file reference caught",
        )
        passed += 1

        # T10: Existing workspace path -> PASS
        m10 = root / "m10_valid_path"
        m10.mkdir()
        (m10 / "MEMORY.md").write_text("Entry point is `src/app.py`.\n", encoding="utf-8")
        r10 = audit_memory_dir(m10, repo_root=repo)
        _check(r10["verdict"] == "PASS" and r10["total_findings"] == 0, "T10 existing workspace path passes")
        passed += 1

        # T11: English rule contradiction across index & topic -> FAIL HIGH MEMORY_RULE_CONTRADICTION
        m11 = root / "m11_contra_en"
        m11.mkdir()
        (m11 / "MEMORY.md").write_text("- Always use `uuidv4` for primary keys.\n- [DB](db.md)\n", encoding="utf-8")
        (m11 / "db.md").write_text("- Never use `uuidv4` for primary keys after perf incident.\n", encoding="utf-8")
        r11 = audit_memory_dir(m11)
        _check(
            r11["verdict"] == "FAIL" and any(f["rule_id"] == "MEMORY_RULE_CONTRADICTION" for f in r11["findings"]),
            "T11 English rule contradiction caught",
        )
        passed += 1

        # T12: Chinese rule contradiction -> FAIL HIGH MEMORY_RULE_CONTRADICTION
        m12 = root / "m12_contra_zh"
        m12.mkdir()
        (m12 / "MEMORY.md").write_text("- 始终使用 `pnpm` 安装依赖。\n- 禁止使用 `pnpm`（改用 npm）。\n", encoding="utf-8")
        r12 = audit_memory_dir(m12)
        _check(
            r12["verdict"] == "FAIL" and any(f["rule_id"] == "MEMORY_RULE_CONTRADICTION" for f in r12["findings"]),
            "T12 Chinese rule contradiction caught",
        )
        passed += 1

        # T13: Non-contradictory rules on different subjects -> PASS
        m13 = root / "m13_distinct"
        m13.mkdir()
        (m13 / "MEMORY.md").write_text("- Always use `pytest`.\n- Never use `nose`.\n", encoding="utf-8")
        r13 = audit_memory_dir(m13)
        _check(r13["verdict"] == "PASS" and r13["total_findings"] == 0, "T13 distinct subjects do not false-positive")
        passed += 1

        # T14: Markdown pruning checklist + missing memory dir exit code 2
        md = render_markdown(r11)
        _check("## Pruning Checklist" in md and "MEMORY_RULE_CONTRADICTION" in md, "T14a markdown pruning checklist")
        rc_missing = main(["--memory-dir", str(root / "does_not_exist")])
        _check(rc_missing == 2, "T14b missing memory-dir returns exit code 2")
        passed += 1

        # T15: Real secret on a line with 'Example' / '<team>' MUST still be caught
        m15 = root / "m15_secret_example_line"
        m15.mkdir()
        (m15 / "MEMORY.md").write_text(
            "- Example token for <team>: " + "ghp_" + "9876543210abcdef123456\n",
            encoding="utf-8",
        )
        r15 = audit_memory_dir(m15)
        _check(
            r15["verdict"] == "FAIL" and any(f["rule_id"] == "MEMORY_SECRET_LEAK" for f in r15["findings"]),
            "T15 real secret on example/<tag> line not bypassed",
        )
        passed += 1

        # T16: Fenced code block examples do not false-positive, but real secret in fence IS caught
        m16_ok = root / "m16_fence_ok"
        m16_ok.mkdir()
        (m16_ok / "MEMORY.md").write_text(
            "```markdown\n- [Missing](nope.md)\n- Always use `old_tool` on `src/nope.py`\n```\n- Never use `old_tool`.\n",
            encoding="utf-8",
        )
        r16_ok = audit_memory_dir(m16_ok, repo_root=repo)
        _check(r16_ok["verdict"] == "PASS" and r16_ok["total_findings"] == 0, "T16a fenced examples do not false-positive")
        m16_sec = root / "m16_fence_secret"
        m16_sec.mkdir()
        (m16_sec / "MEMORY.md").write_text(
            "```bash\nexport KEY=" + "sk-" + "ant-" + "realkey1234567890abcd\n```\n",
            encoding="utf-8",
        )
        r16_sec = audit_memory_dir(m16_sec)
        _check(
            r16_sec["verdict"] == "FAIL" and any(f["rule_id"] == "MEMORY_SECRET_LEAK" for f in r16_sec["findings"]),
            "T16b secret inside fenced code block still caught",
        )
        passed += 1

        # T17: Dead relative link inside linked topic file caught
        m17 = root / "m17_topic_deadlink"
        m17.mkdir()
        (m17 / "MEMORY.md").write_text("- [Topic](topic.md)\n", encoding="utf-8")
        (m17 / "topic.md").write_text("- See [Deleted](deleted_sub.md)\n", encoding="utf-8")
        r17 = audit_memory_dir(m17)
        _check(
            r17["verdict"] == "FAIL"
            and any(f["rule_id"] == "MEMORY_DEAD_TOPIC_LINK" and "topic.md" in f["location"] for f in r17["findings"]),
            "T17 dead link inside topic .md caught",
        )
        passed += 1

        # T18: Shared context path token does not trigger false contradiction
        m18 = root / "m18_shared_ctx"
        m18.mkdir()
        (m18 / "MEMORY.md").write_text(
            "- Always use `pytest` for `src/app.py`.\n- Never use `nose` for `src/app.py`.\n",
            encoding="utf-8",
        )
        r18 = audit_memory_dir(m18, repo_root=repo)
        _check(r18["verdict"] == "PASS" and r18["total_findings"] == 0, "T18 shared context path no false contradiction")
        passed += 1

        # T19: Non-positive --max-lines / --max-bytes return exit code 2
        rc_bad_lines = main(["--memory-dir", str(m18), "--max-lines", "0"])
        rc_bad_bytes = main(["--memory-dir", str(m18), "--max-bytes", "-1"])
        _check(rc_bad_lines == 2 and rc_bad_bytes == 2, "T19 invalid limits return exit code 2")
        passed += 1

        # T20: UTF-8 BOM + `:L1#symbol` anchor + root single-segment file pass cleanly
        (repo / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
        m20 = root / "m20_bom_anchor"
        m20.mkdir()
        (m20 / "MEMORY.md").write_bytes("\ufeff# Memory\n- Entry `src/app.py:L1#main` and `pyproject.toml`.\n".encode("utf-8"))
        r20 = audit_memory_dir(m20, repo_root=repo)
        _check(r20["verdict"] == "PASS" and r20["total_findings"] == 0, "T20 UTF-8 BOM + :L1#symbol + root file pass")
        passed += 1

        # T21: Out-of-directory relative Markdown link rejected with MEMORY_PATH_ESCAPE
        outside_doc = root / "outside_secret.md"
        outside_doc.write_text("# secret\n", encoding="utf-8")
        m21 = root / "m21_link_esc"
        m21.mkdir()
        (m21 / "MEMORY.md").write_text("- [Leak](../outside_secret.md)\n", encoding="utf-8")
        r21 = audit_memory_dir(m21)
        _check(r21["verdict"] == "FAIL" and any(f["rule_id"] == "MEMORY_PATH_ESCAPE" for f in r21["findings"]), "T21 link escape caught")
        passed += 1

        # T22: Symlink or NTFS junction inside memory_dir rejected with MEMORY_PATH_ESCAPE
        ext_dir = root / "ext_dir"
        ext_dir.mkdir()
        (ext_dir / "note.md").write_text("# ext\n", encoding="utf-8")
        m22 = root / "m22_junc"
        m22.mkdir()
        (m22 / "MEMORY.md").write_text("# Memory\n", encoding="utf-8")
        link_p = m22 / "junc_sub"
        linked = False
        try:
            link_p.symlink_to(ext_dir, target_is_directory=True)
            linked = True
        except OSError:
            if os.name == "nt":
                linked = subprocess.run(["cmd", "/c", "mklink", "/J", str(link_p), str(ext_dir)], capture_output=True).returncode == 0
        if linked:
            r22 = audit_memory_dir(m22)
            if os.name == "nt" and not link_p.is_symlink():
                subprocess.run(["cmd", "/c", "rmdir", str(link_p)], capture_output=True)
            else:
                shutil.rmtree(link_p, ignore_errors=True)
            _check(r22["verdict"] == "FAIL" and any(f["rule_id"] == "MEMORY_PATH_ESCAPE" for f in r22["findings"]), "T22 junction escape caught")
        passed += 1

        # T23: Stale root file, suffixed `:15#Old` deleted path, OOB `:999` line, and `..` traversal caught
        m23 = root / "m23_stale_anchors"
        m23.mkdir()
        (m23 / "MEMORY.md").write_text(
            "Check `deleted_root.py`, `src/gone.py:15#Old`, `src/app.py:999`, and `src/../../outside_secret.md`.\n",
            encoding="utf-8",
        )
        r23 = audit_memory_dir(m23, repo_root=repo)
        stale_cnt = sum(1 for f in r23["findings"] if f["rule_id"] == "MEMORY_STALE_WORKSPACE_PATH")
        esc_cnt = sum(1 for f in r23["findings"] if f["rule_id"] == "MEMORY_PATH_ESCAPE")
        _check(r23["verdict"] == "FAIL" and stale_cnt == 3 and esc_cnt == 1, "T23 root/anchor/OOB/traversal caught")
        passed += 1

        # T24: Extended GitLab / npm / PyPI tokens caught as MEMORY_SECRET_LEAK
        m24 = root / "m24_ext_secrets"
        m24.mkdir()
        (m24 / "MEMORY.md").write_text(
            "Tokens: " + "glpat-" + "abcdefghijklmnopqrst12 " + "npm_" + "1234567890abcdefghijklmnopqrstuv " + "pypi-" + "abcdefghijklmnopqrst1234\n",
            encoding="utf-8",
        )
        r24 = audit_memory_dir(m24)
        sec_cnt = sum(1 for f in r24["findings"] if f["rule_id"] == "MEMORY_SECRET_LEAK")
        _check(r24["verdict"] == "FAIL" and sec_cnt == 3, "T24 glpat/npm/pypi tokens caught")
        passed += 1

        # T25: node_modules & build cache junctions skipped without false MEMORY_PATH_ESCAPE
        m25 = root / "m25_nm_skip"
        (m25 / "node_modules" / "pkg").mkdir(parents=True)
        (m25 / "node_modules" / "pkg" / "README.md").write_text("[Dead](missing.md)\n", encoding="utf-8")
        (m25 / "MEMORY.md").write_text("# Clean\n", encoding="utf-8")
        r25 = audit_memory_dir(m25)
        _check(r25["verdict"] == "PASS" and r25["memory_files_scanned"] == 1, "T25 node_modules skipped")
        passed += 1

        # T26: GitHub repo-root /src/app.py link resolves inside repo_root while /../../outside_secret.md blocked
        m26_ok = root / "m26_root_ok"
        m26_ok.mkdir()
        (m26_ok / "MEMORY.md").write_text("- [App](/src/app.py)\n", encoding="utf-8")
        r26_ok = audit_memory_dir(m26_ok, repo_root=repo)
        m26_bad = root / "m26_root_bad"
        m26_bad.mkdir()
        (m26_bad / "MEMORY.md").write_text("- [Escape](/../../outside_secret.md)\n", encoding="utf-8")
        r26_bad = audit_memory_dir(m26_bad, repo_root=repo)
        _check(
            r26_ok["verdict"] == "PASS"
            and r26_bad["verdict"] == "FAIL"
            and any(f["rule_id"] == "MEMORY_PATH_ESCAPE" for f in r26_bad["findings"]),
            "T26 repo-root / link valid vs /../../ escape blocked",
        )
        passed += 1

        # T27: Inline backtick link/image syntax & double-backtick quoted rule do not false-positive
        m27 = root / "m27_inline_code"
        m27.mkdir()
        (m27 / "MEMORY.md").write_text(
            "Syntax `[broken](/no_such)` and `![img](no.png)` plus ``Always use `old_x` ``; Never use `old_x`.\n",
            encoding="utf-8",
        )
        r27 = audit_memory_dir(m27)
        _check(r27["verdict"] == "PASS" and r27["total_findings"] == 0, "T27 inline backticks no FP")
        passed += 1

        # T28: Backtick filename inside Markdown link label [`file.md`](./sub/file.md) passes when link target valid
        m28 = root / "m28_link_label"
        (m28 / ".github").mkdir(parents=True)
        (m28 / ".github" / "PULL_REQUEST_TEMPLATE.md").write_text("# PR\n", encoding="utf-8")
        (m28 / "AGENTS.md").write_text("Read [`PULL_REQUEST_TEMPLATE.md`](./.github/PULL_REQUEST_TEMPLATE.md).\n", encoding="utf-8")
        r28 = audit_memory_dir(m28, repo_root=m28)
        _check(r28["verdict"] == "PASS" and r28["total_findings"] == 0, "T28 backtick link label no FP")
        passed += 1

        # T29: Subpackage README relative backtick path (`src/sub.ts` inside `packages/pkg/README.md`) resolves
        m29 = root / "m29_subpkg"
        (m29 / "packages" / "pkg" / "src").mkdir(parents=True)
        (m29 / "packages" / "pkg" / "src" / "sub.ts").write_text("export const x = 1;\n", encoding="utf-8")
        (m29 / "packages" / "pkg" / "README.md").write_text("Entry `src/sub.ts`.\n", encoding="utf-8")
        r29 = audit_memory_dir(m29, repo_root=m29)
        _check(r29["verdict"] == "PASS" and r29["total_findings"] == 0, "T29 subpackage relative backtick path")
        passed += 1

        # T30: Historical CHANGELOG.md deleted file mentions exempted from current-workspace path check
        m30 = root / "m30_changelog"
        m30.mkdir()
        (m30 / "CHANGELOG.md").write_text("## 1.0.0\n- Removed `legacy_theme.css`.\n", encoding="utf-8")
        r30 = audit_memory_dir(m30, repo_root=repo)
        _check(r30["verdict"] == "PASS" and r30["total_findings"] == 0, "T30 CHANGELOG historical paths exempted")
        passed += 1

        # T31: --agent-docs scopes strictly to agent instruction/skill files and skips unrelated CMS markdown
        m31 = root / "m31_agent_scope"
        (m31 / ".agents" / "skills" / "perf").mkdir(parents=True)
        (m31 / "documentation").mkdir(parents=True)
        (m31 / "AGENTS.md").write_text("# Agent Guide\nSee `src/app.py`.\n", encoding="utf-8")
        (m31 / ".agents" / "skills" / "perf" / "SKILL.md").write_text("# Perf\nCheck `app.py`.\n", encoding="utf-8")
        (m31 / "documentation" / "cms.md").write_text("[RouterSlug]($state)\n", encoding="utf-8")
        r31 = audit_memory_dir(m31, repo_root=repo, agent_docs_only=True)
        _check(r31["verdict"] == "PASS" and r31["memory_files_scanned"] == 2, "T31 agent-docs scope")
        passed += 1

        # T32: --agent-docs fail-closes with rc=2 (NO_AGENT_DOCS_FOUND) when zero agent docs exist
        m32 = root / "m32_no_agent_docs"
        m32.mkdir()
        (m32 / "plain.txt").write_text("hi\n", encoding="utf-8")
        import contextlib, io
        buf32 = io.StringIO()
        with contextlib.redirect_stdout(buf32), contextlib.redirect_stderr(io.StringIO()):
            rc32 = main(["--memory-dir", str(m32), "--agent-docs", "--format", "json"])
        j32 = json.loads(buf32.getvalue())
        _check(rc32 == 2 and j32.get("error_code") == "NO_AGENT_DOCS_FOUND", "T32 empty agent-docs fail-closed rc=2")
        passed += 1

    print(f"SELFTEST PASS: {passed}/32 tests passed (optimize={not __debug__})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit coding-agent MEMORY.md and topic memory files for silent truncation, secrets, stale paths, and rule contradictions."
    )
    parser.add_argument("--memory-dir", type=Path, help="Path to directory containing MEMORY.md and topic .md files.")
    parser.add_argument("--repo-root", type=Path, help="Optional repository root to verify referenced workspace paths.")
    parser.add_argument("--agent-docs", action="store_true", help="Scan only agent memory/instruction/skill Markdown files (AGENTS.md, CLAUDE.md, MEMORY.md, .agents/, .claude/, .codex/, .cursor/).")
    parser.add_argument("--allow-empty", action="store_true", help="Allow 0 matched Markdown files under --agent-docs.")
    parser.add_argument("--exclude-dir", action="append", default=[], help="Relative directory prefix inside --memory-dir to exclude (repeatable).")
    parser.add_argument("--max-lines", type=int, default=DEFAULT_MAX_LINES, help="Line truncation cap for MEMORY.md (default: 200).")
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES, help="Byte truncation cap for MEMORY.md (default: 25600).")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown", help="Output report format.")
    parser.add_argument("--selftest", action="store_true", help="Run 32 built-in offline verification tests.")
    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest()

    def _emit_cli_err(code: str, msg: str) -> int:
        if args.format == "json":
            print(json.dumps({"error_code": code, "error": msg}, ensure_ascii=False, indent=2))
        else:
            print(f"Error [{code}]: {msg}", file=sys.stderr)
        return 2

    if args.max_lines <= 0 or args.max_bytes <= 0:
        return _emit_cli_err("INVALID_LIMIT", "--max-lines and --max-bytes must be positive integers.")

    if args.memory_dir is None:
        return _emit_cli_err("MISSING_MEMORY_DIR", "specify --memory-dir or --selftest.")
    if not args.memory_dir.is_dir():
        return _emit_cli_err("MEMORY_DIR_NOT_FOUND", f"memory directory not found: {args.memory_dir}")
    if args.repo_root is not None and not args.repo_root.is_dir():
        return _emit_cli_err("REPO_ROOT_NOT_FOUND", f"repo root directory not found: {args.repo_root}")

    report = audit_memory_dir(
        memory_dir=args.memory_dir,
        repo_root=args.repo_root,
        max_lines=args.max_lines,
        max_bytes=args.max_bytes,
        exclude_dirs=tuple(args.exclude_dir or ()),
        agent_docs_only=bool(args.agent_docs),
    )
    if args.agent_docs and not args.allow_empty and report["memory_files_scanned"] == 0 and report["blocking_count"] == 0:
        return _emit_cli_err("NO_AGENT_DOCS_FOUND", "No agent memory or instruction Markdown files found under --memory-dir.")
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(report), end="")
    return 1 if report["verdict"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
