"""The tests give the same answer on a computer with KLART and its own settings as in CI."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
# The modules that run KLART's launcher, which reads the settings to colour the search.
CODE = """
import sys, unittest
sys.path[:0] = ["tests", "desktop"]
import palette
suite = unittest.defaultTestLoader.loadTestsFromNames(["test_live", "test_shortcuts", "test_index", "test_update"])
assert unittest.TextTestRunner(buffer=True).run(suite).wasSuccessful()
assert palette.THEME == "", "the theme of this computer reached the tests: " + palette.THEME
"""


class Isolation(unittest.TestCase):
    def test_the_persons_theme_does_not_reach_the_other_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "klart").mkdir()
            Path(tmp, "klart/preferences.json").write_text(json.dumps({"theme": "c64", "language": "en"}))
            env = {k: v for k, v in os.environ.items() if k != "KLART_THEME"}
            result = subprocess.run([sys.executable, "-B", "-c", CODE], cwd=ROOT, capture_output=True, text=True,
                                    env={**env, "XDG_CONFIG_HOME": tmp}, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
