import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


spec = importlib.util.spec_from_file_location("check_repo", Path(__file__).resolve().parents[1] / "scripts/check_repo.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class RepoCheckTests(unittest.TestCase):
  def run_fixture(self, files):
    with tempfile.TemporaryDirectory() as directory:
      root = Path(directory)
      for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
      return module.check(root)

  def test_existing_and_external_links(self):
    self.assertEqual([], self.run_fixture({"README.md": "[a](docs/a.md#section) [web](https://example.com/x)\n", "docs/a.md": "# Section\nok\n"})["errors"])

  def test_installed_dependency_directories_are_not_repository_documents(self):
    result = self.run_fixture({
      "README.md": "[guide](docs/guide.md)",
      "docs/guide.md": "ok",
      "node_modules/dependency/README.md": "[unshipped](docs/missing.md)",
      "experiments/app/node_modules/dependency/package.json": "{",
      "experiments/app/node_modules/dependency/config.toml": "x = [",
      "experiments/app/package.json": "{}",
      "experiments/app/package-lock.json": "{}",
    })
    self.assertEqual(4, result["checked_files"])
    self.assertEqual([], result["errors"])

  def test_dependency_exclusion_keeps_project_inputs_and_similar_names(self):
    files = {
      "experiments/app/package.json": "{",
      "experiments/app/package-lock.json": "{",
      "docs/node_modules.md": "[missing](missing.md)",
      "node_modules-guide/config.toml": "x = [",
    }
    result = self.run_fixture(files)
    self.assertEqual(4, result["checked_files"])
    self.assertEqual(4, len(result["errors"]))
    for name in files:
      self.assertTrue(any(error.startswith(name + ":") for error in result["errors"]))

  def test_missing_and_escape(self):
    result = self.run_fixture({"a.md": "[a](missing.md) [b](../outside.md)"})
    self.assertEqual(2, len(result["errors"]))

  def test_invalid_targets_report_and_continue(self):
    result = self.run_fixture({
      "a.md": "[broken](https://[broken)\n[null](bad%00name.md)\n[missing](missing.md)\n[ok](ok.md)",
      "ok.md": "ok",
    })
    self.assertEqual(2, result["checked_files"])
    self.assertEqual(3, len(result["errors"]))
    self.assertTrue(result["errors"][0].startswith("a.md:1: invalid link target:"))
    self.assertTrue(result["errors"][1].startswith("a.md:2: invalid link target:"))
    self.assertIn("a.md:3: missing link target: missing.md", result["errors"])

  def test_skipped_or_invalid_link_keeps_later_target_on_same_line(self):
    for first in ("https://example.com", "https://[broken"):
      with self.subTest(first=first):
        result = self.run_fixture({
          "a.md": f"[first]({first}) [missing](missing.md)",
        })
        self.assertIn("a.md:1: missing link target: missing.md", result["errors"])
        self.assertEqual(2 if first == "https://[broken" else 1, len(result["errors"]))

  def test_fences_are_not_links(self):
    self.assertEqual([], self.run_fixture({"a.md": "```md\n[x](no.md)\n```\n~~~\n[x](no.md)\n~~~"})["errors"])

  def test_markdown_heading_setext_html_and_duplicate_fragments(self):
    guide = (
      "Guide Title\n===========\n\n"
      "## 3.1 测试与验收 (2026-12)\n\n"
      "### Overview\n\n### Overview\n\n"
      "#### Custom Attr {#attr-anchor}\n\n"
      "<a id=\"html-anchor\"></a>\nBody.\n"
    )
    clean = self.run_fixture({
      "guide.md": guide,
      "index.md": (
        "# Local\n"
        "[t](guide.md#guide-title) [s](guide.md#31-测试与验收-2026-12) "
        "[enc](guide.md#31-%E6%B5%8B%E8%AF%95%E4%B8%8E%E9%AA%8C%E6%94%B6-2026-12) "
        "[o1](guide.md#overview) [o2](guide.md#overview-1) "
        "[at](guide.md#attr-anchor) [ht](guide.md#html-anchor) [self](#local)\n"
      ),
    })
    self.assertEqual([], clean["errors"])
    broken = self.run_fixture({
      "guide.md": guide,
      "broken.md": "# Intro\n[bad1](guide.md#missing-sec)\n[bad2](#missing-local)\n",
    })
    self.assertEqual([
      "broken.md:2: missing link fragment: guide.md#missing-sec",
      "broken.md:3: missing link fragment: #missing-local",
    ], broken["errors"])

  def test_inline_code_spans_and_multiline_code_spans_are_not_links(self):
    result = self.run_fixture({
      "a.md": (
        "# Heading\n"
        "Inline `[skip](missing.md#bad)` and ``[dbl](missing2.md)``.\n"
        "Wrapped `\n[wrapped](#no-such-anchor)` span.\n"
        "Real [broken](#still-missing) on line 5.\n"
      ),
    })
    self.assertEqual(["a.md:5: missing link fragment: #still-missing"], result["errors"])

  def test_line_range_fragments_validate_bounds_and_order(self):
    result = self.run_fixture({
      "mod.py": "a = 1\nb = 2\nc = 3\n",
      "README.md": (
        "[ok1](mod.py#L1-L3) [ok2](mod.py#L2)\n"
        "[oob](mod.py#L4)\n"
        "[rev](mod.py#L3-L1)\n"
      ),
    })
    self.assertEqual([
      "README.md:2: invalid line fragment: mod.py#L4",
      "README.md:3: invalid line fragment: mod.py#L3-L1",
    ], result["errors"])

  def test_null_byte_in_fragment_reports_invalid_link_target(self):
    result = self.run_fixture({
      "ok.md": "# Ok\n",
      "a.md": "[bad](ok.md#bad%00frag)\n",
    })
    self.assertEqual(1, len(result["errors"]))
    self.assertTrue(result["errors"][0].startswith("a.md:1: invalid link target:"))

  def test_reference_link_definitions_validate_paths_fragments_and_line_ranges(self):
    clean = self.run_fixture({
      "guide.md": "# Target Heading\nLine 2\n",
      "code.py": "x = 1\ny = 2\n",
      "README.md": (
        "See [Guide][g] and [Code][c] and [Web][w].\n\n"
        "[g]: guide.md#target-heading \"Guide\"\n"
        "[c]: <code.py#L1-L2> 'Code'\n"
        "[w]: https://example.com (External)\n"
      ),
    })
    self.assertEqual([], clean["errors"])
    broken = self.run_fixture({
      "guide.md": "# Target Heading\n",
      "code.py": "x = 1\n",
      "README.md": (
        "[m]: missing.md\n"
        "[f]: guide.md#wrong-heading\n"
        "[l]: code.py#L9\n"
        "[e]: ../outside.md\n"
      ),
    })
    self.assertEqual([
      "README.md:1: missing link target: missing.md",
      "README.md:2: missing link fragment: guide.md#wrong-heading",
      "README.md:3: invalid line fragment: code.py#L9",
      "README.md:4: link escapes repository: ../outside.md",
    ], broken["errors"])

  def test_multiline_and_encoded_reference_definitions_and_footnotes(self):
    result = self.run_fixture({
      "target.md": "## 使用步骤\nText.\n",
      "a.md": (
        "Footnote[^1] and [Steps][s1] and [Bad][s2].\n\n"
        "[^1]: Footnote body, not a link target.\n"
        "[s1]:\n  target.md#%E4%BD%BF%E7%94%A8%E6%AD%A5%E9%AA%A4\n"
        "[s2]:\n  target.md#%E4%B8%8D%E5%AD%98%E5%9C%A8\n"
      ),
    })
    self.assertEqual(["a.md:7: missing link fragment: target.md#%E4%B8%8D%E5%AD%98%E5%9C%A8"], result["errors"])

  def test_fenced_reference_definitions_are_ignored(self):
    self.assertEqual([], self.run_fixture({
      "a.md": "```md\n[dead]: no_such_file.md#missing\n```\n",
    })["errors"])

  def test_invalid_json_and_toml(self):
    self.assertEqual(2, len(self.run_fixture({"a.json": "{", "b.toml": "x = ["})["errors"]))

  def test_json_rejects_nonstandard_numeric_constants(self):
    for name in ("data.json", "data.json.example"):
      for constant in ("NaN", "Infinity", "-Infinity"):
        for text in (constant, '{"nested": {"value": %s}}' % constant):
          with self.subTest(name=name, constant=constant, text=text):
            result = self.run_fixture({name: text})
            self.assertEqual(1, result["checked_files"])
            self.assertEqual(1, len(result["errors"]))
            self.assertTrue(result["errors"][0].startswith(f"{name}: "), result["errors"])

  def test_json_keeps_legal_values(self):
    files = {
      "empty.json": "{}",
      "strings.json.example": '{"nan": "NaN", "infinity": "Infinity"}',
      "numbers.json": '{"zero": 0, "negative": -1.5, "integer": 42, "large": 1e999}',
    }
    result = self.run_fixture(files)
    self.assertEqual(3, result["checked_files"])
    self.assertEqual([], result["errors"])

  def test_encoded_target(self):
    self.assertEqual([], self.run_fixture({"a.md": "[a](some%20file.md)", "some file.md": "ok"})["errors"])

  def test_example_config_syntax(self):
    result = self.run_fixture({"config.toml.example": "x = [", "mcp.json.example": "{"})
    self.assertEqual(2, result["checked_files"])
    self.assertEqual(2, len(result["errors"]))

  def test_record_limits(self):
    job = "docs/collaboration/local-jobs/X-001.md"
    long_body = "\n".join(f"line {i}" for i in range(90))
    self.assertEqual(1, len(self.run_fixture({job: "status: running\n" + long_body})["errors"]))
    self.assertEqual([], self.run_fixture({job: "status: accepted\n" + long_body})["errors"])
    self.assertEqual([], self.run_fixture({job: "status: running\nshort\n"})["errors"])
    self.assertEqual([], self.run_fixture({"docs/collaboration/local-jobs/README.md": long_body})["errors"])
    self.assertEqual(1, len(self.run_fixture({"docs/collaboration/TASKS.md": "x" * 11000})["errors"]))
    self.assertEqual([], self.run_fixture({"docs/collaboration/TASKS.md": "x" * 9000})["errors"])

  def test_windows_drive_letter_links_are_not_skipped_as_schemes(self):
    result = self.run_fixture({
      "README.md": "[fwd](C:/Users/example/doc.md) [bwd](D:\\work\\a.md) [web](https://example.com) [mail](mailto:dev@example.com)\n",
    })
    self.assertEqual(2, len(result["errors"]))
    self.assertTrue(all("link escapes repository:" in err for err in result["errors"]))

  def test_utf8_bom_json_toml_and_md_configs(self):
    with tempfile.TemporaryDirectory() as directory:
      root = Path(directory)
      (root / "ok.json").write_bytes('{"ok": true}\n'.encode("utf-8-sig"))
      (root / "ok.toml").write_bytes('name = "demo"\n'.encode("utf-8-sig"))
      (root / "README.md").write_bytes("[cfg](ok.json)\n".encode("utf-8-sig"))
      clean = module.check(root)
      self.assertEqual(3, clean["checked_files"])
      self.assertEqual([], clean["errors"])
      (root / "bad.json").write_bytes("{broken".encode("utf-8-sig"))
      (root / "bad.toml").write_bytes("x = [".encode("utf-8-sig"))
      broken = module.check(root)
      self.assertEqual(2, len(broken["errors"]))

  @unittest.skipUnless(sys.platform == "win32" and hasattr(os.path, "isjunction"),
                       "requires Windows NTFS junction support")
  def test_ntfs_junction_directory_is_not_traversed(self):
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as ext:
      root, ext_dir = Path(d), Path(ext)
      (root / "README.md").write_text("# Clean\n", encoding="utf-8")
      (ext_dir / "broken.json").write_text("{bad", encoding="utf-8")
      mk = subprocess.run(["cmd", "/c", "mklink", "/J", str(root / "linked_ext"), str(ext_dir)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
      self.assertEqual(0, mk.returncode, mk.stderr)
      result = module.check(root)
      self.assertEqual(1, result["checked_files"])
      self.assertEqual([], result["errors"])

  def test_repo_root_relative_links_and_root_escape_guard(self):
    clean = self.run_fixture({
      "tests/playwright/README.md": "# Playwright Suite\nLine 2\n",
      "packages/react/README.md": (
        "Run [e2e](/tests/playwright) or [doc](/tests/playwright/README.md#playwright-suite).\n\n"
        "[ref-pw]: /tests/playwright/README.md#L1-L2\n"
      ),
    })
    self.assertEqual([], clean["errors"])
    broken = self.run_fixture({
      "packages/react/README.md": (
        "[escape1](/../../outside.md)\n"
        "[escape2](/../outside.md)\n"
        "[missing](/no_such_dir/doc.md)\n"
      ),
    })
    self.assertEqual([
      "packages/react/README.md:1: link escapes repository: /../../outside.md",
      "packages/react/README.md:2: link escapes repository: /../outside.md",
      "packages/react/README.md:3: missing link target: /no_such_dir/doc.md",
    ], broken["errors"])

  def test_jsonc_configs_allow_comments_and_trailing_commas_while_json_stays_strict(self):
    clean = self.run_fixture({
      "packages/core/tsconfig.lib.json": (
        '{\n  // line comment with http://example.com//path\n'
        '  "compilerOptions": {\n    /* block comment */\n'
        '    "baseUrl": "http://localhost:3000/*literal*/",\n  },\n}\n'
      ),
      ".vscode/settings.json": '{\n  // editor\n  "editor.tabSize": 2,\n}\n',
      "config/api-extractor.base.json": '{\n  // api-extractor\n  "bundledPackages": [],\n}\n',
      "custom.jsonc": '{\n  /* jsonc */\n  "ok": true,\n}\n',
    })
    self.assertEqual(4, clean["checked_files"])
    self.assertEqual([], clean["errors"])
    strict_fail = self.run_fixture({
      "package.json": '{\n  // comment forbidden in strict package.json\n  "name": "pkg"\n}\n',
      "tsconfig.json": '{"nan": NaN}\n',
    })
    self.assertEqual(2, len(strict_fail["errors"]))

  def test_unterminated_jsonc_block_comment_reports_error(self):
    result = self.run_fixture({
      "tsconfig.json": '{\n  /* unterminated\n  "compilerOptions": {}\n}\n',
    })
    self.assertEqual(1, len(result["errors"]))
    self.assertIn("unterminated JSONC block comment", result["errors"][0])

  def test_combining_mark_headings_and_case_folded_heading_fragments(self):
    result = self.run_fixture({
      "README.ar.md": (
        "### أبجدية أو حجم مخصّص\n\n"
        "### مُولِّد بايتات عشوائية مخصّص\n\n"
        "Links: [a](#أبجدية-أو-حجم-مخصّص) [b](#مُولِّد-بايتات-عشوائية-مخصّص)\n"
      ),
      "Api.md": "## PathToRegexp\n\nExtends [pathToRegexp](#pathToRegexp) options.\n",
    })
    self.assertEqual([], result["errors"])


class RepoCheckCLITests(unittest.TestCase):
  def run_cli(self, *args, encoding="gbk"):
    # Exercise redirected stdout encoding, not a native Windows filesystem.
    return subprocess.run([sys.executable, str(Path(module.__file__)), *map(str, args)],
                          env=dict(os.environ, PYTHONIOENCODING=f"{encoding}:strict"),
                          capture_output=True)

  def assert_report(self, root, code):
    expected = module.check(root)
    for encoding in ("utf-8", "gbk", "ascii"):
      with self.subTest(encoding=encoding):
        result = self.run_cli("--root", root, encoding=encoding)
        self.assertEqual(code, result.returncode)
        self.assertEqual(b"", result.stderr)
        self.assertEqual(expected, json.loads(result.stdout.decode("ascii")))

  def test_invalid_link_targets_keep_json_error_contract(self):
    with tempfile.TemporaryDirectory() as directory:
      root = Path(directory)
      (root / "README.md").write_text(
        "[bad](https://[broken)\n[null](bad%00name.md)\n[missing](missing.md)\n",
        encoding="utf-8",
      )
      for encoding in ("utf-8", "gbk", "ascii"):
        with self.subTest(encoding=encoding):
          result = self.run_cli("--root", root, encoding=encoding)
          self.assertEqual(1, result.returncode)
          self.assertEqual(b"", result.stderr)
          report = json.loads(result.stdout.decode("ascii"))
          self.assertEqual(1, report["checked_files"])
          self.assertEqual(3, len(report["errors"]))
          self.assertIn("invalid link target", report["errors"][0])
          self.assertIn("invalid link target", report["errors"][1])
          self.assertIn("missing link target: missing.md", report["errors"][2])

  def test_clean_root_retains_success(self):
    with tempfile.TemporaryDirectory() as directory:
      root = Path(directory)
      (root / "clean-\uf03a.md").write_text("普通文本\n", encoding="utf-8")
      self.assert_report(root, 0)

  def test_unicode_errors_survive_legacy_stdout_encoding(self):
    with tempfile.TemporaryDirectory() as directory:
      root = Path(directory)
      (root / "C\uf03a").mkdir()
      (root / "C\uf03a/README.md").write_text("[link](missing-\U0001f9ea.md)\n", encoding="utf-8")
      (root / "中文.json").write_text("{", encoding="utf-8")
      (root / "bad-\uf03a.md").write_bytes(b"\xff")
      self.assertEqual(3, len(module.check(root)["errors"]))
      self.assert_report(root, 1)

  def test_missing_root_and_argument_remain_usage_errors(self):
    with tempfile.TemporaryDirectory() as directory:
      for args in (("--root", Path(directory) / "missing"), ("--root",)):
        with self.subTest(args=args):
          result = self.run_cli(*args)
          self.assertEqual(2, result.returncode)
          self.assertEqual(b"", result.stdout)
          self.assertIn(b"error:", result.stderr)
          self.assertNotIn(b"Traceback", result.stderr)

  def test_skips_generated_framework_caches_and_rejects_ancestor_junction_root(self):
    with tempfile.TemporaryDirectory() as directory:
      root = Path(directory)
      for rel_name, body in (
        ("README.md", "# Clean\n"),
        (".svelte-kit/tsconfig.json", "{broken"),
        (".turbo/cache/meta.json", "{broken"),
        (".next/manifest.json", "{broken"),
      ):
        target = root / rel_name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
      result = module.check(root)
      self.assertEqual(1, result["checked_files"])
      self.assertEqual([], result["errors"])
    if sys.platform == "win32" and hasattr(os.path, "isjunction"):
      with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
        real_sub = Path(d1) / "pkg"
        real_sub.mkdir()
        (real_sub / "README.md").write_text("# Clean\n", encoding="utf-8")
        junc = Path(d2) / "junc"
        mk = subprocess.run(["cmd", "/c", "mklink", "/J", str(junc), str(d1)], capture_output=True)
        if mk.returncode == 0:
          try:
            res = self.run_cli("--root", junc / "pkg")
            self.assertEqual(2, res.returncode)
          finally:
            subprocess.run(["cmd", "/c", "rmdir", str(junc)], capture_output=True)


if __name__ == "__main__":
  unittest.main()
