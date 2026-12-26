import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import xdg  # noqa: E402


class Folders(unittest.TestCase):
    def test_the_specification(self):
        home = Path("/home/eddie")
        self.assertEqual(xdg.config({}, home), home / ".config")
        self.assertEqual(xdg.cache({}, home), home / ".cache")
        self.assertEqual(xdg.data({}, home), home / ".local/share")
        self.assertEqual(xdg.state({}, home), home / ".local/state")
        self.assertEqual(xdg.cache({"XDG_CACHE_HOME": "/tmp/c"}, home), Path("/tmp/c"))
        # Empty and relative values are ignored, as the specification says.
        self.assertEqual(xdg.config({"XDG_CONFIG_HOME": ""}, home), home / ".config")
        self.assertEqual(xdg.config({"XDG_CONFIG_HOME": "conf"}, home), home / ".config")
        self.assertEqual(xdg.preferences({}, home), home / ".config/klart/preferences.json")

    def test_every_part_of_klart_asks_here(self):
        """One way to find ~/.config and the others, so the desktop and the tools find the same file."""
        sources = [*sorted((ROOT / "desktop").glob("*.py")), ROOT / "live/config/includes.chroot/usr/local/bin/klart",
                   *(ROOT / "packaging" / name for name in ("klart-ai", "klart-spela", "klart-matning", "emu"))]
        pattern = re.compile(r'XDG_(CONFIG|CACHE|DATA)_HOME|get_user_(config|cache|data)_dir|"\.config"|"\.cache"'
                             r'|"\.local/share"')
        found = []
        for path in sources:
            if path.name == "xdg.py":
                continue
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if pattern.search(line.split("#")[0]):
                    found.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
