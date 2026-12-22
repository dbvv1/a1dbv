"""Copy documented standalone bundles; check local links, not client loading."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
GENERIC_FILES = (
  "AGENTS.md", "CLAUDE.md", ".claude/skills/task-decisions/SKILL.md",
)


class TemplatePortabilityTests(unittest.TestCase):
  def copy_minimal(self, target):
    for relative in GENERIC_FILES:
      destination = target / relative
      destination.parent.mkdir(parents=True, exist_ok=True)
      shutil.copy2(ROOT / "templates/generic" / relative, destination)

  def check(self, target):
    result = subprocess.run(
      [sys.executable, str(ROOT / "scripts/check_repo.py"), "--root", str(target)],
      cwd=target, capture_output=True, text=True, encoding="utf-8",
    )
    return result.returncode, json.loads(result.stdout)

  def test_generic_minimal_bundle_in_empty_project(self):
    with tempfile.TemporaryDirectory() as directory:
      target = Path(directory)
      self.copy_minimal(target)
      self.assertEqual(set(GENERIC_FILES), {
        p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()
      })
      code, report = self.check(target)
      self.assertEqual(0, code, report)
      self.assertEqual(3, report["checked_files"])
      self.assertEqual([], report["errors"])

  def test_missing_minimal_skill_is_rejected(self):
    with tempfile.TemporaryDirectory() as directory:
      target = Path(directory)
      self.copy_minimal(target)
      (target / GENERIC_FILES[2]).unlink()
      code, report = self.check(target)
      self.assertEqual(1, code, report)
      self.assertTrue(any("missing link target" in e and "task-decisions" in e
                          for e in report["errors"]), report)

  def test_fixed_delivery_and_reviewer_are_copyable(self):
    with tempfile.TemporaryDirectory() as directory:
      target = Path(directory)
      for relative in ("fixed-delivery-review.md", ".claude/agents/code-reviewer.md", ".claude/agents/verifier.md"):
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "templates/generic" / relative, destination)
      code, report = self.check(target)
      self.assertEqual(0, code, report)
      self.assertEqual(3, report["checked_files"])
      self.assertEqual([], report["errors"])

  def test_codex_config_and_reviewer_role_are_copyable(self):
    with tempfile.TemporaryDirectory() as directory:
      target = Path(directory)
      (target / ".codex/agents").mkdir(parents=True, exist_ok=True)
      shutil.copy2(ROOT / "templates/codex/.codex/config.toml.example", target / ".codex/config.toml")
      shutil.copy2(ROOT / "templates/codex/.codex/agents/a1dbv_reviewer.toml", target / ".codex/agents/a1dbv_reviewer.toml")
      code, report = self.check(target)
      self.assertEqual(0, code, report)
      self.assertEqual(2, report["checked_files"])
      self.assertEqual([], report["errors"])

  def test_each_generic_skill_is_independently_copyable(self):
    for name in ("explore-frontier", "handoff", "spec-interview", "task-decisions", "write-task-guide"):
      with self.subTest(skill=name), tempfile.TemporaryDirectory() as directory:
        target = Path(directory)
        destination = target / ".claude/skills" / name
        shutil.copytree(ROOT / "templates/generic/.claude/skills" / name, destination)
        code, report = self.check(target)
        self.assertEqual(0, code, report)
        self.assertGreater(report["checked_files"], 0)
        self.assertEqual([], report["errors"])

  def test_each_codex_skill_is_independently_copyable(self):
    for name in ("checkpoint-resume", "verify-completion"):
      with self.subTest(skill=name), tempfile.TemporaryDirectory() as directory:
        target = Path(directory)
        destination = target / ".agents/skills" / name
        shutil.copytree(ROOT / "templates/codex/.agents/skills" / name, destination)
        code, report = self.check(target)
        self.assertEqual(0, code, report)
        self.assertGreater(report["checked_files"], 0)
        self.assertEqual([], report["errors"])

  def test_repository_relative_reference_is_rejected_after_copy(self):
    with tempfile.TemporaryDirectory() as directory:
      target = Path(directory)
      destination = target / ".agents/skills/verify-completion"
      shutil.copytree(ROOT / "templates/codex/.agents/skills/verify-completion", destination)
      skill = destination / "SKILL.md"
      with skill.open("a", encoding="utf-8") as stream:
        stream.write("\n[repository-only reference](../../../../../experiments/release-title-roundtrip/README.md)\n")
      code, report = self.check(target)
      self.assertEqual(1, code, report)
      self.assertTrue(any("link escapes repository" in e and "release-title-roundtrip" in e
                          for e in report["errors"]), report)

  def test_full_standalone_generic_and_codex_bundle_merges_cleanly(self):
    with tempfile.TemporaryDirectory() as directory:
      target = Path(directory)
      generic = ROOT / "templates/generic"
      for src in sorted(generic.rglob("*")):
        if not src.is_file():
          continue
        rel = src.relative_to(generic).as_posix()
        if rel == "git-object-delivery.md":
          continue
        dst = target / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
      codex = ROOT / "templates/codex"
      for src_rel, dst_rel in (
        (".codex/config.toml.example", ".codex/config.toml"),
        (".codex/agents/a1dbv_reviewer.toml", ".codex/agents/a1dbv_reviewer.toml"),
        (".agents/skills/checkpoint-resume/SKILL.md", ".agents/skills/checkpoint-resume/SKILL.md"),
        (".agents/skills/verify-completion/SKILL.md", ".agents/skills/verify-completion/SKILL.md"),
      ):
        dst = target / dst_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(codex / src_rel, dst)
      code, report = self.check(target)
      self.assertEqual(0, code, report)
      self.assertEqual([], report["errors"])
      self.assertGreaterEqual(report["checked_files"], 16)

  def test_git_object_delivery_helper_doc_is_flagged_when_copied_outside_kb(self):
    with tempfile.TemporaryDirectory() as directory:
      target = Path(directory)
      shutil.copy2(ROOT / "templates/generic/git-object-delivery.md", target / "git-object-delivery.md")
      code, report = self.check(target)
      self.assertEqual(1, code, report)
      self.assertTrue(any("operations.md" in err for err in report["errors"]), report)

  def test_brownfield_existing_agents_md_and_skills_coexist_with_templates(self):
    with tempfile.TemporaryDirectory() as directory:
      target = Path(directory)
      (target / "AGENTS.md").write_text("# Existing Project Rules\nSee [Guide][g].\n\n[g]: docs/guide.md#intro\n", encoding="utf-8")
      (target / "docs").mkdir()
      (target / "docs/guide.md").write_text("# Intro\nExisting docs.\n", encoding="utf-8")
      for skill_name in ("explore-frontier", "write-task-guide"):
        dst = target / ".claude/skills" / skill_name
        shutil.copytree(ROOT / "templates/generic/.claude/skills" / skill_name, dst)
      code, report = self.check(target)
      self.assertEqual(0, code, report)
      self.assertEqual([], report["errors"])


if __name__ == "__main__":
  unittest.main()
