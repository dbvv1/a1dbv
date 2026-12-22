#!/usr/bin/env python3
"""Regression tests for experiments/replay_oil_ui_css.py cross-platform behavior."""

import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "experiments" / "replay_oil_ui_css.py"


def load_replay_module():
    spec = importlib.util.spec_from_file_location("replay_oil_ui_css", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ReplayOilUiCssTests(unittest.TestCase):
    def test_run_forces_utf8_child_stdio_for_non_ascii_stderr(self):
        mod = load_replay_module()
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "child.txt"
            code = "import sys; sys.stderr.write('找不到本地资源 image.png\\n'); sys.exit(1)"
            result = mod.run([sys.executable, "-c", code], Path(tmp), log)
            self.assertEqual(result.returncode, 1)
            self.assertIn("找不到本地资源 image.png", result.stderr)
            self.assertIn("找不到本地资源 image.png", log.read_text(encoding="utf-8"))

    def test_excluded_tests_includes_windows_only_case_only_off_windows(self):
        mod = load_replay_module()
        win_excluded = mod.excluded_tests("nt")
        posix_excluded = mod.excluded_tests("posix")
        self.assertEqual(len(win_excluded), 3)
        self.assertNotIn(mod.WINDOWS_ONLY_TEST, win_excluded)
        self.assertEqual(len(posix_excluded), 4)
        self.assertIn(mod.WINDOWS_ONLY_TEST, posix_excluded)


if __name__ == "__main__":
    unittest.main()
