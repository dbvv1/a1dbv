#!/usr/bin/env python3
"""Read-only relay record/snapshot checks; never dispatch or execute a payload."""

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

from validate_task import (InvalidInput, enum_at, integer_at, list_at,
                           no_duplicate_keys, object_at, parse_spec,
                           reject_constant, string_at, unique_id, validate,
                           validate_tree_receipt, worktree_control_plane_state)

SCOPE = "record_consistency_and_selected_tree_integrity_only"
MAX_JSON = 1024 * 1024
MAX_FILE = 64 * 1024 * 1024
MAX_TOTAL = 256 * 1024 * 1024
MAX_ENTRIES = 10000
GIT_WORKTREE_SKIP_NAMES = {
  ".git", ".claude_review_state.json", "__pycache__", ".cache", ".venv",
  "node_modules", ".turbo", ".next", ".svelte-kit",
}
GIT_WORKTREE_SKIP_SUFFIXES = (".pyc", ".pyo")
SENSITIVE_CP_DIRS = {".claude", ".codex", ".agents", ".gemini", ".kiro", ".cursor", ".hooks"}
SENSITIVE_CP_PAIRS = {(".vscode", "mcp.json"), (".github", "copilot-instructions.md"), (".github", "workflows")}
SENSITIVE_CP_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules"}
SAFE_ENV_TEMPLATE_SUFFIXES = (".example", ".sample", ".template", ".dist")


def digest(data):
  return hashlib.sha256(data).hexdigest()


def sha_at(value, path):
  if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
    raise InvalidInput(f"{path}: expected lowercase SHA256")
  return value


def relative_path(value, path):
  string_at(value, path)
  parts = value.split("/")
  if (value != value.strip() or "\\" in value or ":" in value
      or any(ord(c) < 32 or ord(c) == 127 for c in value)
      or any(p in ("", ".", "..") for p in parts)
      or PurePosixPath(value).is_absolute()):
    raise InvalidInput(f"{path}: expected canonical relative POSIX file path")
  return value


def paths_at(value, path):
  result = set()
  for item in list_at(value, path):
    unique_id(relative_path(item, path), path, result)
  if not result:
    raise InvalidInput(f"{path}: must not be empty")
  return result


def manifest_at(value, path, allow_empty=False):
  result = {}
  for i, item in enumerate(list_at(value, path)):
    label = f"{path}[{i}]"
    object_at(item, label, ("path", "sha256"))
    name = relative_path(item["path"], f"{label}.path")
    if name in result:
      raise InvalidInput(f"{label}: duplicate file path")
    result[name] = sha_at(item["sha256"], f"{label}.sha256")
  if not result and not allow_empty:
    raise InvalidInput(f"{path}: must not be empty")
  return result


def manifest_sha(files):
  return digest(json.dumps(files, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True).encode("utf-8"))


def revision_at(value, path):
  string_at(value, path)
  if not (re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value)
          or re.fullmatch(r"synthetic-[A-Za-z0-9._-]+", value)):
    raise InvalidInput(f"{path}: expected full Git SHA or explicit synthetic- label")


def runtime_at(value, path):
  object_at(value, path, ("model", "tools"))
  def version(item, label):
    object_at(item, label, ("id", "version"))
    for key in ("id", "version"):
      string_at(item[key], f"{label}.{key}")
  version(value["model"], f"{path}.model")
  seen = set()
  tools = list_at(value["tools"], f"{path}.tools")
  if not tools:
    raise InvalidInput(f"{path}.tools: must not be empty")
  for item in tools:
    version(item, f"{path}.tools")
    unique_id(item["id"], f"{path}.tools.id", seen)
  return {"model": value["model"], "tools": sorted(tools, key=lambda x: x["id"])}


def texts_at(value, path):
  items = list_at(value, path)
  if not items:
    raise InvalidInput(f"{path}: must not be empty")
  for item in items:
    string_at(item, path)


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


def read_record(path):
  raw_path = Path(path)
  if has_link_ancestor(raw_path):
    raise InvalidInput("JSON record must be a nonsymlink regular file")
  resolved = Path(os.path.abspath(str(raw_path))).resolve(strict=True)
  if has_link_ancestor(resolved) or not stat.S_ISREG(resolved.stat().st_mode):
    raise InvalidInput("JSON record must be a nonsymlink regular file")
  with resolved.open("rb") as stream:
    data = stream.read(MAX_JSON + 1)
  if len(data) > MAX_JSON:
    raise InvalidInput("JSON exceeds 1 MiB limit")
  return data


def decode_record(data):
  return json.loads(data.decode("utf-8-sig"), object_pairs_hook=no_duplicate_keys,
                    parse_constant=reject_constant)


def task_at(task):
  object_at(task, "task", ("schema_version", "task_id", "spec_revision",
                          "input_manifest", "input_sha256", "input_revision", "read_scope", "write_scope",
                          "runtime", "comparison", "acceptance", "max_steps",
                          "stop_conditions"),
            ("checkpoints", "workers"))
  integer_at(task["schema_version"], "task.schema_version", 1)
  if task["schema_version"] != 1:
    raise InvalidInput("task.schema_version: unsupported version")
  inputs = manifest_at(task["input_manifest"], "task.input_manifest")
  sha_at(task["input_sha256"], "task.input_sha256")
  revision_at(task["input_revision"], "task.input_revision")
  if manifest_sha(inputs) != task["input_sha256"]:
    raise InvalidInput("task.input_sha256: differs from canonical input manifest digest")
  reads = paths_at(task["read_scope"], "task.read_scope")
  writes = paths_at(task["write_scope"], "task.write_scope")
  if reads != inputs.keys():
    raise InvalidInput("task.read_scope: must exactly equal input manifest paths")
  runtime_at(task["runtime"], "task.runtime")
  comparison = object_at(task["comparison"], "task.comparison",
                         ("baseline", "optimized", "same_conditions"))
  for key in ("baseline", "optimized"):
    string_at(comparison[key], f"task.comparison.{key}")
  texts_at(comparison["same_conditions"], "task.comparison.same_conditions")
  texts_at(task["stop_conditions"], "task.stop_conditions")
  spec = {key: task[key] for key in ("task_id", "spec_revision", "acceptance", "max_steps")}
  for opt_key in ("checkpoints", "workers"):
    if opt_key in task:
      spec[opt_key] = task[opt_key]
  parse_spec(spec)
  return inputs, writes, spec


def root_at(path):
  abs_root = Path(os.path.abspath(str(path)))
  if has_link_ancestor(abs_root) or not abs_root.is_dir():
    raise InvalidInput("Selected tree root must be an existing nonsymlink directory")
  resolved = abs_root.resolve(strict=True)
  if has_link_ancestor(resolved):
    raise InvalidInput("Selected tree root must be an existing nonsymlink directory")
  return resolved


def git_repo_toplevel(root):
  wt = root_at(root)
  try:
    proc = subprocess.run(
      ["git", "-C", str(wt), "-c", "core.quotepath=false", "rev-parse", "--show-toplevel"],
      capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60,
    )
  except subprocess.TimeoutExpired as exc:
    raise InvalidInput("git_worktree: rev-parse --show-toplevel timed out") from exc
  if proc.returncode != 0 or not proc.stdout.strip():
    raise InvalidInput("git_worktree: unable to resolve Git repository top-level root")
  top_abs = Path(os.path.abspath(proc.stdout.strip()))
  if has_link_ancestor(top_abs) or not top_abs.is_dir():
    raise InvalidInput("git_worktree: repository top-level root must not traverse symlink or junction")
  top_resolved = top_abs.resolve(strict=True)
  if has_link_ancestor(top_resolved):
    raise InvalidInput("git_worktree: repository top-level root must not traverse symlink or junction")
  return top_resolved


def git_head_sha(root):
  repo_root = git_repo_toplevel(root)
  try:
    proc = subprocess.run(
      ["git", "-C", str(repo_root), "rev-parse", "--verify", "HEAD^{commit}"],
      capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60,
    )
  except subprocess.TimeoutExpired as exc:
    raise InvalidInput("git_worktree: rev-parse HEAD timed out") from exc
  sha = proc.stdout.strip()
  if proc.returncode != 0 or re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha) is None:
    raise InvalidInput("git_worktree: unable to resolve Git HEAD commit SHA")
  return sha


def git_worktree_tree_sha(root):
  repo_root = git_repo_toplevel(root)
  with tempfile.TemporaryDirectory(prefix="relay_idx_") as td:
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
       ":(glob,exclude)**/.next/**"],
    ):
      if cmd[3] == "add":
        cmd = [*cmd, ":(glob,exclude)**/.svelte-kit/**"]
      try:
        res = subprocess.run(cmd, env=env, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", check=False, timeout=60)
      except subprocess.TimeoutExpired as exc:
        raise InvalidInput(f"git_worktree: indexing worktree timed out ({cmd[3]})") from exc
      if res.returncode != 0:
        raise InvalidInput(f"git_worktree: failed to index worktree ({res.stderr.strip()})")
    try:
      out = subprocess.run(["git", "-C", str(repo_root), "write-tree"], env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", check=False, timeout=60)
    except subprocess.TimeoutExpired as exc:
      raise InvalidInput("git_worktree: write-tree timed out") from exc
    sha = out.stdout.strip()
    if out.returncode != 0 or re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha) is None:
      raise InvalidInput("git_worktree: unable to compute worktree Git tree SHA")
    return sha


def normalize_scopes(root, scopes):
  if not scopes:
    return None
  root = Path(root).resolve(strict=True)
  cleaned = []
  for raw in scopes:
    rel = relative_path(raw, "scope")
    cur = root
    for part in rel.split("/"):
      cur = cur / part
      if is_link_or_junction(cur):
        raise InvalidInput(f"tree: symlink prohibited: {cur.relative_to(root).as_posix()}")
    if not cur.exists():
      raise InvalidInput(f"scope: path does not exist under selected root: {rel}")
    if not cur.resolve(strict=True).is_relative_to(root):
      raise InvalidInput(f"tree: path outside selected root: {rel}")
    cleaned.append(rel)
  unique = sorted(set(cleaned), key=lambda p: (p.count("/"), p))
  kept = []
  for cand in unique:
    if not any(cand == parent or cand.startswith(parent + "/") for parent in kept):
      kept.append(cand)
  return tuple(kept)


def _is_sensitive_control_or_secret_rel(rel_posix):
  low = tuple(p.lower() for p in rel_posix.split("/") if p)
  if not low:
    return False
  if any(p in SENSITIVE_CP_DIRS for p in low):
    return True
  if any((low[i], low[i + 1]) in SENSITIVE_CP_PAIRS for i in range(len(low) - 1)):
    return True
  leaf = low[-1]
  if leaf in SENSITIVE_CP_LEAVES:
    return True
  return leaf == ".env" or (leaf.startswith(".env.") and not leaf.endswith(SAFE_ENV_TEMPLATE_SUFFIXES))


def _scan_sensitive_worktree_files(repo_root):
  found = {}
  prune_dirs = GIT_WORKTREE_SKIP_NAMES | {"dist", "build", "coverage"}
  for cur_s, dirs, files in os.walk(repo_root, followlinks=False):
    cur = Path(cur_s)
    for d in sorted(dirs):
      if d in prune_dirs:
        continue
      dp_d = cur / d
      if is_link_or_junction(dp_d):
        rel_d = dp_d.relative_to(repo_root).as_posix()
        low_d = rel_d.rsplit("/", 1)[-1].lower()
        if _is_sensitive_control_or_secret_rel(rel_d) or low_d in {".github", ".vscode"}:
          found[rel_d] = digest(b"<link>")
    dirs[:] = sorted(
      d for d in dirs
      if d not in prune_dirs and not is_link_or_junction(cur / d)
    )
    for fn in sorted(files):
      if fn == ".git":
        continue
      fp = cur / fn
      rel = fp.relative_to(repo_root).as_posix()
      if is_link_or_junction(fp):
        if _is_sensitive_control_or_secret_rel(rel):
          found[rel] = digest(b"<link>")
        continue
      if not fp.is_file():
        continue
      if _is_sensitive_control_or_secret_rel(rel):
        try:
          found[rel] = digest(fp.read_bytes())
        except OSError:
          found[rel] = "unreadable"
  return found


def _scan_git_hooks_and_info(repo_root):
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
    raise InvalidInput("git_worktree: rev-parse metadata dirs timed out") from exc
  if gdir_proc.returncode != 0 or cdir_proc.returncode != 0:
    return {}
  raw_g, raw_c = gdir_proc.stdout.strip(), cdir_proc.stdout.strip()
  git_dir = Path(raw_g).resolve() if Path(raw_g).is_absolute() else (repo_root / raw_g).resolve()
  common_dir = Path(raw_c).resolve() if Path(raw_c).is_absolute() else (repo_root / raw_c).resolve()
  state = {}
  meta_roots = [("common", common_dir)]
  if git_dir != common_dir:
    meta_roots.append(("git", git_dir))
  for tag, mroot in meta_roots:
    info_dir = mroot / "info"
    info_is_link = is_link_or_junction(info_dir)
    if info_is_link:
      state[f"{tag}:info"] = digest(b"<link>")
    for rel in ("info/exclude", "info/attributes"):
      if info_is_link:
        continue
      fp = mroot / rel
      if is_link_or_junction(fp):
        state[f"{tag}:{rel}"] = digest(b"<link>")
      elif fp.is_file():
        state[f"{tag}:{rel}"] = digest(fp.read_bytes())
    hooks_dir = mroot / "hooks"
    if is_link_or_junction(hooks_dir):
      state[f"{tag}:hooks"] = digest(b"<link>")
    elif hooks_dir.is_dir():
      for hp in sorted(hooks_dir.iterdir(), key=lambda p: p.name):
        if hp.is_file() or is_link_or_junction(hp):
          body = hp.read_bytes() if (hp.is_file() and not is_link_or_junction(hp)) else b"<link>"
          state[f"{tag}:hooks/{hp.name}"] = digest(body)
  return state


def git_out_of_scope_changes(output_tree, base_revision, norm_scopes, input_tree=None):
  if base_revision.startswith("synthetic-"):
    return []
  wt = root_at(output_tree)
  repo_root = git_repo_toplevel(wt)
  sub_rel = wt.relative_to(repo_root).as_posix() if wt != repo_root else ""
  in_sensitive = {}
  if input_tree is not None:
    try:
      in_repo_root = git_repo_toplevel(input_tree)
      in_sensitive = _scan_sensitive_worktree_files(in_repo_root)
    except InvalidInput:
      in_sensitive = {}
  out_sensitive = _scan_sensitive_worktree_files(repo_root)
  sensitive_delta = {
    rel for rel in (set(in_sensitive) | set(out_sensitive))
    if in_sensitive.get(rel) != out_sensitive.get(rel)
  }
  if not norm_scopes and not sub_rel and not sensitive_delta:
    return []
  changed = set(sensitive_delta)
  try:
    p_diff = subprocess.run(
      ["git", "-C", str(repo_root), "-c", "core.quotepath=false", "diff", "--name-only", base_revision, "--"],
      capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60,
    )
  except subprocess.TimeoutExpired as exc:
    raise InvalidInput("git_worktree: diff output worktree timed out") from exc
  if p_diff.returncode != 0:
    raise InvalidInput(f"git_worktree: unable to diff output worktree against {base_revision}")
  for line in p_diff.stdout.splitlines():
    if line.strip():
      changed.add(line.strip())
  try:
    p_untracked = subprocess.run(
      ["git", "-C", str(repo_root), "-c", "core.quotepath=false", "ls-files", "--others", "--exclude-standard"],
      capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60,
    )
  except subprocess.TimeoutExpired as exc:
    raise InvalidInput("git_worktree: ls-files untracked timed out") from exc
  if p_untracked.returncode != 0:
    raise InvalidInput("git_worktree: unable to list untracked output worktree paths")
  for line in p_untracked.stdout.splitlines():
    if line.strip():
      changed.add(line.strip())
  outside = []
  for rel in sorted(changed):
    parts = rel.split("/")
    if any(part in GIT_WORKTREE_SKIP_NAMES for part in parts):
      continue
    if rel.endswith(GIT_WORKTREE_SKIP_SUFFIXES) or rel.endswith("pending_approvals.jsonl"):
      continue
    if sub_rel:
      if not (rel == sub_rel or rel.startswith(sub_rel + "/")):
        outside.append("../" + rel)
        continue
      local_rel = rel[len(sub_rel) + 1:] if rel != sub_rel else ""
    else:
      local_rel = rel
    if norm_scopes is not None and not any(local_rel == sc or local_rel.startswith(sc + "/") for sc in norm_scopes):
      outside.append(local_rel)
  return outside


def snapshot(root, allowed_paths, git_worktree=False, scopes=None):
  """Inventory a caller-selected dedicated tree; no symlink traversal.

  Requires a quiescent trusted filesystem. Not an adversarial race-proof sandbox.
  Empty directories are irrelevant; every file and every symlink is inspected.
  Enumerate first; forbidden file names get a None sentinel, never a content read.
  """
  root = Path(root).resolve(strict=True)
  norm_scopes = normalize_scopes(root, scopes)
  files, regular, total, entries = {}, {}, 0, 0
  pending = []
  if norm_scopes is None:
    pending.append(root)
  else:
    for sc in norm_scopes:
      sp = root / sc
      mode = sp.lstat().st_mode
      if stat.S_ISLNK(mode) or is_link_or_junction(sp):
        raise InvalidInput(f"tree: symlink prohibited: {sc}")
      if git_worktree and sp.name in GIT_WORKTREE_SKIP_NAMES:
        continue
      entries += 1
      if entries > MAX_ENTRIES:
        raise InvalidInput("Selected tree exceeds entry limit")
      if stat.S_ISDIR(mode):
        pending.append(sp)
      elif stat.S_ISREG(mode):
        if not (git_worktree and sp.name.endswith(GIT_WORKTREE_SKIP_SUFFIXES)):
          regular[sc] = sp
      else:
        raise InvalidInput(f"tree: nonregular file prohibited: {sc}")
  while pending:
    directory = pending.pop()
    with os.scandir(directory) as children:
      for child in children:
        path = Path(child.path)
        rel_posix = path.relative_to(root).as_posix()
        mode = child.stat(follow_symlinks=False).st_mode
        if stat.S_ISLNK(mode) or is_link_or_junction(path):
          raise InvalidInput(f"tree: symlink prohibited: {rel_posix}")
        if git_worktree:
          if child.name in GIT_WORKTREE_SKIP_NAMES:
            continue
          if stat.S_ISREG(mode) and child.name.endswith(GIT_WORKTREE_SKIP_SUFFIXES):
            continue
        entries += 1
        if entries > MAX_ENTRIES:
          raise InvalidInput("Selected tree exceeds entry limit")
        name = relative_path(rel_posix, "tree.path")
        if not path.resolve(strict=True).is_relative_to(root):
          raise InvalidInput(f"tree: path outside selected root: {name}")
        if stat.S_ISDIR(mode):
          pending.append(path)
        elif stat.S_ISREG(mode):
          regular[name] = path
        else:
          raise InvalidInput(f"tree: nonregular file prohibited: {name}")
  # Inventory/type checks finish before any content reads. An unexpected file
  # remains visible to set/difference checks, but its contents are never opened.
  for name, path in regular.items():
    if allowed_paths is not None and name not in allowed_paths:
      files[name] = None
      continue
    # Limits bound reading. No shell, model, network, or evidence execution.
    with path.open("rb") as stream:
      data = stream.read(min(MAX_FILE, MAX_TOTAL - total) + 1)
    total += len(data)
    if len(data) > MAX_FILE or total > MAX_TOTAL:
      raise InvalidInput("Selected tree exceeds byte limit")
    files[name] = digest(data)
  return files


def freeze_manifest(root, git_worktree=False, scopes=None):
  selected = root_at(root)
  files = snapshot(selected, None, git_worktree=git_worktree, scopes=scopes)
  if not files:
    raise InvalidInput("Selected tree contains no eligible regular files")
  manifest = [{"path": name, "sha256": files[name]} for name in sorted(files)]
  return {"result": "complete", "manifest": manifest,
          "manifest_sha256": manifest_sha(files), "scope": SCOPE}


def check(task_path, task_sha256, input_root, report_path=None, output_root=None,
          arm=None, git_worktree=False, tree_receipt=False, scopes=None):
  """Anchor before parsing. Findings never attest runtime identity or real execution."""
  sha_at(task_sha256, "trusted_task_sha256")
  data = read_record(task_path)
  if digest(data) != task_sha256:
    raise InvalidInput("Task bytes differ from independently supplied reviewed SHA256")
  task = decode_record(data)
  expected_inputs, writes, spec = task_at(task)
  input_tree = root_at(input_root)
  issues = []
  def issue(code, path, message):
    issues.append({"code": code, "path": path, "message": message})
  def compare_files(expected, actual, label):
    for name in sorted(expected.keys() - actual.keys()):
      issue("missing_file", label, name)
    for name in sorted(actual.keys() - expected.keys()):
      issue("unexpected_file", label, name)
    for name in sorted(expected.keys() & actual.keys()):
      if expected[name] != actual[name]:
        issue("hash_mismatch", label, name)
  norm_scopes = normalize_scopes(input_tree, scopes)
  actual_inputs = snapshot(input_tree, expected_inputs.keys(), git_worktree=git_worktree, scopes=norm_scopes)
  compare_files(expected_inputs, actual_inputs, "input_tree")
  if manifest_sha(actual_inputs) != task["input_sha256"]:
    issue("hash_mismatch", "input_sha256", "Actual input tree differs from frozen snapshot digest")
  if git_worktree and not task["input_revision"].startswith("synthetic-"):
    actual_head = git_head_sha(input_tree)
    if actual_head != task["input_revision"]:
      issue("input_revision_mismatch", "input_revision",
            f"Actual input Git HEAD {actual_head} differs from task.input_revision")
  if report_path is not None:
    enum_at(arm, "selected_arm", ("baseline", "optimized"))
    output_tree = root_at(output_root)
    if input_tree.is_relative_to(output_tree) or output_tree.is_relative_to(input_tree):
      raise InvalidInput("Input and output trees must be separate, nonnested directories")
    report = decode_record(read_record(report_path))
    object_at(report, "return", ("schema_version", "task_id", "task_sha256", "arm",
                                  "input_manifest", "input_sha256", "input_revision", "runtime", "output_manifest", "verification"))
    integer_at(report["schema_version"], "return.schema_version", 1)
    string_at(report["task_id"], "return.task_id")
    sha_at(report["task_sha256"], "return.task_sha256")
    enum_at(report["arm"], "return.arm", ("baseline", "optimized"))
    sha_at(report["input_sha256"], "return.input_sha256")
    revision_at(report["input_revision"], "return.input_revision")
    for key, expected in (("schema_version", 1), ("task_id", task["task_id"]),
                          ("task_sha256", task_sha256), ("arm", arm),
                          ("input_sha256", task["input_sha256"]),
                          ("input_revision", task["input_revision"])):
      if report[key] != expected:
        issue("binding_mismatch", f"return.{key}", "Does not match reviewed task/selected arm")
    if manifest_at(report["input_manifest"], "return.input_manifest") != expected_inputs:
      issue("binding_mismatch", "return.input_manifest", "Different input manifest")
    if runtime_at(report["runtime"], "return.runtime") != runtime_at(task["runtime"], "task.runtime"):
      issue("binding_mismatch", "return.runtime", "Different declared model/tool versions")
    out_norm_scopes = normalize_scopes(output_tree, scopes)
    outputs = manifest_at(report["output_manifest"], "return.output_manifest", allow_empty=True)
    actual_outputs = snapshot(output_tree, expected_inputs.keys() | writes, git_worktree=git_worktree,
                              scopes=out_norm_scopes)
    compare_files(outputs, actual_outputs, "output_tree")
    changed = {name for name in actual_inputs.keys() | actual_outputs.keys()
               if (name not in actual_inputs or name not in actual_outputs
                   or actual_inputs[name] != actual_outputs[name])}
    if git_worktree:
      for out_path in git_out_of_scope_changes(output_tree, task["input_revision"], out_norm_scopes, input_tree=input_tree):
        changed.add(out_path)
    for name in sorted(changed - writes):
      issue("write_scope_mismatch", "output_tree", f"Actual added/deleted/modified path outside write_scope: {name}")
    if tree_receipt:
      issues.extend(validate_tree_receipt(spec, report["verification"])["issues"])
      if (not task["input_revision"].startswith("synthetic-")
          and report["verification"].get("head_sha") != task["input_revision"]):
        issue("receipt_head_mismatch", "return.verification.head_sha",
              "Tree receipt head_sha does not match reviewed task.input_revision")
      if git_worktree:
        live_tree_sha = git_worktree_tree_sha(output_tree)
        if report["verification"].get("tree_sha") != live_tree_sha:
          issue("receipt_tree_mismatch", "return.verification.tree_sha",
                f"Output worktree live tree {live_tree_sha} differs from verified receipt tree_sha")
        out_repo_root = git_repo_toplevel(output_tree)
        live_cp, _ = worktree_control_plane_state(out_repo_root)
        ver_obj = report["verification"]
        if "control_plane_digest" in ver_obj:
          if ver_obj.get("control_plane_digest") != live_cp:
            issue("control_plane_digest_mismatch", "return.verification.control_plane_digest",
                  "Output worktree Git hooks/config or control-plane/secret files changed since receipt")
        elif not task["input_revision"].startswith("synthetic-"):
          in_repo_root = git_repo_toplevel(input_tree)
          if _scan_git_hooks_and_info(in_repo_root) != _scan_git_hooks_and_info(out_repo_root):
            issue("control_plane_digest_mismatch", "output_tree",
                  "Output worktree Git hooks or info metadata differs from input worktree without bound control_plane_digest")
    else:
      issues.extend(validate(spec, report["verification"])["issues"])
      # Legacy validate_task leaves refs opaque. Relay refs are local artifacts,
      # never commands/URLs; require both a declaration and an actual hashed file.
      for index, check_record in enumerate(report["verification"]["checks"]):
        if "evidence" not in check_record:
          continue
        label = f"return.verification.checks[{index}].evidence.ref"
        ref = relative_path(check_record["evidence"]["ref"], label)
        if ref not in outputs or actual_outputs.get(ref) is None:
          issue("missing_evidence_artifact", label,
                "Evidence ref must name a declared, present, allowed output file")
  return {"result": "incomplete" if issues else "complete", "issues": issues, "scope": SCOPE}


def main(argv=None):
  parser = argparse.ArgumentParser(description=__doc__)
  sub = parser.add_subparsers(dest="command", required=True)
  freeze = sub.add_parser("freeze-manifest")
  freeze.add_argument("--root", required=True, help="Dedicated directory or Git worktree to inventory")
  freeze.add_argument("--git-worktree", action="store_true",
                      help="Skip .git, dependency/build caches (node_modules/.venv/.turbo/.cache) and bytecode while keeping symlink/junction rejection")
  freeze.add_argument("--scope", action="append", default=None,
                      help="Repeatable canonical relative directory/file subpath for monorepo slice inventory")
  for name in ("dispatch-check", "return-check"):
    command = sub.add_parser(name)
    command.add_argument("task")
    command.add_argument("--task-sha256", required=True, help="Independent reviewed task byte SHA256; not from the return")
    command.add_argument("--input-root", required=True, help="Dedicated immutable input tree, inventoried in full or within --scope")
    command.add_argument("--git-worktree", action="store_true",
                         help="Inventory Git checkouts/worktrees (skipping .git/caches) and bind Git HEAD/tree SHAs")
    command.add_argument("--scope", action="append", default=None,
                         help="Repeatable canonical relative directory/file subpath for monorepo slice checks")
    if name == "return-check":
      command.add_argument("report")
      command.add_argument("--output-root", required=True, help="Dedicated complete output tree, inventoried in full or within --scope")
      command.add_argument("--arm", choices=("baseline", "optimized"), required=True)
      command.add_argument("--tree-receipt", action="store_true",
                           help="Validate return.verification as a TreeBoundVerificationReceipt")
  args = parser.parse_args(argv)
  try:
    if args.command == "freeze-manifest":
      result = freeze_manifest(args.root, git_worktree=args.git_worktree, scopes=args.scope)
    else:
      result = check(args.task, args.task_sha256, args.input_root,
                     getattr(args, "report", None), getattr(args, "output_root", None),
                     getattr(args, "arm", None), git_worktree=args.git_worktree,
                     tree_receipt=getattr(args, "tree_receipt", False), scopes=args.scope)
  except (InvalidInput, OSError, UnicodeError, ValueError, RecursionError, RuntimeError) as exc:
    result = {"result": "invalid", "issues": [{"code": "invalid_input", "path": "input", "message": str(exc)}], "scope": SCOPE}
  print(json.dumps(result, ensure_ascii=True, indent=2))
  return {"complete": 0, "incomplete": 1, "invalid": 2}[result["result"]]


if __name__ == "__main__":
  sys.exit(main())
