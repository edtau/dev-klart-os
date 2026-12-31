import configparser
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import palette  # noqa: E402
import wayfire  # noqa: E402

SESSION = ROOT / "live/config/includes.chroot/usr/local/bin/klart-session"


def parsed(text):
    ini = configparser.ConfigParser(interpolation=None, delimiters=("=",))
    ini.read_string(text.split("\n", 1)[1])
    return ini


class Config(unittest.TestCase):
    def test_same_keys_as_labwc(self):
        rc = ET.parse(ROOT / "live/config/includes.chroot/etc/xdg/labwc/rc.xml")
        labwc = {b.find("action").get("command") for b in rc.iter("keybind")
                 if b.find("action").get("name") == "Execute"}
        ini = parsed(wayfire.config())
        commands = {value for key, value in ini["command"].items() if key.startswith("command_")}
        self.assertEqual(commands, labwc)
        self.assertEqual(ini["core"]["close_top_view"], "<alt> KEY_F4")
        self.assertEqual(ini["wm-actions"]["toggle_fullscreen"], "<super> KEY_F")
        self.assertEqual(ini["grid"]["slot_l"], "<super> KEY_LEFT")
        self.assertEqual(ini["input"]["xkb_layout"], "se")
        # New windows in the middle of the screen, in both: no sheet or message in a corner.
        self.assertEqual(ini["place"]["mode"], "center")
        self.assertEqual(rc.findtext("placement/policy"), "center")

    def test_the_palm_does_not_move_the_pointer_while_writing(self):
        # Wayfire's default is false, whatever libinput would have chosen.
        for touchpad in ((False, True), (True, False)):
            ini = parsed(wayfire.config(touchpad=touchpad))["input"]
            self.assertEqual(ini["disable_touchpad_while_typing"], "true")
            self.assertEqual((ini["natural_scroll"], ini["tap_to_click"]), tuple(str(v).lower() for v in touchpad))

    def test_the_choices_reach_the_file_from_the_preferences(self):
        self.assertEqual(wayfire.pad({}), (False, True))
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "wayfire.ini"
            wayfire.write(file, False, None, True, wayfire.pad({"pad_natural": True, "pad_tap": False}))
            ini = parsed(file.read_text())["input"]
        self.assertEqual((ini["natural_scroll"], ini["tap_to_click"]), ("true", "false"))

    def test_only_a_computer_with_a_touchpad_has_the_choices(self):
        import entries
        import lang
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "c13:64").write_text("E:ID_INPUT=1\nE:ID_INPUT_MOUSE=1\n")
            (Path(folder) / "b8:0").write_text("E:ID_INPUT_TOUCHPAD=1\n")
            self.assertFalse(entries.has_touchpad(folder, {"XDG_CURRENT_DESKTOP": "wayfire"}))
            (Path(folder) / "c13:65").write_text("E:ID_INPUT=1\nE:ID_INPUT_TOUCHPAD=1\n")
            self.assertTrue(entries.has_touchpad(folder, {"XDG_CURRENT_DESKTOP": "wayfire"}))
            self.assertFalse(entries.has_touchpad(folder, {"XDG_CURRENT_DESKTOP": "labwc"}))
        self.assertFalse(entries.has_touchpad("/finns/inte", {"XDG_CURRENT_DESKTOP": "wayfire"}))
        for part in next(iter(entries.TOUCHPAD)).split(entries.SEP):
            self.assertIn(part, lang.texts("en"))

    def test_every_binding_has_its_command(self):
        ini = parsed(wayfire.config())["command"]
        bindings = {k.split("binding_", 1)[1] for k in ini if k.startswith(("binding_", "repeatable_binding_"))}
        commands = {k[len("command_"):] for k in ini if k.startswith("command_")}
        self.assertEqual(bindings, commands)

    def test_glass_only_behind_klart(self):
        glassy, opaque = parsed(wayfire.config(glass=True)), parsed(wayfire.config(glass=False))
        self.assertIn("blur", glassy["core"]["plugins"].split())
        rule = glassy["blur"]["blur_by_default"]
        self.assertNotIn("type is", rule)
        # Wayfire reads a full stop in a name as a number and then throws the whole rule away.
        names = re.findall(r'"([^"]*)"', rule)
        self.assertEqual([name for name in names if "." in name], [])
        for own in ("se.klart.Workspace", "se.klart.Terminal", "se.klart.AI", "klart-switcher", "klart-flow", "se.edtau.Emu"):
            self.assertTrue(any(f'contains "{part}"' in rule and part in own for part in names), own)
        self.assertEqual(opaque["blur"]["blur_by_default"], "none")

    def test_title_bars_in_klart_colours_and_monochrome_buttons(self):
        for dark in (False, True):
            ini = parsed(wayfire.config(dark=dark, tint="#e8794a"))["decoration"]
            tabs = palette.tinted(dark, "#e8794a")["tabs"]
            numbers = [float(n) for n in ini["active_color"].split()]
            self.assertEqual(len(numbers), 4)
            for got, want in zip(numbers, (int(tabs[i:i + 2], 16) / 255 for i in (1, 3, 5))):
                self.assertAlmostEqual(got, want, places=3)
            self.assertAlmostEqual(numbers[3], 0xb0 / 255, places=3)
            self.assertEqual(ini["button_order"], "minimize maximize close")
            self.assertEqual(ini["font"], "Inter")
        self.assertTrue(parsed(wayfire.config(glass=False))["decoration"]["active_color"].endswith("1.0000"))

    def test_no_value_holds_a_hash_that_wayfire_would_read_as_a_comment(self):
        for dark in (False, True):
            for line in wayfire.config(dark=dark, tint="#e8794a").splitlines():
                if line and not line.startswith("#") and "=" in line:
                    self.assertNotIn("#", line.split("=", 1)[1], line)

    def test_xwayland_starts_when_an_x11_program_needs_it(self):
        # Wayfire 0.9's core.xml: true, false or lazy ("Start when client connects").
        self.assertEqual(parsed(wayfire.config())["core"]["xwayland"], "lazy")

    def test_write_only_when_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "klart/wayfire.ini")
            self.assertTrue(wayfire.write(path, False, None, True))
            self.assertFalse(wayfire.write(path, False, None, True))
            self.assertTrue(wayfire.write(path, True, None, True))
            self.assertIn("[blur]", path.read_text())


class Keyboard(unittest.TestCase):
    def test_layout_from_the_installation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "keyboard")
            path.write_text('XKBMODEL="pc105"\nXKBLAYOUT="no"\n')
            self.assertEqual(wayfire.keyboard(path), "no")
            path.write_text('XKBLAYOUT="se; rm -rf"\n')
            self.assertEqual(wayfire.keyboard(path), "se")
            self.assertEqual(wayfire.keyboard(Path(tmp, "missing")), "se")


class Session(unittest.TestCase):
    def test_wayfire_first_labwc_when_it_cannot_draw(self):
        text = SESSION.read_text()
        self.assertLess(text.index("wayfire -c"), text.index("exec labwc"))
        self.assertIn("-ge 20", text)
        self.assertIn('KLART_COMPOSITOR:-}" != labwc', text)
        subprocess.run(["sh", "-n", str(SESSION)], check=True)
        profile = (ROOT / "live/config/includes.chroot/etc/profile.d/klart.sh").read_text()
        self.assertIn("exec klart-session", profile)
        self.assertNotIn("exec labwc", profile)

    def test_quick_wayfire_failure_falls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp, "bin")
            bin_dir.mkdir()
            for name, body in (("wayfire", "exit 1"), ("labwc", 'echo "labwc $XDG_CURRENT_DESKTOP"'),
                               ("python3", "exit 0")):
                Path(bin_dir, name).write_text("#!/bin/sh\n" + body + "\n")
                Path(bin_dir, name).chmod(0o755)
            env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "HOME": tmp}
            out = subprocess.run(["sh", str(SESSION)], capture_output=True, text=True, env=env, check=True)
            self.assertEqual(out.stdout.strip(), "labwc labwc")
            self.assertIn("Labwc", Path(tmp, ".local/state/klart/session.log").read_text())
            Path(tmp, ".config/klart/labwc").touch()  # Chosen by hand: Wayfire is not tried.
            Path(bin_dir, "wayfire").write_text("#!/bin/sh\necho wayfire\n")
            out = subprocess.run(["sh", str(SESSION)], capture_output=True, text=True, env=env, check=True)
            self.assertEqual(out.stdout.strip(), "labwc labwc")


if __name__ == "__main__":
    unittest.main()
