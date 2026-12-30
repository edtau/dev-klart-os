"""Skärmar i KLART (desktop/screens.py): resolution, scale and placement through wlr-randr, kept for
Wayfire and Labwc alike."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import display  # noqa: E402
import screens  # noqa: E402
import wayfire  # noqa: E402

TWO = """eDP-1 "Chimei Innolux 0x14C9 (eDP-1)"
  Physical size: 294x165 mm
  Enabled: yes
  Modes:
    1366x768 px, 60.000000 Hz
    1920x1080 px, 48.000000 Hz
    1920x1080 px, 60.008999 Hz (preferred, current)
  Position: 0,0
  Scale: 1.500000
HDMI-A-1 "Dell Inc. DELL U2419H (HDMI-A-1)"
  Physical size: 527x296 mm
  Enabled: yes
  Modes:
    1920x1080 px, 60.000000 Hz (preferred, current)
    1280x720 px, 60.000000 Hz
  Position: 1280,0
  Scale: 1.000000
"""


class Layout(unittest.TestCase):
    def setUp(self):
        self.outputs = display.parse_wlr_randr(TWO)

    def test_modes_largest_first_with_their_highest_rate(self):
        self.assertEqual([c[0] for c in screens.choices(self.outputs[0])],
                         ["1920x1080@60.008999", "1366x768@60.000000"])
        self.assertTrue(screens.choices(self.outputs[0])[0][4], "the screen's own recommendation")

    def test_beside_the_built_in_screen_in_logical_pixels(self):
        plans = screens.arrange(self.outputs, {}, 0)
        self.assertEqual([(p.name, p.x, p.y, p.scale) for p in plans],
                         [("eDP-1", 0, 0, 1.5), ("HDMI-A-1", 1280, 0, 1.0)])
        self.assertEqual(screens.commands(plans, self.outputs), [], "nothing to change")
        left = screens.arrange(self.outputs, {"HDMI-A-1": {"place": "left"}}, 0)
        self.assertEqual([(p.name, p.x) for p in left], [("eDP-1", 1920), ("HDMI-A-1", 0)])
        above = screens.arrange(self.outputs, {"HDMI-A-1": {"place": "above", "scale": 125}}, 0)
        self.assertEqual([(p.name, p.x, p.y, p.scale) for p in above], [("eDP-1", 0, 864, 1.5), ("HDMI-A-1", 0, 0, 1.25)])

    def test_commands_turn_on_first_and_off_last_and_never_all(self):
        layout = {"HDMI-A-1": {"mode": "1280x720@60.000000"}, "eDP-1": {"enabled": False}}
        plans = screens.arrange(self.outputs, layout, 0)
        self.assertTrue(plans[0].enabled, "the built-in screen stays on: it is the last one")
        calls = screens.commands(plans, self.outputs)
        self.assertEqual(calls, [["wlr-randr", "--output", "HDMI-A-1", "--mode", "1280x720@60.000000Hz"]])
        off = screens.arrange(self.outputs, {"HDMI-A-1": {"enabled": False}}, 0)
        self.assertEqual(screens.commands(off, self.outputs)[-1], ["wlr-randr", "--output", "HDMI-A-1", "--off"])
        self.assertEqual(screens.arrange(self.outputs, {"HDMI-A-1": {"mode": "9999x9999@60"}}, 0)[1].mode, "",
                         "a mode the screen does not have is never asked for")

    def test_kept_for_wayfire_from_the_file_alone(self):
        with tempfile.TemporaryDirectory() as config:
            layout = {"HDMI-A-1": {"place": "left", "mode": "1280x720@60.000000"}, "bad name!": {}}
            plans = screens.arrange(self.outputs, layout, 0)
            screens.save(config, {k: v for k, v in layout.items() if screens.NAME.fullmatch(k)}, plans)
            self.assertEqual(screens.load(config), {"HDMI-A-1": {"place": "left", "mode": "1280x720@60.000000"}})
            self.assertEqual(screens.placed(screens.path(config)), plans)
            ini = Path(config) / "klart/wayfire.ini"
            wayfire.write(ini, False, None, True)
            text = ini.read_text()
            self.assertIn("[output:HDMI-A-1]\nmode = 1280x720@60000\nposition = 0,0\nscale = 1\n", text)
            self.assertIn("[output:eDP-1]\nposition = 1280,0\nscale = 1.5\n", text)
            (Path(config) / "klart/skarmar.json").write_text("skräp")
            self.assertEqual((screens.load(config), screens.placed(screens.path(config))), ({}, []))


class Page(unittest.TestCase):
    def test_klarts_own_rows_replace_wdisplays(self):
        page = (ROOT / "desktop/settingspage.py").read_text()
        self.assertIn("own = not self.searching and screensettings.fill(self)", page)
        self.assertIn('if not own:\n            self.app_row("Placering och upplösning", "wdisplays")', page)
        own = (ROOT / "desktop/screensettings.py").read_text()
        self.assertIn("GLib.timeout_add_seconds(1, tick)", own, "a new resolution goes back by itself")
        ui = (ROOT / "desktop/ui.py").read_text()
        self.assertIn("plans = screens.chosen(xdg.config(), outputs, P[\"scale\"])", ui)


if __name__ == "__main__":
    unittest.main()
