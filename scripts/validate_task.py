#!/usr/bin/env python3
"""Validate long-task records, with optional offline evidence/worktree binding."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile

HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
MAX_JSON = 1024 * 1024
SENSITIVE_CP_DIRS = {".claude", ".codex", ".agents", ".hooks", ".cursor", ".gemini", ".kiro"}
SENSITIVE_CP_PAIRS = {
  (".github", "workflows"),
  (".vscode", "mcp.json"),
  (".github", "copilot-instructions.md"),
}
SENSITIVE_CP_LEAVES = {
  "agents.md", "agents.override.md", "claude.md", "claude.local.md",
  "gemini.md", ".mcp.json", ".cursorrules",
}
SAFE_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template", ".env.dist"}
PRUNE_WALK_DIRS = {
  ".git", "node_modules", ".venv", "venv", "__pycache__",
  ".turbo", ".cache", ".next", ".svelte-kit",
}


class InvalidInput(ValueError):
  """Input does not follow the documented record format."""


def is_link_or_junction(path):
  is_junction = getattr(os.path, "isjunction", None)
  return path.is_symlink() or (is_junction is not None and is_junction(path))


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def has_link_ancestor(path):
  abs_p = Path(os.path.abspath(str(path)))
  for anc in (abs_p, *abs_p.parents):
    if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
      continue
    if is_link_or_junction(anc):
      return True
  return False


def canonical_rel_path(value, path):
  string_at(value, path)
  parts = value.split("/")
  if (value != value.strip() or "\\" in value or ":" in value
      or any(ord(c) < 32 or ord(c) == 127 for c in value)
      or any(p in ("", ".", "..") for p in parts)
      or PurePosixPath(value).is_absolute()):
    raise InvalidInput(f"{path}: expected canonical relative POSIX file path")
  return value


def resolve_evidence_file(base_root, raw_ref, label):
  rel = canonical_rel_path(raw_ref, label)
  cur = base_root
  for part in rel.split("/"):
    cur = cur / part
    if is_link_or_junction(cur):
      raise InvalidInput(f"{label}: symlink or junction prohibited: {rel}")
  resolved = cur.resolve(strict=False)
  if not resolved.is_relative_to(base_root):
    raise InvalidInput(f"{label}: path escapes verify_evidence root: {rel}")
  return cur


def is_sensitive_control_or_secret(rel_posix):
  parts = [seg.lower() for seg in rel_posix.replace("\\", "/").split("/") if seg and seg != "."]
  if not parts:
    return False
  if any(seg in SENSITIVE_CP_DIRS for seg in parts):
    return True
  for idx in range(len(parts) - 1):
    if (parts[idx], parts[idx + 1]) in SENSITIVE_CP_PAIRS:
      return True
  leaf = parts[-1]
  if leaf in SENSITIVE_CP_LEAVES:
    return True
  return leaf not in SAFE_ENV_TEMPLATES and (leaf == ".env" or leaf.startswith(".env."))


def is_sensitive_control_dir_link(rel_posix):
  if is_sensitive_control_or_secret(rel_posix):
    return True
  parts = [seg.lower() for seg in rel_posix.replace("\\", "/").split("/") if seg and seg != "."]
  return bool(parts and parts[-1] in {".github", ".vscode"})


def worktree_control_plane_state(repo_root):
  try:
    gdir_proc = subprocess.run(
      ["git", "-C", str(repo_root), "rev-parse", "--git-dir"],
      capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60,
    )
    cdir_proc = subprocess.run(
      ["git", "-C", str(repo_root), "rev-parse", "--git-common-dir"],
      capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60,
    )
  except subprocess.TimeoutExpired as exc:
    raise InvalidInput("worktree: rev-parse metadata dirs timed out") from exc
  if gdir_proc.returncode != 0 or cdir_proc.returncode != 0:
    raise InvalidInput("worktree: unable to resolve Git metadata directories")
  raw_g, raw_c = gdir_proc.stdout.strip(), cdir_proc.stdout.strip()
  git_dir = Path(raw_g).resolve() if Path(raw_g).is_absolute() else (repo_root / raw_g).resolve()
  common_dir = Path(raw_c).resolve() if Path(raw_c).is_absolute() else (repo_root / raw_c).resolve()

  digest = hashlib.sha256()
  meta_roots = [("common", common_dir)]
  if git_dir != common_dir:
    meta_roots.append(("git", git_dir))
  for tag, mroot in meta_roots:
    info_dir = mroot / "info"
    info_is_link = is_link_or_junction(info_dir)
    if info_is_link:
      digest.update(f"{tag}:info\0<link>\0".encode("utf-8"))
    for rel in ("config", "info/exclude", "info/attributes"):
      if rel.startswith("info/") and info_is_link:
        continue
      fp = mroot / rel
      if is_link_or_junction(fp):
        digest.update(f"{tag}:{rel}\0<link>\0".encode("utf-8"))
      elif fp.is_file():
        digest.update(f"{tag}:{rel}\0".encode("utf-8") + fp.read_bytes() + b"\0")
    hooks_dir = mroot / "hooks"
    if is_link_or_junction(hooks_dir):
      digest.update(f"{tag}:hooks\0<link>\0".encode("utf-8"))
    elif hooks_dir.is_dir():
      for hp in sorted(hooks_dir.iterdir(), key=lambda p: p.name):
        if hp.is_file() or is_link_or_junction(hp):
          body = hp.read_bytes() if (hp.is_file() and not is_link_or_junction(hp)) else b"<link>"
          digest.update(f"{tag}:hooks/{hp.name}\0".encode("utf-8") + body + b"\0")

  sensitive_on_disk = []
  for dp, dirs, files in os.walk(repo_root):
    rel_dir = Path(dp).relative_to(repo_root)
    prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
    for d in sorted(dirs):
      if d in PRUNE_WALK_DIRS:
        continue
      dp_d = Path(dp) / d
      if is_link_or_junction(dp_d):
        rel_d = f"{prefix}{d}"
        if is_sensitive_control_dir_link(rel_d):
          sensitive_on_disk.append(rel_d)
    dirs[:] = sorted(
      d for d in dirs
      if d not in PRUNE_WALK_DIRS and not is_link_or_junction(Path(dp) / d)
    )
    for fn in sorted(files):
      if fn == ".git":
        continue
      rel = f"{prefix}{fn}"
      if is_sensitive_control_or_secret(rel):
        sensitive_on_disk.append(rel)

  for rel in sorted(sensitive_on_disk):
    fp = repo_root / rel
    body = fp.read_bytes() if (fp.is_file() and not is_link_or_junction(fp)) else b"<link>"
    digest.update(f"wt:{rel}\0".encode("utf-8") + body + b"\0")

  try:
    tr_proc = subprocess.run(
      ["git", "-C", str(repo_root), "-c", "core.quotepath=false", "ls-files", "-z"],
      capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60,
    )
    ot_proc = subprocess.run(
      ["git", "-C", str(repo_root), "-c", "core.quotepath=false", "ls-files", "-z", "--others", "--exclude-standard"],
      capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60,
    )
  except subprocess.TimeoutExpired as exc:
    raise InvalidInput("worktree: ls-files timed out") from exc
  tracked = {p for p in tr_proc.stdout.split("\0") if p}
  unignored_other = {p for p in ot_proc.stdout.split("\0") if p}
  ignored_sensitive = [
    rel for rel in sorted(sensitive_on_disk)
    if rel not in tracked and (rel not in unignored_other or is_link_or_junction(repo_root / rel))
  ]
  return digest.hexdigest(), ignored_sensitive


def _git_worktree_live_state(worktree):
  head_sha, tree_sha, repo_root = _git_worktree_head_tree_root(worktree)
  cp_digest, ignored_sensitive = worktree_control_plane_state(repo_root)
  return head_sha, tree_sha, cp_digest, ignored_sensitive


def git_worktree_head_and_tree(worktree):
  head_sha, tree_sha, _ = _git_worktree_head_tree_root(worktree)
  return head_sha, tree_sha


def _git_worktree_head_tree_root(worktree):
  abs_wt = Path(os.path.abspath(str(worktree)))
  if has_link_ancestor(abs_wt) or not abs_wt.is_dir():
    raise InvalidInput("worktree must be an existing nonsymlink directory")
  wt_resolved = abs_wt.resolve(strict=True)
  if has_link_ancestor(wt_resolved):
    raise InvalidInput("worktree must be an existing nonsymlink directory")
  try:
    top_proc = subprocess.run(
      ["git", "-C", str(wt_resolved), "-c", "core.quotepath=false", "rev-parse", "--show-toplevel"],
      capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60,
    )
  except subprocess.TimeoutExpired as exc:
    raise InvalidInput("worktree: rev-parse --show-toplevel timed out") from exc
  if top_proc.returncode != 0 or not top_proc.stdout.strip():
    raise InvalidInput("worktree: unable to resolve Git repository top-level root")
  repo_root = Path(os.path.abspath(top_proc.stdout.strip()))
  if has_link_ancestor(repo_root):
    raise InvalidInput("worktree repository root must not traverse symlink or junction")
  repo_root = repo_root.resolve(strict=True)
  if has_link_ancestor(repo_root):
    raise InvalidInput("worktree repository root must not traverse symlink or junction")
  try:
    head_proc = subprocess.run(
      ["git", "-C", str(repo_root), "rev-parse", "--verify", "HEAD^{commit}"],
      capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60,
    )
  except subprocess.TimeoutExpired as exc:
    raise InvalidInput("worktree: rev-parse HEAD timed out") from exc
  head_sha = head_proc.stdout.strip()
  if head_proc.returncode != 0 or HEX40.fullmatch(head_sha) is None:
    raise InvalidInput("worktree: unable to resolve Git HEAD commit SHA")
  with tempfile.TemporaryDirectory(prefix="task_idx_") as td:
    env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
    env["GIT_INDEX_FILE"] = str(Path(td) / "index")
    for cmd in (
      ["git", "-C", str(repo_root), "read-tree", "HEAD"],
      ["git", "-C", str(repo_root), "add", "-A", "--", ".",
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
       ":(glob,exclude)**/.svelte-kit/**"],
    ):
      try:
        res = subprocess.run(cmd, env=env, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", check=False, timeout=60)
      except subprocess.TimeoutExpired as exc:
        raise InvalidInput(f"worktree: indexing Git tree timed out ({cmd[3]})") from exc
      if res.returncode != 0:
        raise InvalidInput(f"worktree: failed to index Git tree ({res.stderr.strip()})")
    try:
      tree_proc = subprocess.run(
        ["git", "-C", str(repo_root), "write-tree"],
        env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60,
      )
    except subprocess.TimeoutExpired as exc:
      raise InvalidInput("worktree: write-tree timed out") from exc
    tree_sha = tree_proc.stdout.strip()
    if tree_proc.returncode != 0 or HEX40.fullmatch(tree_sha) is None:
      raise InvalidInput("worktree: unable to compute Git tree SHA")
  return head_sha, tree_sha, repo_root


def object_at(value, path, required, optional=()):
  if not isinstance(value, dict):
    raise InvalidInput(f"{path}: expected object")
  missing = set(required) - value.keys()
  extra = value.keys() - set(required) - set(optional)
  if missing:
    raise InvalidInput(f"{path}: missing fields {', '.join(sorted(missing))}")
  if extra:
    raise InvalidInput(f"{path}: unknown fields {', '.join(sorted(extra))}")
  return value


def string_at(value, path):
  if not isinstance(value, str) or not value.strip():
    raise InvalidInput(f"{path}: expected nonempty string")
  return value


def integer_at(value, path, minimum=0):
  if type(value) is not int or value < minimum:
    raise InvalidInput(f"{path}: expected integer >= {minimum}")
  return value


def list_at(value, path):
  if not isinstance(value, list):
    raise InvalidInput(f"{path}: expected array")
  return value


def unique_id(value, path, seen):
  value = string_at(value, path)
  if value in seen:
    raise InvalidInput(f"{path}: duplicate ID {value!r}")
  seen.add(value)
  return value


def enum_at(value, path, choices):
  string_at(value, path)
  if value not in choices:
    raise InvalidInput(f"{path}: unknown value {value!r}; expected {', '.join(choices)}")
  return value


def parse_spec(spec):
  object_at(spec, "spec", ("task_id", "spec_revision", "acceptance"),
            ("checkpoints", "workers", "max_steps"))
  for key in ("task_id", "spec_revision"):
    string_at(spec[key], f"spec.{key}")
  acceptance_ids, check_ids, checks = set(), set(), {}
  for index, item in enumerate(list_at(spec["acceptance"], "spec.acceptance")):
    path = f"spec.acceptance[{index}]"
    object_at(item, path, ("id", "description", "checks"))
    aid = unique_id(item["id"], f"{path}.id", acceptance_ids)
    string_at(item["description"], f"{path}.description")
    required = list_at(item["checks"], f"{path}.checks")
    if not required:
      raise InvalidInput(f"{path}.checks: must not be empty")
    for check in required:
      cid = unique_id(check, f"{path}.checks", check_ids)
      checks[cid] = aid
  if not acceptance_ids:
    raise InvalidInput("spec.acceptance: must not be empty")
  expected = {}
  for key in ("checkpoints", "workers"):
    ids = set()
    for item in list_at(spec.get(key, []), f"spec.{key}"):
      unique_id(item, f"spec.{key}", ids)
    expected[key] = ids
  if "max_steps" in spec:
    integer_at(spec["max_steps"], "spec.max_steps", 1)
  return checks, expected


def validate_registered_items(container, prefix, expected, issue_fn, *, present_only=False):
  for key in ("checkpoints", "workers"):
    if present_only and key not in container:
      for ident in sorted(expected[key]):
        issue_fn("missing_item", f"spec.{key}",
                 f"Tree receipt does not track registered {key} ID {ident}")
      continue
    seen = set()
    for index, item in enumerate(list_at(container.get(key, []), f"{prefix}.{key}")):
      path = f"{prefix}.{key}[{index}]"
      object_at(item, path, ("id", "status"))
      ident = unique_id(item["id"], f"{path}.id", seen)
      status = enum_at(item["status"], f"{path}.status",
                       ("complete", "running", "blocked", "failed", "not_run"))
      if ident not in expected[key]:
        issue_fn("unregistered_item", f"{path}.id", f"Register {ident} in spec.{key} before closing")
      if status != "complete":
        issue_fn("unfinished_item", f"{path}.status", f"{key}: {ident} is {status}")
    for ident in sorted(expected[key] - seen):
      issue_fn("missing_item", f"{prefix}.{key}", f"Missing registered {key} ID {ident}")


def validate(spec, report, verify_evidence=None):
  """Return consistency findings; malformed input raises InvalidInput."""
  ev_root = None
  if verify_evidence is not None:
    ev_candidate = Path(verify_evidence)
    if has_link_ancestor(ev_candidate) or not ev_candidate.is_dir():
      raise InvalidInput("verify_evidence must be an existing nonsymlink directory")
    ev_root = Path(os.path.abspath(str(ev_candidate))).resolve(strict=True)
    if has_link_ancestor(ev_root) or not ev_root.is_dir():
      raise InvalidInput("verify_evidence must be an existing nonsymlink directory")

  required_checks, expected = parse_spec(spec)
  object_at(report, "report", ("task_id", "spec_revision", "revision", "status",
                              "stop_reason", "checks"),
            ("checkpoints", "workers", "steps_used"))
  for key in ("task_id", "spec_revision", "revision"):
    string_at(report[key], f"report.{key}")
  enum_at(report["status"], "report.status", ("complete", "running", "blocked", "failed"))
  enum_at(report["stop_reason"], "report.stop_reason",
          ("completed", "in_progress", "blocked", "failed", "budget_exhausted"))
  issues = []

  def issue(code, path, message):
    issues.append({"code": code, "path": path, "message": message})

  for key in ("task_id", "spec_revision"):
    if report[key] != spec[key]:
      issue("spec_mismatch", f"report.{key}", "Does not match the supplied task spec")
  if report["status"] != "complete":
    issue("run_incomplete", "report.status", f"Run is {report['status']}")
  if report["stop_reason"] != "completed":
    issue("stop_not_completion", "report.stop_reason", report["stop_reason"])
  if "steps_used" in report:
    integer_at(report["steps_used"], "report.steps_used")
  if "max_steps" in spec:
    if "steps_used" not in report:
      raise InvalidInput("report.steps_used: required when spec.max_steps is set")
    if report["steps_used"] > spec["max_steps"]:
      issue("budget_exceeded", "report.steps_used", "Recorded steps exceed the approved budget")

  seen = set()
  for index, check in enumerate(list_at(report["checks"], "report.checks")):
    path = f"report.checks[{index}]"
    object_at(check, path, ("id", "acceptance_id", "status"), ("evidence",))
    cid = unique_id(check["id"], f"{path}.id", seen)
    aid = string_at(check["acceptance_id"], f"{path}.acceptance_id")
    status = enum_at(check["status"], f"{path}.status",
                     ("passed", "failed", "blocked", "not_run"))
    if cid not in required_checks:
      issue("unknown_check", f"{path}.id", "Check is absent from the supplied spec")
    elif required_checks[cid] != aid:
      issue("acceptance_mismatch", f"{path}.acceptance_id", "Check belongs to another acceptance ID")
    if status != "passed":
      issue("check_not_passed", f"{path}.status", f"Check {cid} is {status}")
    evidence = check.get("evidence")
    if "evidence" in check:
      object_at(evidence, f"{path}.evidence", ("revision", "ref"))
      for key in ("revision", "ref"):
        string_at(evidence[key], f"{path}.evidence.{key}")
      if evidence["revision"] != report["revision"]:
        issue("stale_evidence", f"{path}.evidence.revision", "Evidence is for a different work revision")
      if ev_root is not None:
        ev_file = resolve_evidence_file(ev_root, evidence["ref"], f"{path}.evidence.ref")
        if not ev_file.is_file() or not stat.S_ISREG(ev_file.stat().st_mode):
          issue("missing_evidence_artifact", f"{path}.evidence.ref",
                "Evidence ref does not point to an existing regular file under verify_evidence")
    elif status == "passed":
      issue("missing_evidence", f"{path}.evidence", "Passed check needs an evidence reference")
  for cid in sorted(required_checks.keys() - seen):
    issue("missing_check", "report.checks", f"Missing {cid} for acceptance {required_checks[cid]}")

  validate_registered_items(report, "report", expected, issue, present_only=False)
  scope = "record_consistency_and_evidence_presence" if ev_root is not None else "record_consistency_only"
  return {"result": "incomplete" if issues else "complete", "issues": issues, "scope": scope}


def sha40_at(value, path):
  if not isinstance(value, str) or HEX40.fullmatch(value) is None:
    raise InvalidInput(f"{path}: expected 40-char lowercase hex SHA")
  return value


def bool_at(value, path):
  if type(value) is not bool:
    raise InvalidInput(f"{path}: expected boolean")
  return value


def sha64_at(value, path):
  if not isinstance(value, str) or HEX64.fullmatch(value) is None:
    raise InvalidInput(f"{path}: expected 64-char lowercase hex SHA-256")
  return value


def validate_tree_receipt(spec, receipt, worktree=None):
  """Validate a TreeBoundVerificationReceipt against a reviewed task spec."""
  live_state = _git_worktree_live_state(worktree) if worktree is not None else None
  required_checks, expected = parse_spec(spec)
  object_at(receipt, "receipt",
            ("task_id", "head_sha", "tree_sha", "env_fingerprint", "human_takeover", "checks"),
            ("spec_revision", "checkpoints", "workers", "steps_used", "control_plane_digest"))
  string_at(receipt["task_id"], "receipt.task_id")
  sha40_at(receipt["head_sha"], "receipt.head_sha")
  sha40_at(receipt["tree_sha"], "receipt.tree_sha")
  if "control_plane_digest" in receipt:
    sha64_at(receipt["control_plane_digest"], "receipt.control_plane_digest")
  fp = string_at(receipt["env_fingerprint"], "receipt.env_fingerprint")
  if len(fp.strip()) < 8:
    raise InvalidInput("receipt.env_fingerprint: expected at least 8 non-whitespace chars")
  takeover = bool_at(receipt["human_takeover"], "receipt.human_takeover")
  if "spec_revision" in receipt:
    string_at(receipt["spec_revision"], "receipt.spec_revision")
  if "steps_used" in receipt:
    integer_at(receipt["steps_used"], "receipt.steps_used", 0)
  raw_checks = list_at(receipt["checks"], "receipt.checks")
  if not raw_checks:
    raise InvalidInput("receipt.checks: must not be empty")

  issues = []

  def issue(code, path, message):
    issues.append({"code": code, "path": path, "message": message})

  if receipt["task_id"] != spec["task_id"]:
    issue("spec_mismatch", "receipt.task_id", "Does not match the supplied task spec")
  if "spec_revision" in receipt and receipt["spec_revision"] != spec["spec_revision"]:
    issue("spec_mismatch", "receipt.spec_revision", "Does not match the supplied task spec")
  if takeover:
    issue("human_takeover_active", "receipt.human_takeover", "Human takeover is active")

  seen = set()
  for index, check in enumerate(raw_checks):
    path = f"receipt.checks[{index}]"
    object_at(check, path, ("id", "cmd", "status", "exit_code", "tests_ran", "tests_skipped"),
              ("reason",))
    cid = unique_id(check["id"], f"{path}.id", seen)
    string_at(check["cmd"], f"{path}.cmd")
    status = enum_at(check["status"], f"{path}.status", ("passed", "failed", "not_run"))
    ec = check["exit_code"]
    if ec is not None and type(ec) is not int:
      raise InvalidInput(f"{path}.exit_code: expected integer or null")
    tests_ran = integer_at(check["tests_ran"], f"{path}.tests_ran", 0)
    tests_skipped = integer_at(check["tests_skipped"], f"{path}.tests_skipped", 0)
    if "reason" in check and not isinstance(check["reason"], str):
      raise InvalidInput(f"{path}.reason: expected string")
    if cid not in required_checks:
      issue("unknown_check", f"{path}.id", "Check is absent from the supplied spec")
    if status != "passed" or ec != 0:
      issue("check_not_passed", f"{path}.status", f"Check {cid} is {status} (exit_code={ec!r})")
    elif tests_ran <= 0 or tests_skipped != 0:
      issue("zero_or_skipped_tests", f"{path}.tests_ran",
            f"Check {cid} ran={tests_ran}, skipped={tests_skipped}")

  for cid in sorted(required_checks.keys() - seen):
    issue("missing_check", "receipt.checks", f"Missing {cid} for acceptance {required_checks[cid]}")
  validate_registered_items(receipt, "receipt", expected, issue, present_only=True)
  if "max_steps" in spec:
    if "steps_used" not in receipt:
      issue("missing_steps_used", "spec.max_steps",
            "Tree receipt does not track steps_used required by spec.max_steps")
    elif receipt["steps_used"] > spec["max_steps"]:
      issue("budget_exceeded", "receipt.steps_used", "Recorded steps exceed the approved budget")
  if live_state is not None:
    live_head, live_tree, live_cp, ignored_sensitive = live_state
    if live_head != receipt["head_sha"]:
      issue("head_sha_mismatch", "receipt.head_sha",
            f"Worktree Git HEAD {live_head} differs from receipt.head_sha")
    if live_tree != receipt["tree_sha"]:
      issue("tree_sha_mismatch", "receipt.tree_sha",
            f"Worktree live Git tree {live_tree} differs from receipt.tree_sha")
    if "control_plane_digest" in receipt and live_cp != receipt["control_plane_digest"]:
      issue("control_plane_digest_mismatch", "receipt.control_plane_digest",
            "Worktree Git hooks/config or control-plane/secret files changed since receipt")
    if ignored_sensitive and ("control_plane_digest" not in receipt or live_cp != receipt["control_plane_digest"]):
      issue("untracked_ignored_control_plane", "worktree",
            f"Worktree contains untracked gitignored control-plane/secret files unbound by tree_sha: {ignored_sensitive}")
  scope = ("record_consistency_and_worktree_tree_binding"
           if live_state is not None else "record_consistency_only")
  return {"result": "incomplete" if issues else "complete", "issues": issues, "scope": scope}


def no_duplicate_keys(pairs):
  result = {}
  for key, value in pairs:
    if key in result:
      raise InvalidInput(f"JSON: duplicate object key {key!r}")
    result[key] = value
  return result


def reject_constant(value):
  raise InvalidInput(f"JSON: invalid numeric constant {value}")


def read_json(path):
  target = Path(path)
  if has_link_ancestor(target):
    raise InvalidInput("JSON record must be a nonsymlink regular file")
  resolved = Path(os.path.abspath(str(target))).resolve(strict=False)
  if has_link_ancestor(resolved):
    raise InvalidInput("JSON record must be a nonsymlink regular file")
  with target.open("rb") as stream:
    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
      raise InvalidInput("JSON record must be a nonsymlink regular file")
    raw = stream.read(MAX_JSON + 1)
  if len(raw) > MAX_JSON:
    raise InvalidInput("JSON exceeds 1 MiB limit")
  return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=no_duplicate_keys,
                    parse_constant=reject_constant)


def main(argv=None):
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--tree-receipt", action="store_true",
                      help="Validate a TreeBoundVerificationReceipt JSON against the task spec")
  parser.add_argument("--worktree", default=None,
                      help="With --tree-receipt, verify live Git HEAD and temporary-index tree SHA against receipt")
  parser.add_argument("--verify-evidence", default=None,
                      help="With standard report mode, verify checks[*].evidence.ref regular files under directory")
  parser.add_argument("spec", help="Reviewed task spec JSON (separate from the run report)")
  parser.add_argument("report", help="Run report or tree receipt JSON; no commands or references are executed")
  args = parser.parse_args(argv)
  if args.worktree is not None and not args.tree_receipt:
    parser.error("--worktree requires --tree-receipt")
  if args.verify_evidence is not None and args.tree_receipt:
    parser.error("--verify-evidence applies to standard report mode, not --tree-receipt")
  try:
    spec_data = read_json(args.spec)
    report_data = read_json(args.report)
    if args.tree_receipt:
      result = validate_tree_receipt(spec_data, report_data, worktree=args.worktree)
    else:
      result = validate(spec_data, report_data, verify_evidence=args.verify_evidence)
  except (InvalidInput, OSError, UnicodeError, ValueError, RecursionError) as exc:
    result = {"result": "invalid", "issues": [
      {"code": "invalid_input", "path": "input", "message": str(exc)}],
      "scope": "record_consistency_only"}
    code = 2
  else:
    code = 0 if result["result"] == "complete" else 1
  # JSON escapes preserve Unicode diagnostics on GBK and ASCII stdout too.
  print(json.dumps(result, ensure_ascii=True, indent=2))
  return code


if __name__ == "__main__":
  sys.exit(main())
