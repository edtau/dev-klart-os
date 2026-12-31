"""Kom igång: the first start's sheet can always be found again, and the desktop itself stays empty."""
from pathlib import Path
import runpy
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import backdrop  # noqa: E402
import lang  # noqa: E402

KLART = ROOT / "live/config/includes.chroot/usr/local/bin/klart"


class Found(unittest.TestCase):
    def test_in_the_desktops_menu_and_labwcs(self):
        self.assertIn(("Kom igång", ("klart", "welcome")), backdrop.MENU)
        menu = (ROOT / "live/config/includes.chroot/etc/xdg/labwc/menu.xml").read_text()
        self.assertIn('<item label="Kom igång"><action name="Execute" command="klart welcome"/></item>', menu)
        self.assertIn("Get started", lang.translated_menu(menu, "en"))

    def test_sok_finds_it_by_help_too(self):
        text = (ROOT / "desktop/entries.py").read_text()
        self.assertIn('"Kom igång" + SEP + "hjälp": ("klart", "welcome")', text)
        self.assertIn("welcome", runpy.run_path(str(KLART))["PAGES"], "the desktop opens it, at once")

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


    def test_its_one_button_opens_sok(self):
        """Börja closed the sheet over an empty desktop, and the way on had to be remembered."""
        sheet = (ROOT / "desktop/welcome.py").read_text()
        self.assertIn('button("Öppna Sök", lambda: (app.asked(["search"]), win.destroy()))', sheet)
        self.assertEqual(sheet.count('"primary"'), 1)
        self.assertEqual(sheet.count("button("), 2, "and the other languages, as quiet words")
        self.assertNotIn("hamta", sheet, "a model is offered in the AI window, when one is needed")


class Desktop(unittest.TestCase):
    def test_the_desktop_is_the_picture_and_nothing_else(self):
        """Eddie, December 2026: a line about Sök on the desktop adds nothing but noise."""
        ui = (ROOT / "desktop/ui.py").read_text()
        surface = ui[ui.index("class Backdrop"):ui.index("class Session")]
        for text in ("Gtk.Label", "label(", "Gtk.Overlay", "add_overlay"):
            self.assertNotIn(text, surface)
        self.assertNotIn("desktop-hint", (ROOT / "desktop/klart.css").read_text())
        self.assertNotIn("counted(", KLART.read_text(), "nor is it counted how often Sök is opened")


if __name__ == "__main__":
    unittest.main()
