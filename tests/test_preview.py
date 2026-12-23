"""Snabbvisning in Utforskaren: what each file shows, the start of a text, the PDF's first page
and stepping through a folder. The window itself is tried in tests/gui_probe.py."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import preview  # noqa: E402


class Kinds(unittest.TestCase):
    def test_each_file_shows_what_it_is(self):
        with tempfile.TemporaryDirectory() as base:
            folder = Path(base, "Resor")
            folder.mkdir()
            self.assertEqual(preview.kind(folder), "mapp")
        for name, kind in (("Gryning.PNG", "bild"), ("foto.webp", "bild"), ("Rapport.pdf", "pdf"),
                           ("Semester.mkv", "film"), ("Läs mig.txt", "text"), ("anteckning.md", "text"),
                           ("skript.py", "text"), ("Budget.ods", None), ("låt.flac", None), ("utan", None)):
            self.assertEqual(preview.kind(Path("/nowhere", name)), kind, name)

    def test_a_long_text_shows_its_start_and_bad_bytes_do_no_harm(self):
        with tempfile.TemporaryDirectory() as base:
            path = Path(base, "logg.txt")
            path.write_bytes("Hej världen\n".encode() * 10 + b"\xff\xfe")
            text, cut = preview.excerpt(path)
            self.assertTrue(text.startswith("Hej världen\n") and not cut)
            text, cut = preview.excerpt(path, limit=19)
            self.assertEqual((text, cut), ("Hej världen\nHej v\ufffd", True))  # "ä" cut in half.

    def test_the_pdf_page_is_drawn_by_pdftoppm_with_its_name_last(self):
        command = preview.pdf_command(Path("/h/-r Rapport.pdf"), Path("/tmp/x/sida"), 800)
        self.assertEqual(command[:2], ["pdftoppm", "-f"])
        self.assertEqual(command[-3:], ["--", "/h/-r Rapport.pdf", "/tmp/x/sida"])
        self.assertIn("-singlefile", command)

    def test_arrows_stay_at_the_ends_and_pictures_never_grow(self):
        names = ["a.png", "b.txt", "c.pdf"]
        self.assertEqual(preview.step(names, "a.png", 1), "b.txt")
        self.assertEqual(preview.step(names, "c.pdf", 1), "c.pdf")
        self.assertEqual(preview.step(names, "a.png", -1), "a.png")
        self.assertEqual(preview.step(names, "borta", 1), "a.png")
        self.assertIsNone(preview.step([], "a", 1))
        self.assertEqual(preview.fit(4000, 2000, 800, 600), (800, 400))
        self.assertEqual(preview.fit(100, 50, 800, 600), (100, 50))


class Explorer(unittest.TestCase):
    def test_space_typing_and_ctrl_alt_t_are_wired_and_listed(self):
        explorer = (ROOT / "desktop/explorer.py").read_text()
        self.assertIn("elif not state and k == Gdk.KEY_space and page.has_view_focus():", explorer)
        self.assertIn("page.type_to_find(typed(event))", explorer)
        self.assertIn("elif state == (ctrl | alt) and k == Gdk.KEY_t: page.terminal_here()", explorer)
        keys = (ROOT / "desktop/shortcuts.py").read_text()
        for line in ('("Mellanslag", "Snabbvisning', '("Skriv", "Sök i mappen direkt', '("Ctrl + Alt + T", "Terminal i mappen")'):
            self.assertIn(line, keys)


if __name__ == "__main__":
    unittest.main()
