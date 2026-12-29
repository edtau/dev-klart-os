"""Kom igång: the first start's sheet can always be found again, and a new person is never left on a
clean desktop with nothing to go on."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import backdrop  # noqa: E402
import lang  # noqa: E402
import welcome  # noqa: E402

KLART = ROOT / "live/config/includes.chroot/usr/local/bin/klart"


class Found(unittest.TestCase):
    def test_in_the_desktops_menu_and_labwcs(self):
        self.assertIn(("Kom igång", ("klart", "welcome")), backdrop.MENU)
        menu = (ROOT / "live/config/includes.chroot/etc/xdg/labwc/menu.xml").read_text()
        self.assertIn('<item label="Kom igång"><action name="Execute" command="klart welcome"/></item>', menu)
        self.assertIn("Get started", lang.translated_menu(menu, "en"))

    def test_sok_finds_it_by_help_too(self):
        text = KLART.read_text()
        self.assertIn('"Kom igång" + SEP + "hjälp": ("klart", "welcome")', text)
        self.assertIn('counted("search")', text)
        self.assertIn('counted("menu")', text)
        self.assertIn('if action != "desktop" and ask_desktop(action, *extra):', text, "the desktop opens it, at once")

    def test_kortkommandon_opens_it(self):
        page = (ROOT / "desktop/keyspage.py").read_text()
        self.assertIn('button("Kom igång", lambda: win.get_application().welcome(), side=True)', page)
        ui = (ROOT / "desktop/ui.py").read_text()
        self.assertIn('elif mode == "welcome":', ui)
        self.assertIn('"notes", "ai", "welcome"):', ui, "the menu's Kom igång opens in the desktop's process")

    def test_seen_when_closed_not_when_shown(self):
        sheet = (ROOT / "desktop/welcome.py").read_text()
        self.assertIn('win.connect("destroy", lambda _w: seen(config))', sheet)
        self.assertNotIn("    seen(config)\n    return win", sheet)


class Line(unittest.TestCase):
    def test_until_search_and_the_menu_are_known(self):
        with tempfile.TemporaryDirectory() as state:
            self.assertTrue(welcome.hinting(state))
            for _ in range(welcome.ENOUGH):
                welcome.used(state, "search")
            self.assertTrue(welcome.hinting(state), "the menu has not been opened yet")
            for _ in range(welcome.ENOUGH + 4):
                welcome.used(state, "menu")
            self.assertFalse(welcome.hinting(state))
            self.assertEqual(welcome.counts(state), {"search": welcome.ENOUGH, "menu": welcome.ENOUGH})
            (Path(state) / "klart" / welcome.USED).write_text("skräp")
            self.assertTrue(welcome.hinting(state), "an unreadable file starts over, never a crash")

    def test_the_words_in_both_languages(self):
        lang.use("sv")
        self.assertEqual(welcome.hint(), "Super + Mellanslag söker · Högerklick visar menyn")
        lang.use("en")
        try:
            self.assertEqual(welcome.hint(), "Super + Space searches · Right-click shows the menu")
        finally:
            lang.use("sv")

    def test_drawn_on_the_backdrop_with_the_palette(self):
        ui = (ROOT / "desktop/ui.py").read_text()
        self.assertIn('mark(Gtk.Label(label=welcome.hint()), "desktop-hint")', ui)
        self.assertIn('welcome.used(xdg.state(), "menu")', ui)
        css = (ROOT / "desktop/klart.css").read_text()
        self.assertIn("label.desktop-hint { background: alpha(@paper, 0.82); color: @muted;", css)


if __name__ == "__main__":
    unittest.main()
