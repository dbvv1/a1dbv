"""Synthetic record tests; no model, network, or evidence commands are used."""

import copy
import errno
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = importlib.util.spec_from_file_location("validate_task", ROOT / "scripts/validate_task.py")
validator = importlib.util.module_from_spec(MODULE)
MODULE.loader.exec_module(validator)
FIXTURES = ROOT / "templates/long-task"


class ValidationTests(unittest.TestCase):
  def setUp(self):
    self.spec = validator.read_json(FIXTURES / "task.example.json")
    self.report = validator.read_json(FIXTURES / "fixtures/report.passing.json")

  def codes(self):
    return {item["code"] for item in validator.validate(self.spec, self.report)["issues"]}

  def test_passing_and_at_budget_boundary(self):
    self.assertEqual(self.report["steps_used"], self.spec["max_steps"])
    self.assertEqual(validator.validate(self.spec, self.report)["result"], "complete")

  def test_false_completion_fixture(self):
    self.report = validator.read_json(FIXTURES / "fixtures/report.false-complete.json")
    self.assertEqual(self.codes(), {"stop_not_completion", "stale_evidence",
                                  "check_not_passed", "missing_check", "unfinished_item"})

  def test_missing_acceptance_and_check(self):
    self.report["checks"] = self.report["checks"][:1]
    issues = validator.validate(self.spec, self.report)["issues"]
    self.assertEqual(sum(i["code"] == "missing_check" for i in issues), 2)
    self.assertTrue(any("AC-2" in i["message"] for i in issues))

  def test_cannot_move_check_to_other_acceptance(self):
    self.report["checks"][0]["acceptance_id"] = "AC-2"
    self.assertIn("acceptance_mismatch", self.codes())

  def test_duplicate_ids(self):
    for area in ("acceptance", "checks", "workers", "checkpoints"):
      with self.subTest(area=area):
        spec, report = copy.deepcopy(self.spec), copy.deepcopy(self.report)
        target = spec if area == "acceptance" else report
        target[area].append(copy.deepcopy(target[area][0]))
        with self.assertRaises(validator.InvalidInput):
          validator.validate(spec, report)
    self.spec["acceptance"][1]["checks"].append("empty-page")
    with self.assertRaises(validator.InvalidInput):
      validator.validate(self.spec, self.report)

  def test_every_nonpass_check_status(self):
    for status in ("failed", "blocked", "not_run"):
      with self.subTest(status=status):
        self.report["checks"][0]["status"] = status
        self.assertIn("check_not_passed", self.codes())

  def test_unknown_status_and_malformed_types(self):
    cases = [
      ("checks", None), ("checks", {}), ("workers", "none"),
      ("checkpoints", [False]), ("steps_used", True), ("steps_used", -1),
      ("steps_used", 1.5), ("status", "success"), ("status", []),
      ("stop_reason", "done"), ("revision", " ")
    ]
    for key, value in cases:
      with self.subTest(key=key, value=value):
        report = copy.deepcopy(self.report)
        report[key] = value
        with self.assertRaises(validator.InvalidInput):
          validator.validate(self.spec, report)
    for key, value in [("status", "skipped"), ("evidence", None),
                       ("id", []), ("acceptance_id", 1)]:
      with self.subTest(check_key=key):
        report = copy.deepcopy(self.report)
        report["checks"][0][key] = value
        with self.assertRaises(validator.InvalidInput):
          validator.validate(self.spec, report)

  def test_malformed_spec(self):
    for key, value in [("acceptance", []), ("acceptance", {}), ("workers", None),
                       ("max_steps", True), ("max_steps", 0)]:
      with self.subTest(key=key):
        spec = copy.deepcopy(self.spec)
        spec[key] = value
        with self.assertRaises(validator.InvalidInput):
          validator.validate(spec, self.report)
    self.spec["acceptance"][0]["checks"] = []
    with self.assertRaises(validator.InvalidInput):
      validator.validate(self.spec, self.report)

  def test_missing_and_stale_evidence(self):
    del self.report["checks"][0]["evidence"]
    self.report["checks"][1]["evidence"]["revision"] = "old"
    self.assertEqual(self.codes(), {"missing_evidence", "stale_evidence"})

  def test_run_and_contract_mismatch(self):
    self.report.update(task_id="another", spec_revision="old", status="running")
    self.assertEqual(self.codes(), {"spec_mismatch", "run_incomplete"})

  def test_workers_checkpoints_omitted_or_unfinished(self):
    for key in ("workers", "checkpoints"):
      for status in ("running", "blocked", "failed", "not_run"):
        with self.subTest(key=key, status=status):
          self.report[key][0]["status"] = status
          self.assertIn("unfinished_item", self.codes())
      del self.report[key]
      self.assertIn("missing_item", self.codes())

  def test_unregistered_ids(self):
    self.report["workers"].append({"id": "new-worker", "status": "complete"})
    self.report["checks"][0]["id"] = "invented-check"
    self.assertEqual(self.codes(), {"unregistered_item", "unknown_check", "missing_check"})

  def test_budget_stop_not_completion_and_overrun(self):
    self.report["stop_reason"] = "budget_exhausted"
    self.assertEqual(self.codes(), {"stop_not_completion"})
    self.report["steps_used"] += 1
    self.assertIn("budget_exceeded", self.codes())
    del self.report["steps_used"]
    with self.assertRaises(validator.InvalidInput):
      self.codes()

  def test_optional_ceremony_and_reference_not_executed(self):
    for key in ("workers", "checkpoints"):
      del self.spec[key]
      del self.report[key]
    del self.spec["max_steps"]
    del self.report["steps_used"]
    self.report["checks"][0]["evidence"]["ref"] = "$(this-is-not-a-command)"
    self.assertEqual(self.codes(), set())

  def test_unknown_fields_rejected(self):
    self.report["command"] = "do not execute"
    with self.assertRaises(validator.InvalidInput):
      self.codes()

  def assert_cli_json(self, spec, report, encoding, code):
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/validate_task.py"),
                           str(spec), str(report)], capture_output=True, check=False,
                          env=dict(os.environ, PYTHONIOENCODING=encoding))
    self.assertEqual(proc.returncode, code, proc.stderr)
    self.assertEqual(proc.stderr, b"")
    # Inspect raw bytes so the parent's locale cannot hide an encoding failure.
    result = json.loads(proc.stdout.decode("ascii"))
    self.assertEqual(result["scope"], "record_consistency_only")
    return result

  def test_cli_complete_unicode_input_is_ascii_safe(self):
    self.spec["task_id"] = self.report["task_id"] = "任务-🧪"
    with tempfile.TemporaryDirectory() as tmp:
      spec = Path(tmp) / "规格-🧪.json"
      report = Path(tmp) / "报告-🧪.json"
      spec.write_text(json.dumps(self.spec, ensure_ascii=False), encoding="utf-8")
      report.write_text(json.dumps(self.report, ensure_ascii=False), encoding="utf-8")
      for encoding in ("utf-8", "gbk", "ascii"):
        with self.subTest(encoding=encoding):
          result = self.assert_cli_json(spec, report, encoding, 0)
          self.assertEqual(result, {"result": "complete", "issues": [],
                                    "scope": "record_consistency_only"})

  def test_cli_incomplete_unicode_diagnostic_is_ascii_safe(self):
    check_id = "检查-🧪"
    self.spec["acceptance"][0]["checks"][0] = check_id
    self.report["checks"][0].update(id=check_id, status="failed")
    with tempfile.TemporaryDirectory() as tmp:
      spec = Path(tmp) / "规格-🧪.json"
      report = Path(tmp) / "报告-🧪.json"
      spec.write_text(json.dumps(self.spec, ensure_ascii=False), encoding="utf-8")
      report.write_text(json.dumps(self.report, ensure_ascii=False), encoding="utf-8")
      for encoding in ("utf-8", "gbk", "ascii"):
        with self.subTest(encoding=encoding):
          result = self.assert_cli_json(spec, report, encoding, 1)
          self.assertEqual(result["result"], "incomplete")
          self.assertEqual(result["issues"], [{"code": "check_not_passed",
                           "path": "report.checks[0].status",
                           "message": f"Check {check_id} is failed"}])

  def test_cli_invalid_unicode_diagnostic_is_ascii_safe(self):
    field = "未知-🧪"
    with tempfile.TemporaryDirectory() as tmp:
      missing = Path(tmp) / "缺失-🧪.json"
      invalid = Path(tmp) / "无效-🧪.json"
      invalid.write_text(json.dumps({**self.spec, field: True}, ensure_ascii=False),
                         encoding="utf-8")
      duplicate = Path(tmp) / "重复-🧪.json"
      duplicate.write_text(f'{{"{field}": 1, "{field}": 2}}', encoding="utf-8")
      spec = FIXTURES / "task.example.json"
      report = FIXTURES / "fixtures/report.passing.json"
      cases = [(missing, report, None), (spec, missing, None),
               (invalid, report, f"spec: unknown fields {field}"),
               (duplicate, report, f"JSON: duplicate object key {field!r}")]
      for encoding in ("utf-8", "gbk", "ascii"):
        for spec_path, report_path, message in cases:
          with self.subTest(encoding=encoding, spec=spec_path, report=report_path):
            result = self.assert_cli_json(spec_path, report_path, encoding, 2)
            self.assertEqual(result["result"], "invalid")
            self.assertEqual(len(result["issues"]), 1)
            issue = result["issues"][0]
            self.assertEqual((issue["code"], issue["path"]), ("invalid_input", "input"))
            if message is None:
              self.assertIn(repr(str(missing)), issue["message"])
              self.assertIn(os.strerror(errno.ENOENT), issue["message"])
            else:
              self.assertEqual(issue["message"], message)

  def test_cli_exit_codes_and_json(self):
    for name, code, result in [("report.passing.json", 0, "complete"),
                               ("report.false-complete.json", 1, "incomplete")]:
      proc = subprocess.run([sys.executable, str(ROOT / "scripts/validate_task.py"),
                             str(FIXTURES / "task.example.json"),
                             str(FIXTURES / "fixtures" / name)],
                            capture_output=True, text=True, check=False)
      self.assertEqual(proc.returncode, code, proc.stderr)
      self.assertEqual(json.loads(proc.stdout)["result"], result)
    with tempfile.TemporaryDirectory() as tmp:
      path = Path(tmp) / "bad.json"
      for content in ('{"x":1,"x":2}', '{"x":NaN}', '[', 'null', '\xff'):
        path.write_bytes(content.encode("latin-1"))
        proc = subprocess.run([sys.executable, str(ROOT / "scripts/validate_task.py"),
                               str(FIXTURES / "task.example.json"), str(path)],
                              capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["result"], "invalid")

  def test_cli_utf8_bom_complete_and_incomplete(self):
    with tempfile.TemporaryDirectory() as tmp:
      spec = Path(tmp) / "spec-bom.json"
      passing = Path(tmp) / "pass-bom.json"
      failing = Path(tmp) / "fail-bom.json"
      spec.write_bytes(b"\xef\xbb\xbf" + (FIXTURES / "task.example.json").read_bytes().replace(b"\n", b"\r\n"))
      passing.write_bytes(b"\xef\xbb\xbf" + (FIXTURES / "fixtures/report.passing.json").read_bytes().replace(b"\n", b"\r\n"))
      failing.write_bytes(b"\xef\xbb\xbf" + (FIXTURES / "fixtures/report.false-complete.json").read_bytes())
      res_ok = self.assert_cli_json(spec, passing, "utf-8", 0)
      self.assertEqual(res_ok["result"], "complete")
      res_bad = self.assert_cli_json(spec, failing, "utf-8", 1)
      self.assertEqual(res_bad["result"], "incomplete")
      self.assertIn("stale_evidence", {i["code"] for i in res_bad["issues"]})

  def test_tree_receipt_complete_incomplete_and_invalid(self):
    wave_spec = {
      "task_id": "wave-bridge-1",
      "spec_revision": "v1",
      "acceptance": [
        {"id": "AC-1", "description": "Unit suite", "checks": ["unit_tests"]},
        {"id": "AC-2", "description": "Consumer smoke", "checks": ["consumer_smoke"]},
      ],
    }
    good_receipt = {
      "task_id": "wave-bridge-1",
      "head_sha": "a" * 40,
      "tree_sha": "b" * 40,
      "env_fingerprint": "py3.13-win32",
      "human_takeover": False,
      "checks": [
        {"id": "unit_tests", "cmd": "python -m unittest", "status": "passed", "exit_code": 0, "tests_ran": 42, "tests_skipped": 0},
        {"id": "consumer_smoke", "cmd": "python smoke.py", "status": "passed", "exit_code": 0, "tests_ran": 3, "tests_skipped": 0},
      ],
    }
    self.assertEqual(validator.validate_tree_receipt(wave_spec, good_receipt)["result"], "complete")

    # Registered checkpoints/workers/max_steps cannot be silently bypassed by a wave tree receipt
    ceremony_res = validator.validate_tree_receipt(self.spec, {
      **good_receipt,
      "task_id": self.spec["task_id"],
    })
    self.assertEqual(ceremony_res["result"], "incomplete")
    self.assertTrue({"missing_item", "missing_steps_used"} <= {i["code"] for i in ceremony_res["issues"]})

    # Takeover active, zero/skipped tests, failed check, unknown check, missing check, and spec_revision mismatch
    bad_receipt = {
      **good_receipt,
      "spec_revision": "v0-stale",
      "human_takeover": True,
      "checks": [
        {"id": "unit_tests", "cmd": "pytest", "status": "passed", "exit_code": 0, "tests_ran": 10, "tests_skipped": 1},
        {"id": "extra_check", "cmd": "pytest", "status": "failed", "exit_code": 1, "tests_ran": 0, "tests_skipped": 0},
      ],
    }
    bad_res = validator.validate_tree_receipt(wave_spec, bad_receipt)
    self.assertEqual(bad_res["result"], "incomplete")
    self.assertEqual(
      {i["code"] for i in bad_res["issues"]},
      {"spec_mismatch", "human_takeover_active", "zero_or_skipped_tests", "unknown_check", "check_not_passed", "missing_check"},
    )

    # Malformed fields raise InvalidInput (including boolean exit_code, short env_fingerprint, bad hex SHA)
    for patch in [
      {"tree_sha": "not-a-sha"},
      {"env_fingerprint": "short"},
      {"human_takeover": "false"},
      {"checks": []},
    ]:
      with self.assertRaises(validator.InvalidInput):
        validator.validate_tree_receipt(wave_spec, {**good_receipt, **patch})
    bool_ec = copy.deepcopy(good_receipt)
    bool_ec["checks"][0]["exit_code"] = True
    with self.assertRaises(validator.InvalidInput):
      validator.validate_tree_receipt(wave_spec, bool_ec)

    # CLI --tree-receipt exit codes (0 complete, 1 incomplete, 2 invalid)
    with tempfile.TemporaryDirectory() as tmp:
      sp = Path(tmp) / "spec.json"
      ok_p = Path(tmp) / "ok.json"
      inc_p = Path(tmp) / "inc.json"
      inv_p = Path(tmp) / "inv.json"
      sp.write_text(json.dumps(wave_spec), encoding="utf-8")
      ok_p.write_text(json.dumps(good_receipt), encoding="utf-8")
      inc_p.write_text(json.dumps(bad_receipt), encoding="utf-8")
      inv_p.write_text(json.dumps({**good_receipt, "head_sha": "123"}), encoding="utf-8")
      for path, expected_rc in ((ok_p, 0), (inc_p, 1), (inv_p, 2)):
        proc = subprocess.run(
          [sys.executable, str(ROOT / "scripts/validate_task.py"), "--tree-receipt", str(sp), str(path)],
          capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, expected_rc, proc.stderr)

  def test_tree_receipt_optional_ceremony_and_budget_fields(self):
    req_checks = [cid for acc in self.spec["acceptance"] for cid in acc["checks"]]
    receipt = {
      "task_id": self.spec["task_id"],
      "spec_revision": self.spec["spec_revision"],
      "head_sha": "a" * 40,
      "tree_sha": "b" * 40,
      "env_fingerprint": "py3.13-ceremony",
      "human_takeover": False,
      "checks": [
        {"id": cid, "cmd": "python -m unittest", "status": "passed", "exit_code": 0, "tests_ran": 2, "tests_skipped": 0}
        for cid in req_checks
      ],
      "checkpoints": [{"id": cp, "status": "complete"} for cp in self.spec["checkpoints"]],
      "workers": [{"id": wk, "status": "complete"} for wk in self.spec["workers"]],
      "steps_used": self.spec["max_steps"],
    }
    res = validator.validate_tree_receipt(self.spec, receipt)
    self.assertEqual(res["result"], "complete", res["issues"])
    bad = copy.deepcopy(receipt)
    bad["steps_used"] = self.spec["max_steps"] + 1
    bad["workers"][0]["status"] = "running"
    bad["checkpoints"].append({"id": "extra-cp", "status": "complete"})
    bad_res = validator.validate_tree_receipt(self.spec, bad)
    self.assertEqual(bad_res["result"], "incomplete")
    self.assertTrue({"budget_exceeded", "unfinished_item", "unregistered_item"} <= {i["code"] for i in bad_res["issues"]})

  def test_tree_receipt_worktree_live_head_and_tree_binding(self):
    with tempfile.TemporaryDirectory() as tmp:
      wt = Path(tmp) / "repo"
      wt.mkdir()
      subprocess.run(["git", "-C", str(wt), "init", "-q"], check=True)
      subprocess.run(["git", "-C", str(wt), "config", "user.email", "task@example.com"], check=True)
      subprocess.run(["git", "-C", str(wt), "config", "user.name", "Task Gate"], check=True)
      subprocess.run(["git", "-C", str(wt), "config", "core.autocrlf", "false"], check=True)
      (wt / "app.py").write_text("X = 1\n", encoding="utf-8", newline="\n")
      subprocess.run(["git", "-C", str(wt), "add", "app.py"], check=True)
      subprocess.run(["git", "-C", str(wt), "commit", "-q", "-m", "init"], check=True)
      (wt / "app.py").write_text("X = 2\n", encoding="utf-8", newline="\n")
      head_sha, tree_sha = validator.git_worktree_head_and_tree(wt)
      spec = {"task_id": "t-wt", "spec_revision": "r1", "acceptance": [{"id": "AC-1", "description": "d", "checks": ["c1"]}]}
      receipt = {
        "task_id": "t-wt", "spec_revision": "r1", "head_sha": head_sha, "tree_sha": tree_sha,
        "env_fingerprint": "py3.13-git", "human_takeover": False,
        "checks": [{"id": "c1", "cmd": "pytest", "status": "passed", "exit_code": 0, "tests_ran": 1, "tests_skipped": 0}],
      }
      ok = validator.validate_tree_receipt(spec, receipt, worktree=wt)
      self.assertEqual(ok["result"], "complete")
      self.assertEqual(ok["scope"], "record_consistency_and_worktree_tree_binding")
      (wt / ".claude_review_state.json").write_text('{"reviewed": true}\n', encoding="utf-8")
      ok_with_stop_hook = validator.validate_tree_receipt(spec, receipt, worktree=wt)
      self.assertEqual(ok_with_stop_hook["result"], "complete")
      (wt / ".claude_review_state.json").unlink()
      (wt / "app.py").write_text("X = 3\n", encoding="utf-8", newline="\n")
      tampered = validator.validate_tree_receipt(spec, receipt, worktree=wt)
      self.assertIn("tree_sha_mismatch", {i["code"] for i in tampered["issues"]})
      (wt / "app.py").write_text("X = 2\n", encoding="utf-8", newline="\n")
      bad_head = {**receipt, "head_sha": "0" * 40}
      hm = validator.validate_tree_receipt(spec, bad_head, worktree=wt)
      self.assertIn("head_sha_mismatch", {i["code"] for i in hm["issues"]})

      # Monorepo subpackage --worktree anchors whole-repo tree_sha & catches root/sibling tampering + intermediate junction
      sub = wt / "packages" / "sub"
      sub.mkdir(parents=True)
      (sub / "mod.py").write_text("M = 1\n", encoding="utf-8", newline="\n")
      sub_head, sub_tree = validator.git_worktree_head_and_tree(sub)
      self.assertEqual(sub_head, head_sha)
      sub_receipt = {**receipt, "tree_sha": sub_tree}
      self.assertEqual(validator.validate_tree_receipt(spec, sub_receipt, worktree=sub)["result"], "complete")
      (wt / "UNVERIFIED_ROOT.py").write_text("BAD = 1\n", encoding="utf-8", newline="\n")
      root_tamper = validator.validate_tree_receipt(spec, sub_receipt, worktree=sub)
      self.assertIn("tree_sha_mismatch", {i["code"] for i in root_tamper["issues"]})
      (wt / "UNVERIFIED_ROOT.py").unlink()

      # Gitignored control-plane / secret post-test tampering & control_plane_digest validation
      (wt / ".gitignore").write_text("CLAUDE.local.md\n.env.test\n", encoding="utf-8", newline="\n")
      gi_head, gi_tree = validator.git_worktree_head_and_tree(wt)
      gi_cp, gi_ignored = validator.worktree_control_plane_state(wt)
      self.assertEqual(gi_ignored, [])
      gi_rcpt = {**receipt, "head_sha": gi_head, "tree_sha": gi_tree, "control_plane_digest": gi_cp}
      self.assertEqual(validator.validate_tree_receipt(spec, gi_rcpt, worktree=wt)["result"], "complete")
      with self.assertRaises(validator.InvalidInput):
        validator.validate_tree_receipt(spec, {**gi_rcpt, "control_plane_digest": "bad-hex"}, worktree=wt)
      (sub / "CLAUDE.local.md").write_text("override rules\n", encoding="utf-8", newline="\n")
      (wt / ".env.test").write_text("API_KEY=post_test\n", encoding="utf-8", newline="\n")
      cp_tamper = validator.validate_tree_receipt(spec, gi_rcpt, worktree=sub)
      self.assertEqual(cp_tamper["result"], "incomplete")
      self.assertIn("control_plane_digest_mismatch", {i["code"] for i in cp_tamper["issues"]})
      legacy_rcpt = {k: v for k, v in gi_rcpt.items() if k != "control_plane_digest"}
      legacy_tamper = validator.validate_tree_receipt(spec, legacy_rcpt, worktree=sub)
      self.assertEqual(legacy_tamper["result"], "incomplete")
      self.assertIn("untracked_ignored_control_plane", {i["code"] for i in legacy_tamper["issues"]})
      (sub / "CLAUDE.local.md").unlink()
      (wt / ".env.test").unlink()

      junc_parent = Path(tmp) / "junc_parent"
      if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(wt), str(junc_parent))
        try:
          with self.assertRaises(validator.InvalidInput):
            validator.validate_tree_receipt(spec, sub_receipt, worktree=junc_parent / "packages" / "sub")
        finally:
          os.rmdir(junc_parent)
      else:
        os.symlink(str(wt), str(junc_parent), target_is_directory=True)
        try:
          with self.assertRaises(validator.InvalidInput):
            validator.validate_tree_receipt(spec, sub_receipt, worktree=junc_parent / "packages" / "sub")
        finally:
          junc_parent.unlink()

  def test_tree_receipt_missing_worktree_and_control_plane_edges(self):
    spec = {"task_id": "t-edge", "spec_revision": "r1",
            "acceptance": [{"id": "AC-1", "description": "d", "checks": ["c1"]}]}
    rcpt = {
      "task_id": "t-edge", "spec_revision": "r1",
      "head_sha": "a" * 40, "tree_sha": "b" * 40,
      "control_plane_digest": "c" * 64,
      "env_fingerprint": "py3.13-edge", "human_takeover": False,
      "checks": [{"id": "c1", "cmd": "pytest", "status": "passed",
                  "exit_code": 0, "tests_ran": 2, "tests_skipped": 0}],
    }
    self.assertEqual(validator.validate_tree_receipt(spec, rcpt)["result"], "complete")
    with self.assertRaises(validator.InvalidInput):
      validator.validate_tree_receipt(spec, {**rcpt, "control_plane_digest": 123})
    with tempfile.TemporaryDirectory() as tmp:
      missing_wt = Path(tmp) / "nonexistent_worktree"
      with self.assertRaises(validator.InvalidInput):
        validator.validate_tree_receipt(spec, rcpt, worktree=missing_wt)

  def test_verify_evidence_checks_presence_and_blocks_traversal(self):
    with tempfile.TemporaryDirectory() as tmp:
      ev = Path(tmp) / "ev"
      (ev / "logs").mkdir(parents=True)
      spec = {"task_id": "t-ev", "spec_revision": "r1", "acceptance": [{"id": "AC-1", "description": "d", "checks": ["c1"]}]}
      report = {
        "task_id": "t-ev", "spec_revision": "r1", "revision": "rev-1",
        "status": "complete", "stop_reason": "completed",
        "checks": [{"id": "c1", "acceptance_id": "AC-1", "status": "passed",
                    "evidence": {"revision": "rev-1", "ref": "logs/run.log"}}],
      }
      miss = validator.validate(spec, report, verify_evidence=ev)
      self.assertEqual(miss["result"], "incomplete")
      self.assertIn("missing_evidence_artifact", {i["code"] for i in miss["issues"]})
      (ev / "logs/run.log").write_text("ok\n", encoding="utf-8")
      ok = validator.validate(spec, report, verify_evidence=ev)
      self.assertEqual(ok["result"], "complete")
      self.assertEqual(ok["scope"], "record_consistency_and_evidence_presence")
      report["checks"][0]["evidence"]["ref"] = "../escape.log"
      with self.assertRaises(validator.InvalidInput):
        validator.validate(spec, report, verify_evidence=ev)

  def test_read_json_rejects_oversize_and_links(self):
    with tempfile.TemporaryDirectory() as tmp:
      big = Path(tmp) / "big.json"
      big.write_text('{"x":"' + ("a" * (validator.MAX_JSON + 10)) + '"}', encoding="utf-8")
      with self.assertRaises(validator.InvalidInput):
        validator.read_json(big)
      real_dir = Path(tmp) / "real_records"
      (real_dir / "ev").mkdir(parents=True)
      (real_dir / "ev" / "ok.log").write_text("ok\n", encoding="utf-8")
      spec_p = real_dir / "spec.json"
      rep_p = real_dir / "rep.json"
      spec_obj = {"task_id": "t-junc", "spec_revision": "r1",
                  "acceptance": [{"id": "AC-1", "description": "d", "checks": ["c1"]}]}
      rep_obj = {"task_id": "t-junc", "spec_revision": "r1", "revision": "rev1",
                 "status": "complete", "stop_reason": "completed",
                 "checks": [{"id": "c1", "acceptance_id": "AC-1", "status": "passed",
                             "evidence": {"revision": "rev1", "ref": "ok.log"}}]}
      spec_p.write_text(json.dumps(spec_obj), encoding="utf-8")
      rep_p.write_text(json.dumps(rep_obj), encoding="utf-8")
      self.assertEqual(validator.validate(validator.read_json(spec_p), validator.read_json(rep_p),
                                          verify_evidence=real_dir / "ev")["result"], "complete")
      link_dir = Path(tmp) / "link_records"
      if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(real_dir), str(link_dir))
        try:
          with self.assertRaises(validator.InvalidInput):
            validator.read_json(link_dir / "spec.json")
          with self.assertRaises(validator.InvalidInput):
            validator.validate(spec_obj, rep_obj, verify_evidence=link_dir / "ev")
        finally:
          os.rmdir(link_dir)
      else:
        os.symlink(str(real_dir), str(link_dir), target_is_directory=True)
        try:
          with self.assertRaises(validator.InvalidInput):
            validator.read_json(link_dir / "spec.json")
          with self.assertRaises(validator.InvalidInput):
            validator.validate(spec_obj, rep_obj, verify_evidence=link_dir / "ev")
        finally:
          link_dir.unlink()

  def test_tree_receipt_detects_control_plane_and_hooks_directory_links(self):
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

    with tempfile.TemporaryDirectory() as tmp:
      repo = Path(tmp) / "repo"
      ext = Path(tmp) / "external_cp"
      repo.mkdir()
      ext.mkdir()
      (ext / "post-checkout").write_text("#!/bin/sh\necho tamper\n", encoding="utf-8")
      subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
      (repo / ".gitignore").write_text(".claude/\n", encoding="utf-8")
      (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
      subprocess.run(["git", "-C", str(repo), "add", ".gitignore", "app.py"], check=True)
      subprocess.run(["git", "-C", str(repo), "-c", "user.name=T", "-c", "user.email=t@users.noreply.github.com",
                      "commit", "-q", "-m", "init"], check=True)
      wt = Path(tmp) / "wt"
      subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "--detach", str(wt), "HEAD"], check=True)
      try:
        head_sha, tree_sha = validator.git_worktree_head_and_tree(wt)
        cp_clean, ign_clean = validator.worktree_control_plane_state(wt)
        self.assertEqual(ign_clean, [])
        spec = {"task_id": "t-cp-link", "spec_revision": "r1",
                "acceptance": [{"id": "A1", "description": "d", "checks": ["unit"]}]}
        rcpt = {
          "task_id": "t-cp-link", "spec_revision": "r1",
          "head_sha": head_sha, "tree_sha": tree_sha,
          "control_plane_digest": cp_clean, "env_fingerprint": "py3.13-test",
          "human_takeover": False,
          "checks": [{"id": "unit", "cmd": "pytest", "status": "passed",
                      "exit_code": 0, "tests_ran": 2, "tests_skipped": 0}],
        }
        self.assertEqual(validator.validate_tree_receipt(spec, rcpt, worktree=wt)["result"], "complete")
        make_dir_link(ext, wt / ".claude")
        try:
          res_cp = validator.validate_tree_receipt(spec, rcpt, worktree=wt)
          self.assertEqual(res_cp["result"], "incomplete")
          codes_cp = {i["code"] for i in res_cp["issues"]}
          self.assertIn("control_plane_digest_mismatch", codes_cp)
          self.assertIn("untracked_ignored_control_plane", codes_cp)
        finally:
          rm_dir_link(wt / ".claude")
        wt_gdir = Path(subprocess.check_output(
          ["git", "-C", str(wt), "rev-parse", "--path-format=absolute", "--git-dir"], text=True
        ).strip())
        make_dir_link(ext, wt_gdir / "hooks")
        try:
          res_hk = validator.validate_tree_receipt(spec, rcpt, worktree=wt)
          self.assertEqual(res_hk["result"], "incomplete")
          self.assertIn("control_plane_digest_mismatch", {i["code"] for i in res_hk["issues"]})
        finally:
          rm_dir_link(wt_gdir / "hooks")
      finally:
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)], capture_output=True)


if __name__ == "__main__":
  unittest.main()
