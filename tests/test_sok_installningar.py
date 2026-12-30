"""Sök finds every page KLART has of its own, and says what is a system tool."""
import ast
import json
from pathlib import Path
import runpy
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import catalog  # noqa: E402

KLART = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
SEP, SETTINGS, CORE, SESSION = KLART["SEP"], KLART["SETTINGS"], KLART["CORE"], KLART["SESSION"]


def sections():
    """settingspage.SECTIONS, read without loading GTK."""
    tree = ast.parse((ROOT / "desktop/settingspage.py").read_text(encoding="utf-8"))
    return next(ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign) and node.targets[0].id == "SECTIONS")


class Settings(unittest.TestCase):
    def test_every_section_is_found_by_name(self):
        for title in sections():
            found = [command for label, command in SETTINGS.items() if label.startswith(title + SEP + "inställning")]
            self.assertEqual(found, [("klart", "settings", title)], title)

    def test_a_command_names_a_section_that_exists(self):
        for label, command in SETTINGS.items():
            if command[:2] == ("klart", "settings"):
                self.assertIn(command[2], sections(), label)
                self.assertEqual(KLART["page"]("settings", command[2:]), list(command[2:]))  # The heading comes along.

    def test_klart_comes_before_debians_tool_with_the_same_name(self):
        labels = list(SETTINGS)
        for name in ("Ljud", "Nätverk"):
            own, tool = [n for n, label in enumerate(labels) if label.startswith(name + SEP)]
            self.assertEqual(SETTINGS[labels[own]][0], "klart")
            self.assertTrue(labels[tool].endswith("systemverktyg"))

    def test_a_program_of_debians_never_calls_itself_a_setting(self):
        for label, command in SETTINGS.items():
            if command[0] != "klart":
                self.assertTrue(label.endswith(SEP + "systemverktyg"), label)
                self.assertTrue(catalog.system_tool(command), label)

    def test_program_and_papperskorgen_are_found_too(self):
        self.assertEqual(sum(command == ("klart", "apps") for command in CORE.values()), 1)
        self.assertEqual(CORE["Papperskorg"], ("klart", "trash"))
        self.assertLess(list(CORE).index("Inställningar"), list(CORE).index("Papperskorg"))  # The daily ones first.

    def test_every_line_in_english(self):
        english = json.loads((ROOT / "desktop/en.json").read_text(encoding="utf-8"))
        parts = {part for label in (*SETTINGS, *CORE, *SESSION) for part in label.split(SEP)}
        names = {"Writer", "Calc", "Impress", "Ristretto", "mpv", "Bluetooth", "Wi-Fi"}
        self.assertEqual([p for p in parts if p not in english and p not in names], [])


if __name__ == "__main__":
    unittest.main()
