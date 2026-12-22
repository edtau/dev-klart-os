"""Utforskaren's breadcrumbs (refined KLART LUFT mockup): Hem › Dokument, short for long paths."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
from model import crumb_parts  # noqa: E402

HOME = Path("/home/klart")


class Crumbs(unittest.TestCase):
    def test_home_and_below(self):
        self.assertEqual(crumb_parts(HOME, HOME), [("Hem", HOME)])
        self.assertEqual(crumb_parts(HOME / "Dokument", HOME), [("Hem", HOME), ("Dokument", HOME / "Dokument")])

    def test_outside_home_starts_at_the_root(self):
        self.assertEqual(crumb_parts(Path("/"), HOME), [("/", Path("/"))])
        self.assertEqual(crumb_parts(Path("/media/usb"), HOME),
                         [("/", Path("/")), ("media", Path("/media")), ("usb", Path("/media/usb"))])
        self.assertEqual(crumb_parts(Path("/home/klartx"), HOME)[0], ("/", Path("/")))  # Not under Home.

    def test_long_paths_keep_the_start_and_the_last_parts(self):
        deep = HOME / "a" / "b" / "c" / "d" / "e"
        parts = crumb_parts(deep, HOME)
        self.assertEqual(parts[0], ("Hem", HOME))
        self.assertEqual(parts[1], ("…", None))
        self.assertEqual([name for name, _ in parts[2:]], ["c", "d", "e"])
        self.assertEqual(parts[-1][1], deep)
        self.assertEqual(len(crumb_parts(HOME / "a" / "b" / "c" / "d", HOME)), 5)  # Fits: nothing left out.


if __name__ == "__main__":
    unittest.main()
