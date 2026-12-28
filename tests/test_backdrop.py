import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import backdrop  # noqa: E402

MENU_XML = ROOT / "live/config/includes.chroot/etc/xdg/labwc/menu.xml"


class Menu(unittest.TestCase):
    def test_labwc_and_a_right_click_offer_the_same_menu(self):
        # Super + Escape in Labwc and a right-click on the desktop: one menu, in one order.
        xml = MENU_XML.read_text()
        root = xml[xml.index('<menu id="root-menu"'):xml.index("</menu>")]
        labwc = []
        for line in root.splitlines():
            if "<separator/>" in line:
                labwc.append(None)
            elif "<item " in line:
                label = re.search(r'label="([^"]+)"', line).group(1)
                command = re.search(r'command="([^"]+)"', line)
                labwc.append((label, tuple(command.group(1).split()) if command else None))
        self.assertEqual(labwc, list(backdrop.MENU))

    def test_sok_program_and_installningar_come_first(self):
        titles = [entry[0] for entry in backdrop.MENU if entry]
        self.assertEqual(titles[:3], ["Sök …", "Utforskaren", "Program"])
        self.assertIn("Inställningar", titles)
        self.assertIn("Byt bakgrund …", titles)

    def test_logga_ut_only_where_labwc_can(self):
        self.assertIn(("Logga ut", None), backdrop.entries(labwc=True))
        self.assertNotIn(("Logga ut", None), backdrop.entries(labwc=False))
        self.assertTrue(all(entry is None or entry[1] for entry in backdrop.entries(labwc=False)))

    def test_every_entry_in_english(self):
        english = json.loads((ROOT / "desktop/en.json").read_text(encoding="utf-8"))
        self.assertEqual([e[0] for e in backdrop.MENU if e and e[0] not in english], [])

    def test_no_line_between_groups_and_no_two_spaces_in_a_row(self):
        entries = list(backdrop.MENU)
        self.assertIsNotNone(entries[0])
        self.assertIsNotNone(entries[-1])
        self.assertFalse(any(a is None and b is None for a, b in zip(entries, entries[1:])))
        css = (ROOT / "desktop/klart.css").read_text()
        self.assertIn("menu separator.space { background: transparent;", css)


class Cover(unittest.TestCase):
    def test_a_wide_picture_is_cut_at_the_sides(self):
        self.assertEqual(backdrop.cover(3840, 1600, 1920, 1080), (2592, 1080, -336, 0))

    def test_a_tall_picture_is_cut_at_the_top_and_bottom(self):
        self.assertEqual(backdrop.cover(1000, 1000, 1920, 1080), (1920, 1920, 0, -420))

    def test_the_same_shape_fills_exactly(self):
        self.assertEqual(backdrop.cover(3840, 2160, 1920, 1080), (1920, 1080, 0, 0))

    def test_an_empty_picture_does_not_divide_by_zero(self):
        self.assertEqual(backdrop.cover(0, 0, 1920, 1080), (1920, 1080, 0, 0))


class Session(unittest.TestCase):
    def test_the_desktop_draws_its_own_background_and_keeps_swaybg_as_fallback(self):
        source = (ROOT / "desktop/ui.py").read_text()
        self.assertIn("class Backdrop:", source)
        self.assertIn('Layer.set_namespace(win, "klart-bakgrund")', source)
        self.assertIn("Layer.Layer.BACKGROUND", source)
        self.assertIn('subprocess.Popen(["swaybg", *args])', source)  # Without layer-shell.
        self.assertNotIn("se.klart", "klart-bakgrund")  # Wayfire blurs views whose app_id has se.klart.

    def test_cairo_for_python_comes_with_klart_and_with_ci(self):
        # The background is drawn with cairo: without python3-gi-cairo every frame failed in CI.
        self.assertIn("python3-gi-cairo", (ROOT / "scripts/desktop-deb").read_text())
        for name in ("gui", "screenshots", "store", "open", "themes", "apps"):
            self.assertIn("python3-gi-cairo", (ROOT / ".github/workflows" / f"{name}.yml").read_text(), name)


if __name__ == "__main__":
    unittest.main()


class Keyboard(unittest.TestCase):
    """Super + Escape: the same menu from the keyboard, in Wayfire as in Labwc."""

    def launcher(self):
        import runpy
        return runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))

    def test_super_escape_opens_the_desktops_menu_in_both(self):
        import wayfire
        rc = (ROOT / "live/config/includes.chroot/etc/xdg/labwc/rc.xml").read_text()
        self.assertIn('<keybind key="W-Escape"><action name="Execute" command="klart meny"/>', rc)
        self.assertIn(("menu", "<super> KEY_ESC", "klart meny"), wayfire.COMMANDS)

    def test_the_chosen_entry_runs(self):
        launcher = self.launcher()
        shown, ran = [], []

        def choose(entries, title, **_kw):
            shown.append((list(entries), title))
            return "Inställningar"
        launcher["desktop_menu"].__globals__["choose"] = choose
        self.assertIsNone(launcher["desktop_menu"](run=ran.append, env={"XDG_CURRENT_DESKTOP": "wayfire"}))
        self.assertEqual(ran, [["klart", "settings"]])
        entries, title = shown[0]
        self.assertEqual(title, "Meny")
        self.assertEqual(entries[:3], ["Sök …", "Utforskaren", "Program"])
        self.assertNotIn("Logga ut", entries)  # Wayfire has no such command.

    def test_logga_ut_in_labwc_and_nothing_when_closed(self):
        launcher = self.launcher()
        ran = []
        launcher["desktop_menu"].__globals__["choose"] = lambda entries, title, **_kw: "Logga ut"
        launcher["desktop_menu"](run=ran.append, env={"XDG_CURRENT_DESKTOP": "labwc"})
        self.assertEqual(ran, [["labwc", "--exit"]])
        launcher["desktop_menu"].__globals__["choose"] = lambda entries, title, **_kw: None
        self.assertEqual(launcher["desktop_menu"](run=ran.append, env={}), 0)
        self.assertEqual(len(ran), 1)
