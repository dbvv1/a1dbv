"""Offline tests: all configuration roots are synthetic temporary fixtures."""
from concurrent.futures import ThreadPoolExecutor
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import runpy
from types import SimpleNamespace
import tempfile
import unittest

try:
  import hook_test_support as support
except ImportError:  # imported as tests.test_config_export
  from tests import hook_test_support as support

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/export-ai-config.sh"
BASH = support.resolve_bash()
SECRET = "sk-SYNTHETIC_TEST_SENTINEL_12345678901234567890"


class ConfigExportTests(unittest.TestCase):
  def setUp(self):
    self.temp = tempfile.TemporaryDirectory(prefix="export-fixture-")
    self.addCleanup(self.temp.cleanup)
    self.root = Path(self.temp.name).resolve()
    self.source = self.root / "synthetic-claude"
    self.source.mkdir()
    self.stage = self.root / "stage"
    self.output = self.root / "public-snapshot"

  def put(self, name, text):
    path = self.source / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
      path.write_bytes(text)
    else:
      path.write_text(text, encoding="utf-8")
    return path

  def run_export(self, *args, env=None):
    result = subprocess.run([BASH, str(SCRIPT), *map(str, args)],
                            text=True, encoding="utf-8", errors="replace",
                            capture_output=True, env=env)
    self.assertNotIn(SECRET, result.stdout + result.stderr)
    return result

  def run_export_batch(self, specs):
    if not specs:
      return []
    workers = min(8, len(specs))
    def _one(spec):
      args, env = spec
      return subprocess.run([BASH, str(SCRIPT), *map(str, args)],
                            text=True, encoding="utf-8", errors="replace",
                            capture_output=True, env=env)
    with ThreadPoolExecutor(max_workers=workers) as pool:
      results = list(pool.map(_one, specs))
    for result in results:
      self.assertNotIn(SECRET, result.stdout + result.stderr)
    return results

  def stage_files(self, *names, output=None):
    args = ["stage", "--source", "claude=" + str(self.source), "--output", output or self.stage]
    for name in names:
      args += ["--include", "claude/" + name]
    return self.run_export(*args)

  def promote(self, reviewed=None):
    manifest = (self.stage / "export-manifest.json").read_bytes()
    return self.run_export("promote", "--stage", self.stage, "--output", self.output,
                           "--reviewed", reviewed or hashlib.sha256(manifest).hexdigest())

  def test_explicit_stage_then_promote_exact_snapshot(self):
    self.put("CLAUDE.md", "Public instructions\n")
    self.put("skills/example/README.md", "Public readme\n")
    self.put("skills/example/scripts/run.py", "print('ok')\n")
    self.put("skills/example/ignored.md", SECRET)
    result = self.stage_files("CLAUDE.md", "skills/example/README.md", "skills/example/scripts/run.py")
    self.assertEqual(result.returncode, 0, result.stderr)
    self.assertFalse(self.output.exists())
    manifest = json.loads((self.stage / "export-manifest.json").read_text())
    self.assertEqual(len(manifest["files"]), 3)
    self.assertNotIn(str(self.source), json.dumps(manifest))
    result = self.promote()
    self.assertEqual(result.returncode, 0, result.stderr)
    self.assertEqual((self.output / "claude/CLAUDE.md").read_text(), "Public instructions\n")
    self.assertFalse((self.output / "claude/skills/example/ignored.md").exists())

  def test_status_encoding_preserves_stage_promote_outcomes_and_receipt(self):
    content = "Public instructions: 中文\n"
    self.put("CLAUDE.md", content)
    encodings = ("ascii", "gbk", "utf-8")
    def _check_encoding(encoding):
      stage = self.root / ("stage-" + encoding)
      output = self.root / ("output-" + encoding)
      env = dict(os.environ, PYTHONIOENCODING=encoding)
      def run(*args):
        return subprocess.run([BASH, str(SCRIPT), *map(str, args)],
                              env=env, capture_output=True, text=True, encoding=encoding)
      r_stage = run("stage", "--source", "claude=" + str(self.source),
                    "--include", "claude/CLAUDE.md", "--output", stage)
      reviewed = hashlib.sha256((stage / "export-manifest.json").read_bytes()).hexdigest() if r_stage.returncode == 0 else ""
      r_prom = run("promote", "--stage", stage, "--output", output, "--reviewed", reviewed) if r_stage.returncode == 0 else None
      r_rej = run("promote", "--stage", stage, "--output", output, "--reviewed", reviewed) if (r_prom and r_prom.returncode == 0) else None
      return encoding, stage, output, reviewed, r_stage, r_prom, r_rej
    with ThreadPoolExecutor(max_workers=len(encodings)) as pool:
      outcomes = list(pool.map(_check_encoding, encodings))
    for encoding, stage, output, reviewed, result, r_prom, rejected in outcomes:
      with self.subTest(encoding=encoding):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertIn(reviewed, result.stdout)
        if encoding == "ascii":
          self.assertTrue(result.stdout.isascii())
        else:
          self.assertIn("暂存完成", result.stdout)
        self.assertEqual(r_prom.returncode, 0, r_prom.stderr)
        self.assertEqual(r_prom.stderr, "")
        self.assertEqual((output / "claude/CLAUDE.md").read_text(encoding="utf-8"), content)
        self.assertEqual((output / "export-manifest.json").read_bytes(),
                         (stage / "export-manifest.json").read_bytes())
        self.assertEqual(rejected.returncode, 1)
        self.assertEqual((output / "claude/CLAUDE.md").read_text(encoding="utf-8"), content)

  def test_ascii_promote_success_is_not_reported_as_failure(self):
    self.put("CLAUDE.md", "Public instructions\n")
    self.assertEqual(self.stage_files("CLAUDE.md").returncode, 0)
    reviewed = hashlib.sha256((self.stage / "export-manifest.json").read_bytes()).hexdigest()
    result = self.run_export("promote", "--stage", self.stage, "--output", self.output,
                             "--reviewed", reviewed,
                             env=dict(os.environ, PYTHONIOENCODING="ascii"))
    self.assertEqual(result.returncode, 0, result.stderr)
    self.assertEqual(result.stderr, "")
    self.assertEqual((self.output / "claude/CLAUDE.md").read_text(), "Public instructions\n")

  def test_status_supports_redirected_text_stream_without_buffer(self):
    self.put("CLAUDE.md", "Public instructions\n")
    functions = runpy.run_path(str(SCRIPT.with_name("export_ai_config.py")))
    output = io.StringIO()
    args = SimpleNamespace(output=self.stage, source=["claude=" + str(self.source)],
                           include=["claude/CLAUDE.md"])
    with contextlib.redirect_stdout(output):
      functions["stage"](args)
    self.assertIn("暂存完成", output.getvalue())
    self.assertIn(hashlib.sha256((self.stage / "export-manifest.json").read_bytes()).hexdigest(),
                  output.getvalue())

  def test_ascii_status_keeps_scan_failure_redacted_and_without_output(self):
    self.put("CLAUDE.md", SECRET)
    result = self.run_export("stage", "--source", "claude=" + str(self.source),
                             "--include", "claude/CLAUDE.md", "--output", self.stage,
                             env=dict(os.environ, PYTHONIOENCODING="ascii"))
    self.assertEqual(result.returncode, 1)
    self.assertFalse(self.stage.exists())
    self.assertNotIn(str(self.source), result.stdout + result.stderr)
    self.assertNotIn("Traceback", result.stderr)

  def test_secrets_in_every_supported_text_location_fail_before_write(self):
    names = ("CLAUDE.md", "skills/nested/README.md", "skills/nested/SKILL.md", "hooks/run.sh")
    specs = []
    for index, name in enumerate(names):
      self.put(name, "prefix\n" + SECRET + "\n")
      specs.append((("stage", "--source", "claude=" + str(self.source),
                     "--output", self.root / f"stage-sec-{index}",
                     "--include", "claude/" + name), None))
    for name, result in zip(names, self.run_export_batch(specs)):
      with self.subTest(name=name):
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.stage.exists())
        self.assertFalse(self.output.exists())
        self.assertNotIn(str(self.source), result.stdout + result.stderr)

  def test_late_scan_failure_leaves_no_partial_snapshot_or_temporary_files(self):
    self.put("CLAUDE.md", "public first file")
    self.put("skills/nested/README.md", SECRET)
    before = set(self.root.iterdir())
    result = self.stage_files("CLAUDE.md", "skills/nested/README.md")
    self.assertNotEqual(result.returncode, 0)
    self.assertEqual(set(self.root.iterdir()), before)

  def test_sensitive_filename_and_local_path_are_not_logged(self):
    name = "skills/" + SECRET + ".md"
    self.put(name, "public")
    self.assertNotEqual(self.stage_files(name).returncode, 0)
    local_path = "/home/synthetic-person/private-project"
    self.put("CLAUDE.md", local_path)
    result = self.stage_files("CLAUDE.md")
    self.assertNotEqual(result.returncode, 0)
    self.assertNotIn(local_path, result.stdout + result.stderr)
    self.assertFalse(self.stage.exists())

  def test_windows_and_wsl_local_paths_blocked_without_leak(self):
    samples = [
      r"C:\Users\example\work\app",
      r"c:\users\example\work\app",
      r'{"cwd": "C:\\Users\\example\\work"}',
      r"\\wsl.localhost\Ubuntu\home\example\repo",
      r"\\wsl$\Ubuntu\home\example\repo",
    ]
    specs = []
    stages = []
    for index, sample in enumerate(samples):
      src = self.root / f"src-win-{index}"
      src.mkdir()
      (src / "CLAUDE.md").write_text(f"Path: {sample}\n", encoding="utf-8")
      stage = self.root / f"stage-win-{index}"
      stages.append(stage)
      specs.append((("stage", "--source", "claude=" + str(src), "--output", stage,
                     "--include", "claude/CLAUDE.md"), None))
    # Lowercase /users/ REST API path must not false-positive.
    self.put("CLAUDE.md", "Docs: https://api.example.com/users/42\n")
    ok_stage = self.root / "stage-api-ok"
    specs.append((("stage", "--source", "claude=" + str(self.source), "--output", ok_stage,
                   "--include", "claude/CLAUDE.md"), None))
    results = self.run_export_batch(specs)
    for sample, stage, result in zip(samples, stages, results[:-1]):
      with self.subTest(sample=sample):
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(stage.exists())
        self.assertNotIn("example", result.stdout + result.stderr)
    ok = results[-1]
    self.assertEqual(ok.returncode, 0, ok.stderr)

  def test_windows_utf8_bom_settings_stages_canonical_and_promotes(self):
    self.put("settings.json",
             b'\xef\xbb\xbf{\r\n  "alwaysThinkingEnabled": true,\r\n  "env": {"SECRET": "drop"}\r\n}\r\n')
    result = self.stage_files("settings.json")
    self.assertEqual(result.returncode, 0, result.stderr)
    staged_bytes = (self.stage / "claude/settings.json").read_bytes()
    self.assertFalse(staged_bytes.startswith(b"\xef\xbb\xbf"))
    self.assertEqual(json.loads(staged_bytes.decode("utf-8")), {"alwaysThinkingEnabled": True})
    self.assertEqual(self.promote().returncode, 0)

  def test_windows_8_3_short_path_overlap_rejected(self):
    if os.name != "nt":
      return
    import ctypes
    long_dir = self.root / "Very Long Source Directory Name"
    long_dir.mkdir()
    (long_dir / "CLAUDE.md").write_text("public\n", encoding="utf-8")
    buf = ctypes.create_unicode_buffer(512)
    n = ctypes.windll.kernel32.GetShortPathNameW(str(long_dir), buf, 512)
    if n <= 0 or buf.value.lower() == str(long_dir).lower():
      return
    nested = long_dir / "nested-stage"
    result = self.run_export("stage", "--source", "claude=" + buf.value,
                             "--include", "claude/CLAUDE.md", "--output", nested)
    self.assertNotEqual(result.returncode, 0)
    self.assertFalse(nested.exists())

  def test_total_size_limit_fails_before_write(self):
    names = ["skills/file%d.md" % n for n in range(11)]
    for name in names:
      self.put(name, "a" * (1024 * 1024))
    self.assertNotEqual(self.stage_files(*names).returncode, 0)
    self.assertFalse(self.stage.exists())

  def test_settings_is_constructed_from_allowlist(self):
    self.put("settings.json", json.dumps({"env": {"API_KEY": SECRET}, "mcpServers": {"secret": SECRET},
             "permissions": {"allow": ["Bash(*)"]}, "alwaysThinkingEnabled": True,
             "includeCoAuthoredBy": False, "cleanupPeriodDays": 15}))
    result = self.stage_files("settings.json")
    self.assertEqual(result.returncode, 0, result.stderr)
    settings = json.loads((self.stage / "claude/settings.json").read_text())
    self.assertEqual(settings, {"alwaysThinkingEnabled": True, "includeCoAuthoredBy": False, "cleanupPeriodDays": 15})
    self.assertEqual(self.promote().returncode, 0)

  def test_invalid_settings_are_rejected_without_values_in_log(self):
    texts = ("[", "[]", '{"alwaysThinkingEnabled":"' + SECRET + '"}',
             '{"cleanupPeriodDays":true}', '{"cleanupPeriodDays":-1}',
             '{"alwaysThinkingEnabled":true,"alwaysThinkingEnabled":false}')
    specs = []
    for index, text in enumerate(texts):
      src = self.root / f"src-bad-set-{index}"
      src.mkdir()
      (src / "settings.json").write_text(text, encoding="utf-8")
      specs.append((("stage", "--source", "claude=" + str(src), "--output", self.root / f"stage-bad-set-{index}",
                     "--include", "claude/settings.json"), None))
    for text, result in zip(texts, self.run_export_batch(specs)):
      with self.subTest(text=text[:20]):
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.stage.exists())

  def test_non_json_constants_in_discarded_settings_fail_before_write(self):
    cases = [(token, index, '{"nested":[' + token + ']}' if index else token)
             for token in ("NaN", "Infinity", "-Infinity") for index in (0, 1)]
    specs = []
    srcs = []
    befores = []
    for token, index, value in cases:
      src = self.root / f"src-{token}-{index}"
      src.mkdir()
      (src / "settings.json").write_text('{"discarded":' + value + ',"private":"' + SECRET + '"}', encoding="utf-8")
      stage = self.root / f"stage-{token}-{index}"
      srcs.append(src)
      befores.append(stage)
      specs.append((("stage", "--source", "claude=" + str(src), "--output", stage,
                     "--include", "claude/settings.json"), None))
    for (token, index, _), src, stage, result in zip(cases, srcs, befores, self.run_export_batch(specs)):
      with self.subTest(token=token, nested=bool(index)):
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(str(src), result.stdout + result.stderr)
        self.assertFalse(stage.exists())

  def test_optional_settings_and_valid_discarded_values_roundtrip(self):
    texts = ('{}', '{"discarded":"NaN"}', '{"discarded":"Infinity"}',
             '{"discarded":"-Infinity"}', '{"discarded":1e999}', '{"discarded":-1e999}',
             '{"discarded":{"nested":["NaN","Infinity","-Infinity",true,false,null]}}')
    functions = runpy.run_path(str(SCRIPT.with_name("export_ai_config.py")))
    for index, text in enumerate(texts):
      with self.subTest(text=text):
        self.stage = self.root / ("stage-%d" % index)
        self.output = self.root / ("public-snapshot-%d" % index)
        self.put("settings.json", text)
        if index == 0:
          result = self.stage_files("settings.json")
          self.assertEqual(result.returncode, 0, result.stderr)
          self.assertEqual((self.stage / "claude/settings.json").read_bytes(), b"{}\n")
          result = self.promote()
          self.assertEqual(result.returncode, 0, result.stderr)
        else:
          with contextlib.redirect_stdout(io.StringIO()):
            functions["stage"](SimpleNamespace(
              output=self.stage, source=["claude=" + str(self.source)], include=["claude/settings.json"]))
          self.assertEqual((self.stage / "claude/settings.json").read_bytes(), b"{}\n")
          reviewed = hashlib.sha256((self.stage / "export-manifest.json").read_bytes()).hexdigest()
          with contextlib.redirect_stdout(io.StringIO()):
            functions["promote"](SimpleNamespace(
              stage=self.stage, output=self.output, reviewed=reviewed))
        self.assertEqual((self.output / "claude/settings.json").read_bytes(), b"{}\n")

  def test_missing_settings_file_fails_without_writing(self):
    before = set(self.root.iterdir())
    result = self.stage_files("settings.json")
    self.assertNotEqual(result.returncode, 0)
    self.assertNotIn(str(self.source), result.stdout + result.stderr)
    self.assertEqual(set(self.root.iterdir()), before)

  def test_missing_and_deleted_sources_do_not_reuse_old_snapshot(self):
    source_file = self.put("CLAUDE.md", "old instructions")
    self.assertEqual(self.stage_files("CLAUDE.md").returncode, 0)
    source_file.unlink()
    self.assertNotEqual(self.stage_files("CLAUDE.md").returncode, 0)
    self.assertNotEqual(self.stage_files("CLAUDE.md", output=self.root / "new-stage").returncode, 0)
    self.assertEqual((self.stage / "claude/CLAUDE.md").read_text(), "old instructions")

  def test_existing_destination_is_never_overwritten_or_merged(self):
    self.put("CLAUDE.md", "public")
    self.assertEqual(self.stage_files("CLAUDE.md").returncode, 0)
    self.output.mkdir()
    stale = self.output / "stale.txt"
    stale.write_text("existing data")
    self.assertNotEqual(self.promote().returncode, 0)
    self.assertEqual(list(self.output.iterdir()), [stale])
    self.assertEqual(stale.read_text(), "existing data")

  def test_repeated_promotion_does_not_replace(self):
    self.put("CLAUDE.md", "public")
    self.assertEqual(self.stage_files("CLAUDE.md").returncode, 0)
    self.assertEqual(self.promote().returncode, 0)
    self.assertNotEqual(self.promote().returncode, 0)

  def test_symlink_file_directory_and_source_are_rejected(self):
    outside = self.root / "outside.md"
    outside.write_text(SECRET)
    self.put("CLAUDE.md", "public").unlink()
    (self.source / "CLAUDE.md").symlink_to(outside)
    self.assertNotEqual(self.stage_files("CLAUDE.md").returncode, 0)
    (self.source / "skills").symlink_to(self.root, target_is_directory=True)
    self.assertNotEqual(self.stage_files("skills/outside.md").returncode, 0)
    alias = self.root / "alias"
    alias.symlink_to(self.source, target_is_directory=True)
    result = self.run_export("stage", "--source", "claude=" + str(alias), "--include", "claude/CLAUDE.md", "--output", self.stage)
    self.assertNotEqual(result.returncode, 0)
    self.assertFalse(self.stage.exists())

  def test_output_symlink_ancestor_and_collision_are_rejected(self):
    self.put("CLAUDE.md", "public")
    alias = self.root / "alias"
    alias.symlink_to(self.root, target_is_directory=True)
    self.assertNotEqual(self.stage_files("CLAUDE.md", output=alias / "new").returncode, 0)
    self.assertNotEqual(self.stage_files("CLAUDE.md", output=self.source / "new").returncode, 0)
    self.assertNotEqual(self.stage_files("CLAUDE.md", output=self.source).returncode, 0)

  def test_stage_in_git_tree_rejected(self):
    repository = self.root / "public-repo"
    repository.mkdir()
    (repository / ".git").write_text("gitdir: synthetic")
    self.put("CLAUDE.md", "public")
    self.assertNotEqual(self.stage_files("CLAUDE.md", output=repository / "new").returncode, 0)

  def test_path_traversal_duplicate_and_unknown_types_are_rejected(self):
    self.put("CLAUDE.md", "public")
    cases = (("../outside.md",), ("skills/../CLAUDE.md",), ("CLAUDE.md", "CLAUDE.md"),
             ("skills/model.bin",), ("skills/config.json",), ("settings.local.json",))
    specs = []
    for index, names in enumerate(cases):
      args = ["stage", "--source", "claude=" + str(self.source), "--output", self.root / f"stage-trav-{index}"]
      for name in names:
        args += ["--include", "claude/" + name]
      specs.append((tuple(args), None))
    for names, result in zip(cases, self.run_export_batch(specs)):
      with self.subTest(names=names):
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.stage.exists())

  def test_binary_invalid_utf8_and_oversize_rejected(self):
    payloads = (b"\x00data", b"\xff", b"a" * (1024 * 1024 + 1))
    specs = []
    for index, content in enumerate(payloads):
      src = self.root / f"src-bin-{index}"
      src.mkdir()
      (src / "CLAUDE.md").write_bytes(content)
      specs.append((("stage", "--source", "claude=" + str(src), "--output", self.root / f"stage-bin-{index}",
                     "--include", "claude/CLAUDE.md"), None))
    for result in self.run_export_batch(specs):
      self.assertNotEqual(result.returncode, 0)
      self.assertFalse(self.stage.exists())

  def test_promote_rescans_and_detects_added_modified_symlink(self):
    import shutil as _shutil
    self.put("CLAUDE.md", "public")
    self.assertEqual(self.stage_files("CLAUDE.md").returncode, 0)
    base_manifest = (self.stage / "export-manifest.json").read_bytes()
    base_hash = hashlib.sha256(base_manifest).hexdigest()
    # Prepare 4 independent tampered copies of the staged snapshot
    s_extra = self.root / "stg-extra"
    _shutil.copytree(self.stage, s_extra)
    (s_extra / "extra.md").write_text(SECRET)
    s_sym = self.root / "stg-sym"
    _shutil.copytree(self.stage, s_sym)
    (s_sym / "extra.md").symlink_to(self.source, target_is_directory=True)
    s_mod = self.root / "stg-mod"
    _shutil.copytree(self.stage, s_mod)
    (s_mod / "claude/CLAUDE.md").write_text(SECRET)
    s_man = self.root / "stg-man"
    _shutil.copytree(self.stage, s_man)
    (s_man / "claude/CLAUDE.md").write_text(SECRET)
    manifest = json.loads((s_man / "export-manifest.json").read_text())
    manifest["files"]["claude/CLAUDE.md"] = hashlib.sha256(SECRET.encode()).hexdigest()
    (s_man / "export-manifest.json").write_text(json.dumps(manifest))
    specs = [
      (("promote", "--stage", self.stage, "--output", self.output, "--reviewed", "0" * 64), None),
      (("promote", "--stage", s_extra, "--output", self.output, "--reviewed", base_hash), None),
      (("promote", "--stage", s_sym, "--output", self.output, "--reviewed", base_hash), None),
      (("promote", "--stage", s_mod, "--output", self.output, "--reviewed", base_hash), None),
      (("promote", "--stage", s_man, "--output", self.output,
        "--reviewed", hashlib.sha256((s_man / "export-manifest.json").read_bytes()).hexdigest()), None),
    ]
    for res in self.run_export_batch(specs):
      self.assertNotEqual(res.returncode, 0)
    self.assertFalse(self.output.exists())

  def test_no_default_source_and_no_python_fails_closed(self):
    self.assertNotEqual(self.run_export().returncode, 0)
    env = os.environ.copy()
    empty_path = self.root / "empty-bin"
    empty_path.mkdir()
    env["PATH"] = str(empty_path)
    result = self.run_export("stage", env=env)
    self.assertEqual(result.returncode, 2)
    self.assertIn("Python", result.stderr)
    self.assertFalse(self.stage.exists())

  def test_missing_source_directory_and_include_are_required(self):
    result = self.run_export("stage", "--source", "claude=" + str(self.root / "absent"),
                             "--include", "claude/CLAUDE.md", "--output", self.stage)
    self.assertNotEqual(result.returncode, 0)
    self.assertFalse(self.stage.exists())
    self.assertNotEqual(self.run_export("stage", "--output", self.stage).returncode, 0)

  def test_personal_email_glpat_jwt_and_forward_slash_win_path_blocked_while_safe_allowed(self):
    bad_samples = [
      "Contact: maintainer.real" + "@" + "private-corp.io\n",
      "Path: C:/" + "Users/" + "realperson/work\n",
      "Token: glpat-" + ("A9b8C7d6E5" * 2) + "xZ\n",
      "JWT: eyJhbGciOiJIUzI1NiJ9." + "eyJzdWIiOiIxMjM0NTY3ODkwIn0." + "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c\n",
    ]
    specs = []
    stages = []
    for idx, sample in enumerate(bad_samples):
      src = self.root / f"src-bad-{idx}"
      src.mkdir()
      (src / "CLAUDE.md").write_text(sample, encoding="utf-8")
      stg = self.root / f"stage-bad-{idx}"
      stages.append(stg)
      specs.append((("stage", "--source", "claude=" + str(src), "--output", stg,
                     "--include", "claude/CLAUDE.md"), None))
    self.put(
      "CLAUDE.md",
      "Contacts: noreply@anthropic.com, dev@example.com, 42+bot@users.noreply.github.com\n"
      "Assets: motion-go-@2x-sequence.png, hero@3x.webp\n",
    )
    ok_stg = self.root / "stage-safe-mail"
    specs.append((("stage", "--source", "claude=" + str(self.source), "--output", ok_stg,
                   "--include", "claude/CLAUDE.md"), None))
    results = self.run_export_batch(specs)
    for idx, (stg, res) in enumerate(zip(stages, results[:-1])):
      with self.subTest(idx=idx):
        self.assertNotEqual(res.returncode, 0)
        self.assertFalse(stg.exists())
        self.assertNotIn("private-corp", res.stdout + res.stderr)
        self.assertNotIn("realperson", res.stdout + res.stderr)
    ok = results[-1]
    self.assertEqual(ok.returncode, 0, ok.stderr)

  def test_multi_client_codex_gemini_skills_and_mjs_roundtrip(self):
    codex_src = self.root / "synthetic-codex"
    gemini_src = self.root / "synthetic-gemini"
    for base in (self.source, codex_src, gemini_src):
      (base / "skills/pkg/scripts").mkdir(parents=True, exist_ok=True)
      (base / "skills/pkg/SKILL.md").write_text("# pkg\n", encoding="utf-8")
      (base / "skills/pkg/scripts/tool.mjs").write_text("export const ok = true;\n", encoding="utf-8")
    (gemini_src / "hooks").mkdir(parents=True, exist_ok=True)
    (gemini_src / "hooks/guard.mjs").write_text("export default {};\n", encoding="utf-8")
    res = self.run_export(
      "stage",
      "--source", "claude=" + str(self.source),
      "--source", "codex=" + str(codex_src),
      "--source", "gemini=" + str(gemini_src),
      "--include", "claude/skills/pkg/SKILL.md",
      "--include", "claude/skills/pkg/scripts/tool.mjs",
      "--include", "codex/skills/pkg/SKILL.md",
      "--include", "codex/skills/pkg/scripts/tool.mjs",
      "--include", "gemini/skills/pkg/SKILL.md",
      "--include", "gemini/skills/pkg/scripts/tool.mjs",
      "--include", "gemini/hooks/guard.mjs",
      "--output", self.stage,
    )
    self.assertEqual(res.returncode, 0, res.stderr)
    self.assertEqual(self.promote().returncode, 0)
    self.assertTrue((self.output / "codex/skills/pkg/scripts/tool.mjs").is_file())
    self.assertTrue((self.output / "gemini/hooks/guard.mjs").is_file())

  def test_codex_agent_role_toml_and_skill_openai_yaml_roundtrip(self):
    codex_src = self.root / "synthetic-codex-role"
    (codex_src / "agents").mkdir(parents=True)
    (codex_src / "skills/manual-check/agents").mkdir(parents=True)
    (codex_src / "agents/reviewer.toml").write_bytes(
      'name = "reviewer"\ndescription = "Read-only check"\ndeveloper_instructions = "Inspect diffs."\n'.encode("utf-8-sig")
    )
    (codex_src / "skills/manual-check/SKILL.md").write_text("# Manual Check\n", encoding="utf-8")
    (codex_src / "skills/manual-check/agents/openai.yaml").write_bytes(
      "policy:\n  allow_implicit_invocation: false\n".encode("utf-8-sig")
    )
    res = self.run_export(
      "stage",
      "--source", "codex=" + str(codex_src),
      "--include", "codex/agents/reviewer.toml",
      "--include", "codex/skills/manual-check/SKILL.md",
      "--include", "codex/skills/manual-check/agents/openai.yaml",
      "--output", self.stage,
    )
    self.assertEqual(res.returncode, 0, res.stderr)
    self.assertFalse((self.stage / "codex/agents/reviewer.toml").read_bytes().startswith(b"\xef\xbb\xbf"))
    self.assertFalse((self.stage / "codex/skills/manual-check/agents/openai.yaml").read_bytes().startswith(b"\xef\xbb\xbf"))
    self.assertEqual(self.promote().returncode, 0)
    self.assertTrue((self.output / "codex/agents/reviewer.toml").is_file())
    self.assertTrue((self.output / "codex/skills/manual-check/agents/openai.yaml").is_file())

  def test_invalid_codex_agent_toml_rejected_without_leaking_content(self):
    codex_src = self.root / "synthetic-bad-toml"
    (codex_src / "agents").mkdir(parents=True)
    for idx, body in enumerate(("name = [broken\n", "")):
      with self.subTest(idx=idx):
        (codex_src / "agents/bad.toml").write_text(body, encoding="utf-8")
        stg = self.root / f"stage-bad-toml-{idx}"
        res = self.run_export(
          "stage", "--source", "codex=" + str(codex_src),
          "--include", "codex/agents/bad.toml", "--output", stg,
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertFalse(stg.exists())
        self.assertNotIn(str(codex_src), res.stdout + res.stderr)

  def test_non_allowlisted_yaml_and_secret_in_openai_yaml_rejected(self):
    codex_src = self.root / "synthetic-bad-yaml"
    (codex_src / "skills/s1/agents").mkdir(parents=True)
    (codex_src / "config.yaml").write_text("model: default\n", encoding="utf-8")
    (codex_src / "skills/s1/other.yaml").write_text("policy: true\n", encoding="utf-8")
    (codex_src / "skills/s1/agents/openai.yaml").write_text("secret: " + SECRET + "\n", encoding="utf-8")
    includes = ("codex/config.yaml", "codex/skills/s1/other.yaml", "codex/skills/s1/agents/openai.yaml")
    stgs = [self.root / f"stage-bad-yaml-{idx}" for idx in range(len(includes))]
    specs = [(("stage", "--source", "codex=" + str(codex_src), "--include", inc, "--output", stg), None)
             for inc, stg in zip(includes, stgs)]
    for inc, stg, res in zip(includes, stgs, self.run_export_batch(specs)):
      with self.subTest(inc=inc):
        self.assertNotEqual(res.returncode, 0)
        self.assertFalse(stg.exists())

  def test_git_ssh_remotes_and_actions_bot_allowed_while_personal_github_mail_blocked(self):
    self.put(
      "CLAUDE.md",
      "Clone git@github.com:xyflow/xyflow.git or ssh://git@gitlab.com/org/repo.git\n"
      "CI bot: github-actions@github.com and actions@github.com\n",
    )
    ok = self.stage_files("CLAUDE.md", output=self.root / "stage-ssh-ok")
    self.assertEqual(ok.returncode, 0, ok.stderr)

  def test_personal_github_email_still_blocked_on_export(self):
    self.put("CLAUDE.md", "Contact: " + "person" + "@github.com\n")
    bad = self.stage_files("CLAUDE.md", output=self.root / "stage-gh-mail-bad")
    self.assertNotEqual(bad.returncode, 0)
    self.assertFalse((self.root / "stage-gh-mail-bad").exists())

  def test_safe_home_placeholders_allowed_while_real_paths_and_junction_git_blocked(self):
    safe_home_doc = (
      "See /Users/<username>/.claude/hooks/guard.py or /Users/<you>/.claude/settings.json\n"
      + "Windows: C:\\" + "Users\\<you>\\.codex\\config.toml and C:/" + "Users/<username>/.codex\n"
    )
    self.put("CLAUDE.md", safe_home_doc)
    ok = self.stage_files("CLAUDE.md", output=self.root / "stage-safe-home")
    self.assertEqual(ok.returncode, 0, ok.stderr)
    # /root and bare OS usernames remain strictly blocked.
    for idx, bad_doc in enumerate(("/root/.ssh/config\n", "/Users/" + "alice" + "/.claude/CLAUDE.md\n")):
      with self.subTest(idx=idx):
        self.put("CLAUDE.md", bad_doc)
        bad = self.stage_files("CLAUDE.md", output=self.root / f"stage-bad-home-{idx}")
        self.assertNotEqual(bad.returncode, 0)
    if os.name == "nt" and hasattr(os.path, "isjunction"):
      self.put("CLAUDE.md", "Clean\n")
      git_holder = self.root / "git_holder_empty"
      git_holder.mkdir()
      repo_wrap = self.root / "repo_junc_git"
      repo_wrap.mkdir()
      import _winapi
      try:
        _winapi.CreateJunction(str(git_holder), str(repo_wrap / ".git"))
        self.addCleanup(lambda: os.rmdir(repo_wrap / ".git") if getattr(os.path, "isjunction", lambda p: False)(repo_wrap / ".git") else None)
        jbad = self.stage_files("CLAUDE.md", output=repo_wrap / "staged")
        self.assertNotEqual(jbad.returncode, 0)
      except OSError:
        pass

  def test_export_shell_falls_back_past_winstore_python3_stub_and_fails_closed(self):
    self.put("CLAUDE.md", "Public instructions\n")
    stub_bin = self.root / "stub-bin"
    stub_bin.mkdir()
    for name in ("dirname", "pwd"):
      import shutil
      found = shutil.which(name)
      if found:
        support.write_wrapper(stub_bin / name, found)
    py3 = stub_bin / "python3"
    py3.write_text("#!/bin/bash\nexit 49\n", encoding="utf-8", newline="\n")
    py3.chmod(0o755)
    import sys as _sys
    support.write_wrapper(stub_bin / "python", _sys.executable)
    env_fb = dict(os.environ, PATH=str(stub_bin))
    ok = self.run_export("stage", "--source", "claude=" + str(self.source),
                         "--include", "claude/CLAUDE.md", "--output", self.root / "stage-fb", env=env_fb)
    self.assertEqual(ok.returncode, 0, ok.stderr)
    self.assertTrue((self.root / "stage-fb/export-manifest.json").is_file())
    (stub_bin / "python").unlink()
    bad = self.run_export("stage", "--source", "claude=" + str(self.source),
                          "--include", "claude/CLAUDE.md", "--output", self.root / "stage-nopy", env=env_fb)
    self.assertEqual(bad.returncode, 2)
    self.assertIn("Python 3", bad.stderr)
    self.assertFalse((self.root / "stage-nopy").exists())

  def test_env_http_headers_dynamic_env_and_semver_pins_pass_while_literals_fail(self):
    clean_doc = (
      "Install svelte@5.0.0-next.canary and @xyflow/react@12.4.0-alpha.1+build.7\n"
      "env_http_headers = { Authorization = \"MCP_BEARER_TOKEN\", \"X-Api-Key\" = \"MCP_API_KEY\" }\n"
      "bearer_token_env_var = \"MCP_BEARER_TOKEN\"\n"
      + "token" + " = os.getenv(\"MCP_API_KEY\")\n"
      + "api_key" + " = process.env.MCP_API_KEY\n"
    )
    self.put("CLAUDE.md", clean_doc)
    ok = self.stage_files("CLAUDE.md", output=self.root / "stage-env-semver-ok")
    self.assertEqual(ok.returncode, 0, ok.stderr)
    bad_cases = (
      "env_http_headers = { Authorization = \"" + "HUNTER2" + "\" }\n",
      "bearer_token_env_var = \"" + "secret_lower_var" + "\"\n",
      "api_" + "key = \"" + "live_secret_998877" + "\"\n",
    )
    for idx, bad_text in enumerate(bad_cases):
      with self.subTest(idx=idx):
        self.put("CLAUDE.md", bad_text)
        res = self.stage_files("CLAUDE.md", output=self.root / f"stage-env-bad-{idx}")
        self.assertNotEqual(res.returncode, 0)
        self.assertFalse((self.root / f"stage-env-bad-{idx}").exists())

  def test_posix_os_symlink_ancestors_exempted_while_user_leaf_link_blocked(self):
    import importlib.util
    from unittest import mock

    class _PosixNameOsProxy:
      name = "posix"
      def __getattr__(self, attr):
        return getattr(os, attr)

    spec = importlib.util.spec_from_file_location("export_ai_config", ROOT / "scripts/export_ai_config.py")
    exp_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exp_mod)
    os_anc = Path(os.path.abspath(str(self.root.parent)))
    patched = set(exp_mod.POSIX_OS_SYMLINK_ANCESTORS) | {os_anc, os_anc.resolve()}
    with mock.patch.object(exp_mod, "os", _PosixNameOsProxy()), mock.patch.object(exp_mod, "POSIX_OS_SYMLINK_ANCESTORS", patched):
      with mock.patch.object(exp_mod, "_is_link_or_junction", side_effect=lambda p: Path(p) == os_anc):
        self.assertEqual(exp_mod.path_checked(self.root), self.root.resolve())
      with mock.patch.object(exp_mod, "_is_link_or_junction", side_effect=lambda p: Path(p) in {os_anc, self.root}):
        with self.assertRaises(exp_mod.ExportError):
          exp_mod.path_checked(self.root)


if __name__ == "__main__":
  unittest.main()
