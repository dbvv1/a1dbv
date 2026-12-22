"""Original offline recovery probe and side-effect reconciliation CLI.

No SDK, network, model, or real publication. Separate stores model an external
service and a caller's receipt across process exits only (JSON writes have no
fsync; no power-loss guarantee). A worker exits abruptly in a chosen crash
window. The provider is intentionally NOT idempotent; the recovery gate makes a
decision (`record_existing`, `retry_eligible`, `hold_unknown`, `hold_in_flight`,
`hold_authorization`, `hold_conflict`) without executing writes.

In addition to the original zero-arg synthetic demo and `--worker` crash harness,
this module provides `--reconcile-ledger` for real Git repositories, linked
`git worktree` checkouts, file artifacts, and SQLite/provider state snapshots,
plus `--selftest` (28 assert-free checks compatible with `python -O` / `-OO`).
"""
from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from typing import Any

CRASH_EXIT = 71

GIT_LOCK_FILENAMES: tuple[str, ...] = (
  "index.lock",
  "HEAD.lock",
  "packed-refs.lock",
  "config.lock",
  "shallow.lock",
)

SUPPORTED_KINDS: frozenset[str] = frozenset({
  "git_tag",
  "git_branch_commit",
  "file_artifact",
  "sqlite_provider",
  "provider_rows",
})


class InputValidationError(Exception):
  """Raised when CLI inputs or reconciliation ledgers are missing or malformed."""


class PathEscapeError(Exception):
  """Raised when a symlink, NTFS junction, or relative path escapes root."""


def _configure_stdio() -> None:
  if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
  if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def initialize(root: Path) -> None:
  with closing(sqlite3.connect(root / "provider.sqlite")) as db:
    with db:
      db.execute("CREATE TABLE effects (operation TEXT NOT NULL, payload TEXT NOT NULL)")


def effects(root: Path) -> list[tuple[str, str]]:
  with closing(sqlite3.connect(root / "provider.sqlite")) as db:
    return db.execute("SELECT operation, payload FROM effects ORDER BY rowid").fetchall()


def execute_worker(root: Path, operation: str, payload: str, crash: str) -> None:
  # Caller JSON writes survive these process exits, not necessarily power loss.
  # Provider SQLite commit is independent of the caller receipt.
  (root / "intent.json").write_text(
      json.dumps({"operation": operation, "payload": payload}), encoding="utf-8")
  if crash == "before_send":
    os._exit(CRASH_EXIT)
  with closing(sqlite3.connect(root / "provider.sqlite")) as db:
    with db:
      db.execute("INSERT INTO effects VALUES (?, ?)", (operation, payload))
  if crash == "after_commit":
    os._exit(CRASH_EXIT)
  (root / "receipt.json").write_text(
      json.dumps({"operation": operation, "payload": payload}), encoding="utf-8")
  if crash == "after_receipt":
    os._exit(CRASH_EXIT)


def run_worker(root: Path, operation="op-1", payload="release-note-A", crash="none") -> int:
  return subprocess.run(
    [sys.executable, str(Path(__file__).resolve()), "--worker", str(root),
    "--operation", operation, "--payload", payload, "--crash", crash],
    check=False,
  ).returncode


@dataclass(frozen=True)
class Evidence:
  # authoritative means exact, complete, current provider query, not a search
  # index, cached empty result, or model claim. quiescent excludes late commits.
  rows: tuple[tuple[str, str], ...]
  authoritative: bool
  quiescent: bool


def decide(operation: str, payload: str, evidence: Evidence | None,
     authorized_now: bool) -> str:
  """Pure gate for this probe, not a production authorization system."""
  if evidence is None or not evidence.authoritative:
    return "hold_unknown"
  matches = [value for key, value in evidence.rows if key == operation]
  if matches:
    if len(matches) != 1 or matches[0] != payload:
      return "hold_conflict"
    # Reading an existing result is not permission to perform another write.
    return "record_existing"
  if not evidence.quiescent:
    return "hold_in_flight"
  if not authorized_now:
    return "hold_authorization"
  return "retry_eligible"


def demo() -> dict:
  results = {}
  for policy in ("blind_retry", "reconcile"):
    with tempfile.TemporaryDirectory() as temp:
      root = Path(temp)
      initialize(root)
      code = run_worker(root, crash="after_commit")
      if code != CRASH_EXIT or (root / "receipt.json").exists():
        raise RuntimeError("Expected a post-commit crash without a caller receipt")
      # This probe models business effects, not SDK tool-call matching.
      # Closing an old call does not deduplicate a new business retry.
      decision = "retry" if policy == "blind_retry" else decide(
        "op-1", "release-note-A", Evidence(tuple(effects(root)), True, True), True)
      if decision == "retry":
        if run_worker(root) != 0:
          raise RuntimeError("Blind retry worker failed")
      results[policy] = {"decision": decision, "provider_effects": len(effects(root))}
  return {"scope": "synthetic_failure_model_only", "scenarios": results}


def _is_link_or_junction(path_str: str) -> bool:
  if os.path.islink(path_str):
    return True
  is_junc = getattr(os.path, "isjunction", None)
  return bool(is_junc and is_junc(path_str))


def check_repo_path_safety(repo_dir: Path) -> Path:
  """Reject out-of-root symlinks or Windows NTFS directory junctions inside repo_dir."""
  if not repo_dir.exists() or not repo_dir.is_dir():
    raise InputValidationError(f"Repository directory does not exist: {repo_dir}")
  if _is_link_or_junction(str(repo_dir)):
    raise PathEscapeError(f"Repository root itself cannot be a symlink or junction: {repo_dir}")
  root = repo_dir.resolve()
  for cur_dir, subdirs, files in os.walk(repo_dir, followlinks=False):
    cur_path = Path(cur_dir)
    kept_subdirs: list[str] = []
    for dname in subdirs:
      child = cur_path / dname
      if _is_link_or_junction(str(child)):
        target = child.resolve()
        if not target.is_relative_to(root):
          raise PathEscapeError(f"Out-of-root directory link/junction blocked: {child} -> {target}")
        continue
      if dname == ".git":
        continue
      kept_subdirs.append(dname)
    subdirs[:] = kept_subdirs
    for fname in files:
      fchild = cur_path / fname
      if _is_link_or_junction(str(fchild)):
        ftarget = fchild.resolve()
        if not ftarget.is_relative_to(root):
          raise PathEscapeError(f"Out-of-root file symlink blocked: {fchild} -> {ftarget}")
  return root


def resolve_git_dirs(repo_dir: Path) -> list[Path]:
  """Resolve `.git` directory and common gitdir for normal clones and linked git worktrees."""
  dot_git = repo_dir / ".git"
  if _is_link_or_junction(str(dot_git)):
    target = dot_git.resolve()
    if not target.is_relative_to(repo_dir.resolve()):
      raise PathEscapeError(f"Out-of-root .git link/junction blocked: {dot_git}")
  if dot_git.is_dir():
    return [dot_git.resolve()]
  if dot_git.is_file():
    try:
      raw = dot_git.read_text(encoding="utf-8-sig").strip()
    except OSError as exc:
      raise InputValidationError(f"Cannot read worktree .git file {dot_git}: {exc}") from exc
    prefix = "gitdir:"
    if not raw.lower().startswith(prefix):
      raise InputValidationError(f"Malformed worktree .git pointer in {dot_git}")
    ptr = Path(raw[len(prefix):].strip())
    wt_gitdir = ptr.resolve() if ptr.is_absolute() else (repo_dir / ptr).resolve()
    dirs = [wt_gitdir]
    commondir_file = wt_gitdir / "commondir"
    if commondir_file.is_file():
      try:
        common_rel = commondir_file.read_text(encoding="utf-8-sig").strip()
      except OSError:
        common_rel = ""
      if common_rel:
        cpath = Path(common_rel)
        cdir = cpath.resolve() if cpath.is_absolute() else (wt_gitdir / cpath).resolve()
        if cdir not in dirs:
          dirs.append(cdir)
    return dirs
  return []


def detect_git_locks(repo_dir: Path) -> list[str]:
  """Return active lock file names across worktree gitdir and common gitdir."""
  active: list[str] = []
  for gdir in resolve_git_dirs(repo_dir):
    if not gdir.is_dir():
      continue
    for lock_name in GIT_LOCK_FILENAMES:
      lpath = gdir / lock_name
      if lpath.exists():
        label = f"{gdir.name}/{lock_name}"
        if label not in active:
          active.append(label)
  return active


def _git_rev_parse_tree(repo_dir: Path, rev_spec: str) -> tuple[bool, str]:
  if not resolve_git_dirs(repo_dir):
    raise InputValidationError(f"Not a valid Git repository or worktree: {repo_dir}")
  try:
    proc = subprocess.run(
      ["git", "-C", str(repo_dir), "rev-parse", "--verify", "-q", rev_spec],
      capture_output=True,
      text=True,
      encoding="utf-8",
      errors="replace",
      timeout=15,
      check=False,
    )
  except OSError as exc:
    raise InputValidationError(f"Failed to execute git rev-parse: {exc}") from exc
  sha = proc.stdout.strip()
  if proc.returncode == 0 and len(sha) == 40:
    return True, sha
  return False, ""


def _require_strict_bool(obj: dict[str, Any], key: str, default: bool) -> bool:
  if key not in obj:
    return default
  val = obj[key]
  if not isinstance(val, bool):
    raise InputValidationError(f"Field '{key}' must be a boolean, got {type(val).__name__}")
  return val


def _resolve_artifact_path(raw_path: str, repo_root: Path | None) -> Path:
  candidate = Path(raw_path)
  if candidate.is_absolute():
    if ".." in candidate.parts:
      raise PathEscapeError(f"Parent traversal not allowed in artifact path: {raw_path}")
    if _is_link_or_junction(str(candidate)):
      raise PathEscapeError(f"Symlink/junction artifact target blocked: {raw_path}")
    return candidate
  if repo_root is None:
    raise InputValidationError(f"Relative artifact path '{raw_path}' requires --repo")
  if ".." in candidate.parts:
    raise PathEscapeError(f"Relative artifact path escapes repository root: {raw_path}")
  joined = repo_root / candidate
  if _is_link_or_junction(str(joined)):
    target = joined.resolve()
    if not target.is_relative_to(repo_root):
      raise PathEscapeError(f"Artifact symlink escapes repository root: {raw_path}")
  resolved = joined.resolve()
  if not resolved.is_relative_to(repo_root):
    raise PathEscapeError(f"Resolved artifact path escapes repository root: {raw_path}")
  return resolved


def reconcile_ledger(ledger_path: Path, repo_dir: Path | None = None) -> tuple[int, dict[str, Any]]:
  """Reconcile pending/uncertain operations from a UTF-8/UTF-8-BOM JSON ledger."""
  if not ledger_path.exists() or not ledger_path.is_file():
    raise InputValidationError(f"Ledger file not found: {ledger_path}")
  try:
    raw_text = ledger_path.read_text(encoding="utf-8-sig")
    data = json.loads(raw_text)
  except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
    raise InputValidationError(f"Invalid ledger JSON at {ledger_path}: {exc}") from exc

  if not isinstance(data, dict):
    raise InputValidationError("Ledger root must be a JSON object")
  operations = data.get("operations")
  if not isinstance(operations, list) or not operations:
    raise InputValidationError("Ledger must contain a non-empty 'operations' list")

  repo_root: Path | None = None
  active_locks: list[str] = []
  repo_quiescent = True
  if repo_dir is not None:
    repo_root = check_repo_path_safety(repo_dir)
    active_locks = detect_git_locks(repo_root)
    repo_quiescent = len(active_locks) == 0

  decisions: list[dict[str, Any]] = []
  counts: dict[str, int] = {}

  for idx, item in enumerate(operations):
    if not isinstance(item, dict):
      raise InputValidationError(f"Operation #{idx} must be a JSON object")
    op_name = item.get("operation")
    if not isinstance(op_name, str) or not op_name.strip():
      raise InputValidationError(f"Operation #{idx} missing non-empty string 'operation'")
    payload = item.get("payload")
    if not isinstance(payload, str):
      raise InputValidationError(f"Operation '{op_name}' missing string 'payload'")
    kind = item.get("kind", "provider_rows")
    if not isinstance(kind, str) or kind not in SUPPORTED_KINDS:
      raise InputValidationError(f"Operation '{op_name}' has unsupported kind: {kind!r}")

    authorized_now = _require_strict_bool(item, "authorized_now", True)
    authoritative = _require_strict_bool(item, "authoritative", True)
    op_quiescent_override = (
      _require_strict_bool(item, "quiescent", True) if "quiescent" in item else None
    )
    effective_quiescent = (
      repo_quiescent
      if op_quiescent_override is None
      else (repo_quiescent and op_quiescent_override)
    )

    rows: tuple[tuple[str, str], ...] = ()
    observed_payload: str | None = None

    if kind == "git_tag":
      if repo_root is None:
        raise InputValidationError(f"Operation '{op_name}' (git_tag) requires --repo")
      if any(ch.isspace() or ch in ("..", "~", "^", ":", "\\") for ch in op_name):
        raise InputValidationError(f"Invalid Git tag name in operation: {op_name!r}")
      found, tree_sha = _git_rev_parse_tree(repo_root, f"refs/tags/{op_name}^{{tree}}")
      if found:
        rows = ((op_name, tree_sha),)
        observed_payload = tree_sha
    elif kind == "git_branch_commit":
      if repo_root is None:
        raise InputValidationError(f"Operation '{op_name}' (git_branch_commit) requires --repo")
      ref_target = str(item.get("ref") or op_name).strip()
      if not ref_target or any(ch.isspace() for ch in ref_target):
        raise InputValidationError(f"Invalid Git ref in operation '{op_name}'")
      found, tree_sha = _git_rev_parse_tree(repo_root, f"{ref_target}^{{tree}}")
      if found:
        rows = ((op_name, tree_sha),)
        observed_payload = tree_sha
    elif kind == "file_artifact":
      raw_target = item.get("path")
      if raw_target is None:
        raw_target = op_name
      if not isinstance(raw_target, str) or not raw_target.strip():
        raise InputValidationError(f"Operation '{op_name}' has invalid file_artifact path")
      art_path = _resolve_artifact_path(raw_target.strip(), repo_root)
      if art_path.is_file():
        digest = hashlib.sha256(art_path.read_bytes()).hexdigest()
        rows = ((op_name, digest),)
        observed_payload = digest
    elif kind == "sqlite_provider":
      raw_db_root = item.get("db_root")
      if raw_db_root is not None:
        if not isinstance(raw_db_root, str) or not raw_db_root.strip():
          raise InputValidationError(f"Operation '{op_name}' has invalid db_root")
        db_root = _resolve_artifact_path(raw_db_root.strip(), repo_root)
      elif repo_root is not None:
        db_root = repo_root
      else:
        raise InputValidationError(f"Operation '{op_name}' (sqlite_provider) requires db_root or --repo")
      db_file = db_root / "provider.sqlite"
      if not db_file.is_file():
        raise InputValidationError(f"SQLite provider store not found: {db_file}")
      rows = tuple((str(k), str(v)) for k, v in effects(db_root))
      matched_vals = [v for k, v in rows if k == op_name]
      if len(matched_vals) == 1:
        observed_payload = matched_vals[0]
    elif kind == "provider_rows":
      raw_rows = item.get("observed_rows", [])
      if not isinstance(raw_rows, list):
        raise InputValidationError(f"Operation '{op_name}' field 'observed_rows' must be a list")
      parsed_rows: list[tuple[str, str]] = []
      for pair in raw_rows:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
          raise InputValidationError(f"Operation '{op_name}' observed_rows entries must be [key, payload]")
        if not isinstance(pair[0], str) or not isinstance(pair[1], str):
          raise InputValidationError(f"Operation '{op_name}' observed_rows entries must be strings")
        parsed_rows.append((pair[0], pair[1]))
      rows = tuple(parsed_rows)
      matched_vals = [v for k, v in rows if k == op_name]
      if len(matched_vals) == 1:
        observed_payload = matched_vals[0]

    ev = Evidence(rows=rows, authoritative=authoritative, quiescent=effective_quiescent)
    decision = decide(op_name, payload, ev, authorized_now)
    counts[decision] = counts.get(decision, 0) + 1
    decisions.append({
      "operation": op_name,
      "kind": kind,
      "expected_payload": payload,
      "observed_payload": observed_payload,
      "authoritative": authoritative,
      "quiescent": effective_quiescent,
      "authorized_now": authorized_now,
      "decision": decision,
    })

  any_hold = any(str(d["decision"]).startswith("hold_") for d in decisions)
  report: dict[str, Any] = {
    "status": "HOLD" if any_hold else "READY",
    "quiescent": repo_quiescent,
    "active_locks": active_locks,
    "total_operations": len(decisions),
    "summary": counts,
    "decisions": decisions,
  }
  return (1 if any_hold else 0), report


def _init_temp_git_repo(repo_dir: Path) -> str:
  repo_dir.mkdir(parents=True, exist_ok=True)
  for cmd in (
    ["git", "init", "-q"],
    ["git", "config", "user.email", "probe@example.invalid"],
    ["git", "config", "user.name", "Recovery Probe"],
  ):
    subprocess.run(cmd, cwd=repo_dir, check=True, capture_output=True)
  (repo_dir / "README.md").write_text("# probe\n", encoding="utf-8")
  subprocess.run(["git", "add", "README.md"], cwd=repo_dir, check=True, capture_output=True)
  subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo_dir, check=True, capture_output=True)
  tree = subprocess.run(
    ["git", "rev-parse", "HEAD^{tree}"],
    cwd=repo_dir,
    check=True,
    capture_output=True,
    text=True,
  ).stdout.strip()
  return tree


def _make_test_dir_link(link_path: Path, target_dir: Path) -> bool:
  try:
    os.symlink(str(target_dir), str(link_path), target_is_directory=True)
    return True
  except OSError:
    if os.name == "nt":
      res = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link_path), str(target_dir)],
        capture_output=True,
        text=True,
        check=False,
      )
      return res.returncode == 0 and _is_link_or_junction(str(link_path))
    return False


def _remove_test_dir_link(link_path: Path) -> None:
  if not _is_link_or_junction(str(link_path)) and not link_path.exists():
    return
  try:
    link_path.unlink()
    return
  except OSError:
    pass
  if os.name == "nt":
    subprocess.run(["cmd", "/c", "rmdir", str(link_path)], capture_output=True, check=False)


def run_selftest() -> tuple[int, dict[str, Any]]:
  """Execute 28 deterministic assert-free selftests compatible with `python -O` / `-OO`."""
  cases: list[dict[str, Any]] = []

  def check(name: str, ok: bool, detail: str = "") -> None:
    cases.append({"name": name, "passed": bool(ok), "detail": detail})

  with tempfile.TemporaryDirectory() as tmp_str:
    tmp = Path(tmp_str)

    # 01: demo() blind_retry=2 vs reconcile=1
    d_res = demo()["scenarios"]
    check(
      "01_demo_blind_retry_vs_reconcile",
      d_res["blind_retry"]["provider_effects"] == 2 and d_res["reconcile"]["provider_effects"] == 1,
      f"blind={d_res['blind_retry']['provider_effects']}, rec={d_res['reconcile']['provider_effects']}",
    )

    # 02..04: SQLite worker crash windows
    w_before = tmp / "w_before"
    w_before.mkdir()
    initialize(w_before)
    rc_b = run_worker(w_before, crash="before_send")
    check(
      "02_worker_crash_before_send_retry_eligible",
      rc_b == CRASH_EXIT and decide("op-1", "release-note-A", Evidence(tuple(effects(w_before)), True, True), True) == "retry_eligible",
      f"rc={rc_b}",
    )

    w_commit = tmp / "w_commit"
    w_commit.mkdir()
    initialize(w_commit)
    rc_c = run_worker(w_commit, crash="after_commit")
    check(
      "03_worker_crash_after_commit_records_existing",
      rc_c == CRASH_EXIT
      and not (w_commit / "receipt.json").exists()
      and decide("op-1", "release-note-A", Evidence(tuple(effects(w_commit)), True, True), True) == "record_existing",
      f"rc={rc_c}",
    )

    w_rcpt = tmp / "w_rcpt"
    w_rcpt.mkdir()
    initialize(w_rcpt)
    rc_r = run_worker(w_rcpt, crash="after_receipt")
    check(
      "04_worker_crash_after_receipt_records_existing",
      rc_r == CRASH_EXIT
      and (w_rcpt / "receipt.json").exists()
      and decide("op-1", "release-note-A", Evidence(tuple(effects(w_rcpt)), True, True), True) == "record_existing",
      f"rc={rc_r}",
    )

    # 05..12: Pure decide() contract boundaries
    check("05_decide_none_evidence_hold_unknown", decide("op-1", "A", None, True) == "hold_unknown")
    check("06_decide_non_authoritative_hold_unknown", decide("op-1", "A", Evidence((), False, True), True) == "hold_unknown")
    check("07_decide_non_quiescent_hold_in_flight", decide("op-1", "A", Evidence((), True, False), True) == "hold_in_flight")
    check("08_decide_unauthorized_hold_authorization", decide("op-1", "A", Evidence((), True, True), False) == "hold_authorization")
    check(
      "09_decide_existing_without_auth_records_existing",
      decide("op-1", "A", Evidence((("op-1", "A"),), True, True), False) == "record_existing",
    )
    check(
      "10_decide_payload_mismatch_hold_conflict",
      decide("op-1", "A", Evidence((("op-1", "B"),), True, True), True) == "hold_conflict",
    )
    check(
      "11_decide_duplicate_rows_hold_conflict",
      decide("op-1", "A", Evidence((("op-1", "A"), ("op-1", "A")), True, True), True) == "hold_conflict",
    )
    check(
      "12_decide_other_op_leaves_retry_eligible",
      decide("op-1", "A", Evidence((("op-2", "A"),), True, True), True) == "retry_eligible",
    )

    # 13..18: Live Git repo & linked worktree reconciliation
    git_repo = tmp / "git_repo"
    head_tree = _init_temp_git_repo(git_repo)
    subprocess.run(["git", "tag", "rel-v1", "HEAD"], cwd=git_repo, check=True, capture_output=True)

    led13 = tmp / "led13.json"
    led13.write_text(
      json.dumps({
        "operations": [
          {"operation": "rel-v1", "kind": "git_tag", "payload": head_tree, "authorized_now": True},
          {"operation": "rel-v2", "kind": "git_tag", "payload": head_tree, "authorized_now": True},
        ]
      }),
      encoding="utf-8-sig",
    )
    rc13, rep13 = reconcile_ledger(led13, git_repo)
    m13 = {d["operation"]: d["decision"] for d in rep13["decisions"]}
    check(
      "13_reconcile_git_tag_existing_and_missing_ready",
      rc13 == 0 and m13.get("rel-v1") == "record_existing" and m13.get("rel-v2") == "retry_eligible",
      str(m13),
    )

    led14 = tmp / "led14.json"
    led14.write_text(
      json.dumps({"operations": [{"operation": "rel-v1", "kind": "git_tag", "payload": "0" * 40}]}),
      encoding="utf-8",
    )
    rc14, rep14 = reconcile_ledger(led14, git_repo)
    check(
      "14_reconcile_git_tag_tree_mismatch_hold_conflict",
      rc14 == 1 and rep14["decisions"][0]["decision"] == "hold_conflict",
      rep14["decisions"][0]["decision"],
    )

    led15 = tmp / "led15.json"
    led15.write_text(
      json.dumps({"operations": [{"operation": "HEAD", "kind": "git_branch_commit", "payload": head_tree}]}),
      encoding="utf-8",
    )
    rc15, rep15 = reconcile_ledger(led15, git_repo)
    check(
      "15_reconcile_git_branch_commit_tree_match",
      rc15 == 0 and rep15["decisions"][0]["decision"] == "record_existing",
    )

    idx_lock = git_repo / ".git" / "index.lock"
    idx_lock.write_text("busy\n", encoding="utf-8")
    rc16, rep16 = reconcile_ledger(led13, git_repo)
    idx_lock.unlink(missing_ok=True)
    m16 = {d["operation"]: d["decision"] for d in rep16["decisions"]}
    check(
      "16_reconcile_index_lock_holds_missing_op",
      rc16 == 1 and m16.get("rel-v1") == "record_existing" and m16.get("rel-v2") == "hold_in_flight",
      str(m16),
    )

    head_lock = git_repo / ".git" / "HEAD.lock"
    head_lock.write_text("busy\n", encoding="utf-8")
    rc17, rep17 = reconcile_ledger(led13, git_repo)
    head_lock.unlink(missing_ok=True)
    check(
      "17_reconcile_head_lock_holds_in_flight",
      rc17 == 1 and rep17["quiescent"] is False,
    )

    wt_dir = tmp / "linked_wt"
    subprocess.run(["git", "worktree", "add", "--detach", str(wt_dir), "HEAD"], cwd=git_repo, check=True, capture_output=True)
    wt_gdirs = resolve_git_dirs(wt_dir)
    wt_lock = wt_gdirs[0] / "index.lock"
    wt_lock.write_text("busy\n", encoding="utf-8")
    rc18, rep18 = reconcile_ledger(led13, wt_dir)
    wt_lock.unlink(missing_ok=True)
    shutil.rmtree(wt_dir, ignore_errors=True)
    subprocess.run(["git", "worktree", "prune"], cwd=git_repo, check=False, capture_output=True)
    check(
      "18_reconcile_linked_worktree_gitdir_lock_detected",
      rc18 == 1 and rep18["quiescent"] is False and len(wt_gdirs) >= 1,
    )

    # 19..22: file_artifact, sqlite_provider, provider_rows
    art_file = git_repo / "dist.bundle"
    art_file.write_text("wave-output-v1", encoding="utf-8")
    art_sha = hashlib.sha256(art_file.read_bytes()).hexdigest()
    led19 = tmp / "led19.json"
    led19.write_text(
      json.dumps({
        "operations": [
          {"operation": "bundle-ok", "kind": "file_artifact", "path": "dist.bundle", "payload": art_sha},
          {"operation": "bundle-miss", "kind": "file_artifact", "path": "missing.bundle", "payload": art_sha},
        ]
      }),
      encoding="utf-8",
    )
    rc19, rep19 = reconcile_ledger(led19, git_repo)
    m19 = {d["operation"]: d["decision"] for d in rep19["decisions"]}
    check(
      "19_reconcile_file_artifact_sha256_match_and_missing",
      rc19 == 0 and m19.get("bundle-ok") == "record_existing" and m19.get("bundle-miss") == "retry_eligible",
      str(m19),
    )

    led20 = tmp / "led20.json"
    led20.write_text(
      json.dumps({"operations": [{"operation": "esc", "kind": "file_artifact", "path": "../outside.txt", "payload": "x"}]}),
      encoding="utf-8",
    )
    escaped_caught = False
    try:
      reconcile_ledger(led20, git_repo)
    except PathEscapeError:
      escaped_caught = True
    check("20_reconcile_relative_dotdot_artifact_blocked", escaped_caught)

    led21 = tmp / "led21.json"
    led21.write_text(
      json.dumps({
        "operations": [
          {"operation": "op-1", "kind": "sqlite_provider", "db_root": str(w_commit), "payload": "release-note-A"}
        ]
      }),
      encoding="utf-8",
    )
    rc21, rep21 = reconcile_ledger(led21, git_repo)
    check(
      "21_reconcile_sqlite_provider_post_commit_crash",
      rc21 == 0 and rep21["decisions"][0]["decision"] == "record_existing",
    )

    led22 = tmp / "led22.json"
    led22.write_text(
      json.dumps({
        "operations": [
          {"operation": "api-op-1", "kind": "provider_rows", "payload": "v1", "observed_rows": [["api-op-1", "v1"]]},
          {"operation": "api-op-2", "kind": "provider_rows", "payload": "v2", "observed_rows": [], "authorized_now": False},
        ]
      }),
      encoding="utf-8-sig",
    )
    rc22, rep22 = reconcile_ledger(led22)
    d22 = [d["decision"] for d in rep22["decisions"]]
    check(
      "22_reconcile_provider_rows_utf8_bom_ledger",
      rc22 == 1 and d22 == ["record_existing", "hold_authorization"],
      str(d22),
    )

    # 23..28: Negative input validation & out-of-root link/junction escape
    err23 = False
    try:
      reconcile_ledger(tmp / "does_not_exist.json")
    except InputValidationError:
      err23 = True
    check("23_missing_ledger_raises_input_error", err23)

    bad_json = tmp / "bad.json"
    bad_json.write_text("{not-json", encoding="utf-8")
    err24 = False
    try:
      reconcile_ledger(bad_json)
    except InputValidationError:
      err24 = True
    check("24_malformed_json_raises_input_error", err24)

    bad_bool = tmp / "bad_bool.json"
    bad_bool.write_text(
      json.dumps({"operations": [{"operation": "x", "payload": "y", "authorized_now": "yes"}]}),
      encoding="utf-8",
    )
    err25 = False
    try:
      reconcile_ledger(bad_bool)
    except InputValidationError:
      err25 = True
    check("25_non_boolean_flag_rejected", err25)

    git_no_repo = tmp / "git_no_repo.json"
    git_no_repo.write_text(
      json.dumps({"operations": [{"operation": "rel-v1", "kind": "git_tag", "payload": head_tree}]}),
      encoding="utf-8",
    )
    err26 = False
    try:
      reconcile_ledger(git_no_repo, None)
    except InputValidationError:
      err26 = True
    check("26_git_tag_without_repo_rejected", err26)

    bad_kind = tmp / "bad_kind.json"
    bad_kind.write_text(
      json.dumps({"operations": [{"operation": "x", "kind": "shell_exec", "payload": "y"}]}),
      encoding="utf-8",
    )
    err27 = False
    try:
      reconcile_ledger(bad_kind)
    except InputValidationError:
      err27 = True
    check("27_unknown_operation_kind_rejected", err27)

    outside_dir = tmp / "outside_secret"
    outside_dir.mkdir()
    junc_path = git_repo / "escaped_link"
    made_link = _make_test_dir_link(junc_path, outside_dir)
    err28 = False
    if made_link:
      try:
        reconcile_ledger(led13, git_repo)
      except PathEscapeError:
        err28 = True
      finally:
        _remove_test_dir_link(junc_path)
    check("28_out_of_root_link_or_junction_blocked", made_link and err28, f"made={made_link}, blocked={err28}")

  passed = sum(1 for c in cases if c["passed"])
  all_passed = passed == len(cases)
  payload = {
    "selftest": {
      "total": len(cases),
      "passed": passed,
      "failed": len(cases) - passed,
      "all_passed": all_passed,
      "cases": cases,
    }
  }
  return (0 if all_passed else 1), payload


def _emit_output(payload: dict[str, Any], *, as_json: bool, json_out: Path | None) -> None:
  rendered = json.dumps(payload, ensure_ascii=False, indent=2)
  if json_out is not None:
    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(rendered + "\n", encoding="utf-8")
  if as_json:
    print(rendered)
  elif "error_code" in payload:
    print(f"[{payload['error_code']}] {payload.get('error', '')}", file=sys.stderr)
  elif "selftest" in payload:
    st = payload["selftest"]
    print(f"SELFTEST: {st['passed']}/{st['total']} passed (all_passed={st['all_passed']})")
  else:
    print(rendered)


def main(argv: list[str] | None = None) -> int:
  _configure_stdio()
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--worker", type=Path)
  parser.add_argument("--operation", default="op-1")
  parser.add_argument("--payload", default="release-note-A")
  parser.add_argument("--crash", choices=["none", "before_send", "after_commit", "after_receipt"], default="none")
  parser.add_argument("--reconcile-ledger", type=Path, help="UTF-8/BOM JSON ledger of uncertain operations to reconcile")
  parser.add_argument("--repo", type=Path, help="Target Git repository or linked worktree directory for reconciliation")
  parser.add_argument("--selftest", action="store_true", help="Run 28 deterministic assert-free selftests")
  parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output")
  parser.add_argument("--json-out", type=Path, help="Write JSON output to file")
  args = parser.parse_args(argv)

  if args.worker is not None:
    execute_worker(args.worker, args.operation, args.payload, args.crash)
    return 0

  if args.selftest:
    rc, payload = run_selftest()
    _emit_output(payload, as_json=args.json, json_out=args.json_out)
    return rc

  if args.reconcile_ledger is not None:
    try:
      rc, report = reconcile_ledger(args.reconcile_ledger, args.repo)
    except PathEscapeError as exc:
      _emit_output(
        {"error_code": "PATH_ESCAPE", "error": str(exc)},
        as_json=args.json,
        json_out=args.json_out,
      )
      return 2
    except InputValidationError as exc:
      _emit_output(
        {"error_code": "INPUT_ERROR", "error": str(exc)},
        as_json=args.json,
        json_out=args.json_out,
      )
      return 2
    _emit_output(report, as_json=args.json, json_out=args.json_out)
    return rc

  demo_payload = demo()
  if args.json_out is not None:
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(demo_payload, indent=2) + "\n", encoding="utf-8")
  print(json.dumps(demo_payload, indent=2))
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
