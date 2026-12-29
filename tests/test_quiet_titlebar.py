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
        for func in ("confirm", "message"):
            body = re.search(r"\ndef %s\(.*?(?=\ndef )" % func, widgets, re.S).group(0)
            self.assertIn("quiet_titlebar(dialog, close=False)", body, func)

    def test_only_close_and_no_title_text(self):
        helper = re.search(r"\ndef quiet_titlebar\(.*?(?=\ndef )", source("widgets.py"), re.S).group(0)
        self.assertIn('set_decoration_layout(":close" if close else "")', helper)
        self.assertIn("set_custom_title(box())", helper)
        # The window keeps its own title for Alt + Tab: GTK copies the header's title to the window.
        self.assertIn("bar.set_title(window.get_title())", helper)
        self.assertLess(helper.index("bar.set_title("), helper.index("window.set_titlebar(bar)"))

    def test_the_strip_is_the_windows_own_surface(self):
        css = source("klart.css")
        self.assertRegex(css, r"headerbar\.quiet, headerbar\.quiet:backdrop \{ background: transparent;")
        self.assertIn("window.glass headerbar.quiet, window.glass headerbar.quiet:backdrop { background: transparent; }",
                      source("widgets.py"))


if __name__ == "__main__":
    unittest.main()
