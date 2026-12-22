#!/usr/bin/env python3
"""Re-runnable local verifier for cross-client AGENTS.md loading boundaries
and HarnessTax prefix/quadratic context cost sensitivity.

Scope & honesty boundary:
- Verifies deterministic filesystem/contract loading rules documented for
  Codex CLI (32 KiB project_doc_max_bytes, empty AGENTS.override.md shadowing,
  0.169.0+ untrusted directory requiring --trust) and Claude Code
  (v2.1.277+/2.1.281+ CLAUDE.md/CLAUDE.local.md fallback suppression,
  @AGENTS.md blank-line separation rule #110857).
- Computes cumulative input token sensitivity using HarnessTax (arXiv:2612.05657v1)
  Appendix C.3 formula: T(n, p, h) = n * p + h * n * (n - 1) / 2.
- Does NOT execute closed-source CLIs (Claude Code / Codex / Cursor) against live
  models; live closed-source CLI runtime behavior is explicitly marked "未验证".
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

try:
  import tomllib
except ImportError:  # pragma: no cover
  tomllib = None  # type: ignore[assignment]

CODEX_DEFAULT_MAX_BYTES = 32 * 1024  # 32 KiB project_doc_max_bytes
MAX_IMPORT_HOPS = 5
LIVE_CLI_STATUS = "未验证（本地纯确定性契约核查，未调用闭源 CLI 在线模型）"
_INLINE_CODE_RE = re.compile(r"`[^`]+`")
_AT_MD_TOKEN_RE = re.compile(r"(?:^|\s)@([A-Za-z0-9_./-]+\.md)(?![A-Za-z0-9_./-])")


def _is_link_or_junction(p: Path) -> bool:
  is_junc = getattr(os.path, "isjunction", None)
  return p.is_symlink() or bool(is_junc and is_junc(p))


def _normalize_excludes(raw: list[str] | None) -> tuple[list[str], str | None]:
  out: list[str] = []
  for item in raw or []:
    s = item.strip()
    if not s:
      return [], "ERROR: --exclude prefix cannot be empty."
    if s.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", s):
      return [], f"ERROR: --exclude must be a relative path inside repository: {item!r}"
    parts = [p for p in s.replace("\\", "/").split("/") if p and p != "."]
    if not parts:
      return [], f"ERROR: --exclude cannot target repository root: {item!r}"
    if any(p == ".." for p in parts):
      return [], f"ERROR: --exclude cannot contain '..': {item!r}"
    out.append("/".join(parts))
  return out, None


def _is_excluded(rel_posix: str, excludes: list[str]) -> bool:
  return any(rel_posix == ex or rel_posix.startswith(ex + "/") for ex in excludes)


@dataclass
class ClientLoadResult:
  client: str
  loaded_files: list[str]
  warnings: list[str]
  errors: list[str]
  total_bytes: int
  truncated: bool


def estimate_tokens(text: str) -> int:
  """Rough CJK + ASCII token estimate (deterministic, no external tokenizer)."""
  cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
  other = len(text) - cjk
  # Empirical heuristic: ~1.5 tokens per CJK char, ~0.25 tokens per ASCII char
  return max(1, int(round(cjk * 1.5 + other * 0.25))) if text else 0


def _rel(root: Path, path: Path) -> str:
  try:
    return path.relative_to(root).as_posix()
  except ValueError:
    return path.name


def extract_at_imports(text: str) -> tuple[list[str], list[str]]:
  """Extract @*.md imports outside fenced/inline code blocks and check #110857 tag separation."""
  lines = text.splitlines()
  targets: list[str] = []
  issues: list[str] = []
  in_fence = False
  fence_marker = ""

  for idx, raw in enumerate(lines):
    stripped = raw.strip()
    if not in_fence:
      if stripped.startswith("```") or stripped.startswith("~~~"):
        in_fence = True
        fence_marker = stripped[:3]
        continue
    else:
      if stripped.startswith(fence_marker):
        in_fence = False
        fence_marker = ""
      continue

    cleaned = _INLINE_CODE_RE.sub(" ", raw)
    line_hits = _AT_MD_TOKEN_RE.findall(cleaned)
    for rel_target in line_hits:
      if rel_target not in targets:
        targets.append(rel_target)
    if line_hits and stripped.startswith("@") and idx > 0:
      prev = lines[idx - 1].strip()
      if prev and re.match(r"^<[^>]+>$", prev):
        issues.append(
            f"line {idx + 1}: `@{line_hits[0]}` 紧跟标签 `{prev}` 且无空行分隔，"
            "在 Claude Code 已知问题 (#110857) 中可能无法展开"
        )
  return targets, issues


def check_at_import_syntax(text: str) -> tuple[bool, list[str]]:
  """Check whether AGENTS.md is imported cleanly (blank-line separated from tags)."""
  targets, issues = extract_at_imports(text)
  imports_agents = any(Path(t).name == "AGENTS.md" for t in targets)
  return imports_agents, issues


def read_codex_project_config(repo_root: Path) -> dict[str, Any]:
  """Read optional .codex/config.toml for project_doc_max_bytes (stdlib tomllib)."""
  cfg_path = repo_root / ".codex" / "config.toml"
  result: dict[str, Any] = {
      "config_exists": cfg_path.is_file(),
      "project_doc_max_bytes": CODEX_DEFAULT_MAX_BYTES,
      "source": "default_32kib",
      "parse_error": None,
  }
  if not cfg_path.is_file() or tomllib is None:
    return result
  try:
    data = tomllib.loads(cfg_path.read_text(encoding="utf-8-sig"))
  except Exception as exc:
    result["parse_error"] = str(exc)
    return result
  val = data.get("project_doc_max_bytes")
  if isinstance(val, int) and not isinstance(val, bool) and val > 0:
    result["project_doc_max_bytes"] = val
    result["source"] = ".codex/config.toml"
  return result


def simulate_codex_load(
    repo_root: Path,
    cwd: Path,
    trusted: bool = True,
    max_bytes: int = CODEX_DEFAULT_MAX_BYTES,
) -> ClientLoadResult:
  """Simulate Codex CLI instruction chain from repo_root down to cwd."""
  repo_root = repo_root.resolve()
  cwd = cwd.resolve()
  loaded: list[str] = []
  warnings: list[str] = []
  errors: list[str] = []

  if not trusted:
    warnings.append(
        "Codex 0.169.0+ 在未信任目录（如全新 CI Runner）默认跳过 "
        ".codex/config.toml、项目 MCP 与 AGENTS.md，需显式传入 --trust"
    )
    return ClientLoadResult(
        client="codex-cli",
        loaded_files=[],
        warnings=warnings,
        errors=errors,
        total_bytes=0,
        truncated=False,
    )

  # Walk directories from repo_root to cwd inclusive
  rel_parts = cwd.relative_to(repo_root).parts
  chain = [repo_root]
  cur = repo_root
  for part in rel_parts:
    cur = cur / part
    chain.append(cur)

  total_bytes = 0
  truncated = False
  for directory in chain:
    override = directory / "AGENTS.override.md"
    agents = directory / "AGENTS.md"
    chosen: Path | None = None
    if override.is_file():
      chosen = override
      override_text = override.read_text(encoding="utf-8-sig", errors="replace")
      if (override.stat().st_size == 0 or not override_text.strip()) and agents.is_file():
        errors.append(
            f"{_rel(repo_root, override)} 为空/纯空白文件但优先级高于 "
            f"{_rel(repo_root, agents)}，会静默遮蔽同目录 AGENTS.md"
        )
    elif agents.is_file():
      chosen = agents

    if chosen is not None:
      size = chosen.stat().st_size
      prev_total = total_bytes
      total_bytes += size
      if total_bytes > max_bytes:
        if not truncated:
          truncated = True
          loaded.append(f"{_rel(repo_root, chosen)} (truncated)")
          errors.append(
              f"Codex 累计指令 {total_bytes} B 超过默认上限 {max_bytes} B "
              "(32 KiB project_doc_max_bytes)，尾部规则将被静默截断"
          )
        else:
          loaded.append(f"{_rel(repo_root, chosen)} (skipped: budget exhausted at {prev_total} B)")
      else:
        loaded.append(_rel(repo_root, chosen))

  if not loaded:
    warnings.append("未在目录链中发现 AGENTS.md 或 AGENTS.override.md")

  return ClientLoadResult(
      client="codex-cli",
      loaded_files=loaded,
      warnings=warnings,
      errors=errors,
      total_bytes=total_bytes,
      truncated=truncated,
  )


def simulate_claude_code_load(
    repo_root: Path,
    cwd: Path,
    exclude_prefixes: list[str] | None = None,
) -> ClientLoadResult:
  """Simulate Claude Code default `claude-md-or-agents-md` discovery contract (up to 5-hop @import)."""
  repo_root = repo_root.resolve()
  cwd = cwd.resolve()
  excludes = exclude_prefixes or []
  loaded: list[str] = []
  warnings: list[str] = []
  errors: list[str] = []
  total_bytes = 0

  rel_parts = cwd.relative_to(repo_root).parts
  chain = [repo_root]
  cur = repo_root
  for part in rel_parts:
    cur = cur / part
    chain.append(cur)

  suppressors: list[Path] = []
  imported_targets: set[Path] = set()

  def _walk_imports(seed_file: Path, seed_rel: str, seed_targets: list[str]) -> None:
    nonlocal total_bytes
    queue: list[tuple[Path, str, list[str], int]] = [(seed_file, seed_rel, seed_targets, 0)]
    visited_sources: set[Path] = {seed_file.resolve()}
    while queue:
      src_file, src_rel, cur_targets, depth = queue.pop(0)
      if depth >= MAX_IMPORT_HOPS:
        continue
      for rel_target in cur_targets:
        raw_cand = src_file.parent / rel_target
        if not raw_cand.exists() and not raw_cand.is_symlink() and not rel_target.startswith("."):
          alt_cand = repo_root / rel_target
          if alt_cand.exists() or alt_cand.is_symlink():
            raw_cand = alt_cand
        has_link = _is_link_or_junction(raw_cand)
        if not has_link:
          try:
            rel_probe = raw_cand.resolve().relative_to(repo_root)
            walk_p = repo_root
            for seg in rel_probe.parts:
              walk_p = walk_p / seg
              if _is_link_or_junction(walk_p):
                has_link = True
                break
          except ValueError:
            pass
        if has_link:
          errors.append(f"{src_rel} 引用了符号链接或 NTFS 联接目标 @{rel_target}（禁止逃逸）")
          continue
        resolved = raw_cand.resolve()
        if not resolved.is_relative_to(repo_root):
          errors.append(f"{src_rel} 引用了越界路径 @{rel_target}（超出工作区根目录）")
          continue
        if not resolved.is_file():
          errors.append(f"{src_rel} 引用了 @{rel_target}，但目标文件不存在")
          continue
        imp_rel = _rel(repo_root, resolved)
        if _is_excluded(imp_rel, excludes):
          continue
        if resolved not in imported_targets:
          imported_targets.add(resolved)
          t_bytes = resolved.stat().st_size
          loaded.append(f"{imp_rel} (via @{rel_target})")
          total_bytes += t_bytes
        if resolved not in visited_sources:
          visited_sources.add(resolved)
          sub_text = resolved.read_text(encoding="utf-8-sig", errors="replace")
          sub_targets, sub_syntax = extract_at_imports(sub_text)
          if sub_syntax:
            errors.extend(f"{imp_rel}: {msg}" for msg in sub_syntax)
          if sub_targets and not sub_syntax:
            queue.append((resolved, imp_rel, sub_targets, depth + 1))

  for directory in chain:
    candidates = [
        directory / "CLAUDE.md",
        directory / ".claude" / "CLAUDE.md",
        directory / "CLAUDE.local.md",
    ]
    for cand in candidates:
      if not cand.exists() and not cand.is_symlink():
        continue
      cand_rel = _rel(repo_root, cand)
      if _is_excluded(cand_rel, excludes):
        continue
      if _is_link_or_junction(cand):
        errors.append(f"{cand_rel}: 禁止使用符号链接或 NTFS 联接作为指令入口")
        continue
      if cand.is_file():
        suppressors.append(cand)
        text = cand.read_text(encoding="utf-8-sig", errors="replace")
        loaded.append(cand_rel)
        total_bytes += len(text.encode("utf-8"))
        import_targets, syntax_issues = extract_at_imports(text)
        if syntax_issues:
          errors.extend(f"{cand_rel}: {msg}" for msg in syntax_issues)
        if import_targets and not syntax_issues:
          _walk_imports(cand, cand_rel, import_targets)

  chain_agents = [
      (d / "AGENTS.md").resolve()
      for d in chain
      if (d / "AGENTS.md").is_file()
      and not _is_link_or_junction(d / "AGENTS.md")
      and not _is_excluded(_rel(repo_root, d / "AGENTS.md"), excludes)
  ]

  if suppressors:
    suppressed_agents = [p for p in chain_agents if p not in imported_targets]
    for ag in suppressed_agents:
      errors.append(
          f"存在 CLAUDE.md / .claude/CLAUDE.md / CLAUDE.local.md 抑制项，且 "
          f"{_rel(repo_root, ag)} 未通过 @AGENTS.md 显式导入："
          "Claude Code 默认 claude-md-or-agents-md 会跳过该 AGENTS.md"
      )
  else:
    for ag in chain_agents:
      loaded.append(f"{_rel(repo_root, ag)} (native fallback)")
      total_bytes += ag.stat().st_size

  if any(
      (d / "AGENTS.override.md").is_file()
      and not _is_excluded(_rel(repo_root, d / "AGENTS.override.md"), excludes)
      for d in chain
  ):
    warnings.append(
        "Claude Code 不读取 AGENTS.override.md / AGENTS.local.md / .agents/，跨端共享勿依赖 override"
    )

  if not loaded:
    warnings.append("未在目录链中发现 CLAUDE.md 或 AGENTS.md")

  return ClientLoadResult(
      client="claude-code",
      loaded_files=loaded,
      warnings=warnings,
      errors=errors,
      total_bytes=total_bytes,
      truncated=False,
  )


def quadratic_input_tokens(calls: int, prefix_tokens: int, per_call_growth: int) -> int:
  """HarnessTax Appendix C.3 pre-compaction cumulative input token model:
  T(n, p, h) = n * p + h * n * (n - 1) / 2
  """
  if calls <= 0:
    return 0
  return calls * prefix_tokens + per_call_growth * calls * (calls - 1) // 2


def run_cost_sensitivity(repo_agents_tokens: int) -> dict[str, Any]:
  """Compare minimal vs bloated harness + subagent cost multipliers across horizons."""
  profiles = {
      "minimal_4tool_pi_like": {"prefix": 2500 + repo_agents_tokens, "h": 1500, "mult": 1.0},
      "bloated_23tool_like": {"prefix": 32000 + repo_agents_tokens, "h": 1500, "mult": 1.0},
      "bloated_23tool_output_cap": {"prefix": 32000 + repo_agents_tokens, "h": 1200, "mult": 1.0},
      "bloated_plus_subagents_3x": {"prefix": 32000 + repo_agents_tokens, "h": 1500, "mult": 3.0},
  }
  horizons = {"short_10_calls": 10, "medium_30_calls": 30, "long_80_calls": 80}
  table: dict[str, dict[str, Any]] = {}
  for h_name, n in horizons.items():
    base = quadratic_input_tokens(
        n,
        profiles["minimal_4tool_pi_like"]["prefix"],
        profiles["minimal_4tool_pi_like"]["h"],
    )
    row: dict[str, Any] = {}
    for p_name, cfg in profiles.items():
      raw = int(round(quadratic_input_tokens(n, cfg["prefix"], cfg["h"]) * cfg["mult"]))
      row[p_name] = {
          "cumulative_input_tokens": raw,
          "ratio_vs_minimal": round(raw / base, 2) if base else 0.0,
      }
    table[h_name] = row
  return {
      "formula": "T(n, p, h) = n * p + h * n * (n - 1) / 2 (HarnessTax Appendix C.3)",
      "repo_agents_estimated_tokens": repo_agents_tokens,
      "horizons": table,
  }


SKIP_DIRS = {
    ".git",
    "__pycache__",
    ".cache",
    ".venv",
    "venv",
    "node_modules",
    ".svelte-kit",
    "dist",
    "build",
    ".turbo",
    ".next",
    "coverage",
    ".pytest_cache",
    ".mypy_cache",
}
INSTRUCTION_NAMES = {"AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "CLAUDE.local.md"}


def _discover_git_worktree_root(start_dir: Path) -> Path | None:
  """Walk ancestors to find enclosing Git repo or linked-worktree root (.git dir or pointer file)."""
  cur = start_dir.resolve()
  for _ in range(10):
    git_marker = cur / ".git"
    if (git_marker.is_dir() or git_marker.is_file()) and not _is_link_or_junction(git_marker):
      return cur
    parent = cur.parent
    if parent == cur or _is_link_or_junction(parent):
      break
    cur = parent
  return None


def _check_subpath_no_link(root_res: Path, sub_res: Path) -> bool:
  """Return True if sub_res is inside root_res and traverses zero symlinks/junctions."""
  if not sub_res.is_relative_to(root_res):
    return False
  cur = root_res
  for part in sub_res.relative_to(root_res).parts:
    cur = cur / part
    if _is_link_or_junction(cur):
      return False
  return True


def discover_instruction_files(
    repo_root: Path,
    exclude_prefixes: list[str] | None = None,
    symlink_errors: list[str] | None = None,
) -> list[dict[str, Any]]:
  """Walk the repository tree with os.walk pruning SKIP_DIRS and excludes."""
  repo_root = repo_root.resolve()
  excludes = exclude_prefixes or []
  found: list[dict[str, Any]] = []
  for dirpath, dirnames, filenames in os.walk(repo_root, followlinks=False):
    cur_dir = Path(dirpath)
    cur_rel = "" if cur_dir == repo_root else cur_dir.relative_to(repo_root).as_posix()
    kept_dirs: list[str] = []
    for d in sorted(dirnames):
      if d in SKIP_DIRS:
        continue
      rel_d = f"{cur_rel}/{d}" if cur_rel else d
      if _is_excluded(rel_d, excludes):
        continue
      dp = cur_dir / d
      if _is_link_or_junction(dp):
        if symlink_errors is not None:
          symlink_errors.append(f"{rel_d}: 发现符号链接或 NTFS 联接目录（禁止逃逸工作区）")
        continue
      kept_dirs.append(d)
    dirnames[:] = kept_dirs
    for fname in sorted(filenames):
      if fname not in INSTRUCTION_NAMES:
        continue
      path = cur_dir / fname
      rel_f = path.relative_to(repo_root).as_posix()
      if _is_excluded(rel_f, excludes):
        continue
      if _is_link_or_junction(path):
        if symlink_errors is not None:
          symlink_errors.append(f"{rel_f}: 禁止使用符号链接或 NTFS 联接作为指令文件")
        continue
      if not path.is_file():
        continue
      rel = path.relative_to(repo_root)
      size = path.stat().st_size
      parent_posix = rel.parent.as_posix() if rel.parent != Path(".") else "."
      found.append({
          "path": rel_f,
          "bytes": size,
          "dir": parent_posix,
      })
  found.sort(key=lambda item: item["path"])
  return found


def _effective_audit_dir(rel_dir: str) -> str:
  """Map .claude config directory back to its owning workspace directory."""
  if rel_dir == ".claude":
    return "."
  if rel_dir.endswith("/.claude"):
    return rel_dir[: -len("/.claude")] or "."
  return rel_dir


def audit_repository(
    repo_root: Path,
    max_bytes_override: int | None = None,
    exclude_prefixes: list[str] | None = None,
    target_cwd: Path | None = None,
) -> dict[str, Any]:
  repo_root = repo_root.resolve()
  cwd_res = target_cwd.resolve() if target_cwd is not None else repo_root
  explicit_sub_cwd = cwd_res != repo_root
  target_cwd_rel = "." if not explicit_sub_cwd else cwd_res.relative_to(repo_root).as_posix()
  excludes = exclude_prefixes or []
  agents_path = repo_root / "AGENTS.md"
  claude_path = repo_root / "CLAUDE.md"

  codex_cfg = read_codex_project_config(repo_root)
  effective_max_bytes = (
      max_bytes_override
      if (max_bytes_override is not None and max_bytes_override > 0)
      else codex_cfg["project_doc_max_bytes"]
  )
  budget_source = "cli:--max-bytes" if (max_bytes_override is not None and max_bytes_override > 0) else codex_cfg["source"]

  ag_ok = agents_path.is_file() and not _is_link_or_junction(agents_path) and not _is_excluded("AGENTS.md", excludes)
  cl_ok = claude_path.is_file() and not _is_link_or_junction(claude_path) and not _is_excluded("CLAUDE.md", excludes)
  agents_bytes = agents_path.stat().st_size if ag_ok else 0
  claude_bytes = claude_path.stat().st_size if cl_ok else 0
  agents_text = agents_path.read_text(encoding="utf-8-sig", errors="replace") if ag_ok else ""
  claude_text = claude_path.read_text(encoding="utf-8-sig", errors="replace") if cl_ok else ""

  agents_tokens = estimate_tokens(agents_text)
  claude_tokens = estimate_tokens(claude_text)

  codex_trusted = simulate_codex_load(repo_root, cwd_res, trusted=True, max_bytes=effective_max_bytes)
  codex_untrusted_ci = simulate_codex_load(repo_root, cwd_res, trusted=False, max_bytes=effective_max_bytes)
  claude_load = simulate_claude_code_load(repo_root, cwd_res, exclude_prefixes=excludes)

  symlink_errors: list[str] = []
  all_instruction_files = discover_instruction_files(repo_root, exclude_prefixes=excludes, symlink_errors=symlink_errors)
  if symlink_errors:
    claude_load.errors.extend(symlink_errors)

  nested_dirs = sorted({
      eff
      for item in all_instruction_files
      for eff in [_effective_audit_dir(item["dir"])]
      if eff != "." and not _is_excluded(eff, excludes)
  })
  nested_audits: list[dict[str, Any]] = []
  for rel_dir in nested_dirs:
    sub_path = repo_root / rel_dir
    c_sim = simulate_codex_load(repo_root, sub_path, trusted=True, max_bytes=effective_max_bytes)
    cl_sim = simulate_claude_code_load(repo_root, sub_path, exclude_prefixes=excludes)
    nested_audits.append({
        "dir": rel_dir,
        "codex_total_bytes": c_sim.total_bytes,
        "codex_truncated": c_sim.truncated,
        "codex_errors": c_sim.errors,
        "claude_errors": cl_sim.errors,
    })

  has_at_import = any(
      f == "AGENTS.md" or f.startswith("AGENTS.md (via @")
      for f in claude_load.loaded_files
  ) or check_at_import_syntax(claude_text)[0]
  dual_file_drift_risk = ag_ok and cl_ok and not has_at_import
  if explicit_sub_cwd:
    total_errors = len(codex_trusted.errors) + len(claude_load.errors)
  else:
    total_errors = (
        len(codex_trusted.errors)
        + len(claude_load.errors)
        + sum(len(n["codex_errors"]) + len(n["claude_errors"]) for n in nested_audits)
    )
  eff_cost_tokens = agents_tokens if not explicit_sub_cwd else max(agents_tokens, int(round(codex_trusted.total_bytes * 0.25)))

  return {
      "repo_name": repo_root.name,
      "target_cwd": target_cwd_rel,
      "live_closed_source_cli_verification": LIVE_CLI_STATUS,
      "codex_budget": {
          "max_bytes": effective_max_bytes,
          "source": budget_source,
          "config_exists": codex_cfg["config_exists"],
          "parse_error": codex_cfg["parse_error"],
      },
      "total_errors": total_errors,
      "instruction_files": {
          "AGENTS.md": {
              "exists": agents_path.is_file(),
              "bytes": agents_bytes,
              "pct_of_codex_32kib_budget": round(agents_bytes / effective_max_bytes * 100, 2),
              "estimated_tokens": agents_tokens,
          },
          "CLAUDE.md": {
              "exists": claude_path.is_file(),
              "bytes": claude_bytes,
              "estimated_tokens": claude_tokens,
              "imports_agents_md": has_at_import,
          },
          "dual_file_drift_risk": dual_file_drift_risk,
          "discovered_all_count": len(all_instruction_files),
          "discovered_all": all_instruction_files,
          "nested_dir_audits": nested_audits,
      },
      "client_simulations": {
          "codex_trusted": asdict(codex_trusted),
          "codex_untrusted_ci": asdict(codex_untrusted_ci),
          "claude_code_default": asdict(claude_load),
      },
      "cost_sensitivity": run_cost_sensitivity(eff_cost_tokens),
  }


def run_selftests() -> dict[str, Any]:
  """8 deterministic unit/regression tests covering normal, failure & missing-input cases."""
  cases: list[dict[str, Any]] = []

  def record(name: str, passed: bool, detail: str) -> None:
    cases.append({"case": name, "passed": passed, "detail": detail})

  with tempfile.TemporaryDirectory(prefix="harness_audit_") as tmp:
    base = Path(tmp)

    # 1. Normal: AGENTS.md + CLAUDE.md with clean @AGENTS.md import
    d1 = base / "c1_normal"
    d1.mkdir()
    (d1 / "AGENTS.md").write_text("# Rules\nRun pytest.\n", encoding="utf-8")
    (d1 / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
    r_codex = simulate_codex_load(d1, d1, trusted=True)
    r_claude = simulate_claude_code_load(d1, d1)
    ok1 = (not r_codex.errors and not r_claude.errors and "AGENTS.md (via @AGENTS.md)" in r_claude.loaded_files)
    record("1_normal_shared_at_import", ok1, f"codex={r_codex.loaded_files}, claude={r_claude.loaded_files}")

    # 2. Failure: Codex > 32 KiB truncation (36 KiB)
    d2 = base / "c2_codex_36kib"
    (d2 / "pkg").mkdir(parents=True)
    (d2 / "AGENTS.md").write_text("A" * (20 * 1024), encoding="utf-8")
    (d2 / "pkg" / "AGENTS.md").write_text("B" * (16 * 1024), encoding="utf-8")
    r2 = simulate_codex_load(d2, d2 / "pkg", trusted=True)
    record("2_codex_36kib_truncation", r2.truncated and len(r2.errors) == 1, f"bytes={r2.total_bytes}, truncated={r2.truncated}")

    # 3. Failure: Empty AGENTS.override.md silently shadowing AGENTS.md
    d3 = base / "c3_empty_override"
    d3.mkdir()
    (d3 / "AGENTS.md").write_text("# Important rules\n", encoding="utf-8")
    (d3 / "AGENTS.override.md").write_text("", encoding="utf-8")
    r3 = simulate_codex_load(d3, d3, trusted=True)
    ok3 = any("静默遮蔽" in e for e in r3.errors)
    record("3_empty_override_shadows_agents", ok3, f"errors={r3.errors}")

    # 4. Boundary: Codex 0.169.0+ untrusted CI dir skips AGENTS.md until --trust
    r4_untrusted = simulate_codex_load(d1, d1, trusted=False)
    r4_trusted = simulate_codex_load(d1, d1, trusted=True)
    ok4 = (r4_untrusted.loaded_files == [] and any("--trust" in w for w in r4_untrusted.warnings) and r4_trusted.loaded_files == ["AGENTS.md"])
    record("4_codex_untrusted_ci_requires_trust", ok4, f"untrusted={r4_untrusted.loaded_files}, trusted={r4_trusted.loaded_files}")

    # 5. Failure: Ancestor CLAUDE.local.md suppresses native AGENTS.md fallback
    d5 = base / "c5_ancestor_local_suppress"
    (d5 / "sub").mkdir(parents=True)
    (d5 / "CLAUDE.local.md").write_text("Local personal note\n", encoding="utf-8")
    (d5 / "sub" / "AGENTS.md").write_text("# Sub rules\n", encoding="utf-8")
    r5 = simulate_claude_code_load(d5, d5 / "sub")
    ok5 = any("抑制项" in e for e in r5.errors)
    record("5_claude_local_suppresses_agents", ok5, f"errors={r5.errors}")

    # 6. Failure: @AGENTS.md glued to <role> without blank line (#110857)
    d6 = base / "c6_blankline_bug"
    d6.mkdir()
    (d6 / "AGENTS.md").write_text("# Rules\n", encoding="utf-8")
    (d6 / "CLAUDE.md").write_text("\n".join(["<role>", "@AGENTS.md", "</role>", ""]), encoding="utf-8")
    r6 = simulate_claude_code_load(d6, d6)
    ok6 = any("#110857" in e for e in r6.errors)
    record("6_claude_at_import_blankline_110857", ok6, f"errors={r6.errors}")

    # 7. Missing input: empty repo directory (neither AGENTS.md nor CLAUDE.md)
    d7 = base / "c7_missing_files"
    d7.mkdir()
    r7_codex = simulate_codex_load(d7, d7, trusted=True)
    r7_claude = simulate_claude_code_load(d7, d7)
    ok7 = (r7_codex.loaded_files == [] and r7_claude.loaded_files == [] and len(r7_codex.warnings) == 1 and len(r7_claude.warnings) == 1)
    record("7_missing_instruction_files_graceful", ok7, f"codex_warn={r7_codex.warnings}")

    # 8. Cost model sanity: bloated 23-tool prefix dominates short tasks; subagents 3x amplifies long tasks
    c8 = run_cost_sensitivity(repo_agents_tokens=800)
    short_ratio = c8["horizons"]["short_10_calls"]["bloated_23tool_like"]["ratio_vs_minimal"]
    long_sub_ratio = c8["horizons"]["long_80_calls"]["bloated_plus_subagents_3x"]["ratio_vs_minimal"]
    ok8 = (short_ratio > 3.0 and long_sub_ratio > 4.0)
    record("8_quadratic_prefix_and_subagent_cost_model", ok8, f"short_23tool={short_ratio}x, long_subagent3x={long_sub_ratio}x")

    # 9. Regression: nested CLAUDE.md importing @AGENTS.md must NOT mask un-imported ancestor root AGENTS.md
    d9 = base / "c9_nested_import_root_suppressed"
    (d9 / "templates").mkdir(parents=True)
    (d9 / "AGENTS.md").write_text("# Root rules\n", encoding="utf-8")
    (d9 / "CLAUDE.md").write_text("# Root claude without import\n", encoding="utf-8")
    (d9 / "templates" / "AGENTS.md").write_text("# Nested rules\n", encoding="utf-8")
    (d9 / "templates" / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
    r9 = simulate_claude_code_load(d9, d9 / "templates")
    ok9 = any("AGENTS.md 未通过 @AGENTS.md 显式导入" in e for e in r9.errors)
    record("9_nested_import_does_not_mask_root_agents", ok9, f"errors={r9.errors}")

    # 10. .claude/CLAUDE.md importing @../AGENTS.md resolves root AGENTS.md cleanly
    d10 = base / "c10_dot_claude_rel_import"
    (d10 / ".claude").mkdir(parents=True)
    (d10 / "AGENTS.md").write_text("# Root rules\n", encoding="utf-8")
    (d10 / ".claude" / "CLAUDE.md").write_text("# Local\n\n@../AGENTS.md\n", encoding="utf-8")
    r10 = simulate_claude_code_load(d10, d10)
    ok10 = (not r10.errors) and any("AGENTS.md (via @../AGENTS.md)" in f for f in r10.loaded_files)
    record("10_dot_claude_relative_at_import", ok10, f"loaded={r10.loaded_files}, errors={r10.errors}")

    # 11. @./AGENTS.md relative import supported cleanly
    d11 = base / "c11_dot_slash_import"
    d11.mkdir()
    (d11 / "AGENTS.md").write_text("# Root\n", encoding="utf-8")
    (d11 / "CLAUDE.md").write_text("@./AGENTS.md\n", encoding="utf-8")
    r11 = simulate_claude_code_load(d11, d11)
    ok11 = (not r11.errors) and any("AGENTS.md (via @./AGENTS.md)" in f for f in r11.loaded_files)
    record("11_dot_slash_at_import", ok11, f"loaded={r11.loaded_files}")

    # 12. Fenced code block @AGENTS.md must NOT count as a live import
    d12 = base / "c12_fenced_code_ignored"
    d12.mkdir()
    (d12 / "AGENTS.md").write_text("# Root\n", encoding="utf-8")
    (d12 / "CLAUDE.md").write_text("\n".join(["# Doc", "```markdown", "@AGENTS.md", "```", ""]), encoding="utf-8")
    r12 = simulate_claude_code_load(d12, d12)
    ok12 = any("抑制项" in e for e in r12.errors) and not any("via @" in f for f in r12.loaded_files)
    record("12_fenced_at_import_ignored", ok12, f"errors={r12.errors}")

    # 13. Whitespace / UTF-8 BOM only AGENTS.override.md triggers silent shadow error
    d13 = base / "c13_ws_bom_override"
    d13.mkdir()
    (d13 / "AGENTS.md").write_text("# Rules\n", encoding="utf-8")
    (d13 / "AGENTS.override.md").write_text("\ufeff  \n\t\n", encoding="utf-8")
    r13 = simulate_codex_load(d13, d13, trusted=True)
    ok13 = any("静默遮蔽" in e for e in r13.errors)
    record("13_whitespace_bom_override_shadows", ok13, f"errors={r13.errors}")

    # 14. .codex/config.toml project_doc_max_bytes overrides default 32 KiB
    d14 = base / "c14_codex_config_budget"
    (d14 / ".codex").mkdir(parents=True)
    (d14 / ".codex" / "config.toml").write_text("project_doc_max_bytes = 65536\n", encoding="utf-8")
    (d14 / "AGENTS.md").write_text("A" * 40000, encoding="utf-8")
    ra14 = audit_repository(d14)
    ok14 = (
        ra14["codex_budget"]["max_bytes"] == 65536
        and ra14["codex_budget"]["source"] == ".codex/config.toml"
        and ra14["client_simulations"]["codex_trusted"]["truncated"] is False
        and ra14["total_errors"] == 0
    )
    record("14_codex_config_toml_budget", ok14, f"budget={ra14['codex_budget']}")

    # 15. discover_instruction_files prunes SKIP_DIRS and maps .claude to owning dir
    d15 = base / "c15_prune_and_dot_claude"
    (d15 / ".claude").mkdir(parents=True)
    (d15 / "node_modules" / "pkg").mkdir(parents=True)
    (d15 / "AGENTS.md").write_text("# Root\n", encoding="utf-8")
    (d15 / ".claude" / "CLAUDE.md").write_text("@../AGENTS.md\n", encoding="utf-8")
    (d15 / "node_modules" / "pkg" / "AGENTS.md").write_text("# Ignored\n", encoding="utf-8")
    ra15 = audit_repository(d15)
    disc15 = [x["path"] for x in ra15["instruction_files"]["discovered_all"]]
    ok15 = (
        "node_modules/pkg/AGENTS.md" not in disc15
        and ra15["instruction_files"]["nested_dir_audits"] == []
        and ra15["total_errors"] == 0
    )
    record("15_prune_skip_dirs_and_dot_claude_map", ok15, f"disc={disc15}, nested={ra15['instruction_files']['nested_dir_audits']}")

    # 16. audit_repository reports non-zero total_errors on broken repo for --fail-on-error
    ra16 = audit_repository(d3)
    ok16 = ra16["total_errors"] >= 1
    record("16_total_errors_nonzero_for_ci_gate", ok16, f"total_errors={ra16['total_errors']}")

    # 17. Mid-line @AGENTS.md + 2-hop general @docs/*.md transitive expansion & inline backtick ignore
    d17 = base / "c17_midline_and_2hop"
    (d17 / "docs").mkdir(parents=True)
    (d17 / "AGENTS.md").write_text("# Root contract\n", encoding="utf-8")
    (d17 / "docs" / "hop1.md").write_text("Hop1 body\nSee @hop2.md\n", encoding="utf-8")
    (d17 / "docs" / "hop2.md").write_text("Hop2 body " + ("x" * 600) + "\n", encoding="utf-8")
    (d17 / "CLAUDE.md").write_text("Follow @AGENTS.md and @docs/hop1.md (ignore `@fake.md`).\n", encoding="utf-8")
    ra17 = audit_repository(d17)
    cl17 = ra17["client_simulations"]["claude_code_default"]
    ok17 = (
        ra17["total_errors"] == 0
        and ra17["instruction_files"]["CLAUDE.md"]["imports_agents_md"] is True
        and cl17["total_bytes"] >= 650
    )
    record("17_midline_and_transitive_2hop_import", ok17, f"bytes={cl17['total_bytes']}, errors={cl17['errors']}")

    # 18. Broken 2nd-hop @import inside imported doc increments total_errors
    (d17 / "docs" / "hop2.md").write_text("Broken @missing_leaf.md\n", encoding="utf-8")
    ra18 = audit_repository(d17)
    record("18_broken_2nd_hop_import_detected", ra18["total_errors"] >= 1, f"errors={ra18['total_errors']}")

    # 19. Out-of-workspace @../outside.md escape rejected as error (never silently loaded)
    outside19 = base / "outside_leak.md"
    outside19.write_text("LEAK\n", encoding="utf-8")
    d19 = base / "c19_escape"
    d19.mkdir()
    (d19 / "AGENTS.md").write_text("# Root\n", encoding="utf-8")
    (d19 / "CLAUDE.md").write_text("@AGENTS.md\n@../outside_leak.md\n", encoding="utf-8")
    r19 = simulate_claude_code_load(d19, d19)
    ok19 = any("越界" in e for e in r19.errors) and not any("outside_leak.md" in f for f in r19.loaded_files)
    record("19_out_of_workspace_import_rejected", ok19, f"errors={r19.errors}, loaded={r19.loaded_files}")

    # 20. --exclude filters copyable templates/ directory cleanly (AGENTS.md:L53)
    d20 = base / "c20_exclude_templates"
    (d20 / "templates" / "demo").mkdir(parents=True)
    (d20 / "AGENTS.md").write_text("# Clean root\n", encoding="utf-8")
    (d20 / "templates" / "demo" / "AGENTS.md").write_text("T" * 40000, encoding="utf-8")
    ra20 = audit_repository(d20, exclude_prefixes=["templates"])
    record("20_exclude_templates_prefix", ra20["total_errors"] == 0 and ra20["instruction_files"]["discovered_all_count"] == 1, f"errors={ra20['total_errors']}")

    # 21. Invalid --exclude ('../x') and missing --audit-repo return exit code 2
    def _quiet_main(cli_args: list[str]) -> tuple[int, str]:
      buf_out = io.StringIO()
      buf_err = io.StringIO()
      with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
        rc_val = main(cli_args)
      return rc_val, buf_out.getvalue()

    rc_bad_ex, _ = _quiet_main(["--audit-repo", str(d1), "--exclude", "../x"])
    rc_missing_repo, _ = _quiet_main(["--audit-repo", str(base / "no_such_repo_dir")])
    record("21_invalid_exclude_and_missing_repo_rc2", rc_bad_ex == 2 and rc_missing_repo == 2, f"bad_ex={rc_bad_ex}, missing={rc_missing_repo}")

    # 22. Monorepo subpackage auto-discovers enclosing Git directory (.git/) root
    d22 = base / "c22_mono_git"
    (d22 / ".git").mkdir(parents=True)
    (d22 / "packages" / "core").mkdir(parents=True)
    (d22 / "AGENTS.md").write_text("# Monorepo Root Rules\n", encoding="utf-8")
    rc22, out22 = _quiet_main(["--audit-repo", str(d22 / "packages" / "core"), "--json"])
    j22 = json.loads(out22) if out22.strip() else {}
    ra22 = j22.get("repo_audit") or {}
    ok22 = rc22 == 0 and ra22.get("target_cwd") == "packages/core" and "AGENTS.md" in (((ra22.get("client_simulations") or {}).get("codex_trusted") or {}).get("loaded_files") or [])
    record("22_monorepo_subpkg_autodiscovers_git_root", ok22, f"rc={rc22}, cwd={ra22.get('target_cwd')}")

    # 23. Linked git worktree (.git pointer file) root discovery stops at worktree root
    d23 = base / "c23_linked_wt"
    (d23 / "packages" / "svelte" / "src").mkdir(parents=True)
    (d23 / ".git").write_text("gitdir: /tmp/fake_common_git/worktrees/wt1\n", encoding="utf-8")
    (d23 / "AGENTS.md").write_text("# Worktree Root\n", encoding="utf-8")
    rc23, out23 = _quiet_main(["--audit-repo", str(d23 / "packages" / "svelte" / "src"), "--json"])
    j23 = json.loads(out23) if out23.strip() else {}
    ra23 = j23.get("repo_audit") or {}
    ok23 = rc23 == 0 and ra23.get("repo_name") == "c23_linked_wt" and ra23.get("target_cwd") == "packages/svelte/src"
    record("23_linked_worktree_git_file_root_discovery", ok23, f"rc={rc23}, repo={ra23.get('repo_name')}")

    # 24. Explicit --cwd scopes error rollup to requested subpackage chain while preserving sibling clean exit
    d24 = base / "c24_scoped_cwd"
    (d24 / "packages" / "bloated").mkdir(parents=True)
    (d24 / "packages" / "clean").mkdir(parents=True)
    (d24 / "AGENTS.md").write_text("R" * 20480, encoding="utf-8")
    (d24 / "packages" / "bloated" / "AGENTS.md").write_text("B" * 16384, encoding="utf-8")
    (d24 / "packages" / "clean" / "AGENTS.md").write_text("C" * 1024, encoding="utf-8")
    rc24_bad, _ = _quiet_main(["--audit-repo", str(d24), "--cwd", "packages/bloated", "--fail-on-error", "--json"])
    rc24_ok, _ = _quiet_main(["--audit-repo", str(d24), "--cwd", "packages/clean", "--fail-on-error", "--json"])
    record("24_explicit_cwd_scoped_truncation_vs_clean_sibling", rc24_bad == 1 and rc24_ok == 0, f"bad={rc24_bad}, ok={rc24_ok}")

    # 25. Monorepo build/framework cache dirs (.svelte-kit, dist, build, .turbo, .next, coverage) pruned
    d25 = base / "c25_prune_build_dirs"
    d25.mkdir()
    (d25 / "AGENTS.md").write_text("# Clean\n", encoding="utf-8")
    for bdir in (".svelte-kit", "dist", "build", ".turbo", ".next", "coverage"):
      (d25 / bdir).mkdir()
      (d25 / bdir / "AGENTS.md").write_text("X" * 40000, encoding="utf-8")
    ra25 = audit_repository(d25)
    record("25_monorepo_build_cache_dirs_pruned", ra25["total_errors"] == 0 and ra25["instruction_files"]["discovered_all_count"] == 1, f"cnt={ra25['instruction_files']['discovered_all_count']}")

    # 26. --no-git-root keeps subpackage isolated from ancestor .git root
    rc26, out26 = _quiet_main(["--audit-repo", str(d22 / "packages" / "core"), "--no-git-root", "--json"])
    j26 = json.loads(out26) if out26.strip() else {}
    ra26 = j26.get("repo_audit") or {}
    record("26_no_git_root_flag_isolates_subdir", rc26 == 0 and ra26.get("repo_name") == "core" and ra26.get("target_cwd") == ".", f"repo={ra26.get('repo_name')}")

    # 27. Escaping --cwd ('../../outside') rejected with fail-closed rc=2 and PATH_ESCAPE JSON
    rc27, out27 = _quiet_main(["--audit-repo", str(d22), "--cwd", "../../outside", "--json"])
    j27 = json.loads(out27) if out27.strip() else {}
    record("27_escaping_cwd_rejected_rc2_path_escape", rc27 == 2 and j27.get("error_code") == "PATH_ESCAPE", f"rc={rc27}, j={j27}")

    # 28. Nonexistent --cwd inside repo returns rc=2
    rc28, _ = _quiet_main(["--audit-repo", str(d22), "--cwd", "packages/does_not_exist", "--json"])
    record("28_nonexistent_cwd_returns_rc2", rc28 == 2, f"rc={rc28}")

    # 29. Absolute --cwd rejected with rc=2 PATH_ESCAPE
    rc29, out29 = _quiet_main(["--audit-repo", str(d22), "--cwd", str(d22.resolve()), "--json"])
    j29 = json.loads(out29) if out29.strip() else {}
    record("29_absolute_cwd_rejected_rc2", rc29 == 2 and j29.get("error_code") == "PATH_ESCAPE", f"rc={rc29}")

    # 30. Symlink or NTFS junction --audit-repo root rejected with rc=2 PATH_ESCAPE
    j30 = base / "c30_junc_root"
    ok30 = False
    try:
      if os.name == "nt":
        import subprocess as _sp
        created30 = _sp.run(["cmd", "/c", "mklink", "/J", str(j30), str(d22)], capture_output=True).returncode == 0
      else:
        os.symlink(str(d22), str(j30), target_is_directory=True)
        created30 = True
      if created30:
        rc30, out30 = _quiet_main(["--audit-repo", str(j30), "--json"])
        j30_obj = json.loads(out30) if out30.strip() else {}
        ok30 = rc30 == 2 and j30_obj.get("error_code") == "PATH_ESCAPE"
    finally:
      if os.name == "nt" and j30.exists():
        import subprocess as _sp
        _sp.run(["cmd", "/c", "rmdir", str(j30)], capture_output=True)
      elif j30.is_symlink():
        j30.unlink(missing_ok=True)
    record("30_junction_audit_repo_root_rejected_rc2", ok30, f"ok={ok30}")

    # 31. Symlink or NTFS junction --cwd subdirectory rejected with rc=2 PATH_ESCAPE
    j31 = d22 / "packages" / "junc_pkg"
    ok31 = False
    try:
      if os.name == "nt":
        import subprocess as _sp
        created31 = _sp.run(["cmd", "/c", "mklink", "/J", str(j31), str(d1)], capture_output=True).returncode == 0
      else:
        os.symlink(str(d1), str(j31), target_is_directory=True)
        created31 = True
      if created31:
        rc31, out31 = _quiet_main(["--audit-repo", str(d22), "--cwd", "packages/junc_pkg", "--json"])
        j31_obj = json.loads(out31) if out31.strip() else {}
        ok31 = rc31 == 2 and j31_obj.get("error_code") == "PATH_ESCAPE"
    finally:
      if os.name == "nt" and j31.exists():
        import subprocess as _sp
        _sp.run(["cmd", "/c", "rmdir", str(j31)], capture_output=True)
      elif j31.is_symlink():
        j31.unlink(missing_ok=True)
    record("31_junction_cwd_subdir_rejected_rc2", ok31, f"ok={ok31}")

    # 32. Subpackage-only AGENTS.md (no root AGENTS.md) feeds non-zero tokens into cost_sensitivity under --cwd
    d32 = base / "c32_sub_only_cost"
    (d32 / "packages" / "ui").mkdir(parents=True)
    (d32 / "packages" / "ui" / "AGENTS.md").write_text("U" * 4000, encoding="utf-8")
    ra32 = audit_repository(d32, target_cwd=d32 / "packages" / "ui")
    record("32_subpkg_only_agents_feeds_cost_sensitivity", ra32["cost_sensitivity"]["repo_agents_estimated_tokens"] >= 900, f"tok={ra32['cost_sensitivity']['repo_agents_estimated_tokens']}")

  all_passed = all(c["passed"] for c in cases)
  return {"all_passed": all_passed, "passed": sum(c["passed"] for c in cases), "passed_count": sum(c["passed"] for c in cases), "total": len(cases), "cases": cases}


def _emit_cli_error(msg: str, as_json: bool, error_code: str = "INVALID_ARGS") -> int:
  if as_json:
    print(json.dumps({"ok": False, "error_code": error_code, "error": msg}, ensure_ascii=False, indent=2))
  else:
    print(msg, file=sys.stderr)
  return 2


def main(argv: list[str] | None = None) -> int:
  if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
  if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
  parser = argparse.ArgumentParser(description="Audit cross-client AGENTS.md loading boundaries and HarnessTax cost sensitivity.")
  parser.add_argument("--selftest", action="store_true", help="Run 32 deterministic self-test regression cases.")
  parser.add_argument("--audit-repo", type=str, default="", help="Audit a repository (or Monorepo subpackage) directory.")
  parser.add_argument("--cwd", type=str, default="", help="Optional relative subpackage working directory inside --audit-repo.")
  parser.add_argument("--no-git-root", action="store_true", help="Do not walk up to enclosing Git worktree root when --audit-repo is a subdirectory.")
  parser.add_argument("--exclude", action="append", default=[], help="Relative directory/file prefix to exclude (repeatable).")
  parser.add_argument("--max-bytes", type=int, default=0, help="Optional override for Codex project_doc_max_bytes (default: .codex/config.toml or 32768).")
  parser.add_argument("--fail-on-error", action="store_true", help="Return exit code 1 when --audit-repo finds any Codex/Claude loading errors.")
  parser.add_argument("--json", action="store_true", help="Emit pure UTF-8 JSON report to stdout.")
  parser.add_argument("--json-out", type=str, default="", help="Optional path to write structured JSON report.")
  args = parser.parse_args(argv)

  if args.max_bytes < 0:
    return _emit_cli_error("ERROR: --max-bytes must be a non-negative integer.", args.json)
  excludes, ex_err = _normalize_excludes(args.exclude)
  if ex_err:
    return _emit_cli_error(ex_err, args.json, error_code="PATH_ESCAPE" if ".." in ex_err else "INVALID_ARGS")

  if not args.selftest and not args.audit_repo:
    parser.error("Specify at least one of --selftest or --audit-repo.")

  report: dict[str, Any] = {
      "schema_version": "1.3",
      "live_closed_source_cli_verification": LIVE_CLI_STATUS,
  }
  exit_code = 0

  if args.selftest:
    st = run_selftests()
    report["selftest"] = st
    if not st["all_passed"]:
      exit_code = 1

  if args.audit_repo:
    repo_path = Path(args.audit_repo)
    if _is_link_or_junction(repo_path):
      return _emit_cli_error(f"ERROR: --audit-repo cannot be a symlink or NTFS junction: {repo_path.name}", args.json, error_code="PATH_ESCAPE")
    if not repo_path.is_dir():
      return _emit_cli_error(f"ERROR: repository path not found: {args.audit_repo}", args.json, error_code="NOT_FOUND")

    effective_root = repo_path.resolve()
    effective_cwd = effective_root

    if args.cwd:
      raw_cwd = args.cwd.strip()
      if raw_cwd.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", raw_cwd):
        return _emit_cli_error("ERROR: --cwd must be a relative path inside --audit-repo.", args.json, error_code="PATH_ESCAPE")
      parts_cwd = [p for p in raw_cwd.replace("\\", "/").split("/") if p and p != "."]
      if any(p == ".." for p in parts_cwd):
        return _emit_cli_error("ERROR: --cwd cannot escape --audit-repo via '..'.", args.json, error_code="PATH_ESCAPE")
      cand_cwd = effective_root.joinpath(*parts_cwd)
      if not _check_subpath_no_link(effective_root, cand_cwd) or _is_link_or_junction(cand_cwd):
        return _emit_cli_error("ERROR: --cwd traverses symlink/junction or escapes --audit-repo.", args.json, error_code="PATH_ESCAPE")
      if not cand_cwd.is_dir():
        return _emit_cli_error(f"ERROR: --cwd directory not found: {raw_cwd}", args.json, error_code="NOT_FOUND")
      effective_cwd = cand_cwd.resolve()
    elif not args.no_git_root:
      git_root = _discover_git_worktree_root(effective_root)
      if git_root is not None and git_root != effective_root:
        if not _check_subpath_no_link(git_root, effective_root):
          return _emit_cli_error("ERROR: subdirectory traverses symlink/junction inside Git worktree.", args.json, error_code="PATH_ESCAPE")
        effective_cwd = effective_root
        effective_root = git_root

    max_override = args.max_bytes if args.max_bytes > 0 else None
    ra = audit_repository(
        effective_root,
        max_bytes_override=max_override,
        exclude_prefixes=excludes,
        target_cwd=effective_cwd,
    )
    report["repo_audit"] = ra
    if args.fail_on_error and ra["total_errors"] > 0:
      exit_code = 1

  payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
  if args.json_out:
    out_path = Path(args.json_out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(payload, encoding="utf-8")

  if args.json:
    print(payload, end="")
    return exit_code

  # Concise stdout summary
  if "selftest" in report:
    st = report["selftest"]
    print(f"[selftest] {st['passed_count']}/{st['total']} passed (all_passed={st['all_passed']})")
  if "repo_audit" in report:
    ra = report["repo_audit"]
    ag = ra["instruction_files"]["AGENTS.md"]
    cl = ra["instruction_files"]["CLAUDE.md"]
    print(
        f"[repo_audit] repo={ra['repo_name']} cwd={ra['target_cwd']} "
        f"AGENTS.md={ag['bytes']}B ({ag['pct_of_codex_32kib_budget']}% of {ra['codex_budget']['max_bytes']}B, ~{ag['estimated_tokens']} tok) "
        f"CLAUDE.md={cl['bytes']}B (~{cl['estimated_tokens']} tok, @AGENTS.md={cl['imports_agents_md']}, "
        f"drift_risk={ra['instruction_files']['dual_file_drift_risk']}, errors={ra['total_errors']})"
    )
    cs = ra["cost_sensitivity"]["horizons"]
    print(
        f"[cost_model] short(10 calls) 23-tool={cs['short_10_calls']['bloated_23tool_like']['ratio_vs_minimal']}x | "
        f"long(80 calls) 23-tool+cap={cs['long_80_calls']['bloated_23tool_output_cap']['ratio_vs_minimal']}x | "
        f"long(80 calls) subagent3x={cs['long_80_calls']['bloated_plus_subagents_3x']['ratio_vs_minimal']}x"
    )
  print(f"[boundary] {LIVE_CLI_STATUS}")
  return exit_code


if __name__ == "__main__":
  raise SystemExit(main())
