"""Every part of the desktop takes its colours from desktop/palette.py."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import palette  # noqa: E402

LAB = ROOT / "live/config/includes.chroot/etc/xdg/labwc"


def defines(path):
    return dict(re.findall(r"@define-color (\w+) (#[0-9a-f]{6});", path.read_text()))


class Palette(unittest.TestCase):
    def test_program_theme_uses_the_workspace_colours(self):
        for name, colours in (("gtk.css", palette.LIGHT), ("gtk-dark.css", palette.DARK)):
            found = defines(ROOT / "applications" / name)
            for key in ("paper", "ink", "panel", "line", "mark"):
                self.assertEqual(found[key], colours[key], (name, key))
            self.assertEqual(found["chosen"], colours["sel"], name)

    def test_title_bars_and_menus_use_the_palette(self):
        import daylight
        self.assertEqual((LAB / "themerc-override").read_text(), daylight.labwc_theme(False),
                         "Regenerate etc/xdg/labwc/themerc-override from daylight.labwc_theme(False)")
        dark = daylight.labwc_theme(True)
        self.assertIn(f"menu.items.bg.color: {palette.DARK['paper']}", dark)
        # KLART LUFT: no coloured title band; the title bar is part of the window.
        self.assertIn(f"window.active.title.bg.color: {palette.DARK['tabs']}", dark)
        self.assertIn(f"window.active.label.text.color: {palette.DARK['ink']}", dark)
        self.assertNotIn(palette.NAV, daylight.labwc_theme(False))

    def test_search_looks_like_the_rest(self):
        light = palette.fuzzel_args(False, "Sök   ", "Program, filer och inställningar")
        dark = palette.fuzzel_args(True, "Sök   ")
        options = dict(zip(light[::2], light[1::2]))
        self.assertEqual(options["--background-color"], "ffffffff")
        self.assertEqual(options["--selection-color"], palette.LIGHT["sel"][1:] + "ff")
        self.assertEqual(options["--font"], "Inter:size=12")
        self.assertEqual(options["--border-radius"], "0")
        self.assertIn("--no-icons", light)
        self.assertIn("--placeholder", light)
        self.assertNotIn("--placeholder", dark)
        self.assertIn(palette.DARK["paper"][1:] + "ff", dark)

    def test_lock_screen_and_terminal_are_dark_and_quiet(self):
        lock = palette.swaylock_args()
        self.assertEqual(lock[:2], ["-c", palette.DARK["paper"][1:]])
        self.assertEqual(len(lock[2:]) % 2, 0)
        foot = (ROOT / "desktop/foot.ini").read_text()
        self.assertIn("[colors]\nbackground=" + palette.TERMINAL["background"], foot)
        for key, value in palette.TERMINAL.items():
            self.assertIn(f"{key}={value}\n", foot)

    def test_workspace_css_has_no_stray_colours(self):
        css = (ROOT / "desktop/klart.css").read_text()
        stray = set(re.findall(r"#[0-9a-fA-F]{6}\b", css))
        self.assertEqual(stray, set(), "klart.css must use @palette names, not literal colours")


if __name__ == "__main__":
    unittest.main()


class NoMacButtons(unittest.TestCase):
    """KLART LUFT: monochrome controls on the right, never red/yellow/green traffic lights."""

    def test_window_controls_are_monochrome_and_on_the_right(self):
        import daylight
        import model
        rc = (ROOT / "live/config/includes.chroot/etc/xdg/labwc/rc.xml").read_text()
        self.assertIn("<layout>:iconify,max,close</layout>", rc)
        self.assertTrue(model.DECORATION.endswith("=:minimize,maximize,close"))
        lights = ("#ff5f57", "#febc2e", "#28c840", "#ff605c", "#ffbd44", "#00ca4e")
        for dark in (False, True):
            theme = daylight.labwc_theme(dark).lower()
            self.assertFalse([c for c in lights if c in theme])
            for line in theme.splitlines():
                if "button" in line and "image.color" in line:
                    self.assertIn(line.split(": ")[1], (palette.colors(dark)["ink"], palette.colors(dark)["dim"]))
