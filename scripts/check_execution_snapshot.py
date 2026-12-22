#!/usr/bin/env python3
"""Check an explicit work snapshot; never execute, schedule, or approve work."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess
from validate_task import HEX40, list_at, integer_at, no_duplicate_keys, reject_constant
from validate_relay import has_link_ancestor, is_link_or_junction, relative_path

LINES = {'core', 'production', 'cases', 'scout'}
STATES = {'ready', 'queued', 'running', 'blocked', 'done'}
PHASES = {'implement', 'review', 'rework', 'publish', 'verify'}
UNKNOWN_REFS = {'unknown', 'n/a', 'none', 'null', 'tbd', 'todo', 'pending', '?', '未知', '待核', '未核', '待确认', '未确认', '不可读取'}
SHA = re.compile(r'^[0-9a-f]{40}$|^[0-9a-f]{64}$')
HEX64 = re.compile(r'^[0-9a-f]{64}$')
SYNTHETIC_REV = re.compile(r'^synthetic-[A-Za-z0-9._-]+$')


def timestamp(value):
  if not isinstance(value, str):
    raise ValueError('timestamps must be explicit ISO 8601 strings')
  try:
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
  except ValueError as exc:
    raise ValueError('invalid timestamp') from exc
  if parsed.tzinfo is None:
    raise ValueError('timestamps require an explicit UTC offset')
  return parsed


def nonempty(value):
  return isinstance(value, str) and bool(value.strip())


def repository_identity(value):
  # Reuse local-jobs target_repo URL identity, not a checkout/worktree path.
  if not isinstance(value, str) or not re.fullmatch(
      r'https://github\.com/[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+', value, re.IGNORECASE):
    raise ValueError('target_repo requires https://github.com/owner/repo without suffix, query or fragment')
  if value.lower().endswith('.git') or value.rsplit('/', 1)[-1] in {'.', '..'}:
    raise ValueError('target_repo must use the canonical repository URL, without .git')
  return value.lower()


def resolve_verified_source_path(base_root, raw_ref, label):
  rel = relative_path(raw_ref, label)
  cur = base_root
  for part in rel.split('/'):
    cur = cur / part
    if is_link_or_junction(cur):
      raise ValueError(f'{label}: symlink or junction prohibited: {rel}')
  resolved = cur.resolve(strict=False)
  if not resolved.is_relative_to(base_root):
    raise ValueError(f'{label}: path escapes verify_sources root: {rel}')
  return cur


def _valid_manifest_list(items, allow_empty=False):
  if not isinstance(items, list) or (not items and not allow_empty):
    return None
  paths = set()
  for entry in items:
    if not isinstance(entry, dict) or set(entry) != {'path', 'sha256'}:
      return None
    try:
      rel = relative_path(entry['path'], 'manifest.path')
    except ValueError:
      return None
    if rel in paths or not isinstance(entry['sha256'], str) or HEX64.fullmatch(entry['sha256']) is None:
      return None
    paths.add(rel)
  return paths


def _verified_payload_pass(obj, repo_root=None):
  if not isinstance(obj, dict):
    return False
  if 'tree_sha' in obj and 'head_sha' in obj:
    checks = obj.get('checks')
    if (not nonempty(obj.get('task_id'))
        or not HEX40.fullmatch(str(obj.get('head_sha', '')))
        or not HEX40.fullmatch(str(obj.get('tree_sha', '')))
        or not isinstance(obj.get('env_fingerprint'), str)
        or len(obj['env_fingerprint'].strip()) < 8
        or obj.get('human_takeover') is not False
        or not isinstance(checks, list) or not checks):
      return False
    if 'control_plane_digest' in obj:
      cpd = obj.get('control_plane_digest')
      if not isinstance(cpd, str) or HEX64.fullmatch(cpd) is None:
        return False
    if 'spec_revision' in obj and not nonempty(obj.get('spec_revision')):
      return False
    if 'steps_used' in obj and (type(obj['steps_used']) is not int or obj['steps_used'] < 0):
      return False
    for group in ('checkpoints', 'workers'):
      if group in obj:
        items = obj.get(group)
        if not isinstance(items, list):
          return False
        seen_gids = set()
        for item in items:
          if (not isinstance(item, dict)
              or not nonempty(item.get('id'))
              or item['id'].strip() in seen_gids
              or item.get('status') != 'complete'):
            return False
          seen_gids.add(item['id'].strip())
    seen_cids = set()
    for chk in checks:
      if (not isinstance(chk, dict)
          or not nonempty(chk.get('id'))
          or chk['id'].strip() in seen_cids
          or not nonempty(chk.get('cmd'))
          or chk.get('status') != 'passed'
          or type(chk.get('exit_code')) is not int or chk['exit_code'] != 0
          or type(chk.get('tests_ran')) is not int or chk['tests_ran'] <= 0
          or type(chk.get('tests_skipped')) is not int or chk['tests_skipped'] != 0):
        return False
      seen_cids.add(chk['id'].strip())
    if repo_root is not None:
      if not (git_object_has_type(repo_root, obj['head_sha'], 'commit')
              and git_object_has_type(repo_root, obj['tree_sha'], 'tree')):
        return False
    return True
  if obj.get('scope') in {
      'record_consistency_and_selected_tree_integrity_only',
      'record_consistency_only',
      'record_consistency_and_worktree_tree_binding',
      'record_consistency_and_evidence_presence',
  }:
    return obj.get('result') == 'complete' and obj.get('issues') == []
  if 'arm' in obj and 'output_manifest' in obj and 'verification' in obj:
    in_rev = obj.get('input_revision')
    runtime = obj.get('runtime')
    ver = obj.get('verification')
    if (type(obj.get('schema_version')) is not int or obj['schema_version'] != 1
        or not nonempty(obj.get('task_id'))
        or obj.get('arm') not in {'baseline', 'optimized'}
        or not isinstance(obj.get('task_sha256'), str) or HEX64.fullmatch(obj['task_sha256']) is None
        or not isinstance(obj.get('input_sha256'), str) or HEX64.fullmatch(obj['input_sha256']) is None
        or not isinstance(in_rev, str) or not (SHA.fullmatch(in_rev) or SYNTHETIC_REV.fullmatch(in_rev))
        or _valid_manifest_list(obj.get('input_manifest'), allow_empty=False) is None
        or not isinstance(runtime, dict) or not isinstance(runtime.get('model'), dict)
        or not isinstance(runtime.get('tools'), list) or not runtime['tools']
        or not isinstance(ver, dict) or ver.get('task_id') != obj['task_id']):
      return False
    out_paths = _valid_manifest_list(obj.get('output_manifest'), allow_empty=True)
    if out_paths is None:
      return False
    if repo_root is not None and SHA.fullmatch(in_rev) and not git_object_has_type(repo_root, in_rev, 'commit'):
      return False
    if not _verified_payload_pass(ver, repo_root=repo_root):
      return False
    if 'tree_sha' not in ver:
      for chk in ver.get('checks', []):
        ev = chk.get('evidence') if isinstance(chk, dict) else None
        if not isinstance(ev, dict) or ev.get('ref') not in out_paths:
          return False
    return True
  if 'status' in obj and 'stop_reason' in obj and 'checks' in obj:
    checks = obj.get('checks')
    rev = obj.get('revision')
    if (obj.get('status') != 'complete'
        or obj.get('stop_reason') != 'completed'
        or not nonempty(obj.get('task_id'))
        or not nonempty(obj.get('spec_revision'))
        or not nonempty(rev)
        or not isinstance(checks, list) or not checks):
      return False
    for chk in checks:
      ev = chk.get('evidence') if isinstance(chk, dict) else None
      if (not isinstance(chk, dict)
          or chk.get('status') != 'passed'
          or not isinstance(ev, dict)
          or ev.get('revision') != rev
          or not nonempty(ev.get('ref'))):
        return False
    for group in ('checkpoints', 'workers'):
      items = obj.get(group, [])
      if not isinstance(items, list):
        return False
      for item in items:
        if not isinstance(item, dict) or item.get('status') != 'complete':
          return False
    if 'steps_used' in obj and (type(obj['steps_used']) is not int or obj['steps_used'] < 0):
      return False
    if repo_root is not None and SHA.fullmatch(rev) and not git_object_has_type(repo_root, rev, 'commit'):
      return False
    return True
  return False


def receipt_is_verified_pass(path, repo_root=None):
  if not path.is_file() or is_link_or_junction(path):
    return False
  try:
    obj = json.loads(path.read_text(encoding='utf-8-sig'),
                     object_pairs_hook=no_duplicate_keys, parse_constant=reject_constant)
  except (OSError, UnicodeError, ValueError):
    return False
  return _verified_payload_pass(obj, repo_root=repo_root)


def git_object_exists(repo_root, sha):
  try:
    proc = subprocess.run(
      ['git', '-C', str(repo_root), 'cat-file', '-e', f'{sha}^{{object}}'],
      capture_output=True, text=True, encoding='utf-8', errors='replace', check=False, timeout=60,
    )
  except subprocess.TimeoutExpired:
    return False
  return proc.returncode == 0


def git_object_has_type(repo_root, sha, expected_type):
  try:
    proc = subprocess.run(
      ['git', '-C', str(repo_root), 'cat-file', '-t', sha],
      capture_output=True, text=True, encoding='utf-8', errors='replace', check=False, timeout=60,
    )
  except subprocess.TimeoutExpired:
    return False
  if proc.returncode != 0:
    return False
  actual = proc.stdout.strip()
  if isinstance(expected_type, (tuple, list, set, frozenset)):
    return actual in expected_type
  return actual == expected_type


def _resolve_git_repo_root(git_repo):
  repo_candidate = Path(git_repo)
  if has_link_ancestor(repo_candidate) or not repo_candidate.is_dir():
    raise ValueError('git_repo must be an existing nonsymlink Git directory')
  resolved = repo_candidate.resolve(strict=True)
  if has_link_ancestor(resolved):
    raise ValueError('git_repo must be an existing nonsymlink Git directory')
  try:
    top_proc = subprocess.run(
      ['git', '-C', str(resolved), '-c', 'core.quotepath=false', 'rev-parse', '--show-toplevel'],
      capture_output=True, text=True, encoding='utf-8', errors='replace', check=False, timeout=60,
    )
  except subprocess.TimeoutExpired as exc:
    raise ValueError(f'git_repo rev-parse timed out: {exc}') from exc
  if top_proc.returncode != 0 or not top_proc.stdout.strip():
    raise ValueError('git_repo must point inside a valid Git repository or worktree')
  top_abs = Path(os.path.abspath(top_proc.stdout.strip()))
  if has_link_ancestor(top_abs) or not top_abs.is_dir():
    raise ValueError('git_repo top-level root must not traverse a symlink or junction')
  top_resolved = top_abs.resolve(strict=True)
  if has_link_ancestor(top_resolved) or is_link_or_junction(top_resolved / '.git'):
    raise ValueError('git_repo top-level root must not traverse a symlink or junction')
  return top_resolved


def inspect(data, verify_sources=None, git_repo=None):
  src_root = None
  if verify_sources is not None:
    candidate = Path(verify_sources)
    if has_link_ancestor(candidate) or not candidate.is_dir():
      raise ValueError('verify_sources must be an existing nonsymlink directory')
    src_root = candidate.resolve(strict=True)
    if has_link_ancestor(src_root):
      raise ValueError('verify_sources must be an existing nonsymlink directory')
  repo_root = None
  if git_repo is not None:
    repo_root = _resolve_git_repo_root(git_repo)

  if not isinstance(data, dict) or data.get('schema') != 1:
    raise ValueError('expected snapshot object with schema=1')
  integer_at(data['schema'], 'schema', 1)
  if not nonempty(data.get('queue_basis')):
    raise ValueError('queue_basis must reference actual map/inbox/returned-result inspection')
  observed = timestamp(data.get('observed_at'))
  if data.get('intent') not in {'continue', 'wait'}:
    raise ValueError('intent must be continue or wait')
  units, lines = data.get('units'), data.get('lines')
  if not isinstance(units, list) or not isinstance(lines, dict) or set(lines) != LINES:
    raise ValueError('units must be a list; lines must cover core/production/cases/scout')
  findings = []
  evidence_checks = []
  verified_count = 0
  unverified_count = 0

  def flag(code, unit=None):
    findings.append({'code': code, **({'unit': unit} if unit else {})})

  ids = set()
  for unit in units:
    if not isinstance(unit, dict) or not nonempty(unit.get('id')) or unit['id'] in ids:
      raise ValueError('each unit needs a unique nonempty id')
    ids.add(unit['id'])
    if unit.get('kind') not in {'game', 'knowledge'} or unit.get('line') not in LINES or unit.get('state') not in STATES or unit.get('phase') not in PHASES:
      raise ValueError('invalid unit kind/line/state/phase')
    if not nonempty(unit.get('outcome')) or not nonempty(unit.get('next_action')):
      raise ValueError('unit needs a concrete outcome and next_action')
    if not isinstance(unit.get('writes'), list) or not all(nonempty(x) for x in unit['writes']):
      raise ValueError('writes must list exact repository paths; read-only may use []')
    for path in unit['writes']:
      relative_path(path, 'writes')
    repository_identity(unit.get('target_repo'))
    uid = unit['id']
    if unit['state'] == 'running':
      ev_entry = {'unit': uid, 'status': 'unknown',
                  'required': 'verify_original_tool_process_or_artifact_source'}
      evidence_checks.append(ev_entry)
      evidence = unit.get('execution')
      running_bad = False
      if (not isinstance(evidence, dict) or evidence.get('kind') not in {'process', 'tool_result', 'artifact_delta'}
          or not nonempty(evidence.get('ref'))):
        flag('running_without_observation', uid)
        running_bad = True
      else:
        # A non-placeholder reference still requires reading the original source.
        # Without --verify-sources/--git-repo this checker accepts no trust-me bypass.
        if evidence['ref'].strip().casefold() in UNKNOWN_REFS:
          flag('running_unknown_reference', uid)
          running_bad = True
        if evidence['kind'] == 'artifact_delta' and (not SHA.fullmatch(str(evidence.get('before', ''))) or not SHA.fullmatch(str(evidence.get('after', ''))) or evidence['before'] == evidence['after']):
          flag('static_artifact_is_not_execution', uid)
          running_bad = True
        at = timestamp(evidence.get('at'))
        if at > observed:
          raise ValueError('execution observation cannot be in the future')
        if (observed - at).total_seconds() > 1800:
          flag('execution_needs_recheck_not_restart', uid)
          running_bad = True
        if src_root is not None and evidence['kind'] == 'artifact_delta' and not running_bad:
          ref_file = resolve_verified_source_path(src_root, evidence['ref'], 'execution.ref')
          git_ok = (repo_root is not None
                    and git_object_has_type(repo_root, evidence['before'], ('commit', 'tree'))
                    and git_object_has_type(repo_root, evidence['after'], ('commit', 'tree')))
          ref_ok = (ref_file.is_file() and not is_link_or_junction(ref_file) and ref_file.stat().st_size > 0)
          bad_git = (repo_root is not None and not git_ok)
          if bad_git:
            flag('running_unverified_git_object', uid)
          if not ref_ok:
            flag('running_unverified_observation_source', uid)
          if bad_git or not ref_ok:
            ev_entry['status'] = 'unverified'
            unverified_count += 1
          elif repo_root is not None:
            ev_entry['status'] = 'verified'
            verified_count += 1
          else:
            unverified_count += 1
        elif src_root is not None and evidence['kind'] in {'tool_result', 'process'} and not running_bad:
          ref_file = resolve_verified_source_path(src_root, evidence['ref'], 'execution.ref')
          if ref_file.is_file() and not is_link_or_junction(ref_file) and ref_file.stat().st_size > 0:
            ev_entry['status'] = 'verified'
            verified_count += 1
          else:
            flag('running_unverified_observation_source', uid)
            ev_entry['status'] = 'unverified'
            unverified_count += 1
        elif src_root is not None:
          unverified_count += 1
    if unit['state'] == 'blocked':
      blocker = unit.get('blocker')
      if not isinstance(blocker, dict) or not all(nonempty(blocker.get(k)) for k in ('action', 'reason', 'resume')):
        flag('blocker_missing_action_or_resume', uid)
    # Reuse the existing task/relay receipt; do not create another acceptance schema.
    if unit['state'] == 'done':
      if not nonempty(unit.get('receipt_ref')):
        flag('done_without_existing_receipt', uid)
        if src_root is not None:
          unverified_count += 1
      elif src_root is not None:
        rcpt_file = resolve_verified_source_path(src_root, unit['receipt_ref'], 'receipt_ref')
        if receipt_is_verified_pass(rcpt_file, repo_root=repo_root):
          verified_count += 1
        else:
          flag('done_receipt_missing_or_unverified', uid)
          unverified_count += 1
    if unit['state'] == 'ready' and unit['phase'] in {'review', 'rework', 'publish', 'verify'}:
      flag('returned_work_needs_reception', uid)

  for line, choice in lines.items():
    if not isinstance(choice, dict):
      raise ValueError('each line needs a next unit or a bounded blocker')
    if choice.get('next') not in ids:
      if not nonempty(choice.get('reason')) or not nonempty(choice.get('resume')):
        flag('line_without_next_or_blocker:' + line)
    elif not any(u['id'] == choice['next'] and u['line'] == line for u in units):
      raise ValueError('line next points to a different line')
    elif any(u['id'] == choice['next'] and u['state'] == 'done' for u in units):
      flag('line_next_already_done:' + line)
  owners = {}
  for unit in units:
    if unit['state'] == 'running':
      repo_id = repository_identity(unit['target_repo'])
      prior = owners.setdefault(repo_id, [])
      # Repeated declarations by one unit are still one writer; also catch parent/child directory overlaps.
      for path in dict.fromkeys(unit['writes']):
        norm_p = path.strip('/')
        if any(
            other_uid != unit['id']
            and (norm_p == other_p or norm_p.startswith(other_p + '/') or other_p.startswith(norm_p + '/'))
            for other_p, other_uid in prior
        ):
          flag('concurrent_write_conflict', unit['id'])
        prior.append((norm_p, unit['id']))
  ready = [u['id'] for u in units if u['state'] == 'ready']
  if data['intent'] == 'wait' and ready:
    flag('wait_with_declared_ready_work')
  if data['intent'] == 'wait' and not nonempty(data.get('wait_reason')):
    flag('wait_without_reason')
  if any(u['state'] == 'ready' and u['phase'] == 'review' for u in units) and not any(
      u['state'] == 'running' and u['phase'] == 'review' for u in units):
    flag('review_capacity_needs_attention')

  # These are *explicitly recorded waits*, not idle CPU or all-agent inactivity.
  intervals = []
  for wait in list_at(data.get('waits', []), 'waits'):
    if not isinstance(wait, dict) or not nonempty(wait.get('ref')):
      raise ValueError('wait interval needs its observation reference')
    start, end = timestamp(wait.get('start')), timestamp(wait.get('end'))
    if start >= end or end > observed:
      raise ValueError('wait intervals require start < end <= observed_at')
    intervals.append((start, end))
  merged = []
  for start, end in sorted(intervals):
    if merged and start <= merged[-1][1]:
      merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
      merged.append((start, end))
  if src_root is not None and verified_count > 0 and unverified_count == 0:
    evidence_status = 'verified'
  else:
    evidence_status = 'unknown' if (evidence_checks or unverified_count) else 'not_assessed'
  return {'status': 'needs_review' if findings else 'no_inconsistency_found',
          'findings': findings, 'declared_ready_units': ready,
          'execution_evidence_status': evidence_status,
          'source_verification_required': evidence_checks,
          'recorded_wait_seconds': sum((end-start).total_seconds() for start, end in merged),
          'recorded_wait_scope': 'recorder only, not global idle',
          'net_execution_seconds': None, 'parallel_utilization': None,
          'limits': 'Input assertions are not independently verified unless --verify-sources/--git-repo is supplied. No quality, permission, process exit, or continuous execution is inferred.'}


def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('snapshot', type=Path)
  parser.add_argument('--verify-sources', type=Path, default=None,
                      help='Directory root containing referenced receipt JSON files to verify offline')
  parser.add_argument('--git-repo', type=Path, default=None,
                      help='Local Git repository or worktree used to verify artifact_delta object SHAs')
  args = parser.parse_args()
  try:
    if has_link_ancestor(args.snapshot):
      raise ValueError(f'snapshot must not traverse a symlink or junction: {args.snapshot.name}')
    snap_resolved = args.snapshot.resolve(strict=True)
    if has_link_ancestor(snap_resolved):
      raise ValueError(f'snapshot must not traverse a symlink or junction: {args.snapshot.name}')
    payload = json.loads(snap_resolved.read_text(encoding='utf-8-sig'),
                         object_pairs_hook=no_duplicate_keys, parse_constant=reject_constant)
    result = inspect(payload, verify_sources=args.verify_sources, git_repo=args.git_repo)
  except (OSError, ValueError, TypeError, AttributeError) as exc:
    print(json.dumps({'status': 'invalid_input', 'error': str(exc)}, ensure_ascii=True))
    return 2
  print(json.dumps(result, ensure_ascii=True, indent=2))
  return 1 if result['findings'] else 0


if __name__ == '__main__':
  raise SystemExit(main())
