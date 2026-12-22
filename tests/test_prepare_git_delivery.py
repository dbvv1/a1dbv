from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/prepare_git_delivery.py'
spec = importlib.util.spec_from_file_location('prepare_git_delivery', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class DeliveryManifestTests(unittest.TestCase):
  """Synthetic local Git fixtures, not reconstructed API error logs."""

  @classmethod
  def setUpClass(cls):
    super().setUpClass()
    cls._template_tmp = tempfile.TemporaryDirectory()
    cls.addClassCleanup(cls._template_tmp.cleanup)
    cls._base_template = Path(cls._template_tmp.name)
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
    def run_git(*args):
      return subprocess.check_output(
        ['git', '-C', str(cls._base_template), '-c', 'user.name=Fixture', '-c',
         'user.email=fixture@users.noreply.github.com', *args],
        stderr=subprocess.PIPE, env=env)
    run_git('init', '-q', '--initial-branch=main')
    (cls._base_template / 'tasks.md').write_text(''.join(f'line {i}\n' for i in range(40)), encoding='utf-8')
    (cls._base_template / 'old.txt').write_text('original\n', encoding='utf-8')
    run_git('add', '-A')
    run_git('commit', '-qm', 'base')
    cls._base_sha = run_git('rev-parse', 'HEAD').decode().strip()

  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    self.root = Path(self.tmp.name)
    shutil.copytree(self._base_template, self.root, dirs_exist_ok=True)
    self.base = self._base_sha

  def git(self, *args, input=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
    return subprocess.check_output(
      ['git', '-C', str(self.root), '-c', 'user.name=Fixture', '-c',
       'user.email=fixture@users.noreply.github.com', *args],
      input=input, stderr=subprocess.PIPE, env=env)

  def write(self, path, data):
    target = self.root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(data, encoding='utf-8')

  def commit(self, message):
    self.git('add', '-A')
    self.git('commit', '-qm', message)
    return self.git('rev-parse', 'HEAD').decode().strip()

  def hash_blob(self, data):
    return self.git('hash-object', '-w', '--stdin', input=data).decode('ascii').strip()

  def mktree_z(self, entries):
    payload = b''.join(
      f'{mode} {kind} {sha}\t'.encode('ascii') + name + b'\0'
      for mode, kind, sha, name in entries
    )
    return self.git('mktree', '-z', input=payload).decode('ascii').strip()

  def prepare(self, head='HEAD', known=()):
    return module.prepare(self.root, self.base, head, known, full=True)

  def cli(self, *args):
    return subprocess.run([sys.executable, str(SCRIPT), '--repo', str(self.root),
                           *args], capture_output=True, text=True)

  def _run_parallel(self, func, items, max_workers=4):
    with ThreadPoolExecutor(max_workers=min(max_workers, len(items) or 1)) as pool:
      return list(pool.map(func, items))

  def cli_bytes(self, output_encoding, *args):
    """Run the production CLI and keep stdout as bytes under the real output encoding."""
    env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
               PYTHONIOENCODING=output_encoding, LC_ALL='C')
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, env=env)

  def fixture_entries(self, rev, paths):
    # These fixtures contain only explicitly known regular 100644 files.
    # Read each object directly instead of duplicating production ls-tree parsing.
    result = {}
    for path in paths:
      sha = self.git('rev-parse', f'{rev}:{path}').decode('ascii').strip()
      kind = self.git('cat-file', '-t', sha).decode('ascii').strip()
      self.assertEqual('blob', kind)
      result[path] = {'path': path, 'mode': '100644', 'type': kind, 'sha': sha,
                      'size': int(self.git('cat-file', '-s', sha))}
    return result

  def test_noop_has_complete_tree_and_no_changes(self):
    result = self.prepare()
    self.assertEqual([], result['changes'])
    self.assertEqual([], result['changed_blobs'])
    self.assertEqual(self.git('rev-parse', 'HEAD^{tree}').decode().strip(), result['head']['tree'])
    self.assertEqual({'old.txt', 'tasks.md'}, {e['path'] for e in result['entries']})
    self.assertTrue(result['base_is_ancestor'])
    self.assertFalse(result['remote_presence_checked'])

  def test_changes_include_delete_binary_modes_and_unusual_paths(self):
    # Construct Git objects directly so 100755, 120000 and control-char paths
    # run identically on NTFS/Windows without relying on POSIX worktree quirks.
    tasks_sha = self.git('rev-parse', f'{self.base}:tasks.md').decode('ascii').strip()
    binary_sha = self.hash_blob(b'\x00\xff\x01\r\n')
    unusual_sha = self.hash_blob(b'retained exactly\n')
    run_sha = self.hash_blob(b'#!/bin/sh\nexit 0\n')
    link_sha = self.hash_blob(b'../not-read.txt')
    name = '目录/tab\tand\nline.txt'
    sub_tree = self.mktree_z([('100644', 'blob', unusual_sha, 'tab\tand\nline.txt'.encode('utf-8'))])
    tree = self.mktree_z([
      ('100644', 'blob', tasks_sha, b'tasks.md'),
      ('100644', 'blob', binary_sha, b'binary.dat'),
      ('100755', 'blob', run_sha, b'run.sh'),
      ('120000', 'blob', link_sha, b'link'),
      ('040000', 'tree', sub_tree, '目录'.encode('utf-8')),
    ])
    head = self.git('commit-tree', tree, '-p', self.base, '-m', 'modes and names').decode('ascii').strip()
    result = self.prepare(head)
    by_path = {e['path']: e for e in result['entries']}
    self.assertEqual('100755', by_path['run.sh']['mode'])
    self.assertEqual('120000', by_path['link']['mode'])
    self.assertEqual(len('../not-read.txt'), by_path['link']['size'])
    self.assertEqual(5, by_path['binary.dat']['size'])
    self.assertIn(name, by_path)
    self.assertEqual('tree', by_path['目录']['type'])
    deleted = next(c for c in result['changes'] if c['path'] == 'old.txt')
    self.assertIsNone(deleted['after'])
    self.assertEqual(result, json.loads(json.dumps(result, ensure_ascii=False)))
    # Independent native tree enumeration, not this helper's parser.
    native = self.git('ls-tree', '-rz', '--full-tree', head).split(b'\0')
    expected = {}
    for line in filter(None, native):
      header, path = line.split(b'\t', 1)
      mode, kind, sha = header.decode().split()
      expected[path.decode()] = (mode, kind, sha)
    self.assertEqual(expected, {p: (e['mode'], e['type'], e['sha'])
                              for p, e in by_path.items() if e['type'] != 'tree'})

  def test_same_blob_reused_by_identity_not_name(self):
    self.write('renamed.txt', 'original\n')
    self.git('rm', '-q', 'old.txt')
    self.commit('same bytes new path')
    result = self.prepare()
    blob = result['changed_blobs'][0]
    self.assertEqual(['renamed.txt'], blob['paths'])
    self.assertEqual([result['base']['tree']], blob['same_object_in_trees'])

  def test_merge_new_content_is_not_old_prepared_blob(self):
    self.git('checkout', '-qb', 'candidate')
    self.write('tasks.md', 'candidate\n' + ''.join(f'line {i}\n' for i in range(1, 40)))
    self.write('new.md', 'prepared body\n')
    prepared = self.commit('prepared candidate')
    old_blob = self.git('rev-parse', prepared + ':tasks.md').decode().strip()
    self.git('checkout', '-q', 'main')
    self.write('tasks.md', ''.join(f'line {i}\n' for i in range(39)) + 'main advance\n')
    current_main = self.commit('other author advance')
    self.git('checkout', '-q', 'candidate')
    self.git('merge', '-qm', 'merge current main', 'main')
    result = module.prepare(self.root, current_main, 'HEAD', [prepared])
    blobs = {p: b for b in result['changed_blobs'] for p in b['paths']}
    self.assertNotEqual(old_blob, blobs['tasks.md']['sha'])
    self.assertEqual([], blobs['tasks.md']['same_object_in_trees'])
    self.assertEqual([self.git('rev-parse', prepared + '^{tree}').decode().strip()],
                     blobs['new.md']['same_object_in_trees'])
    self.assertTrue(result['base_is_ancestor'])

  def test_mode_only_change_preserves_blob_identity(self):
    self.git('update-index', '--chmod=+x', 'old.txt')
    self.git('commit', '-qm', 'executable')
    result = self.prepare()
    self.assertEqual('100755', result['changes'][0]['after']['mode'])
    self.assertEqual([result['base']['tree']], result['changed_blobs'][0]['same_object_in_trees'])

  def test_reads_commits_not_dirty_worktree_and_does_not_mutate_index(self):
    expected = self.prepare()
    self.write('tasks.md', 'unstaged must not be read\n')
    self.write('untracked.md', 'not in commit\n')
    watched = ['.git/HEAD', '.git/index', '.git/refs/heads/main']
    before = {p: (self.root / p).read_bytes() for p in watched}
    self.assertEqual(expected, self.prepare())
    self.assertEqual(before, {p: (self.root / p).read_bytes() for p in watched})
    self.assertEqual('unstaged must not be read\n', (self.root / 'tasks.md').read_text())

  def test_gitlink_and_empty_tree_remain_in_complete_inventory(self):
    empty = self.git('mktree', input=b'').decode().strip()
    lines = self.git('ls-tree', 'HEAD')
    lines += f'040000 tree {empty}\tempty\n160000 commit {"a" * 40}\tsubmodule\n'.encode()
    tree = self.git('mktree', input=lines).decode().strip()
    head = self.git('commit-tree', tree, '-p', self.base, '-m', 'special trees').decode().strip()
    result = self.prepare(head)
    by_path = {e['path']: e for e in result['entries']}
    self.assertEqual('040000', by_path['empty']['mode'])
    self.assertEqual('commit', by_path['submodule']['type'])
    self.assertIsNone(by_path['submodule']['size'])
    self.assertEqual(tree, result['head']['tree'])

  def test_non_ancestor_is_reported_not_assumed_fast_forward(self):
    self.write('new.md', 'new\n')
    newer = self.commit('advance')
    result = module.prepare(self.root, newer, self.base)
    self.assertFalse(result['base_is_ancestor'])

  def test_cli_ascii_manifest_parses_under_non_utf8_output_encoding(self):
    expected = self.fixture_entries('HEAD', ('old.txt', 'tasks.md'))
    encodings = ('utf-8', 'gbk', 'ascii')
    results = self._run_parallel(
      lambda enc: self.cli_bytes(enc, '--repo', str(self.root),
                                 '--base', self.base, '--head', self.base, '--full'),
      encodings,
      max_workers=3,
    )
    for encoding, result in zip(encodings, results):
      with self.subTest(encoding=encoding):
        self.assertEqual(0, result.returncode,
                         result.stderr.decode('utf-8', 'backslashreplace'))
        self.assertNotIn(b'Traceback', result.stderr)
        manifest = json.loads(result.stdout.decode('utf-8'))
        self.assertEqual([expected[path] for path in sorted(expected)], manifest['entries'])
        self.assertEqual([], manifest['changes'])

  def test_cli_unicode_paths_parse_under_non_utf8_output_encoding(self):
    name = '测试-🧪.txt'
    self.write(name, 'unicode path\n')
    self.write('plain-ascii.txt', 'ascii\n')
    head = self.commit('unicode path')
    old = self.fixture_entries(self.base, ('old.txt', 'tasks.md'))
    new = self.fixture_entries(head, ('old.txt', 'tasks.md', name, 'plain-ascii.txt'))
    expected_changes = sorted(path for path in old.keys() | new.keys()
                              if old.get(path) != new.get(path))
    expected_tree = self.git('rev-parse', head + '^{tree}').decode('ascii').strip()
    encodings = ('utf-8', 'gbk', 'ascii')
    results = self._run_parallel(
      lambda enc: self.cli_bytes(enc, '--repo', str(self.root),
                                 '--base', self.base, '--head', head, '--full'),
      encodings,
      max_workers=3,
    )
    for encoding, result in zip(encodings, results):
      with self.subTest(encoding=encoding):
        self.assertEqual(0, result.returncode,
                         result.stderr.decode('utf-8', 'backslashreplace'))
        self.assertNotIn(b'Traceback', result.stderr)
        # Contract: the CLI emits ASCII-only JSON (ensure_ascii), decoded here as UTF-8.
        manifest = json.loads(result.stdout.decode('utf-8'))
        by_path = {entry['path']: entry for entry in manifest['entries']}
        self.assertEqual(len(new), len(manifest['entries']))
        self.assertEqual(len(by_path), len(manifest['entries']))
        self.assertEqual(new, by_path)
        self.assertEqual(head, manifest['head']['commit'])
        self.assertEqual(expected_tree, manifest['head']['tree'])
        self.assertEqual(expected_changes, [change['path'] for change in manifest['changes']])
        self.assertIn(name, by_path)
        self.assertEqual(new[name]['mode'], '100644')
        self.assertEqual(new[name]['sha'], next(
          blob['sha'] for blob in manifest['changed_blobs'] if name in blob['paths']))
        self.assertFalse(manifest['remote_presence_checked'])

  def test_cli_stdout_is_ascii_for_unicode_paths(self):
    self.write('测试-🧪.txt', 'unicode path\n')
    head = self.commit('ASCII output contract')
    encodings = ('utf-8', 'gbk', 'ascii')
    results = self._run_parallel(
      lambda enc: self.cli_bytes(enc, '--repo', str(self.root),
                                 '--base', self.base, '--head', head, '--full'),
      encodings,
      max_workers=3,
    )
    for encoding, result in zip(encodings, results):
      with self.subTest(encoding=encoding):
        self.assertEqual(0, result.returncode)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(json.loads(result.stdout.decode('ascii'))['entries'])

  def test_unicode_error_diagnostic_is_not_masked_by_output_encoding(self):
    missing = self.root / '不存在目录'
    encodings = ('utf-8', 'gbk', 'ascii')
    results = self._run_parallel(
      lambda enc: self.cli_bytes(enc, '--repo', str(missing), '--base', 'HEAD'),
      encodings,
      max_workers=3,
    )
    for encoding, result in zip(encodings, results):
      with self.subTest(encoding=encoding):
        self.assertEqual(2, result.returncode)
        self.assertEqual(b'', result.stdout)
        self.assertIn(b'error:', result.stderr)
        self.assertIn(b'git rev-parse failed:', result.stderr)
        self.assertIn(b'cannot change to', result.stderr)
        self.assertIn(b'No such file or directory', result.stderr)
        self.assertNotIn(b'UnicodeEncodeError', result.stderr)
        self.assertNotIn(b'Traceback', result.stderr)

  def test_invalid_or_missing_reference_has_no_partial_json(self):
    cases = ([], ['--base', 'missing'], ['--base', self.base, '--known-ref', '-bad'],
             ['--base', self.base, '--head', 'HEAD:tasks.md'])
    results = self._run_parallel(lambda args: self.cli(*args), cases, max_workers=4)
    for args, result in zip(cases, results):
      with self.subTest(args=args):
        self.assertEqual(2, result.returncode)
        self.assertEqual('', result.stdout)
        self.assertTrue(result.stderr)

  def test_non_utf8_path_fails_explicitly_without_partial_output(self):
    tasks_sha = self.git('rev-parse', f'{self.base}:tasks.md').decode('ascii').strip()
    old_sha = self.git('rev-parse', f'{self.base}:old.txt').decode('ascii').strip()
    bad_sha = self.hash_blob(b'fixture')
    tree = self.mktree_z([
      ('100644', 'blob', tasks_sha, b'tasks.md'),
      ('100644', 'blob', old_sha, b'old.txt'),
      ('100644', 'blob', bad_sha, b'bad-\xff'),
    ])
    head = self.git('commit-tree', tree, '-p', self.base, '-m', 'non utf8').decode('ascii').strip()
    result = self.cli('--base', self.base, '--head', head)
    self.assertEqual(2, result.returncode)
    self.assertEqual('', result.stdout)
    self.assertIn('non-UTF-8', result.stderr)

  def test_unavailable_git_and_missing_repository_fail(self):
    with mock.patch.object(module.subprocess, 'run', side_effect=FileNotFoundError('git')):
      with self.assertRaises(module.InvalidInput):
        self.prepare()
    with self.assertRaises(module.InvalidInput):
      module.prepare(self.root / 'absent', 'HEAD', 'HEAD')

  def test_cli_json_and_duplicate_known_refs_are_deterministic(self):
    cli_cases = (
      ('--base', self.base, '--known-ref', self.base, '--known-ref', self.base),
      ('--base', self.base, '--full'),
    )
    result, full = self._run_parallel(lambda args: self.cli(*args), cli_cases, max_workers=2)
    self.assertEqual(0, result.returncode, result.stderr)
    manifest = json.loads(result.stdout)
    self.assertNotIn('entries', manifest)
    self.assertEqual(2, manifest['target_entry_count'])
    self.assertEqual(module.prepare(self.root, self.base, 'HEAD'), manifest)
    self.assertEqual(0, full.returncode, full.stderr)
    self.assertEqual(self.prepare(), json.loads(full.stdout))

  def test_subdirectory_repo_matches_root_and_rejects_symlink_or_junction_ancestors(self):
    self.write('packages/core/mod.py', 'x = 1\n')
    head = self.commit('subpkg')
    sub_real = self.root / 'packages/core'
    sub_res = self.cli_bytes('utf-8', '--repo', str(sub_real), '--base', self.base, '--head', head)
    self.assertEqual(0, sub_res.returncode, sub_res.stderr.decode('utf-8', 'replace'))
    self.assertEqual(module.prepare(self.root, self.base, head), json.loads(sub_res.stdout.decode('utf-8')))

    with tempfile.TemporaryDirectory() as link_parent:
      link_repo = Path(link_parent) / 'linked-repo'
      created_junction = False
      try:
        if os.name == 'nt':
          import _winapi
          _winapi.CreateJunction(str(self.root), str(link_repo))
          created_junction = True
        else:
          os.symlink(str(self.root), str(link_repo), target_is_directory=True)
      except OSError as exc:
        self.skipTest(f'directory link creation unavailable: {exc}')
      try:
        bad_targets = (link_repo, link_repo / 'packages/core')
        bad_results = self._run_parallel(
          lambda t: self.cli_bytes('utf-8', '--repo', str(t), '--base', self.base, '--head', head),
          bad_targets,
          max_workers=2,
        )
        for bad_target, bad in zip(bad_targets, bad_results):
          with self.subTest(target=bad_target.name):
            self.assertEqual(2, bad.returncode)
            self.assertEqual(b'', bad.stdout)
            self.assertIn(b'symlink or NTFS junction', bad.stderr)
      finally:
        if created_junction:
          os.rmdir(link_repo)
        elif link_repo.is_symlink():
          link_repo.unlink()

  def test_posix_os_symlink_ancestors_exempted_while_user_leaf_link_blocked(self):
    class _PosixNameOsProxy:
      name = 'posix'
      def __getattr__(self, attr):
        return getattr(os, attr)

    os_anc = Path(os.path.abspath(str(self.root.parent)))
    patched = set(module.POSIX_OS_SYMLINK_ANCESTORS) | {os_anc, os_anc.resolve()}
    with mock.patch.object(module, 'os', _PosixNameOsProxy()), mock.patch.object(module, 'POSIX_OS_SYMLINK_ANCESTORS', patched):
      with mock.patch.object(module, '_is_link_or_junction', side_effect=lambda p: Path(p) == os_anc):
        self.assertFalse(module._has_link_ancestor(self.root))
      with mock.patch.object(module, '_is_link_or_junction', side_effect=lambda p: Path(p) in {os_anc, self.root}):
        self.assertTrue(module._has_link_ancestor(self.root))


if __name__ == '__main__':
  unittest.main()
