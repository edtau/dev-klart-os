import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import model  # noqa: E402


class WriteAtomic(unittest.TestCase):
    def test_all_or_nothing_and_for_the_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.ini"
            model.write_atomic(path, "ny\n")
            self.assertEqual(path.read_text(), "ny\n")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            model.write_atomic(path, b"\x00bytes")
            self.assertEqual(path.read_bytes(), b"\x00bytes")
            # A failed write keeps the old file and leaves no temporary file behind.
            with patch("os.replace", side_effect=OSError("full")), self.assertRaises(OSError):
                model.write_atomic(path, "halv")
            self.assertEqual(path.read_bytes(), b"\x00bytes")
            self.assertEqual(os.listdir(tmp), ["a.ini"])

    def test_one_way_to_write_a_whole_file(self):
        """No module writes a file through a fixed temporary name that two writers could share."""
        for path in sorted((ROOT / "desktop").glob("*.py")):
            text = path.read_text()
            self.assertNotIn('with_suffix(".tmp")', text, path.name)
            self.assertNotIn('path.name + ".klart"', text, path.name)


if __name__ == "__main__":
    unittest.main()
