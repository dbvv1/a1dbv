"""Synthetic relay checks only; no model/tool payload is executed."""

from concurrent.futures import ThreadPoolExecutor
import copy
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
MODULE = importlib.util.spec_from_file_location("validate_relay", ROOT / "scripts/validate_relay.py")
validator = importlib.util.module_from_spec(MODULE)
MODULE.loader.exec_module(validator)
FIXTURES = ROOT / "templates/long-task"


class RelayTests(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    self.root = Path(self.tmp.name)
    self.inputs = self.root / "inputs"
    self.outputs = self.root / "outputs"
    self.inputs.mkdir()
    self.outputs.mkdir()
    shutil.copyfile(FIXTURES / "fixtures/relay-input.txt", self.inputs / "relay-input.txt")
    shutil.copyfile(FIXTURES / "fixtures/relay-input.txt", self.outputs / "relay-input.txt")
    shutil.copyfile(FIXTURES / "fixtures/relay-output.txt", self.outputs / "relay-output.txt")
    self.task = json.loads((FIXTURES / "relay-task.example.json").read_text())
    self.report = json.loads((FIXTURES / "relay-return.example.json").read_text())
    self.task_path = self.root / "task.json"
    self.report_path = self.root / "return.json"
    self.save()

  def _run_checks_parallel(self, specs):
    """Run independent validator.check calls concurrently with isolated report files."""
    def _one(item):
      name, report_obj, out_dir, input_dir, kwargs = item
      rep_path = self.root / f"return_{name}.json"
      rep_path.write_text(json.dumps(report_obj), encoding="utf-8")
      return name, validator.check(self.task_path, self.anchor, input_dir, rep_path, out_dir, "baseline", **kwargs)
    with ThreadPoolExecutor(max_workers=min(len(specs), 6)) as pool:
      return dict(pool.map(_one, specs))

  def save(self):
    self.task_path.write_text(json.dumps(self.task))
    self.anchor = validator.digest(self.task_path.read_bytes())
    self.report["task_sha256"] = self.anchor
    self.report_path.write_text(json.dumps(self.report))

  def result(self, dispatch=False):
    self.save()
    return validator.check(self.task_path, self.anchor, self.inputs,
                           None if dispatch else self.report_path,
                           None if dispatch else self.outputs,
                           None if dispatch else "baseline")

  def codes(self, dispatch=False):
    return {i["code"] for i in self.result(dispatch)["issues"]}

  def sync_outputs(self):
    self.report["output_manifest"] = [{"path": name, "sha256": sha}
                                      for name, sha in validator.snapshot(
                                        self.outputs, {p.relative_to(self.outputs).as_posix()
                                                       for p in self.outputs.rglob("*") if p.is_file()}).items()]

  def test_passing_both_modes_and_fixture_anchor(self):
    self.assertEqual(self.result(True)["result"], "complete")
    self.assertEqual(self.result()["result"], "complete")
    example = json.loads((FIXTURES / "relay-return.example.json").read_text())
    self.assertEqual(example["task_sha256"], validator.digest((FIXTURES / "relay-task.example.json").read_bytes()))

  def test_each_required_field_missing(self):
    for target in ("task", "report"):
      original = copy.deepcopy(getattr(self, target))
      for key in original:
        with self.subTest(target=target, key=key):
          setattr(self, target, copy.deepcopy(original))
          del getattr(self, target)[key]
          # save() binds the report hash; remove that field after save separately.
          if target == "report" and key == "task_sha256":
            self.save()
            report = copy.deepcopy(self.report)
            del report[key]
            self.report_path.write_text(json.dumps(report))
            with self.assertRaises(validator.InvalidInput):
              validator.check(self.task_path, self.anchor, self.inputs, self.report_path, self.outputs, "baseline")
          else:
            with self.assertRaises(validator.InvalidInput):
              self.result()
      setattr(self, target, original)

  def test_strict_json_and_types(self):
    for raw in ('{"a":1,"a":2}', '{"a":NaN}', '[', 'null', '\xff'):
      with self.subTest(raw=raw):
        self.report_path.write_bytes(raw.encode("latin-1"))
        with self.assertRaises((ValueError, UnicodeError)):
          validator.check(self.task_path, self.anchor, self.inputs, self.report_path, self.outputs, "baseline")
    for key, value in [("schema_version", True), ("max_steps", True), ("read_scope", {}),
                       ("input_manifest", []), ("input_sha256", "A" * 64),
                       ("runtime", {"model": "wrong", "tools": []}), ("input_revision", "short")]:
      original = copy.deepcopy(self.task)
      self.task[key] = value
      with self.subTest(key=key), self.assertRaises(validator.InvalidInput):
        self.result()
      self.task = original
    self.report["schema_version"] = True
    with self.assertRaises(validator.InvalidInput):
      self.result()

  def test_changed_inputs_missing_added_and_digest(self):
    (self.inputs / "relay-input.txt").write_text("changed")
    self.assertIn("hash_mismatch", self.codes(True))
    (self.inputs / "relay-input.txt").unlink()
    self.assertIn("missing_file", self.codes(True))
    (self.inputs / "extra.txt").write_text("extra")
    self.assertIn("unexpected_file", self.codes(True))

  def test_double_tamper_cannot_replace_independent_anchor(self):
    old_anchor = self.anchor
    (self.inputs / "relay-input.txt").write_text("changed")
    self.task["input_manifest"][0]["sha256"] = validator.digest(b"changed")
    self.task["input_sha256"] = validator.manifest_sha({"relay-input.txt": validator.digest(b"changed")})
    self.report["input_manifest"] = self.task["input_manifest"]
    self.report["input_sha256"] = self.task["input_sha256"]
    self.save()
    with self.assertRaises(validator.InvalidInput):
      validator.check(self.task_path, old_anchor, self.inputs, self.report_path, self.outputs, "baseline")

  def test_binding_arm_runtime_revision_and_manifest(self):
    original = copy.deepcopy(self.report)
    cases = [("arm", "optimized"), ("task_id", "other"), ("input_revision", "synthetic-other"),
             ("input_sha256", "0" * 64), ("input_manifest", [{"path": "relay-input.txt", "sha256": "0" * 64}])]
    for key, value in cases:
      self.report = copy.deepcopy(original)
      self.report[key] = value
      with self.subTest(key=key):
        self.assertIn("binding_mismatch", self.codes())
    for area in ("model", "tools"):
      self.report = copy.deepcopy(original)
      item = self.report["runtime"][area]
      (item[0] if isinstance(item, list) else item)["version"] = "wrong"
      self.assertIn("binding_mismatch", self.codes())
    self.save()
    raw = json.loads(self.report_path.read_text())
    raw["task_sha256"] = "0" * 64
    self.report_path.write_text(json.dumps(raw))
    result = validator.check(self.task_path, self.anchor, self.inputs, self.report_path, self.outputs, "baseline")
    self.assertIn("binding_mismatch", {i["code"] for i in result["issues"]})

  def test_unexpected_contents_are_never_opened(self):
    extra_input = self.inputs / "private-extra.txt"
    extra_output = self.outputs / "private-extra.txt"
    extra_input.write_text("must not read input")
    extra_output.write_text("must not read output")
    original_open = Path.open
    opened = []
    forbidden = {extra_input.resolve(), extra_output.resolve()}
    def guarded_open(path, *args, **kwargs):
      resolved = path.resolve()
      if resolved in forbidden:
        self.fail("Attempted to open unauthorized file content")
      opened.append(resolved)
      return original_open(path, *args, **kwargs)
    with mock.patch.object(Path, "open", guarded_open):
      self.assertIn("unexpected_file", self.codes(True))
      # Both trees may contain the same forbidden name; neither is opened.
      self.assertIn("unexpected_file", self.codes())
    self.assertIn((self.inputs / "relay-input.txt").resolve(), opened)
    extra_input.unlink()
    self.report["output_manifest"].append({"path": "private-extra.txt", "sha256": "0" * 64})
    with mock.patch.object(Path, "open", guarded_open):
      # A declaration in the untrusted return cannot expand the reviewed scope.
      self.assertIn("write_scope_mismatch", self.codes())

  def test_output_integrity_missing_unlisted_and_tampered(self):
    (self.outputs / "relay-output.txt").write_text("tampered")
    self.assertIn("hash_mismatch", self.codes())
    (self.outputs / "relay-output.txt").unlink()
    self.assertIn("missing_file", self.codes())
    (self.outputs / "unlisted.txt").write_text("unlisted")
    self.assertTrue({"unexpected_file", "write_scope_mismatch"} <= self.codes())

  def test_readonly_modified_deleted_and_sibling_prefix_rejected(self):
    (self.outputs / "relay-input.txt").write_text("modified")
    self.sync_outputs()
    self.assertIn("write_scope_mismatch", self.codes())
    (self.outputs / "relay-input.txt").unlink()
    self.sync_outputs()
    self.assertIn("write_scope_mismatch", self.codes())
    shutil.copyfile(self.inputs / "relay-input.txt", self.outputs / "relay-input.txt")
    (self.outputs / "relay-output.txt-evil").write_text("sibling")
    self.sync_outputs()
    self.assertIn("write_scope_mismatch", self.codes())

  def test_allowed_modification_deletion_and_no_change(self):
    self.task["write_scope"].append("relay-input.txt")
    (self.outputs / "relay-input.txt").write_text("permitted")
    self.sync_outputs()
    self.assertEqual(self.result()["result"], "complete")
    (self.outputs / "relay-input.txt").unlink()
    self.sync_outputs()
    self.assertEqual(self.result()["result"], "complete")
    shutil.copyfile(self.inputs / "relay-input.txt", self.outputs / "relay-input.txt")
    (self.outputs / "relay-output.txt").unlink()
    self.report["verification"]["checks"][0]["evidence"]["ref"] = "relay-input.txt"
    self.sync_outputs()
    self.assertEqual(self.result()["result"], "complete")

  def test_paths_and_duplicate_manifest_rejected(self):
    for path in ("/outside", "../outside", "a/../b", "a//b", "./a", "a/", "C:/escape", "C:escape", "\\\\host\\share", "a\\b", "a\x00b"):
      for area in ("read_scope", "write_scope"):
        original = self.task[area]
        self.task[area] = [path]
        with self.subTest(path=path, area=area), self.assertRaises(validator.InvalidInput):
          self.result()
        self.task[area] = original
      self.report["output_manifest"][0]["path"] = path
      with self.assertRaises(validator.InvalidInput):
        self.result()
    self.report = json.loads((FIXTURES / "relay-return.example.json").read_text())
    self.task["input_manifest"].append(copy.deepcopy(self.task["input_manifest"][0]))
    with self.assertRaises(validator.InvalidInput):
      self.result()

  def test_symlinks_inside_outside_directory_and_root(self):
    outside = self.root / "outside.txt"
    outside.write_text("outside")
    for target in (outside, self.inputs / "relay-input.txt", self.inputs):
      link = self.outputs / "link"
      link.symlink_to(target)
      with self.subTest(target=target.name), self.assertRaises(validator.InvalidInput):
        self.result()
      link.unlink()
    root_link = self.root / "linked-root"
    root_link.symlink_to(self.inputs, target_is_directory=True)
    with self.assertRaises(validator.InvalidInput):
      validator.check(self.task_path, self.anchor, root_link)
    with self.assertRaises(validator.InvalidInput):
      validator.check(self.task_path, self.anchor, self.inputs, self.report_path, self.inputs, "baseline")

  def test_input_symlink_nested_root_and_special_files(self):
    source = self.inputs / "relay-input.txt"
    source.unlink()
    source.symlink_to(self.outputs / "relay-input.txt")
    with self.assertRaises(validator.InvalidInput):
      self.result(True)
    source.unlink()
    shutil.copyfile(self.outputs / "relay-input.txt", source)
    nested = self.outputs / "nested"
    nested.mkdir()
    with self.assertRaises(validator.InvalidInput):
      validator.check(self.task_path, self.anchor, self.outputs, self.report_path, nested, "baseline")

  @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX mkfifo unavailable on Windows")
  def test_special_fifo_files_rejected(self):
    fifo = self.outputs / "fifo"
    os.mkfifo(fifo)
    with self.assertRaises(validator.InvalidInput):
      self.result()
    fifo.unlink()
    os.mkfifo(self.root / "record-fifo")
    with self.assertRaises(validator.InvalidInput):
      validator.read_record(self.root / "record-fifo")

  def test_malformed_nested_fields_and_duplicate_scope(self):
    original = copy.deepcopy(self.task)
    mutations = [
      lambda t: t["read_scope"].append(t["read_scope"][0]),
      lambda t: t["write_scope"].append(t["write_scope"][0]),
      lambda t: t["runtime"]["tools"].append(copy.deepcopy(t["runtime"]["tools"][0])),
      lambda t: t["input_manifest"][0].update(path="../escape"),
      lambda t: t["comparison"].update(same_conditions=[]),
      lambda t: t.update(stop_conditions=[]),
      lambda t: t.update(input_sha256="0" * 64),
      lambda t: t["acceptance"][0].update(checks=[]),
    ]
    for i, mutate in enumerate(mutations):
      self.task = copy.deepcopy(original)
      mutate(self.task)
      with self.subTest(mutation=i), self.assertRaises(validator.InvalidInput):
        self.result()
    self.task = original
    self.report["output_manifest"].append(copy.deepcopy(self.report["output_manifest"][0]))
    with self.assertRaises(validator.InvalidInput):
      self.result()

  def test_failed_check_unknown_fields_and_scope(self):
    self.report["verification"]["checks"][0]["status"] = "failed"
    self.assertIn("check_not_passed", self.codes())
    self.assertEqual(self.result()["scope"], validator.SCOPE)
    self.task["enable"] = True
    with self.assertRaises(validator.InvalidInput):
      self.result()

  def test_evidence_ref_is_existing_relative_output_artifact(self):
    record = self.report["verification"]["checks"][0]
    for ref in ("/outside", "../escape", "C:/outside", "https://example.invalid/evidence"):
      record["evidence"]["ref"] = ref
      with self.subTest(ref=ref), self.assertRaises(validator.InvalidInput):
        self.result()
    record["evidence"]["ref"] = "missing.txt"
    self.assertIn("missing_evidence_artifact", self.codes())
    record["evidence"]["ref"] = "relay-output.txt"
    self.assertEqual(self.result()["result"], "complete")
    # Existing but undeclared does not qualify; declared but absent fails too.
    original = copy.deepcopy(self.report["output_manifest"])
    self.report["output_manifest"] = [item for item in original if item["path"] != "relay-output.txt"]
    self.assertIn("missing_evidence_artifact", self.codes())
    self.report["output_manifest"] = original
    (self.outputs / "relay-output.txt").unlink()
    self.assertIn("missing_evidence_artifact", self.codes())
    for status in ("failed", "not_run"):
      record["status"] = status
      record.pop("evidence", None)
      self.assertNotIn("missing_evidence_artifact", self.codes())
      record["evidence"] = {"revision": "synthetic-output-v1", "ref": "../escape"}
      with self.subTest(status=status), self.assertRaises(validator.InvalidInput):
        self.result()

  def test_cli_unpaired_surrogate_always_emits_json(self):
    self.report["verification"]["checks"][0].update(id="\ud800", status="failed")
    self.save()
    proc = subprocess.run([
      sys.executable, str(ROOT / "scripts/validate_relay.py"), "return-check",
      str(self.task_path), str(self.report_path), "--task-sha256", self.anchor,
      "--input-root", str(self.inputs), "--output-root", str(self.outputs),
      "--arm", "baseline"], capture_output=True, text=True, check=False)
    self.assertEqual(proc.returncode, 1, proc.stderr)
    result = json.loads(proc.stdout)
    self.assertEqual(result["result"], "incomplete")
    self.assertIn("check_not_passed", {i["code"] for i in result["issues"]})

  def test_cli_codes_and_no_payload_execution(self):
    marker = self.root / "MUST_NOT_EXIST"
    payload = f"$(touch {marker})"
    self.task["comparison"]["optimized"] = payload
    (self.outputs / "relay-output.txt").write_text(payload)
    self.sync_outputs()
    self.save()
    base = [sys.executable, str(ROOT / "scripts/validate_relay.py")]
    args = [str(self.task_path), "--task-sha256", self.anchor, "--input-root", str(self.inputs)]
    for mode in ("dispatch-check", "return-check"):
      extra = [] if mode == "dispatch-check" else [str(self.report_path), "--output-root", str(self.outputs), "--arm", "baseline"]
      proc = subprocess.run(base + [mode] + args + extra, capture_output=True, text=True, check=False)
      self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
      self.assertEqual(json.loads(proc.stdout)["result"], "complete")
    self.assertFalse(marker.exists())
    (self.inputs / "relay-input.txt").write_text("tampered")
    proc = subprocess.run(base + ["dispatch-check"] + args, capture_output=True, text=True, check=False)
    self.assertEqual(proc.returncode, 1)
    self.assertEqual(json.loads(proc.stdout)["result"], "incomplete")
    self.task_path.unlink()
    proc = subprocess.run(base + ["dispatch-check"] + args, capture_output=True, text=True, check=False)
    self.assertEqual(proc.returncode, 2)
    self.assertEqual(json.loads(proc.stdout)["result"], "invalid")

  def test_utf8_bom_task_and_return_preserve_raw_sha256(self):
    raw_no_bom = json.dumps(self.task).encode("utf-8")
    raw_bom = b"\xef\xbb\xbf" + raw_no_bom
    self.task_path.write_bytes(raw_bom)
    bom_anchor = validator.digest(raw_bom)
    no_bom_anchor = validator.digest(raw_no_bom)
    self.report["task_sha256"] = bom_anchor
    self.report_path.write_bytes(b"\xef\xbb\xbf" + json.dumps(self.report).encode("utf-8"))
    self.assertEqual(validator.check(self.task_path, bom_anchor, self.inputs)["result"], "complete")
    self.assertEqual(validator.check(self.task_path, bom_anchor, self.inputs,
                                     self.report_path, self.outputs, "baseline")["result"], "complete")
    # Anchor must still match the exact raw file bytes (including BOM).
    with self.assertRaises(validator.InvalidInput):
      validator.check(self.task_path, no_bom_anchor, self.inputs)

  def _make_junction(self, link_path, target_path):
    if os.name != "nt" or not hasattr(os.path, "isjunction"):
      return False
    try:
      import _winapi
      _winapi.CreateJunction(str(target_path), str(link_path))
      self.addCleanup(lambda: os.rmdir(link_path) if getattr(os.path, "isjunction", lambda p: False)(link_path) else None)
      return True
    except OSError:
      return False

  def test_windows_ntfs_junction_root_and_internal_rejected(self):
    if os.name != "nt" or not hasattr(os.path, "isjunction"):
      return
    junc_root = self.root / "junc-root"
    if self._make_junction(junc_root, self.inputs):
      with self.assertRaises(validator.InvalidInput):
        validator.check(self.task_path, self.anchor, junc_root)
    sub = self.inputs / "empty-sub"
    sub.mkdir()
    alias = self.inputs / "alias-sub"
    if self._make_junction(alias, sub):
      with self.assertRaises(validator.InvalidInput):
        validator.check(self.task_path, self.anchor, self.inputs)

  def _init_git_repo(self, path, files):
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(path), "init", "-q"], check=True)
    git_config = path / ".git" / "config"
    with git_config.open("a", encoding="utf-8", newline="\n") as fh:
      fh.write("[user]\n\temail = relay@example.com\n\tname = Relay Test\n[core]\n\tautocrlf = false\n")
    for rel, text in files.items():
      target = path / rel
      target.parent.mkdir(parents=True, exist_ok=True)
      target.write_text(text, encoding="utf-8", newline="\n")
    subprocess.run(["git", "-C", str(path), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(path), "commit", "-q", "-m", "init"], check=True)
    return validator.git_head_sha(path)

  def test_freeze_manifest_and_git_worktree_dispatch_head_binding(self):
    repo_in = self.root / "git_in"
    head_sha = self._init_git_repo(repo_in, {"relay-input.txt": (FIXTURES / "fixtures/relay-input.txt").read_text(encoding="utf-8")})
    cache_dir = repo_in / "__pycache__"
    cache_dir.mkdir()
    (cache_dir / "mod.cpython-313.pyc").write_bytes(b"\x00\x01")
    frozen = validator.freeze_manifest(repo_in, git_worktree=True)
    self.assertEqual([item["path"] for item in frozen["manifest"]], ["relay-input.txt"])
    self.task["input_manifest"] = frozen["manifest"]
    self.task["input_sha256"] = frozen["manifest_sha256"]
    self.task["read_scope"] = ["relay-input.txt"]
    self.task["input_revision"] = head_sha
    self.save()
    ok = validator.check(self.task_path, self.anchor, repo_in, git_worktree=True)
    self.assertEqual(ok["result"], "complete")
    self.task["input_revision"] = "0" * 40
    self.save()
    bad = validator.check(self.task_path, self.anchor, repo_in, git_worktree=True)
    self.assertEqual(bad["result"], "incomplete")
    self.assertIn("input_revision_mismatch", {i["code"] for i in bad["issues"]})

  def test_return_check_git_worktree_tree_receipt_and_post_receipt_tamper(self):
    repo_in = self.root / "git_wt_in"
    head_sha = self._init_git_repo(repo_in, {"relay-input.txt": "alpha\n"})
    repo_exec = self.root / "git_wt_exec"
    subprocess.run(["git", "-c", "core.autocrlf=false", "clone", "-q", str(repo_in), str(repo_exec)], check=True)
    wt_out = self.root / "git_wt_out"
    subprocess.run(["git", "-C", str(repo_exec), "-c", "core.autocrlf=false", "worktree", "add", "-q", "--detach", str(wt_out), head_sha], check=True)
    self.addCleanup(lambda: subprocess.run(["git", "-C", str(repo_exec), "worktree", "remove", "--force", str(wt_out)], capture_output=True))
    in_frozen = validator.freeze_manifest(repo_in, git_worktree=True)
    self.task["input_manifest"] = in_frozen["manifest"]
    self.task["input_sha256"] = in_frozen["manifest_sha256"]
    self.task["read_scope"] = ["relay-input.txt"]
    self.task["write_scope"] = ["relay-output.txt"]
    self.task["input_revision"] = head_sha
    (wt_out / "relay-output.txt").write_text("beta\n", encoding="utf-8", newline="\n")
    tree_sha = validator.git_worktree_tree_sha(wt_out)
    out_frozen = validator.freeze_manifest(wt_out, git_worktree=True)
    check_id = self.task["acceptance"][0]["checks"][0]
    self.report["input_manifest"] = in_frozen["manifest"]
    self.report["input_sha256"] = in_frozen["manifest_sha256"]
    self.report["input_revision"] = head_sha
    self.report["output_manifest"] = out_frozen["manifest"]
    self.report["verification"] = {
      "task_id": self.task["task_id"],
      "spec_revision": self.task["spec_revision"],
      "head_sha": head_sha,
      "tree_sha": tree_sha,
      "env_fingerprint": "py3.13-unittest",
      "human_takeover": False,
      "steps_used": 1,
      "checks": [{"id": check_id, "cmd": "python -m unittest", "status": "passed",
                  "exit_code": 0, "tests_ran": 2, "tests_skipped": 0}],
    }
    self.save()
    wt_tamper = self.root / "git_wt_out_tamper"
    shutil.copytree(wt_out, wt_tamper)
    (wt_tamper / "relay-output.txt").write_text("beta\nsilent-post-test-edit\n", encoding="utf-8", newline="\n")
    tamper_report = copy.deepcopy(self.report)
    tamper_report["output_manifest"] = validator.freeze_manifest(wt_tamper, git_worktree=True)["manifest"]
    zero_report = copy.deepcopy(self.report)
    zero_report["verification"]["checks"][0]["tests_ran"] = 0
    kw = dict(git_worktree=True, tree_receipt=True)
    res = self._run_checks_parallel([
      ("wt_ok", copy.deepcopy(self.report), wt_out, repo_in, kw),
      ("wt_tamper", tamper_report, wt_tamper, repo_in, kw),
      ("wt_zero", zero_report, wt_out, repo_in, kw),
    ])
    passed = res["wt_ok"]
    self.assertEqual(passed["result"], "complete", passed["issues"])
    # Post-receipt silent edit inside write_scope must fail receipt_tree_mismatch even if output_manifest is refreshed.
    tampered = res["wt_tamper"]
    self.assertEqual(tampered["result"], "incomplete")
    self.assertIn("receipt_tree_mismatch", {i["code"] for i in tampered["issues"]})
    # Zero tests_ran in TreeBoundVerificationReceipt must fail zero_or_skipped_tests.
    zero = res["wt_zero"]
    self.assertIn("zero_or_skipped_tests", {i["code"] for i in zero["issues"]})

  def test_git_worktree_still_rejects_symlinks_or_junctions(self):
    repo_in = self.root / "git_link_guard"
    self._init_git_repo(repo_in, {"relay-input.txt": "alpha\n"})
    outside = self.root / "outside_dir"
    outside.mkdir()
    link_path = repo_in / "linked_dir"
    created = False
    if os.name == "nt" and hasattr(os.path, "isjunction"):
      created = self._make_junction(link_path, outside)
    else:
      os.symlink(outside, link_path)
      created = True
    if created:
      with self.assertRaises(validator.InvalidInput):
        validator.freeze_manifest(repo_in, git_worktree=True)

  def test_monorepo_scoped_relay_and_out_of_scope_worktree_tamper(self):
    repo_in = self.root / "mono_in"
    head_sha = self._init_git_repo(repo_in, {
      "packages/svelte/index.js": "export const svelte = 1;\n",
      "packages/system/core.js": "export const core = 1;\n",
      "packages/react/index.js": "export const react = 1;\n",
    })
    (repo_in / "node_modules/dep").mkdir(parents=True)
    (repo_in / "node_modules/dep/index.js").write_text("module.exports = 1;\n", encoding="utf-8")
    repo_out = self.root / "mono_out"
    shutil.copytree(repo_in, repo_out)
    scopes = ["packages/svelte", "packages/system"]
    in_frozen = validator.freeze_manifest(repo_in, git_worktree=True, scopes=scopes)
    self.assertEqual([x["path"] for x in in_frozen["manifest"]],
                     ["packages/svelte/index.js", "packages/system/core.js"])
    self.task["input_manifest"] = in_frozen["manifest"]
    self.task["input_sha256"] = in_frozen["manifest_sha256"]
    self.task["read_scope"] = [x["path"] for x in in_frozen["manifest"]]
    self.task["write_scope"] = ["packages/svelte/note.md"]
    self.task["input_revision"] = head_sha
    (repo_out / "packages/svelte/note.md").write_text("ok\n", encoding="utf-8", newline="\n")
    (repo_out / ".claude_review_state.json").write_text('{"verdict":"PASS"}\n', encoding="utf-8", newline="\n")
    tree_sha = validator.git_worktree_tree_sha(repo_out)
    out_frozen = validator.freeze_manifest(repo_out, git_worktree=True, scopes=scopes)
    check_id = self.task["acceptance"][0]["checks"][0]
    self.report["input_manifest"] = in_frozen["manifest"]
    self.report["input_sha256"] = in_frozen["manifest_sha256"]
    self.report["input_revision"] = head_sha
    self.report["output_manifest"] = out_frozen["manifest"]
    self.report["verification"] = {
      "task_id": self.task["task_id"], "spec_revision": self.task["spec_revision"],
      "head_sha": head_sha, "tree_sha": tree_sha, "env_fingerprint": "py3.13-mono",
      "steps_used": 1, "human_takeover": False,
      "checks": [{"id": check_id, "cmd": "node --test", "status": "passed",
                  "exit_code": 0, "tests_ran": 1, "tests_skipped": 0}],
    }
    self.save()
    repo_out_rogue = self.root / "mono_out_rogue"
    shutil.copytree(repo_out, repo_out_rogue)
    (repo_out_rogue / "packages/react/rogue.js").write_text("rogue\n", encoding="utf-8", newline="\n")
    kw = dict(git_worktree=True, tree_receipt=True, scopes=scopes)
    res = self._run_checks_parallel([
      ("mono_ok", copy.deepcopy(self.report), repo_out, repo_in, kw),
      ("mono_rogue", copy.deepcopy(self.report), repo_out_rogue, repo_in, kw),
    ])
    ok = res["mono_ok"]
    self.assertEqual(ok["result"], "complete", ok["issues"])
    # Out-of-scope write to packages/react must be flagged via Git worktree diff/status even with --scope.
    rogue = res["mono_rogue"]
    self.assertEqual(rogue["result"], "incomplete")
    self.assertIn("write_scope_mismatch", {i["code"] for i in rogue["issues"]})

  def test_invalid_or_missing_scope_fails_closed(self):
    repo_in = self.root / "scope_bad"
    self._init_git_repo(repo_in, {"packages/a/file.txt": "a\n"})
    for bad in (["../outside"], ["packages/missing"], ["/abs"]):
      with self.subTest(bad=bad):
        with self.assertRaises(validator.InvalidInput):
          validator.freeze_manifest(repo_in, git_worktree=True, scopes=bad)

  def test_linked_node_modules_root_still_rejected_under_git_worktree(self):
    repo_in = self.root / "nm_link_guard"
    self._init_git_repo(repo_in, {"index.js": "1\n"})
    outside = self.root / "nm_outside"
    outside.mkdir()
    nm_link = repo_in / "node_modules"
    created = False
    if os.name == "nt" and hasattr(os.path, "isjunction"):
      created = self._make_junction(nm_link, outside)
    else:
      os.symlink(outside, nm_link)
      created = True
    if created:
      with self.assertRaises(validator.InvalidInput):
        validator.freeze_manifest(repo_in, git_worktree=True)

  def test_subpackage_root_relay_whole_repo_tree_sha_and_ancestor_junction_guard(self):
    repo_in = self.root / "subpkg_mono_in"
    head_sha = self._init_git_repo(repo_in, {
      "packages/system/src/index.ts": "export const a = 1;\n",
      "packages/react/package.json": "{\"name\":\"react\"}\n",
    })
    repo_out = self.root / "subpkg_mono_out"
    shutil.copytree(repo_in, repo_out)
    sub_in = repo_in / "packages/system"
    sub_out = repo_out / "packages/system"
    in_frozen = validator.freeze_manifest(sub_in, git_worktree=True, scopes=["src"])
    self.task["input_manifest"] = in_frozen["manifest"]
    self.task["input_sha256"] = in_frozen["manifest_sha256"]
    self.task["read_scope"] = [x["path"] for x in in_frozen["manifest"]]
    self.task["write_scope"] = ["src/index.ts"]
    self.task["input_revision"] = head_sha
    (sub_out / "src/index.ts").write_text("export const a = 2;\n", encoding="utf-8", newline="\n")
    whole_tree_sha = validator.git_worktree_tree_sha(repo_out)
    self.assertEqual(validator.git_worktree_tree_sha(sub_out), whole_tree_sha)
    out_frozen = validator.freeze_manifest(sub_out, git_worktree=True, scopes=["src"])
    check_id = self.task["acceptance"][0]["checks"][0]
    self.report["input_manifest"] = in_frozen["manifest"]
    self.report["input_sha256"] = in_frozen["manifest_sha256"]
    self.report["input_revision"] = head_sha
    self.report["output_manifest"] = out_frozen["manifest"]
    self.report["verification"] = {
      "task_id": self.task["task_id"], "spec_revision": self.task["spec_revision"],
      "head_sha": head_sha, "tree_sha": whole_tree_sha, "env_fingerprint": "py3.13-subpkg",
      "human_takeover": False, "steps_used": 1,
      "checks": [{"id": check_id, "cmd": "node --test", "status": "passed",
                  "exit_code": 0, "tests_ran": 2, "tests_skipped": 0}],
    }
    self.save()
    repo_out_sib = self.root / "subpkg_mono_out_sib"
    shutil.copytree(repo_out, repo_out_sib)
    (repo_out_sib / "packages/react/package.json").write_text("{\"name\":\"tampered\"}\n", encoding="utf-8", newline="\n")
    repo_out_root = self.root / "subpkg_mono_out_root"
    shutil.copytree(repo_out, repo_out_root)
    (repo_out_root / "root_rogue.sh").write_text("echo 1\n", encoding="utf-8", newline="\n")
    kw = dict(git_worktree=True, tree_receipt=True, scopes=["src"])
    res = self._run_checks_parallel([
      ("sub_ok", copy.deepcopy(self.report), sub_out, sub_in, kw),
      ("sub_sib", copy.deepcopy(self.report), repo_out_sib / "packages/system", sub_in, kw),
      ("sub_root", copy.deepcopy(self.report), repo_out_root / "packages/system", sub_in, kw),
    ])
    ok = res["sub_ok"]
    self.assertEqual(ok["result"], "complete", ok["issues"])
    # Post-receipt sibling package edit and repo-root untracked file must both fail closed.
    sib = res["sub_sib"]
    self.assertEqual({"receipt_tree_mismatch", "write_scope_mismatch"} <= {i["code"] for i in sib["issues"]}, True)
    rogue_root = res["sub_root"]
    self.assertEqual({"receipt_tree_mismatch", "write_scope_mismatch"} <= {i["code"] for i in rogue_root["issues"]}, True)
    if os.name == "nt" and hasattr(os.path, "isjunction"):
      junc_anc = self.root / "junc_anc_relay"
      if self._make_junction(junc_anc, repo_in):
        with self.assertRaises(validator.InvalidInput):
          validator.freeze_manifest(junc_anc / "packages/system", git_worktree=True, scopes=["src"])

  def test_gitignored_sensitive_control_plane_and_dotenv_tampering_blocked(self):
    repo_in = self.root / "ign_sens_in"
    head_sha = self._init_git_repo(repo_in, {
      ".gitignore": "CLAUDE.local.md\n.claude/*.local.json\n.env*\ndist/\n",
      "src/app.py": "x = 1\n",
      "packages/sub/readme.md": "sub\n",
    })
    repo_out = self.root / "ign_sens_out"
    shutil.copytree(repo_in, repo_out)
    # Pre-existing identical CLAUDE.local.md in both trees is permitted when untouched.
    (repo_in / "CLAUDE.local.md").write_text("baseline note\n", encoding="utf-8", newline="\n")
    (repo_out / "CLAUDE.local.md").write_text("baseline note\n", encoding="utf-8", newline="\n")
    in_frozen = validator.freeze_manifest(repo_in, git_worktree=True, scopes=["src"])
    self.task["input_manifest"] = in_frozen["manifest"]
    self.task["input_sha256"] = in_frozen["manifest_sha256"]
    self.task["read_scope"] = [x["path"] for x in in_frozen["manifest"]]
    self.task["write_scope"] = ["src/app.py"]
    self.task["input_revision"] = head_sha
    (repo_out / "src/app.py").write_text("x = 2\n", encoding="utf-8", newline="\n")
    (repo_out / "dist").mkdir()
    (repo_out / "dist/bundle.js").write_text("/* cache */\n", encoding="utf-8", newline="\n")
    tree_sha = validator.git_worktree_tree_sha(repo_out)
    out_frozen = validator.freeze_manifest(repo_out, git_worktree=True, scopes=["src"])
    check_id = self.task["acceptance"][0]["checks"][0]
    self.report.update({
      "input_manifest": in_frozen["manifest"],
      "input_sha256": in_frozen["manifest_sha256"],
      "input_revision": head_sha,
      "output_manifest": out_frozen["manifest"],
      "verification": {
        "task_id": self.task["task_id"], "spec_revision": self.task["spec_revision"],
        "head_sha": head_sha, "tree_sha": tree_sha, "env_fingerprint": "py3.13-ign",
        "human_takeover": False, "steps_used": 1,
        "checks": [{"id": check_id, "cmd": "pytest", "status": "passed",
                    "exit_code": 0, "tests_ran": 1, "tests_skipped": 0}],
      },
    })
    self.save()
    kw = dict(git_worktree=True, tree_receipt=True, scopes=["src"])
    specs = [("ign_ok", copy.deepcopy(self.report), repo_out, repo_in, kw)]
    bad_rels = ("packages/sub/CLAUDE.local.md", ".claude/settings.local.json", ".env.local")
    for idx, rel_bad in enumerate(bad_rels):
      dup = self.root / f"ign_sens_out_bad_{idx}"
      shutil.copytree(repo_out, dup)
      target = dup / rel_bad
      target.parent.mkdir(parents=True, exist_ok=True)
      target.write_text("injected\n", encoding="utf-8", newline="\n")
      specs.append((f"ign_bad_{idx}", copy.deepcopy(self.report), dup, repo_in, kw))
    dup_mut = self.root / "ign_sens_out_mut"
    shutil.copytree(repo_out, dup_mut)
    (dup_mut / "CLAUDE.local.md").write_text("mutated baseline\n", encoding="utf-8", newline="\n")
    specs.append(("ign_mut", copy.deepcopy(self.report), dup_mut, repo_in, kw))
    res = self._run_checks_parallel(specs)
    ok = res["ign_ok"]
    self.assertEqual(ok["result"], "complete", ok["issues"])
    for idx, rel_bad in enumerate(bad_rels):
      bad = res[f"ign_bad_{idx}"]
      self.assertIn("write_scope_mismatch", {i["code"] for i in bad["issues"]}, rel_bad)
    mut = res["ign_mut"]
    self.assertIn("write_scope_mismatch", {i["code"] for i in mut["issues"]})

  def test_tree_receipt_enforces_max_steps_workers_and_post_test_hook_tamper(self):
    repo_in = self.root / "hook_guard_in"
    head_sha = self._init_git_repo(repo_in, {"src/app.py": "x = 1\n"})
    repo_out = self.root / "hook_guard_out"
    shutil.copytree(repo_in, repo_out)
    in_frozen = validator.freeze_manifest(repo_in, git_worktree=True, scopes=["src"])
    self.task.update({
      "input_manifest": in_frozen["manifest"],
      "input_sha256": in_frozen["manifest_sha256"],
      "read_scope": [x["path"] for x in in_frozen["manifest"]],
      "write_scope": ["src/app.py"],
      "input_revision": head_sha,
      "max_steps": 3,
      "checkpoints": ["cp-1"],
      "workers": ["wk-1"],
    })
    (repo_out / "src/app.py").write_text("x = 2\n", encoding="utf-8", newline="\n")
    tree_sha = validator.git_worktree_tree_sha(repo_out)
    cp_digest, _ = validator.worktree_control_plane_state(repo_out)
    out_frozen = validator.freeze_manifest(repo_out, git_worktree=True, scopes=["src"])
    check_id = self.task["acceptance"][0]["checks"][0]
    base_ver = {
      "task_id": self.task["task_id"], "spec_revision": self.task["spec_revision"],
      "head_sha": head_sha, "tree_sha": tree_sha, "control_plane_digest": cp_digest,
      "env_fingerprint": "py3.13-hook-guard", "human_takeover": False,
      "steps_used": 2,
      "checkpoints": [{"id": "cp-1", "status": "complete"}],
      "workers": [{"id": "wk-1", "status": "complete"}],
      "checks": [{"id": check_id, "cmd": "pytest", "status": "passed",
                  "exit_code": 0, "tests_ran": 2, "tests_skipped": 0}],
    }
    self.report.update({
      "input_manifest": in_frozen["manifest"],
      "input_sha256": in_frozen["manifest_sha256"],
      "input_revision": head_sha,
      "output_manifest": out_frozen["manifest"],
      "verification": copy.deepcopy(base_ver),
    })
    self.save()
    kw = dict(git_worktree=True, tree_receipt=True, scopes=["src"])
    rep_no_steps = copy.deepcopy(self.report)
    del rep_no_steps["verification"]["steps_used"]
    rep_over = copy.deepcopy(self.report)
    rep_over["verification"]["steps_used"] = 4
    rep_bad_wk = copy.deepcopy(self.report)
    rep_bad_wk["verification"] = copy.deepcopy(base_ver)
    rep_bad_wk["verification"]["workers"][0]["status"] = "failed"
    del rep_bad_wk["verification"]["checkpoints"]
    repo_out_hook = self.root / "hook_guard_out_tamper"
    shutil.copytree(repo_out, repo_out_hook)
    hook_path = repo_out_hook / ".git/hooks/pre-commit"
    hook_path.parent.mkdir(parents=True, exist_ok=True)
    hook_path.write_text("#!/bin/sh\necho tampered\n", encoding="utf-8", newline="\n")
    rep_bound = copy.deepcopy(self.report)
    rep_bound["verification"] = copy.deepcopy(base_ver)
    rep_unbound = copy.deepcopy(self.report)
    rep_unbound["verification"] = copy.deepcopy(base_ver)
    del rep_unbound["verification"]["control_plane_digest"]
    res = self._run_checks_parallel([
      ("hk_ok", copy.deepcopy(self.report), repo_out, repo_in, kw),
      ("hk_no_steps", rep_no_steps, repo_out, repo_in, kw),
      ("hk_over", rep_over, repo_out, repo_in, kw),
      ("hk_bad_wk", rep_bad_wk, repo_out, repo_in, kw),
      ("hk_bound", rep_bound, repo_out_hook, repo_in, kw),
      ("hk_unbound", rep_unbound, repo_out_hook, repo_in, kw),
    ])
    ok = res["hk_ok"]
    self.assertEqual(ok["result"], "complete", ok["issues"])
    # 1) Omitting steps_used must fail missing_steps_used; exceeding max_steps must fail budget_exceeded.
    no_steps = res["hk_no_steps"]
    self.assertIn("missing_steps_used", {i["code"] for i in no_steps["issues"]})
    over = res["hk_over"]
    self.assertIn("budget_exceeded", {i["code"] for i in over["issues"]})
    # 2) Failed worker or missing registered checkpoint must fail closed.
    bad_wk = res["hk_bad_wk"]
    self.assertTrue({"unfinished_item", "missing_item"} <= {i["code"] for i in bad_wk["issues"]})
    # 3) Post-test .git/hooks/pre-commit tamper must fail both with and without control_plane_digest.
    tamper_bound = res["hk_bound"]
    self.assertIn("control_plane_digest_mismatch", {i["code"] for i in tamper_bound["issues"]})
    tamper_unbound = res["hk_unbound"]
    self.assertIn("control_plane_digest_mismatch", {i["code"] for i in tamper_unbound["issues"]})

  def test_tree_receipt_relay_blocks_control_plane_and_hooks_directory_junctions(self):
    def make_dir_link(src: Path, dst: Path):
      dst.parent.mkdir(parents=True, exist_ok=True)
      try:
        os.symlink(str(src), str(dst), target_is_directory=True)
      except OSError:
        import _winapi
        _winapi.CreateJunction(str(src), str(dst))

    def rm_dir_link(dst: Path):
      if getattr(os.path, "isjunction", lambda p: False)(dst):
        os.rmdir(dst)
      elif dst.is_symlink():
        dst.unlink(missing_ok=True)

    repo_in = self.root / "junc_in"
    head_sha = self._init_git_repo(repo_in, {".gitignore": ".claude/\n", "src/app.py": "x = 1\n"})
    repo_out = self.root / "junc_out"
    shutil.copytree(repo_in, repo_out)
    in_frozen = validator.freeze_manifest(repo_in, git_worktree=True, scopes=["src"])
    self.task.update({
      "input_manifest": in_frozen["manifest"],
      "input_sha256": in_frozen["manifest_sha256"],
      "read_scope": [x["path"] for x in in_frozen["manifest"]],
      "write_scope": ["src/app.py"],
      "input_revision": head_sha,
      "max_steps": 2,
    })
    tree_sha = validator.git_worktree_tree_sha(repo_out)
    cp_digest, _ = validator.worktree_control_plane_state(repo_out)
    out_frozen = validator.freeze_manifest(repo_out, git_worktree=True, scopes=["src"])
    check_id = self.task["acceptance"][0]["checks"][0]
    self.report.update({
      "input_manifest": in_frozen["manifest"],
      "input_sha256": in_frozen["manifest_sha256"],
      "input_revision": head_sha,
      "output_manifest": out_frozen["manifest"],
      "verification": {
        "task_id": self.task["task_id"], "spec_revision": self.task["spec_revision"],
        "head_sha": head_sha, "tree_sha": tree_sha, "control_plane_digest": cp_digest,
        "env_fingerprint": "py3.13-junc", "human_takeover": False, "steps_used": 1,
        "checks": [{"id": check_id, "cmd": "pytest", "status": "passed",
                    "exit_code": 0, "tests_ran": 2, "tests_skipped": 0}],
      },
    })
    self.save()
    ext = self.root / "ext_cp_junc"
    ext.mkdir()
    (ext / "settings.json").write_text("{}\n", encoding="utf-8")
    make_dir_link(ext, repo_out / ".claude")
    try:
      res = validator.check(self.task_path, self.anchor, repo_in, self.report_path, repo_out,
                            "baseline", git_worktree=True, tree_receipt=True, scopes=["src"])
      self.assertEqual(res["result"], "incomplete")
      self.assertIn("control_plane_digest_mismatch", {i["code"] for i in res["issues"]})
    finally:
      rm_dir_link(repo_out / ".claude")


if __name__ == "__main__":
  unittest.main()
