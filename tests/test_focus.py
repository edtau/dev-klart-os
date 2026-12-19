"""Focus mode and shelf pictures, with fake windows instead of a compositor."""
from pathlib import Path
import json
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import focus  # noqa: E402
import model  # noqa: E402
import thumbs  # noqa: E402


class Window:
    def __init__(self, app="", skip=False, minimized=False, refuse=False):
        self.app, self.skip, self.minimized, self.refuse = app, skip, minimized, refuse
        self.maximized = self.active = False

    def get_class_ids(self):
        return [self.app] if self.app else []

    def is_skip_tasklist(self):
        return self.skip

    def is_minimized(self):
        return self.minimized

    def is_active(self):
        return self.active

    def set_minimized(self, value):
        if self.refuse:
            raise RuntimeError("compositor refused")
        self.minimized = value

    def set_maximized(self, value):
        self.maximized = value

    def __repr__(self):
        return f"Window({self.app})"


class FocusMode(unittest.TestCase):
    def setUp(self):
        self.activated = []
        self.focus = focus.Focus(self.activated.append)

    def show(self, window, windows):
        self.focus.opened(window)
        return self.focus.front(window, windows)

    def test_new_program_sends_the_others_to_the_shelf_and_fills_the_screen(self):
        files, term = Window("se.klart.Workspace"), Window("foot")
        self.show(files, [files])
        self.assertTrue(files.maximized)
        sent = self.show(term, [files, term])
        self.assertEqual(sent, [files])
        self.assertTrue(files.minimized and term.maximized and not term.minimized)

    def test_dialogs_of_the_same_program_stay_and_keep_their_size(self):
        office, dialog = Window("libreoffice"), Window("libreoffice")
        self.show(office, [office])
        self.assertEqual(self.show(dialog, [office, dialog]), [])
        self.assertFalse(office.minimized)
        self.assertFalse(dialog.maximized)

    def test_floating_helpers_never_replace_the_program_in_front(self):
        browser = Window("firefox-esr")
        self.show(browser, [browser])
        for helper in (Window("se.klart.Scratch"), Window("lxpolkit"), Window("panel", skip=True)):
            self.assertEqual(self.show(helper, [browser, helper]), [])
            self.assertFalse(browser.minimized or helper.maximized)

    def test_windows_without_a_program_id_are_separate_programs(self):
        a, b = Window(), Window()
        self.show(a, [a])
        self.assertEqual(self.show(b, [a, b]), [a])

    def test_only_the_first_appearance_maximizes(self):
        term = Window("foot")
        self.show(term, [term])
        term.maximized = False  # The user chose Super + Down.
        self.focus.front(term, [term])
        self.assertFalse(term.maximized)

    def test_closing_the_front_window_brings_back_the_most_recent(self):
        a, b, c = Window("a"), Window("b"), Window("c")
        self.show(a, [a])
        self.show(b, [a, b])
        self.show(c, [a, b, c])
        self.assertEqual(self.focus.closed(c, [a, b, c]), b)
        self.assertFalse(b.minimized)
        self.assertEqual(self.activated, [b])

    def test_closing_a_window_on_the_shelf_restores_nothing(self):
        a, b = Window("a"), Window("b")
        self.show(a, [a])
        self.show(b, [a, b])
        self.assertIsNone(self.focus.closed(a, [a, b]))
        self.assertEqual(self.activated, [])

    def test_alt_tab_alternates_and_shift_reaches_the_oldest(self):
        a, b, c = Window("a"), Window("b"), Window("c")
        for w, seen in ((a, [a]), (b, [a, b]), (c, [a, b, c])):
            self.show(w, seen)
        self.assertEqual(self.focus.waiting([a, b, c]), [b, a])
        self.assertEqual(self.focus.cycle([a, b, c], 1), b)
        self.focus.front(b, [a, b, c])
        self.assertTrue(c.minimized)
        self.assertEqual(self.focus.cycle([a, b, c], 1), c)
        self.focus.front(c, [a, b, c])
        self.assertEqual(self.focus.cycle([a, b, c], -1), a)
        self.assertIsNone(focus.Focus(print).cycle([], 1))

    def test_a_refused_request_does_not_break_focus(self):
        stuck, term = Window("stuck", refuse=True), Window("foot")
        self.show(stuck, [stuck])
        self.assertEqual(self.show(term, [stuck, term]), [])
        self.assertFalse(stuck.minimized)


class AppIds(unittest.TestCase):
    def test_klart_windows_announce_the_ids_focus_mode_expects(self):
        launcher = (ROOT / "live/config/includes.chroot/usr/local/bin/klart").read_text()
        self.assertIn('GLib.set_prgname("se.klart.Scratch")', launcher)
        self.assertIn("se.klart.Scratch", focus.EXEMPT)
        widgets = (ROOT / "desktop/widgets.py").read_text()
        self.assertIn('GLib.set_prgname("se.klart.Workspace")', widgets)
        self.assertLess(widgets.index("set_prgname"), widgets.index("Gtk.CssProvider()"))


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

    def test_region_leaves_out_the_shelf_column(self):
        self.assertEqual(thumbs.region((0, 0, 1920, 1080), 230, False), (230, 0, 1690, 1080))
        self.assertEqual(thumbs.region((1920, 0, 1280, 800), 230, True), (1920, 0, 1050, 800))
        self.assertEqual(thumbs.region((0, 0, 800, 600), 0, False), (0, 0, 800, 600))
        self.assertEqual(thumbs.region((0, 0, 100, 100), 500, False), (99, 0, 1, 100))

    def test_grim_shrinks_while_copying(self):
        args = thumbs.grim_args((230, 0, 1690, 1080))
        self.assertEqual(args[:3], ["grim", "-g", "230,0 1690x1080"])
        self.assertAlmostEqual(float(args[4]) * 1690, thumbs.WIDTH, places=0)
        self.assertEqual(args[-3:], ["-t", "ppm", "-"])
        self.assertEqual(thumbs.grim_args((0, 0, 100, 50))[4], "1.0000")
        with self.assertRaises(ValueError):
            thumbs.grim_args((0, 0, 0, 10))


class Settings(unittest.TestCase):
    def test_private_list_accepts_program_ids_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preferences.json"
            prefs = model.Preferences(path)
            self.assertTrue(prefs.values["thumbs"])
            self.assertIn("org.keepassxc.KeePassXC", prefs.values["private_apps"])
            prefs.change(private_apps=["firefox-esr", "org.gnome.Calculator"])
            self.assertEqual(json.loads(path.read_text())["private_apps"], ["firefox-esr", "org.gnome.Calculator"])
            for bad in (["/bin/sh"], ["a b"], [""], ["x"] * 33, "firefox"):
                with self.assertRaises(ValueError):
                    prefs.change(private_apps=bad)


if __name__ == "__main__":
    unittest.main()
