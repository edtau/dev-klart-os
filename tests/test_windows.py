"""Window order, screen scale and switcher pictures, with fake windows instead of a compositor."""
from pathlib import Path
import json
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import display  # noqa: E402
import model  # noqa: E402
import thumbs  # noqa: E402
import windows  # noqa: E402


class Window:
    def __init__(self, app="", skip=False, minimized=False, refuse=False):
        self.app, self.skip, self.minimized, self.refuse = app, skip, minimized, refuse

    def get_class_ids(self):
        return [self.app] if self.app else []

    def is_skip_tasklist(self):
        return self.skip

    def is_minimized(self):
        return self.minimized

    def set_minimized(self, value):
        if self.refuse:
            raise RuntimeError("compositor refused")
        self.minimized = value

    def __repr__(self):
        return f"Window({self.app})"


class Order(unittest.TestCase):
    def setUp(self):
        self.activated = []
        self.order = windows.Order(self.activated.append)

    def use(self, *seen):
        for w in seen:
            self.order.opened(w)
            self.order.front(w)

    def test_numbers_follow_opening_order_and_close_gaps(self):
        a, b, c = Window("files"), Window("foot"), Window("firefox")
        self.use(a, b, c)
        self.order.front(a)  # Using a window again does not renumber anything.
        self.assertEqual(self.order.numbered([a, b, c]), {a: 1, b: 2, c: 3})
        self.assertIs(self.order.number([a, b, c], 2), b)
        self.order.closed(b, [a, b, c])
        self.assertEqual(self.order.numbered([a, c]), {a: 1, c: 2})
        self.assertIsNone(self.order.number([a, c], 3))
        self.assertIsNone(self.order.number([a, c], 0))

    def test_a_closed_window_leaves_the_row_and_the_mark_stays(self):
        for listed, selected, gone, expected in (
                ("abcd", 2, "a", ("bcd", 1)),  # Before the marked one: the mark stays on its window.
                ("abcd", 1, "d", ("abc", 1)),
                ("abcd", 1, "b", ("acd", 1)),  # The marked one: the next takes its place.
                ("abcd", 3, "d", ("abc", 2)),
                ("a", 0, "a", ("", 0)),
                ("ab", 1, "x", ("ab", 1))):
            rest, mark = windows.without(list(listed), selected, gone)
            self.assertEqual(("".join(rest), mark), expected)

    def test_only_nine_numbers(self):
        many = [Window(f"app{i}") for i in range(12)]
        self.use(*many)
        numbers = self.order.numbered(many)
        self.assertEqual(sorted(numbers.values()), list(range(1, 10)))
        self.assertNotIn(many[9], numbers)

    def test_helpers_and_hidden_windows_get_no_number(self):
        a = Window("files")
        helpers = [Window("se.klart.Scratch"), Window("lxpolkit"), Window("panel", skip=True)]
        self.use(a, *helpers)
        self.assertEqual(self.order.numbered([a, *helpers]), {a: 1})
        self.assertEqual(self.order.used([a, *helpers]), [a])

    def test_alt_tab_order_is_most_recent_first(self):
        a, b, c = Window("a"), Window("b"), Window("c")
        self.use(a, b, c)
        self.assertEqual(self.order.used([a, b, c]), [c, b, a])
        self.assertEqual(self.order.start([a, b, c], 1), 1)  # A quick press: the previous window.
        self.assertEqual(self.order.start([a, b, c], -1), 2)  # Shift: the oldest.
        self.assertEqual(self.order.start([a], 1), 0)

    def test_windows_present_before_the_desktop_started_are_counted(self):
        a, b = Window("a"), Window("b")
        self.assertEqual(self.order.numbered([a, b]), {a: 1, b: 2})
        self.assertEqual(self.order.used([a, b]), [a, b])

    def test_show_restores_a_minimized_window(self):
        a = Window("a", minimized=True)
        self.assertIs(self.order.show(a), a)
        self.assertFalse(a.minimized)
        self.assertEqual(self.activated, [a])
        self.assertIsNone(self.order.show(None))

    def test_closing_brings_back_a_window_only_when_all_others_are_minimized(self):
        a, b, c = Window("a"), Window("b"), Window("c")
        self.use(a, b, c)
        self.assertIsNone(self.order.closed(c, [a, b, c]))  # a and b are still visible.
        self.use(c)
        a.minimized = b.minimized = True
        self.assertIs(self.order.closed(c, [a, b, c]), b)
        self.assertFalse(b.minimized)

    def test_a_refused_request_does_not_break_switching(self):
        stuck = Window("stuck", minimized=True, refuse=True)
        self.assertIs(self.order.show(stuck), stuck)
        self.assertEqual(self.activated, [stuck])


class Scale(unittest.TestCase):
    def test_automatic_scale_by_screen_size(self):
        cases = [
            (1920, 294, True, 1.5),   # 13.3" laptop, 1080p.
            (1366, 294, True, 1.0),   # 13.3" laptop, 768p.
            (1920, 344, True, 1.25),  # 15.6" laptop, 1080p.
            (2880, 302, True, 2.25),  # 14" laptop, 1800p.
            (2560, 597, True, 1.0),   # 27" iMac.
            (1920, 531, False, 1.0),  # 24" screen, 1080p.
            (3840, 597, False, 1.75),  # 27" screen, 4K.
            (1920, 0, False, 1.0),    # No size reported.
            (1920, 1, False, 1.0),    # Nonsense size.
        ]
        for width, mm, built_in, expected in cases:
            with self.subTest(width=width, mm=mm):
                self.assertEqual(display.auto_scale(width, mm, built_in), expected)

    def test_wlr_randr_output_and_commands(self):
        text = """eDP-1 "Chimei Innolux 0x14C9 (eDP-1)"
  Make: Chimei Innolux
  Physical size: 294x165 mm
  Enabled: yes
  Modes:
    1366x768 px, 60.000000 Hz
    1920x1080 px, 60.008999 Hz (preferred, current)
  Position: 0,0
  Scale: 1.000000
HDMI-A-1 "Dell U2414H (HDMI-A-1)"
  Physical size: 531x299 mm
  Enabled: no
  Modes:
    1920x1080 px, 60.000000 Hz (preferred)
  Scale: 1.000000
bad;name "x"
  Enabled: yes
"""
        outputs = display.parse_wlr_randr(text)
        self.assertEqual([o["name"] for o in outputs], ["eDP-1", "HDMI-A-1"])
        self.assertEqual(outputs[0], {"name": "eDP-1", "description": "Chimei Innolux 0x14C9 (eDP-1)", "enabled": True,
                                      "width": 1920, "height": 1080, "width_mm": 294, "scale": 1.0, "x": 0, "y": 0,
                                      "modes": [(1366, 768, "60.000000", False, False),
                                                (1920, 1080, "60.008999", True, True)]})
        self.assertEqual(display.commands(outputs, 0), [["wlr-randr", "--output", "eDP-1", "--scale", "1.5"]])
        self.assertEqual(display.commands(outputs, 125), [["wlr-randr", "--output", "eDP-1", "--scale", "1.25"]])
        outputs[0]["scale"] = 1.5
        self.assertEqual(display.commands(outputs, 0), [])

    def test_choices_match_the_preferences(self):
        self.assertEqual(display.CHOICES, model.SCALES)
        with tempfile.TemporaryDirectory() as tmp:
            prefs = model.Preferences(Path(tmp) / "p.json")
            self.assertEqual(prefs.values["scale"], 0)
            prefs.change(scale=150)
            self.assertEqual(json.loads((Path(tmp) / "p.json").read_text())["scale"], 150)
            for bad in (90, 160, "150", 1.5):
                with self.assertRaises(ValueError):
                    prefs.change(scale=bad)


class Pictures(unittest.TestCase):
    def setUp(self):
        self.prefs = {"thumbs": True, "private_apps": ["org.keepassxc.KeePassXC"]}
        self.grabs = []

        def grab(window):
            self.grabs.append(window)
            if window.app == "broken":
                raise OSError("grim failed")
            return f"picture of {window.app}"
        self.pictures = thumbs.Pictures(grab, thumbs.allowed(self.prefs))

    def test_private_programs_by_the_names_people_know(self):
        standard = ["org.keepassxc.KeePassXC", "keepassxc"]
        # Two ids, one program, and nothing about a program that is not on the computer.
        self.assertEqual(thumbs.private_programs(standard, standard, lambda app: None), [])
        self.assertEqual(thumbs.private_programs(standard, standard, {"org.keepassxc.KeePassXC": "KeePassXC"}.get),
                         [("KeePassXC", standard)])
        # One that the person chose is always there, so that it can be taken back.
        self.assertEqual(thumbs.private_programs([*standard, "org.gnome.Calculator", "bank"], standard, lambda app: None),
                         [("Calculator", ["org.gnome.Calculator"]), ("bank", ["bank"])])

    def test_take_keep_and_drop(self):
        files = Window("se.klart.Workspace")
        self.assertEqual(self.pictures.take(files), "picture of se.klart.Workspace")
        self.assertEqual(self.pictures.get(files), "picture of se.klart.Workspace")
        self.pictures.drop(files)
        self.assertIsNone(self.pictures.get(files))

    def test_private_programs_and_the_switch_mean_no_picture_at_all(self):
        vault, files = Window("org.keepassxc.KeePassXC"), Window("files")
        self.assertIsNone(self.pictures.take(vault))
        self.assertNotIn(vault, self.grabs)
        self.pictures.take(files)
        self.prefs["thumbs"] = False
        self.assertIsNone(self.pictures.get(files))
        self.assertEqual(self.pictures.store, {})

    def test_failed_grab_keeps_the_previous_picture(self):
        w = Window("broken")
        self.pictures.store[w] = "older picture"
        self.assertEqual(self.pictures.take(w), "older picture")

    def test_closed_windows_and_lock_clear_memory(self):
        a, b = Window("a"), Window("b")
        self.pictures.take(a)
        self.pictures.take(b)
        self.pictures.keep([b])
        self.assertEqual(list(self.pictures.store), [b])
        self.pictures.forget()
        self.assertEqual(self.pictures.store, {})

    def test_region_is_the_whole_screen(self):
        self.assertEqual(thumbs.region((1920, 0, 1280, 800)), (1920, 0, 1280, 800))

    def test_grim_shrinks_while_copying(self):
        args = thumbs.grim_args((0, 0, 1920, 1080))
        self.assertEqual(args[:3], ["grim", "-g", "0,0 1920x1080"])
        self.assertAlmostEqual(float(args[4]) * 1920, thumbs.WIDTH, places=0)
        self.assertEqual(args[-3:], ["-t", "ppm", "-"])
        with self.assertRaises(ValueError):
            thumbs.grim_args((0, 0, 0, 10))


class AppIds(unittest.TestCase):
    def test_klart_windows_announce_the_ids_the_switcher_expects(self):
        launcher = (ROOT / "live/config/includes.chroot/usr/local/bin/klart").read_text()
        self.assertIn('GLib.set_prgname("se.klart.Scratch")', launcher)
        self.assertIn("se.klart.Scratch", windows.EXEMPT)
        widgets = (ROOT / "desktop/widgets.py").read_text()
        self.assertIn('GLib.set_prgname("se.klart.Workspace")', widgets)


class Settings(unittest.TestCase):
    def test_private_list_accepts_program_ids_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preferences.json"
            prefs = model.Preferences(path)
            self.assertTrue(prefs.values["thumbs"])
            self.assertIn("org.keepassxc.KeePassXC", prefs.values["private_apps"])
            prefs.change(private_apps=["firefox-esr", "org.gnome.Calculator"])
            for bad in (["/bin/sh"], ["a b"], [""], ["x"] * 33, "firefox"):
                with self.assertRaises(ValueError):
                    prefs.change(private_apps=bad)


if __name__ == "__main__":
    unittest.main()
