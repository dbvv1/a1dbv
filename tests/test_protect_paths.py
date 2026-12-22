"""Synthetic subprocess tests; no Claude installation or real project writes."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

try:
  import hook_test_support as support
except ImportError:  # imported as tests.test_protect_paths
  from tests import hook_test_support as support

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
HOOK = support.hook_under_test()
BASH = support.resolve_bash()
PARSER = os.environ.get('TEST_PARSER', 'python3')


class HookTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    cls._class_tmp = tempfile.TemporaryDirectory(prefix='protect-paths-bin-')
    cls.addClassCleanup(cls._class_tmp.cleanup)
    cls._bin_template, cls._parser, cls._parser_target = support.isolated_bin(cls._class_tmp.name, PARSER)
    support.verify_isolated_bin(BASH, cls._bin_template, cls._class_tmp.name)

  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    self.base = Path(self.tmp.name)
    self.root = self.base / 'project'
    self.root.mkdir()
    self.rules = self.base / 'rules'
    self.rules.write_text('deny dist/* generated\nask *.lock package lock\n', encoding='utf-8')
    self.bin = self._bin_template
    self.parser = self._parser
    self.parser_target = self._parser_target
    self.env = support.hook_env(self.bin, self.root, self.rules)

  def writable_bin(self):
    if self.bin == self._bin_template:
      target = self.base / 'hook-bin'
      shutil.copytree(self._bin_template, target)
      self.bin = target
      self.env['PATH'] = str(self.bin)
    return self.bin

  def run_hook(self, event=None, raw=None, env=None, cwd=None):
    if raw is None:
      raw = json.dumps(event)
    return subprocess.run([BASH, str(HOOK)], input=raw, text=True, encoding="utf-8",
                          capture_output=True, env=self.env if env is None else env,
                          cwd=self.root if cwd is None else cwd, timeout=10)

  def run_hook_batch(self, items, max_workers=None):
    """Run independent read-only hook subprocess checks concurrently."""
    workers = max_workers or min(8, max(2, os.cpu_count() or 4))
    def _one(item):
      event, raw, env, cwd = item
      return self.run_hook(event=event, raw=raw, env=env, cwd=cwd)
    with ThreadPoolExecutor(max_workers=workers) as pool:
      return list(pool.map(_one, items))

  def event(self, path, **extra):
    return dict(tool_input={'file_path': path}, **extra)

  def trace_parser(self):
    # Keep the isolated PATH; delegate to the same actual CLI, not a JSON mock.
    parser = self.writable_bin() / self.parser
    self.env['REAL_PARSER'] = support.shell_path(self.parser_target)
    calls = self.base / 'parser-calls'
    self.env['PARSER_CALLS'] = support.shell_path(calls)
    parser.unlink()
    parser.write_text('''#!/bin/bash
printf 'call\\n' >> "$PARSER_CALLS"
if [ "${PARSER_FAIL_AFTER_OUTPUT:-0}" = 1 ]; then
  "$REAL_PARSER" "$@"
  status=$?
  [ "$status" -eq 0 ] || exit "$status"
  exit 23
fi
exec "$REAL_PARSER" "$@"
''', encoding='utf-8', newline='\n')
    parser.chmod(0o755)
    return calls

  def decision(self, path, expected='deny', **extra):
    p = self.run_hook(self.event(path, **extra))
    self.assertEqual(p.returncode, 0, p.stderr)
    data = json.loads(p.stdout)['hookSpecificOutput']
    self.assertEqual(data['hookEventName'], 'PreToolUse')
    self.assertEqual(data['permissionDecision'], expected)
    return data

  def test_utf8_subprocess_protocol_ignores_locale_default(self):
    # Keep the parent environment untouched and pin only child Python pipes.
    parent_encoding = os.environ.get("PYTHONIOENCODING")
    self.assertEqual("utf-8", self.env["PYTHONIOENCODING"])
    with patch("subprocess._text_encoding", return_value="gbk"):
      self.rules.write_text("deny dist/* 中文原因\n", encoding="utf-8")
      raw = json.dumps(self.event("dist/文件.txt"), ensure_ascii=False)
      result = self.run_hook(raw=raw)
      self.assertEqual(0, result.returncode, result.stderr)
      self.assertEqual("中文原因", json.loads(result.stdout)["hookSpecificOutput"]["permissionDecisionReason"])
      (self.writable_bin() / self.parser).unlink()
      result = self.run_hook(raw=raw)
      self.assertEqual(1, result.returncode)
      self.assertEqual("", result.stdout)
      self.assertIn("需要 jq、python3 或 python", result.stderr)
    self.assertEqual(parent_encoding, os.environ.get("PYTHONIOENCODING"))

  def test_missing_bash_is_an_error_not_a_skip(self):
    with patch("subprocess.Popen", side_effect=FileNotFoundError("bash unavailable")) as launch:
      with self.assertRaisesRegex(FileNotFoundError, "bash unavailable"):
        self.run_hook(self.event("dist/x"))
      self.assertEqual(BASH, launch.call_args.args[0][0])

  def test_template_copies_identical(self):
    generic = (REPO / 'templates/generic/.claude/hooks/protect-paths.sh').read_bytes()
    for domain in ['unity', 'unreal']:
      with self.subTest(domain=domain):
        self.assertEqual(generic, (REPO / 'domains/game-dev' / domain /
                                  'templates/.claude/hooks/protect-paths.sh').read_bytes())

  def test_template_rules_protect_gitfile_without_blocking_git_neighbors(self):
    # A linked worktree has a .git file, not a directory. The Hook only checks
    # paths; this synthetic pointer is never followed or passed to Git.
    (self.root / '.git').write_text('gitdir: ../main/.git/worktrees/project\n', encoding='utf-8')
    templates = [REPO / 'templates/generic'] + [
      REPO / 'domains/game-dev' / domain / 'templates' for domain in ['unity', 'unreal']]
    cases = [('.git', 'deny'), ('.git/config', 'deny'),
             ('.gitignore', None), ('.gitmodules', None),
             ('.github/workflows/ci.yml', 'ask'), ('src/main.py', None)]
    specs = []
    for template in templates:
      # Consume the shipped rules rather than restating them in a fixture.
      env_t = dict(self.env)
      env_t['PROTECTED_PATHS_FILE'] = str(template / '.claude/protected-paths.txt')
      label = str(template.relative_to(REPO))
      for relative, expected in cases:
        for path in [relative, str(self.root / relative)]:
          specs.append((label, relative, path, expected, env_t))
    results = self.run_hook_batch([(self.event(path), None, env_t, None) for _, _, path, _, env_t in specs])
    for (label, relative, path, expected, _), p in zip(specs, results):
      with self.subTest(template=label, path=path):
        self.assertEqual((p.returncode, p.stderr), (0, ''))
        if expected is None:
          self.assertEqual(p.stdout, '')
        else:
          self.assertTrue(p.stdout, f'{relative} must emit {expected}')
          data = json.loads(p.stdout)['hookSpecificOutput']
          self.assertEqual(data['hookEventName'], 'PreToolUse')
          self.assertEqual(data['permissionDecision'], expected)

  def test_canonical_absolute(self):
    self.decision(str(self.root / 'dist' / 'x'))

  def test_relative(self):
    self.decision('dist/x')

  def test_ask(self):
    self.decision('package.lock', 'ask')

  def test_unmatched(self):
    p = self.run_hook(self.event('src/x'))
    self.assertEqual((p.returncode, p.stdout, p.stderr), (0, '', ''))

  def test_notebook_fallback(self):
    p = self.run_hook({'tool_input': {'notebook_path': 'dist/x.ipynb'}})
    self.assertEqual(json.loads(p.stdout)['hookSpecificOutput']['permissionDecision'], 'deny')
    for file_path in [None, '']:
      with self.subTest(file_path=file_path):
        p = self.run_hook({'tool_input': {'file_path': file_path, 'notebook_path': 'dist/x.ipynb'}})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)['hookSpecificOutput']['permissionDecision'], 'deny')
    p = self.run_hook({'tool_input': {'file_path': 'src/x', 'notebook_path': 'dist/x.ipynb'}})
    self.assertEqual((p.returncode, p.stdout, p.stderr), (0, '', ''))

  def test_missing_path(self):
    events = [{}, {'tool_input': {}}, {'tool_input': {'file_path': None}},
              self.event('', cwd=str(self.root)), self.event('', cwd='relative')]
    results = self.run_hook_batch([(event, None, None, None) for event in events])
    for event, p in zip(events, results):
      with self.subTest(event=event):
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, '', ''))

  def test_input_parser_called_once(self):
    calls = self.trace_parser()
    for event, expected in [(self.event('src/x'), 1), ({}, 1),
                            (self.event('dist/x', cwd=str(self.root)), 2)]:
      with self.subTest(event=event):
        calls.write_text('', encoding='utf-8')
        p = self.run_hook(event)
        self.assertEqual(p.returncode, 0, p.stderr)
        # Matching rules retain one additional CLI call to serialize decide().
        self.assertEqual(calls.read_text(encoding='utf-8').splitlines(), ['call'] * expected)
        if expected == 2:
          self.assertEqual(json.loads(p.stdout)['hookSpecificOutput']['permissionDecision'], 'deny')
        else:
          self.assertEqual(p.stdout, '')

  def test_parser_failure_after_output_is_not_swallowed(self):
    calls = self.trace_parser()
    self.env['PARSER_FAIL_AFTER_OUTPUT'] = '1'
    p = self.run_hook(self.event('dist/x', cwd=str(self.root)))
    self.assertEqual(p.returncode, 1)
    self.assertEqual(p.stdout, '')
    self.assertIn('无效 Hook 输入', p.stderr)
    self.assertEqual(calls.read_text(encoding='utf-8').splitlines(), ['call'])

  def test_missing_rules(self):
    self.rules.unlink()
    p = self.run_hook(raw='{')
    self.assertEqual((p.returncode, p.stdout, p.stderr), (0, '', ''))

  def test_first_match_and_final_line(self):
    self.rules.write_text('# comment\r\n\nask dist/* first\ndeny dist/* second', encoding='utf-8')
    self.decision('dist/x', 'ask')

  def test_lexical_aliases(self):
    paths = ['./dist/x', 'src/../dist/x', 'dist//x',
             str(self.root) + '/./dist/x', str(self.root) + '/src/../dist/x']
    results = self.run_hook_batch([(self.event(path), None, None, None) for path in paths])
    for path, p in zip(paths, results):
      with self.subTest(path=path):
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)['hookSpecificOutput']
        self.assertEqual(data['hookEventName'], 'PreToolUse')
        self.assertEqual(data['permissionDecision'], 'deny')

  def test_trailing_root_slash(self):
    self.env['CLAUDE_PROJECT_DIR'] += '/'
    self.decision(str(self.root / 'dist' / 'x'))

  def test_relative_event_cwd(self):
    self.decision('../dist/x', cwd=str(self.root / 'src'))

  def test_empty_cwd_falls_back_to_root(self):
    for cwd in [None, '']:
      with self.subTest(cwd=cwd):
        self.decision('dist/x', cwd=cwd)

  def test_path_and_cwd_fields_are_lossless(self):
    self.rules.write_text('deny *\n', encoding='utf-8')
    directory = '  目录 " $() ;  '
    path = r'  文件 " $() ; \child  '
    result = self.decision(path, cwd=str(self.root / directory))
    relative = directory + '/' + path.replace('\\', '/')
    self.assertEqual(result['permissionDecisionReason'], f'{relative} 受保护（规则：deny *）')

  def test_root_sibling_unmatched(self):
    p = self.run_hook(self.event(str(self.root) + '-other/dist/x'))
    self.assertEqual((p.returncode, p.stdout), (0, ''))

  def test_invalid_json(self):
    raws = ['{', '', '{} {}', '[1, 2]', 'null', '42']
    results = self.run_hook_batch([(None, raw, None, None) for raw in raws])
    for raw, p in zip(raws, results):
      with self.subTest(raw=raw):
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stdout, '')
        self.assertTrue(p.stderr)

  def test_invalid_field_types(self):
    events = [{'tool_input': []}, {'tool_input': None},
              self.event(['dist/x']), self.event({'path': 'dist/x'}),
              self.event(42), self.event(False), self.event('dist/x', cwd=10),
              {'cwd': 10}, {'tool_input': {'notebook_path': False}},
              {'tool_input': {'file_path': 'dist/x', 'notebook_path': []}}]
    results = self.run_hook_batch([(event, None, None, None) for event in events])
    for event, p in zip(events, results):
      with self.subTest(event=event):
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stdout, '')
        self.assertTrue(p.stderr)

  def test_control_in_path_is_explicit_error(self):
    chars = ['\x00', '\n', '\t', '\x7f']
    results = self.run_hook_batch([(self.event('dist/a' + c + 'b'), None, None, None) for c in chars])
    for c, p in zip(chars, results):
      with self.subTest(char=repr(c)):
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stdout, '')

  def test_separator_and_controls_in_all_fields_are_errors(self):
    specs = []
    for field in ['file_path', 'notebook_path', 'cwd']:
      for char in ['\x1f', '\n', '\t']:
        event = self.event('dist/x')
        if field == 'cwd':
          event[field] = str(self.root) + char
        else:
          event['tool_input'][field] = 'dist/x' + char
        specs.append((field, char, event))
    results = self.run_hook_batch([(event, None, None, None) for _, _, event in specs])
    for (field, char, _), p in zip(specs, results):
      with self.subTest(field=field, char=repr(char)):
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stdout, '')
        self.assertIn('无效 Hook 输入', p.stderr)

  def test_output_json_escaping(self):
    for reason in ['tab\there', 'control\x01here', 'carriage\rreturn', 'quote" and \\ slash']:
      with self.subTest(reason=repr(reason)):
        self.rules.write_text('deny dist/* ' + reason + '\n', encoding='utf-8')
        self.assertEqual(self.decision('dist/x')['permissionDecisionReason'], reason)

  def test_unicode_and_spaces(self):
    self.decision('dist/文件 with spaces.txt')

  def test_repeated_parent_components(self):
    self.decision('a/b/../../dist/x')

  def test_project_root_slash(self):
    self.env['CLAUDE_PROJECT_DIR'] = '/'
    self.decision('/dist/x')

  def test_final_rule_without_newline(self):
    self.rules.write_text('deny dist/* final', encoding='utf-8')
    self.assertEqual(self.decision('dist/x')['permissionDecisionReason'], 'final')

  def test_drive_absolute_compatibility(self):
    for root, path in [('C:/project', 'C:/project/dist/x'),
                       (r'C:\project', r'C:\project\dist\x')]:
      with self.subTest(root=root):
        self.env['CLAUDE_PROJECT_DIR'] = root
        self.decision(path)

  def test_drive_relative_and_aliases(self):
    self.env['CLAUDE_PROJECT_DIR'] = 'C:/project'
    self.decision('dist/x')
    self.decision('../dist/x', cwd='C:/project/src')
    self.decision('C:/project/src/../dist/x')
    p = self.run_hook(self.event('D:/project/dist/x'))
    self.assertEqual((p.returncode, p.stdout), (0, ''))

  def test_drive_root(self):
    self.env['CLAUDE_PROJECT_DIR'] = 'C:/'
    self.decision('C:/dist/x')
    self.decision('dist/x')

  def test_unc_absolute_compatibility(self):
    for root, path in [('//server/share/project', '//server/share/project/dist/x'),
                       (r'\\server\share\project', r'\\server\share\project\dist\x')]:
      with self.subTest(root=root):
        self.env['CLAUDE_PROJECT_DIR'] = root
        self.decision(path)

  def test_no_parser_is_explicit_error(self):
    (self.writable_bin() / self.parser).unlink()
    p = self.run_hook(self.event('dist/x'))
    self.assertEqual(p.returncode, 1)
    self.assertEqual(p.stdout, '')
    self.assertIn('jq', p.stderr)

  def test_utf8_clean_env_without_pythonioencoding(self):
    self.env.pop('PYTHONIOENCODING', None)
    self.env.pop('PYTHONUTF8', None)
    self.rules.write_text('deny dist/* 中文原因\n', encoding='utf-8')
    raw = json.dumps(self.event('dist/文件.txt'), ensure_ascii=False)
    p = self.run_hook(raw=raw)
    self.assertEqual(p.returncode, 0, p.stderr)
    data = json.loads(p.stdout)['hookSpecificOutput']
    self.assertEqual(data['permissionDecision'], 'deny')
    self.assertEqual(data['permissionDecisionReason'], '中文原因')

  def test_msys_drive_prefix_matches_windows_drive_path(self):
    if os.name != 'nt':
      return
    resolved_root = self.root.resolve()
    msys_root = support.shell_path(resolved_root)
    self.env['CLAUDE_PROJECT_DIR'] = msys_root
    self.decision(str(resolved_root / 'dist' / 'a.js'))
    self.env['CLAUDE_PROJECT_DIR'] = str(resolved_root)
    self.decision('../dist/a.js', cwd=msys_root + '/src')

  def test_utf8_bom_rules_file_line1_enforced(self):
    self.rules.write_bytes(b'\xef\xbb\xbfdeny .env secret file\r\n')
    self.assertEqual(self.decision('.env')['permissionDecisionReason'], 'secret file')

  def test_utf8_bom_stdin_json_accepted(self):
    raw = '\ufeff' + json.dumps(self.event('dist/x'))
    p = self.run_hook(raw=raw)
    self.assertEqual(p.returncode, 0, p.stderr)
    self.assertEqual(json.loads(p.stdout)['hookSpecificOutput']['permissionDecision'], 'deny')

  def test_python_fallback_when_python3_absent(self):
    if self.parser != 'python3':
      return
    (self.writable_bin() / 'python3').unlink()
    support.write_wrapper(self.bin / 'python', self.parser_target)
    self.assertEqual(self.decision('dist/x')['permissionDecision'], 'deny')

  def test_template_rules_protect_monorepo_subpackages_and_pnpm_lock(self):
    self.env['PROTECTED_PATHS_FILE'] = str(REPO / 'templates/generic/.claude/protected-paths.txt')
    cases = [
      ('packages/system/dist/index.js', 'deny'),
      ('packages/system/node_modules/d3-zoom/index.js', 'deny'),
      ('packages/react/.env', 'deny'),
      ('packages/react/.env.local', 'deny'),
      ('pnpm-lock.yaml', 'ask'),
      ('packages/app/pnpm-lock.yaml', 'ask'),
      ('packages/system/src/distributed/index.ts', None),
      ('packages/react/src/env.ts', None),
    ]
    results = self.run_hook_batch([(self.event(rel), None, None, None) for rel, _ in cases])
    for (relative, expected), p in zip(cases, results):
      with self.subTest(path=relative):
        self.assertEqual((p.returncode, p.stderr), (0, ''))
        if expected is None:
          self.assertEqual(p.stdout, '')
        else:
          data = json.loads(p.stdout)['hookSpecificOutput']
          self.assertEqual(data['permissionDecision'], expected)

  def test_windows_ntfs_case_insensitive_root_and_rules(self):
    if os.name != 'nt':
      return
    self.env['PROTECTED_PATHS_FILE'] = str(REPO / 'templates/generic/.claude/protected-paths.txt')
    resolved_root = self.root.resolve()
    self.env['CLAUDE_PROJECT_DIR'] = str(resolved_root)
    self.assertEqual(self.decision(str(resolved_root).lower() + r'\.env')['permissionDecision'], 'deny')
    self.assertEqual(self.decision('.ENV')['permissionDecision'], 'deny')
    self.assertEqual(self.decision('.GIT/config')['permissionDecision'], 'deny')
    self.assertEqual(self.decision('packages/system/DIST/index.js')['permissionDecision'], 'deny')

  def test_windows_verbatim_prefix_and_python_nested_git_rules(self):
    self.env['PROTECTED_PATHS_FILE'] = str(REPO / 'templates/generic/.claude/protected-paths.txt')
    cases = [
      ('.venv/Lib/site-packages/pkg.py', 'deny'),
      ('services/api/.venv/bin/python', 'deny'),
      ('__pycache__/app.cpython-313.pyc', 'deny'),
      ('src/__pycache__/mod.cpython-313.pyc', 'deny'),
      ('sub/.git', 'deny'),
      ('sub/.git/config', 'deny'),
      ('src/venv_helper.py', None),
      ('src/git_utils.py', None),
    ]
    results = self.run_hook_batch([(self.event(rel), None, None, None) for rel, _ in cases])
    for (relative, expected), p in zip(cases, results):
      with self.subTest(path=relative):
        self.assertEqual((p.returncode, p.stderr), (0, ''))
        if expected is None:
          self.assertEqual(p.stdout, '')
        else:
          self.assertEqual(json.loads(p.stdout)['hookSpecificOutput']['permissionDecision'], expected)
    if os.name == 'nt':
      resolved_root = self.root.resolve()
      self.env['CLAUDE_PROJECT_DIR'] = str(resolved_root)
      self.assertEqual(self.decision('\\\\?\\' + str(resolved_root / '.env'))['permissionDecision'], 'deny')
      self.assertEqual(self.decision('\\\\?\\' + str(resolved_root / '.git' / 'config'))['permissionDecision'], 'deny')
      self.assertEqual(self.decision('\\\\.\\' + str(resolved_root / '.env'))['permissionDecision'], 'deny')
      self.env['CLAUDE_PROJECT_DIR'] = '\\\\?\\' + str(resolved_root)
      self.assertEqual(self.decision(str(resolved_root / '.env'))['permissionDecision'], 'deny')
      p_outside = self.run_hook(self.event(r'\\?\UNC\server\share\.env'))
      self.assertEqual((p_outside.returncode, p_outside.stdout, p_outside.stderr), (0, '', ''))

  def test_monorepo_subpackage_ancestor_discovery_without_claude_project_dir(self):
    (self.root / '.claude').mkdir(exist_ok=True)
    shipped = (REPO / 'templates/generic/.claude/protected-paths.txt').read_bytes()
    (self.root / '.claude/protected-paths.txt').write_bytes(shipped)
    sub = self.root / 'packages' / 'app'
    sub.mkdir(parents=True)
    env_sub = dict(self.env)
    env_sub.pop('CLAUDE_PROJECT_DIR', None)
    env_sub.pop('PROTECTED_PATHS_FILE', None)
    cases = [
      ('../../.env', 'deny'),
      ('../../.mcp.json', 'deny'),
      ('../../.claude/settings.json', 'deny'),
      ('../../.vscode/mcp.json', 'deny'),
      ('../../.kiro/hooks/guard.json', 'deny'),
      ('dist/bundle.js', 'deny'),
      ('../../pnpm-lock.yaml', 'ask'),
      ('../../bun.lockb', 'ask'),
      ('src/index.ts', None),
    ]
    results = self.run_hook_batch([(self.event(rel), None, env_sub, sub) for rel, _ in cases])
    for (rel, expected), p in zip(cases, results):
      with self.subTest(path=rel):
        self.assertEqual((p.returncode, p.stderr), (0, ''))
        if expected is None:
          self.assertEqual(p.stdout, '')
        else:
          self.assertEqual(json.loads(p.stdout)['hookSpecificOutput']['permissionDecision'], expected)

  def test_multiedit_edits_array_priority_and_validation(self):
    self.env['PROTECTED_PATHS_FILE'] = str(REPO / 'templates/generic/.claude/protected-paths.txt')
    events = [
      {'tool_input': {'edits': [
        {'file_path': 'src/clean.ts'},
        {'file_path': 'pnpm-lock.yaml'},
        {'file_path': '.claude/hooks/protect-paths.sh'},
      ]}},
      {'tool_input': {'edits': [
        {'file_path': 'src/clean.ts'},
        {'file_path': 'Cargo.lock'},
      ]}},
      {'tool_input': {'edits': [{'file_path': 'src/a.ts'}, {'file_path': 'src/b.ts'}]}},
      {'tool_input': {'edits': 'not-a-list'}},
      {'tool_input': {'edits': [123]}},
      {'tool_input': {'edits': [{'file_path': 'a\nb'}]}},
    ]
    p_deny, p_ask, p_ok, *bad_results = self.run_hook_batch([(ev, None, None, None) for ev in events])
    self.assertEqual((p_deny.returncode, p_deny.stderr), (0, ''))
    self.assertEqual(json.loads(p_deny.stdout)['hookSpecificOutput']['permissionDecision'], 'deny')
    self.assertEqual(json.loads(p_ask.stdout)['hookSpecificOutput']['permissionDecision'], 'ask')
    self.assertEqual((p_ok.returncode, p_ok.stdout, p_ok.stderr), (0, '', ''))
    for bad, pb in zip(events[3:], bad_results):
      with self.subTest(bad=bad):
        self.assertEqual(pb.returncode, 1)
        self.assertEqual(pb.stdout, '')

  def test_windows_store_python3_stub_falls_back_to_python_and_fails_without_python(self):
    if self.parser != 'python3':
      return
    stub = self.writable_bin() / 'python3'
    for code in (49, 9009):
      with self.subTest(stub_exit=code):
        stub.write_text(f'#!/bin/bash\nexit {code}\n', encoding='utf-8', newline='\n')
        stub.chmod(0o755)
        support.write_wrapper(self.bin / 'python', self.parser_target)
        self.assertEqual(self.decision('dist/x')['permissionDecision'], 'deny')
        p_ok = self.run_hook(self.event('src/x'))
        self.assertEqual((p_ok.returncode, p_ok.stdout, p_ok.stderr), (0, '', ''))
        (self.bin / 'python').unlink()
        p_fail = self.run_hook(self.event('dist/x'))
        self.assertEqual(p_fail.returncode, 1)
        self.assertEqual(p_fail.stdout, '')


if __name__ == '__main__':
  unittest.main(verbosity=2)
