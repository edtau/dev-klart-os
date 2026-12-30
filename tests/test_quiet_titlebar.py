"""Small windows have no title row of their own: the heading inside already says what they are."""
import re
import unittest
from pathlib import Path

DESKTOP = Path(__file__).resolve().parents[1] / "desktop"


def source(name):
    return (DESKTOP / name).read_text(encoding="utf-8")


class QuietTitlebar(unittest.TestCase):
    def test_the_small_windows_use_it(self):
        """Välkomstbladet, spelbeskedet and Snabbvisning keep only ×; Radera för alltid and the
        message dialogs no button at all, since Avbryt and Esc close them."""
        for name in ("welcome.py", "gamemessage.py", "quicklook.py"):
            self.assertRegex(source(name), r"quiet_titlebar\((win|self)\)", name)
        widgets = source("widgets.py")
        for func, needed in (("question", "quiet_titlebar(dialog, close=False)"), ("confirm", "question(owner,"),
                             ("message", "question(owner,")):
            body = re.search(r"\ndef %s\(.*?(?=\ndef )" % func, widgets, re.S).group(0)
            self.assertIn(needed, body, func)
        # GTK's own message window keeps the light or dark the program started with: white, with
        # white words on its button, once KLART had turned dark.
        for path in DESKTOP.glob("*.py"):
            self.assertNotIn("Gtk.MessageDialog(", path.read_text(encoding="utf-8"), path.name)

    def test_only_close_and_no_title_text(self):
        helper = re.search(r"\ndef quiet_titlebar\(.*?(?=\ndef )", source("widgets.py"), re.S).group(0)
        self.assertIn('set_decoration_layout(":close" if close else "")', helper)
        self.assertIn("set_custom_title(box())", helper)
        # The window keeps its own title for Alt + Tab: GTK copies the header's title to the window.
        self.assertIn("bar.set_title(window.get_title())", helper)
        self.assertLess(helper.index("bar.set_title("), helper.index("window.set_titlebar(bar)"))

    def test_the_strip_is_the_windows_own_surface(self):
        css = source("klart.css")
        # GTK paints the window's background under the content only: the strip needs its own, the same.
        self.assertRegex(css, r"headerbar\.quiet, headerbar\.quiet:backdrop \{ background: @paper;")
        self.assertRegex(css, r"window, \.paper,[^{]*\{\s*background: @paper;")
        self.assertIn("window.glass headerbar.quiet, window.glass headerbar.quiet:backdrop { background: alpha(@paper, %(window)s); }",
                      source("widgets.py"))
        self.assertIn("window.glass, window.glass.background { background: alpha(@paper, %(window)s); }", source("widgets.py"))

    def test_the_welcome_sheet_keeps_its_width(self):
        welcome = source("welcome.py")
        self.assertIn("column.set_size_request(560, -1)", welcome)
        self.assertNotIn("set_default_size", welcome)


if __name__ == "__main__":
    unittest.main()
