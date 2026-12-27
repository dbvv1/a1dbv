"""Real EXR regression for cycles-lightgroup-roi.py. Needs numpy and OpenEXR>=3.3."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import OpenEXR


class TestROI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        for name, key in [('all', 1), ('off', 0)]:
            channels = {}
            for group, scalar in [('', key + 1), ('_KEY', key), ('_FILL', 1)]:
                for rgb in 'RGB':
                    channels[f'ViewLayer.Combined{group}.{rgb}'] = np.full((4, 4), scalar, 'f')
            OpenEXR.File({}, channels).write(str(self.dir / f'{name}.exr'))

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(Path(__file__).with_name('cycles-lightgroup-roi.py')),
                               *args], cwd=self.dir, capture_output=True, text=True)

    def test_closure_and_real_off(self):
        result = self.run_cli('all.exr', '--roi', '0,0;.5,0;.5,.5;0,.5',
                              '--drop', 'KEY', '--off', 'off.exr')
        self.assertEqual(result.returncode, 0, result.stderr)
        obj = json.loads(result.stdout)
        self.assertEqual(obj['pixels'], 4)
        self.assertAlmostEqual(obj['actual_off_Y'], 1)
        self.assertAlmostEqual(obj['predicted_off_Y'], 1)
        self.assertEqual(obj['sum_abs_RGB_mean_error'], 0)

    def test_errors(self):
        for args in [('missing.exr', '--roi', '0,0;1,0;1,1'), ('all.exr', '--roi', '0,0;0,0;0,0'),
                     ('all.exr', '--roi', '0,0;1,0;1,1', '--drop', 'UNKNOWN', '--off', 'off.exr')]:
            with self.subTest(args=args):
                self.assertNotEqual(self.run_cli(*args).returncode, 0)


if __name__ == '__main__':
    unittest.main()
