import copy
import importlib.util
import json
import os
import io
from contextlib import redirect_stdout
from unittest.mock import patch
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('snapshot', ROOT / 'scripts/check_execution_snapshot.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
SHA = 'a' * 40


def sample():
  return {'schema': 1, 'observed_at': '2026-10-28T08:00:00Z', 'intent': 'continue', 'queue_basis': 'synthetic-map-inbox-review',
          'lines': {line: {'reason': 'Current action needs an authorized input', 'resume': 'Input supplied'} for line in module.LINES},
          'units': []}


def unit(**overrides):
  return {'id': 'one', 'target_repo': 'https://github.com/dbvv1/a1dbv', 'line': 'core', 'kind': 'knowledge', 'state': 'ready',
          'phase': 'implement', 'outcome': 'Correct the existing consumer',
          'next_action': 'Run its regression', 'writes': ['example/src/consumer.py'], **overrides}


class SnapshotTests(unittest.TestCase):
  def codes(self, data):
    return [x['code'] for x in module.inspect(data)['findings']]

  def test_empty_is_not_proof_of_execution_or_quality(self):
    result = module.inspect(sample())
    self.assertEqual(result['status'], 'no_inconsistency_found')
    self.assertIsNone(result['net_execution_seconds'])
    self.assertIsNone(result['parallel_utilization'])

  def test_declared_running_requires_observation_not_label(self):
    data = sample(); data['units'] = [unit(state='running')]
    self.assertIn('running_without_observation', self.codes(data))
    data['units'][0]['execution'] = {'kind': 'tool_result', 'ref': 'test-result-1', 'at': '2026-10-28T07:59:00Z'}
    self.assertNotIn('running_without_observation', self.codes(data))

  def test_placeholder_reference_does_not_establish_observation(self):
    for ref in ['UNKNOWN',' unknown ','N/A','TBD','未知','待核']:
      data=sample();data['units']=[unit(state='running',execution={'kind':'tool_result','ref':ref,'at':'2026-10-28T07:59:00Z'})]
      with self.subTest(ref=ref):
        self.assertIn('running_unknown_reference',self.codes(data))
        self.assertEqual(module.inspect(data)['status'],'needs_review')

  def test_plausible_or_unreadable_reference_still_needs_source_verification(self):
    for ref in ['original-tool-result-1','unreadable-result-2']:
      data=sample();data['units']=[unit(state='running',execution={'kind':'tool_result','ref':ref,'at':'2026-10-28T07:59:00Z','verified':True})]
      with self.subTest(ref=ref):
        result=module.inspect(data)
        self.assertEqual(result['status'],'no_inconsistency_found')
        self.assertEqual(result['execution_evidence_status'],'unknown')
        self.assertEqual(result['source_verification_required'][0]['status'],'unknown')
        self.assertIsNone(module.inspect(data)['net_execution_seconds'])

  def test_old_observation_requests_recheck_not_kill(self):
    data = sample(); data['units'] = [unit(state='running', execution={'kind': 'process', 'ref': 'observed-run-1', 'at': '2026-10-28T07:00:00Z'})]
    self.assertIn('execution_needs_recheck_not_restart', self.codes(data))

  def test_static_artifact_does_not_establish_activity(self):
    data = sample(); data['units'] = [unit(state='running', execution={'kind': 'artifact_delta', 'ref': 'delta-1', 'at': '2026-10-28T07:59:00Z', 'before': SHA, 'after': SHA})]
    self.assertIn('static_artifact_is_not_execution', self.codes(data))

  def test_queue_is_not_active_and_wait_requires_readiness_check(self):
    data = sample(); data.update(intent='wait', wait_reason='awaiting dependent input')
    data['units'] = [unit(state='queued')]
    self.assertNotIn('running_without_observation', self.codes(data))
    data['units'][0]['state'] = 'ready'
    self.assertIn('wait_with_declared_ready_work', self.codes(data))

  def test_blocker_and_four_line_coverage(self):
    data = sample(); data['lines']['core'] = {}; data['units'] = [unit(state='blocked')]
    self.assertIn('line_without_next_or_blocker:core', self.codes(data))
    self.assertIn('blocker_missing_action_or_resume', self.codes(data))

  def test_finished_unit_is_not_a_next_unit(self):
    data=sample();data['units']=[unit(state='done')];data['lines']['core']={'next':'one'}
    self.assertIn('done_without_existing_receipt',self.codes(data))
    self.assertIn('line_next_already_done:core',self.codes(data))

  def test_reception_and_review_capacity_are_visible(self):
    data = sample(); data['units'] = [unit(phase='review')]
    self.assertIn('returned_work_needs_reception', self.codes(data))
    self.assertIn('review_capacity_needs_attention', self.codes(data))

  def test_conflicting_writers(self):
    data = sample(); data['units'] = [unit(state='running'), unit(id='two', state='running')]
    self.assertIn('concurrent_write_conflict', self.codes(data))

  def test_repeated_write_paths_count_distinct_units_not_declarations(self):
    path = 'example/src/consumer.py'
    execution = {'kind': 'tool_result', 'ref': 'synthetic-result',
                 'at': '2026-10-28T07:59:00Z'}
    for count in (1, 2, 3):
      with self.subTest(writers=count):
        data = sample()
        data['units'] = [unit(id=str(i), state='running', writes=[path, path],
                              execution=execution) for i in range(count)]
        before = copy.deepcopy(data)
        result = module.inspect(data)
        conflicts = [item['unit'] for item in result['findings']
                     if item['code'] == 'concurrent_write_conflict']
        self.assertEqual(conflicts, [str(i) for i in range(1, count)])
        self.assertEqual(data, before)
        self.assertEqual(result['execution_evidence_status'], 'unknown')
        self.assertEqual(len(result['source_verification_required']), count)
        self.assertIsNone(result['net_execution_seconds'])

  def test_cli_repeated_write_declarations_preserve_real_conflicts(self):
    execution = {'kind': 'tool_result', 'ref': 'synthetic-result',
                 'at': '2026-10-28T07:59:00Z'}
    path = 'example/src/consumer.py'
    with tempfile.TemporaryDirectory() as folder:
      snapshot = Path(folder) / 'snapshot.json'
      for second_repo, expected in [(None, 0),
          ('https://github.com/dbvv1/a1dbv', 1),
          ('https://github.com/dbvv1/MOBA-Like', 0)]:
        with self.subTest(second_repo=second_repo):
          data = sample()
          data['units'] = [unit(state='running', writes=[path, path], execution=execution)]
          if second_repo:
            data['units'].append(unit(id='two', state='running', target_repo=second_repo,
                                      writes=[path, path], execution=execution))
          snapshot.write_text(json.dumps(data), encoding='utf-8')
          original = snapshot.read_bytes()
          result = subprocess.run([sys.executable,
            str(ROOT / 'scripts/check_execution_snapshot.py'), str(snapshot)],
            capture_output=True, text=True, timeout=10)
          self.assertEqual(result.returncode, expected, result.stderr)
          self.assertEqual(result.stderr, '')
          parsed = json.loads(result.stdout)
          self.assertEqual(parsed['findings'],
            [{'code': 'concurrent_write_conflict', 'unit': 'two'}] if expected else [])
          self.assertEqual(parsed['execution_evidence_status'], 'unknown')
          self.assertEqual(snapshot.read_bytes(), original)
          self.assertEqual(list(Path(folder).iterdir()), [snapshot])

  def test_repository_namespace_distinguishes_same_file_names(self):
    data=sample();data['units']=[unit(state='running'),unit(id='two',state='running',target_repo='https://github.com/dbvv1/MOBA-Like')]
    self.assertNotIn('concurrent_write_conflict',self.codes(data))
    data['units'][1]['target_repo']='HTTPS://GitHub.COM/DBVV1/A1DBV'
    self.assertIn('concurrent_write_conflict',self.codes(data))

  def test_repository_identity_rejects_checkout_paths_and_url_aliases(self):
    for repo in [None,'a1dbv','/tmp/worktree','https://github.com/dbvv1/a1dbv.git','https://github.com/dbvv1/a1dbv/','https://github.com/dbvv1/a1dbv?branch=next','https://github.com/dbvv1/a1dbv#next']:
      data=sample();data['units']=[unit(target_repo=repo)]
      with self.subTest(repo=repo), self.assertRaises(ValueError):module.inspect(data)

  def test_existing_receipt_is_only_a_reference_not_acceptance(self):
    data=sample();data['units']=[unit(state='done',receipt_ref='existing-task-report')]
    self.assertNotIn('done_without_existing_receipt',self.codes(data))
    self.assertIsNone(module.inspect(data)['parallel_utilization'])

  def test_noncanonical_write_paths_are_rejected(self):
    for path in ['./src/game.py','src//game.py','src/../game.py','/tmp/game.py','src\\game.py']:
      data=sample();data['units']=[unit(writes=[path])]
      with self.subTest(path=path), self.assertRaises(ValueError):module.inspect(data)

  def test_invalid_wait_container_schema_and_missing_queue_basis(self):
    for change in [{'waits':{}},{'waits':''},{'schema':True},{'queue_basis':''}]:
      with self.subTest(change=change),self.assertRaises(ValueError):module.inspect({**sample(),**change})

  def test_recorded_waits_union_without_extrapolating_gaps(self):
    data = sample(); data['waits'] = [{'start':'2026-10-28T07:00:00Z','end':'2026-10-28T07:10:00Z','ref':'wait-1'}, {'start':'2026-10-28T07:05:00Z','end':'2026-10-28T07:15:00Z','ref':'wait-2'}]
    self.assertEqual(module.inspect(data)['recorded_wait_seconds'],900)
    self.assertIsNone(module.inspect(data)['net_execution_seconds'])

  def test_invalid_and_missing_inputs_fail_closed(self):
    for data in [None, {}, {**sample(), 'observed_at':'2026-10-28T08:00:00'}, {**sample(), 'units':[unit(),unit()]}]:
      with self.subTest(data=data), self.assertRaises(ValueError): module.inspect(data)
    data=sample();data['waits']=[{'start':'2026-10-28T08:01:00Z','end':'2026-10-28T08:02:00Z','ref':'future'}]
    with self.assertRaises(ValueError):module.inspect(data)

  def test_cli_json_roundtrips_unicode_under_output_encodings(self):
    name = '任务📦'
    valid = sample(); valid['units'] = [unit(id=name)]
    review = sample(); review['units'] = [unit(id=name, state='running')]
    with tempfile.TemporaryDirectory() as folder:
      path = Path(folder) / '快照📦.json'
      for encoding in ['ascii', 'gbk', 'utf-8']:
        for data, expected_code, expected_status in [
            (valid, 0, 'no_inconsistency_found'),
            (review, 1, 'needs_review'),
            (None, 2, 'invalid_input')]:
          with self.subTest(encoding=encoding, status=expected_status):
            if data is None:
              if path.exists(): path.unlink()
            else:
              path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            result = subprocess.run(
              [sys.executable, str(ROOT / 'scripts/check_execution_snapshot.py'), str(path)],
              env={**os.environ, 'PYTHONIOENCODING': encoding + ':strict'},
              capture_output=True)
            self.assertEqual(result.returncode, expected_code, result.stderr)
            self.assertEqual(result.stderr, b'')
            self.assertTrue(result.stdout.isascii())
            parsed = json.loads(result.stdout)
            self.assertEqual(parsed['status'], expected_status)
            if expected_code == 0:
              self.assertEqual(parsed['declared_ready_units'], [name])
            elif expected_code == 1:
              self.assertEqual(parsed['findings'][0]['unit'], name)
              self.assertEqual(parsed['execution_evidence_status'], 'unknown')
            else:
              self.assertIn(path.name, parsed['error'])

  def test_main_preserves_text_only_stdout(self):
    with tempfile.TemporaryDirectory() as folder:
      path = Path(folder) / 'snapshot.json'
      data = sample(); data['units'] = [unit(id='任务📦')]
      path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
      output = io.StringIO()
      with patch.object(sys, 'argv', ['check_execution_snapshot.py', str(path)]), redirect_stdout(output):
        self.assertEqual(module.main(), 0)
      self.assertTrue(output.getvalue().isascii())
      self.assertEqual(json.loads(output.getvalue())['declared_ready_units'], ['任务📦'])

  def test_cli_does_not_create_outputs_or_execute_actions(self):
    with tempfile.TemporaryDirectory() as folder:
      path=Path(folder)/'snapshot.json';path.write_text(json.dumps(sample()))
      result=subprocess.run([sys.executable,str(ROOT/'scripts/check_execution_snapshot.py'),str(path)],capture_output=True,text=True)
      self.assertEqual(result.returncode,0);self.assertEqual(json.loads(result.stdout)['status'],'no_inconsistency_found')
      self.assertEqual([p.name for p in Path(folder).iterdir()],['snapshot.json'])
      path.write_text('{broken')
      bad=subprocess.run([sys.executable,str(ROOT/'scripts/check_execution_snapshot.py'),str(path)],capture_output=True,text=True)
      self.assertEqual(bad.returncode,2);self.assertEqual(json.loads(bad.stdout)['status'],'invalid_input')

  def test_cli_accepts_utf8_bom_and_rejects_malformed_bom_json(self):
    with tempfile.TemporaryDirectory() as folder:
      path = Path(folder) / 'snapshot.json'
      path.write_bytes(json.dumps(sample()).encode('utf-8-sig'))
      ok = subprocess.run([sys.executable, str(ROOT / 'scripts/check_execution_snapshot.py'), str(path)],
                          capture_output=True, text=True, encoding='utf-8')
      self.assertEqual(ok.returncode, 0, ok.stderr)
      self.assertEqual(json.loads(ok.stdout)['status'], 'no_inconsistency_found')
      path.write_bytes('{broken'.encode('utf-8-sig'))
      bad = subprocess.run([sys.executable, str(ROOT / 'scripts/check_execution_snapshot.py'), str(path)],
                           capture_output=True, text=True, encoding='utf-8')
      self.assertEqual(bad.returncode, 2)
      self.assertEqual(json.loads(bad.stdout)['status'], 'invalid_input')

  def test_verify_sources_validates_done_tree_receipt_and_flags_missing_or_false_complete(self):
    with tempfile.TemporaryDirectory() as folder:
      ws = Path(folder)
      (ws / 'receipts').mkdir()
      valid_rcpt = {
        'task_id': 'slice-1',
        'head_sha': 'a' * 40,
        'tree_sha': 'b' * 40,
        'env_fingerprint': 'py3.13-win32',
        'human_takeover': False,
        'checks': [{'id': 'gate', 'cmd': 'python -m unittest', 'status': 'passed',
                    'exit_code': 0, 'tests_ran': 4, 'tests_skipped': 0}],
      }
      (ws / 'receipts/ok.json').write_text(json.dumps(valid_rcpt), encoding='utf-8')
      (ws / 'receipts/fc.json').write_text(
        (ROOT / 'templates/long-task/fixtures/report.false-complete.json').read_text(encoding='utf-8'),
        encoding='utf-8',
      )
      data = sample()
      data['units'] = [unit(state='done', phase='verify', receipt_ref='receipts/ok.json')]
      ok = module.inspect(data, verify_sources=ws)
      self.assertEqual(ok['status'], 'no_inconsistency_found')
      self.assertEqual(ok['execution_evidence_status'], 'verified')
      data['units'][0]['receipt_ref'] = 'receipts/missing.json'
      miss = module.inspect(data, verify_sources=ws)
      self.assertIn('done_receipt_missing_or_unverified', [f['code'] for f in miss['findings']])
      data['units'][0]['receipt_ref'] = 'receipts/fc.json'
      fc = module.inspect(data, verify_sources=ws)
      self.assertIn('done_receipt_missing_or_unverified', [f['code'] for f in fc['findings']])

  def test_verify_sources_and_git_repo_check_running_artifact_delta_git_objects(self):
    with tempfile.TemporaryDirectory() as folder:
      ws = Path(folder)
      repo = ws / 'repo'
      repo.mkdir()
      subprocess.run(['git', '-C', str(repo), 'init', '-q'], check=True)
      subprocess.run(['git', '-C', str(repo), 'config', 'user.email', 'snap@example.com'], check=True)
      subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'Snap Test'], check=True)
      (repo / 'f.txt').write_text('v1\n', encoding='utf-8')
      subprocess.run(['git', '-C', str(repo), 'add', 'f.txt'], check=True)
      subprocess.run(['git', '-C', str(repo), 'commit', '-q', '-m', 'c1'], check=True)
      t1 = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD^{tree}'],
                          capture_output=True, text=True, check=True).stdout.strip()
      (repo / 'f.txt').write_text('v2\n', encoding='utf-8')
      subprocess.run(['git', '-C', str(repo), 'add', 'f.txt'], check=True)
      subprocess.run(['git', '-C', str(repo), 'commit', '-q', '-m', 'c2'], check=True)
      t2 = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD^{tree}'],
                          capture_output=True, text=True, check=True).stdout.strip()
      (ws / 'delta.json').write_text('{}', encoding='utf-8')
      data = sample()
      data['units'] = [unit(state='running', execution={
        'kind': 'artifact_delta', 'ref': 'delta.json', 'at': '2026-10-28T07:59:00Z',
        'before': t1, 'after': t2,
      })]
      ok = module.inspect(data, verify_sources=ws, git_repo=repo)
      self.assertEqual(ok['status'], 'no_inconsistency_found')
      self.assertEqual(ok['execution_evidence_status'], 'verified')
      data['units'][0]['execution']['after'] = 'f' * 40
      bad = module.inspect(data, verify_sources=ws, git_repo=repo)
      self.assertIn('running_unverified_git_object', [f['code'] for f in bad['findings']])

  def test_verify_sources_rejects_traversal_and_linked_receipt_or_snapshot(self):
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as outside:
      ws, ext = Path(folder), Path(outside)
      (ext / 'r.json').write_text('{}', encoding='utf-8')
      data = sample()
      data['units'] = [unit(state='done', phase='verify', receipt_ref='../escape.json')]
      snap = ws / 'snap.json'
      snap.write_text(json.dumps(data), encoding='utf-8')
      trav = subprocess.run(
        [sys.executable, str(ROOT / 'scripts/check_execution_snapshot.py'),
         str(snap), '--verify-sources', str(ws)],
        capture_output=True, text=True,
      )
      self.assertEqual(trav.returncode, 2)
      link_dir = ws / 'linked'
      created = False
      if os.name == 'nt' and hasattr(os.path, 'isjunction'):
        mk = subprocess.run(['cmd', '/c', 'mklink', '/J', str(link_dir), str(ext)], capture_output=True)
        created = mk.returncode == 0
      else:
        os.symlink(ext, link_dir)
        created = True
      if created:
        try:
          data['units'][0]['receipt_ref'] = 'linked/r.json'
          snap.write_text(json.dumps(data), encoding='utf-8')
          linked = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/check_execution_snapshot.py'),
             str(snap), '--verify-sources', str(ws)],
            capture_output=True, text=True,
          )
          self.assertEqual(linked.returncode, 2)
        finally:
          if os.name == 'nt':
            subprocess.run(['cmd', '/c', 'rmdir', str(link_dir)], capture_output=True)

  def test_verify_sources_accepts_validate_task_result_scopes_and_rejects_incomplete(self):
    with tempfile.TemporaryDirectory() as folder:
      ws = Path(folder)
      for idx, scope in enumerate((
          'record_consistency_only',
          'record_consistency_and_worktree_tree_binding',
          'record_consistency_and_evidence_presence',
      )):
        (ws / f'ok_{idx}.json').write_text(
          json.dumps({'result': 'complete', 'issues': [], 'scope': scope}), encoding='utf-8')
        data = sample()
        data['units'] = [unit(state='done', phase='verify', receipt_ref=f'ok_{idx}.json')]
        res = module.inspect(data, verify_sources=ws)
        self.assertEqual(res['status'], 'no_inconsistency_found')
        self.assertEqual(res['execution_evidence_status'], 'verified')
      (ws / 'bad_vt.json').write_text(
        json.dumps({'result': 'incomplete', 'issues': [{'code': 'missing_check'}],
                    'scope': 'record_consistency_and_worktree_tree_binding'}), encoding='utf-8')
      bad_data = sample()
      bad_data['units'] = [unit(state='done', phase='verify', receipt_ref='bad_vt.json')]
      bad_res = module.inspect(bad_data, verify_sources=ws)
      self.assertIn('done_receipt_missing_or_unverified', [f['code'] for f in bad_res['findings']])

  def test_concurrent_write_conflict_detects_parent_descendant_directory_overlap(self):
    data = sample()
    data['units'] = [
      unit(id='parent_writer', state='running', writes=['packages/svelte/src']),
      unit(id='child_writer', state='running', writes=['packages/svelte/src/lib/Flow.svelte']),
    ]
    self.assertIn('concurrent_write_conflict', self.codes(data))

  def test_concurrent_write_conflict_allows_disjoint_sibling_prefixes(self):
    data = sample()
    data['units'] = [
      unit(id='pkg_a', state='running', writes=['packages/svelte']),
      unit(id='pkg_b', state='running', writes=['packages/svelte-utils/index.ts']),
    ]
    self.assertNotIn('concurrent_write_conflict', self.codes(data))

  def test_verify_sources_accepts_relay_return_verifies_tool_obs_and_checks_git_shas(self):
    with tempfile.TemporaryDirectory() as folder:
      ws = Path(folder)
      repo = ws / 'git_repo'
      repo.mkdir()
      subprocess.run(['git', '-C', str(repo), 'init', '-q'], check=True)
      subprocess.run(['git', '-C', str(repo), 'config', 'user.email', 'snap@example.com'], check=True)
      subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'Snap Test'], check=True)
      (repo / 'a.txt').write_text('ok\n', encoding='utf-8')
      subprocess.run(['git', '-C', str(repo), 'add', 'a.txt'], check=True)
      subprocess.run(['git', '-C', str(repo), 'commit', '-q', '-m', 'init'], check=True)
      head_sha = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
      tree_sha = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD^{tree}'], capture_output=True, text=True, check=True).stdout.strip()
      relay_txt = (ROOT / 'templates/long-task/relay-return.example.json').read_text(encoding='utf-8')
      (ws / 'relay_example.json').write_text(relay_txt, encoding='utf-8')
      (ws / 'tool_obs.log').write_text('vitest 5 passed\n', encoding='utf-8')
      data = sample()
      data['units'] = [
        unit(id='u_relay', state='done', phase='verify', receipt_ref='relay_example.json'),
        unit(id='u_tool', line='production', state='running', phase='implement',
             writes=['other.py'], execution={'kind': 'tool_result', 'ref': 'tool_obs.log', 'at': '2026-10-28T07:59:00Z'}),
      ]
      data['lines']['production'] = {'next': 'u_tool'}
      ok = module.inspect(data, verify_sources=ws, git_repo=repo)
      self.assertEqual(ok['status'], 'no_inconsistency_found', ok['findings'])
      self.assertEqual(ok['execution_evidence_status'], 'verified')
      # Missing tool_result source file must be flagged under --verify-sources.
      data['units'][1]['execution']['ref'] = 'missing_obs.log'
      miss = module.inspect(data, verify_sources=ws, git_repo=repo)
      self.assertIn('running_unverified_observation_source', [f['code'] for f in miss['findings']])
      # TreeBoundVerificationReceipt with fabricated non-existent Git SHAs must fail under --git-repo.
      (ws / 'real_tree.json').write_text(json.dumps({
        'task_id': 't1', 'head_sha': head_sha, 'tree_sha': tree_sha,
        'env_fingerprint': 'py3.13-win32', 'human_takeover': False,
        'checks': [{'id': 'c1', 'cmd': 'pytest', 'status': 'passed', 'exit_code': 0, 'tests_ran': 2, 'tests_skipped': 0}],
      }), encoding='utf-8')
      (ws / 'fake_tree.json').write_text(json.dumps({
        'task_id': 't1', 'head_sha': 'f' * 40, 'tree_sha': tree_sha,
        'env_fingerprint': 'py3.13-win32', 'human_takeover': False,
        'checks': [{'id': 'c1', 'cmd': 'pytest', 'status': 'passed', 'exit_code': 0, 'tests_ran': 2, 'tests_skipped': 0}],
      }), encoding='utf-8')
      d_real = sample()
      d_real['units'] = [unit(id='u_rt', state='done', phase='verify', receipt_ref='real_tree.json')]
      self.assertEqual(module.inspect(d_real, verify_sources=ws, git_repo=repo)['execution_evidence_status'], 'verified')
      d_fake = sample()
      d_fake['units'] = [unit(id='u_ft', state='done', phase='verify', receipt_ref='fake_tree.json')]
      bad_git = module.inspect(d_fake, verify_sources=ws, git_repo=repo)
      self.assertIn('done_receipt_missing_or_unverified', [f['code'] for f in bad_git['findings']])

  def test_git_object_types_non_git_repo_malformed_checks_and_missing_delta_ref(self):
    with tempfile.TemporaryDirectory() as folder:
      ws = Path(folder)
      repo = ws / 'typed_repo'
      repo.mkdir()
      subprocess.run(['git', '-C', str(repo), 'init', '-q'], check=True)
      subprocess.run(['git', '-C', str(repo), 'config', 'user.email', 'snap@example.com'], check=True)
      subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'Snap Test'], check=True)
      (repo / 'f.txt').write_text('hello\n', encoding='utf-8')
      subprocess.run(['git', '-C', str(repo), 'add', 'f.txt'], check=True)
      subprocess.run(['git', '-C', str(repo), 'commit', '-q', '-m', 'init'], check=True)
      commit_sha = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
      tree_sha = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD^{tree}'], capture_output=True, text=True, check=True).stdout.strip()
      blob_sha = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD:f.txt'], capture_output=True, text=True, check=True).stdout.strip()
      # Swapped commit/tree SHAs must fail type verification.
      (ws / 'swapped.json').write_text(json.dumps({
        'task_id': 't1', 'head_sha': tree_sha, 'tree_sha': commit_sha,
        'env_fingerprint': 'py3.13', 'human_takeover': False,
        'checks': [{'id': 'c1', 'cmd': 'pytest', 'status': 'passed', 'exit_code': 0, 'tests_ran': 1, 'tests_skipped': 0}],
      }), encoding='utf-8')
      d_swap = sample()
      d_swap['units'] = [unit(id='u_sw', state='done', phase='verify', receipt_ref='swapped.json')]
      self.assertIn('done_receipt_missing_or_unverified', [f['code'] for f in module.inspect(d_swap, verify_sources=ws, git_repo=repo)['findings']])
      # Duplicate check IDs or empty cmd must fail receipt verification.
      (ws / 'dup_chk.json').write_text(json.dumps({
        'task_id': 't1', 'head_sha': commit_sha, 'tree_sha': tree_sha,
        'env_fingerprint': 'py3.13', 'human_takeover': False,
        'checks': [
          {'id': 'c1', 'cmd': 'pytest', 'status': 'passed', 'exit_code': 0, 'tests_ran': 1, 'tests_skipped': 0},
          {'id': 'c1', 'cmd': '', 'status': 'passed', 'exit_code': 0, 'tests_ran': 1, 'tests_skipped': 0},
        ],
      }), encoding='utf-8')
      d_dup = sample()
      d_dup['units'] = [unit(id='u_dup', state='done', phase='verify', receipt_ref='dup_chk.json')]
      self.assertIn('done_receipt_missing_or_unverified', [f['code'] for f in module.inspect(d_dup, verify_sources=ws, git_repo=repo)['findings']])
      # Blob SHA in artifact_delta.after and missing artifact_delta.ref file must both be flagged.
      d_delta = sample()
      d_delta['units'] = [unit(id='u_dl', state='running', execution={
        'kind': 'artifact_delta', 'ref': 'absent_delta.json', 'at': '2026-10-28T07:59:00Z',
        'before': tree_sha, 'after': blob_sha,
      })]
      codes = [f['code'] for f in module.inspect(d_delta, verify_sources=ws, git_repo=repo)['findings']]
      self.assertIn('running_unverified_git_object', codes)
      self.assertIn('running_unverified_observation_source', codes)
      # Non-Git --git-repo directory must fail closed with exit code 2.
      non_git = ws / 'plain_dir'
      non_git.mkdir()
      snap = ws / 'snap.json'
      snap.write_text(json.dumps(sample()), encoding='utf-8')
      cli_bad = subprocess.run(
        [sys.executable, str(ROOT / 'scripts/check_execution_snapshot.py'),
         str(snap), '--git-repo', str(non_git)],
        capture_output=True, text=True,
      )
      self.assertEqual(cli_bad.returncode, 2)
      # Malformed control_plane_digest or unfinished workers/checkpoints in tree receipt must fail verification.
      base_rec = {
        'task_id': 't-cp-wk', 'spec_revision': 'v1', 'head_sha': commit_sha, 'tree_sha': tree_sha,
        'control_plane_digest': 'a' * 64, 'steps_used': 2,
        'env_fingerprint': 'py3.13-test', 'human_takeover': False,
        'checkpoints': [{'id': 'cp-1', 'status': 'complete'}],
        'workers': [{'id': 'wk-1', 'status': 'complete'}],
        'checks': [{'id': 'c1', 'cmd': 'pytest', 'status': 'passed', 'exit_code': 0, 'tests_ran': 2, 'tests_skipped': 0}],
      }
      (ws / 'ok_cp_wk.json').write_text(json.dumps(base_rec), encoding='utf-8')
      d_ok = sample()
      d_ok['units'] = [unit(id='u_ok', state='done', phase='verify', receipt_ref='ok_cp_wk.json')]
      self.assertEqual(module.inspect(d_ok, verify_sources=ws, git_repo=repo)['status'], 'no_inconsistency_found')
      for idx_b, bad_patch in enumerate((
          {'control_plane_digest': 'not-hex64'},
          {'workers': [{'id': 'wk-1', 'status': 'failed'}]},
          {'checkpoints': [{'id': 'cp-1', 'status': 'blocked'}]},
          {'workers': [{'id': 'wk-1', 'status': 'complete'}, {'id': 'wk-1', 'status': 'complete'}]},
          {'workers': [{'id': '', 'status': 'complete'}]},
      )):
        fn = f'bad_rec_{idx_b}.json'
        (ws / fn).write_text(json.dumps({**base_rec, **bad_patch}), encoding='utf-8')
        d_bad = sample()
        d_bad['units'] = [unit(id=f'u_b{idx_b}', state='done', phase='verify', receipt_ref=fn)]
        self.assertIn('done_receipt_missing_or_unverified',
                      [f['code'] for f in module.inspect(d_bad, verify_sources=ws, git_repo=repo)['findings']],
                      bad_patch)


if __name__ == '__main__':
  unittest.main()
