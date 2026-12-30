"""KLART Anteckningar: notebooks, sections and pages as files, search and formatting."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import notes  # noqa: E402


class Store(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = notes.root(Path(work.name))
        self.base.mkdir()

    def test_first_run_makes_one_notebook_once(self):
        page = notes.first_run(self.base)
        self.assertEqual(page.relative_to(self.base).parts, ("Min anteckningsbok", "Allmänt", "Välkommen.md"))
        self.assertIn("## Ordning", notes.load(page))
        self.assertIsNone(notes.first_run(self.base))

    def test_old_zim_files_at_the_top_are_not_notebooks(self):
        (self.base / "notebook.zim").write_text("[Notebook]")
        (self.base / "Start.txt").write_text("x")
        (self.base / ".zim").mkdir()
        self.assertEqual(notes.notebooks(self.base), [])
        self.assertIsNotNone(notes.first_run(self.base))

    def test_create_list_and_never_replace(self):
        book = notes.new_notebook(self.base, "  Jobb  ")
        self.assertEqual(notes.sections(book), [book / "Allmänt"])
        section = notes.new_section(book, "Möten")
        first = notes.new_page(section)
        second = notes.new_page(section)
        self.assertEqual([p.name for p in notes.pages(section)], ["Ny sida.md", "Ny sida 2.md"])
        notes.save(first, "a")
        moved = notes.rename(second, "Ny sida")
        self.assertEqual(moved.name, "Ny sida 3.md")
        self.assertEqual(notes.load(first), "a")
        self.assertEqual(notes.rename(first, "Ny sida"), first)
        renamed = notes.rename(section, "Möten 2026")
        self.assertTrue((renamed / "Ny sida.md").is_file())

    def test_names_are_cleaned(self):
        self.assertEqual(notes.clean(" a/b  c "), "a-b c")
        for bad in ("", "  ", "..", "/"[:0]):
            with self.assertRaises(ValueError):
                notes.clean(bad)
        with self.assertRaises(ValueError):
            notes.clean("x" * 300)

    def test_text_and_pictures_folders_are_not_pages_or_sections(self):
        book = notes.new_notebook(self.base, "B")
        section = book / "Allmänt"
        (section / "lista.txt").write_text("gammal")
        (section / "bild.png").write_bytes(b"x")
        page = notes.new_page(section, "Sida")
        picture = notes.picture_path(page)
        picture.write_bytes(b"png")
        self.assertEqual([p.name for p in notes.pages(section)], ["lista.txt", "Sida.md"])
        self.assertEqual(notes.sections(book), [section])
        link = notes.picture_link(page, picture)
        self.assertTrue(link.startswith("![](.bilder/Sida-"))
        self.assertEqual(notes.pictures(page, f"text\n{link}\n![](../../hemligt.png)"), [(1, picture.resolve())])

    def test_search_finds_words_anywhere_title_first(self):
        book = notes.new_notebook(self.base, "Hem")
        section = book / "Allmänt"
        notes.save(notes.new_page(section, "Inköp"), "mjölk\nbröd och SMÖR\n")
        notes.save(notes.new_page(section, "Recept"), "# Kaka\nsmör, socker\n")
        notes.save(notes.new_page(section, "Smör och bröd"), "")
        hits = notes.search(self.base, "smör")
        self.assertEqual([h.page.stem for h in hits], ["Smör och bröd", "Inköp", "Recept"])
        self.assertEqual(hits[1].line, "bröd och SMÖR")
        self.assertEqual([h.page.stem for h in notes.search(self.base, "smör socker")], ["Recept"])
        self.assertEqual(notes.search(self.base, "  "), [])
        self.assertEqual(notes.where(self.base, hits[0].page), "Hem  ·  Allmänt")


class Formatting(unittest.TestCase):
    def tags(self, text):
        return [(tag, text[a:b]) for tag, a, b in notes.spans(text)]

    def test_headings_lists_and_boxes(self):
        tags = self.tags("# Titel\n- punkt\n- [x] klar\n- [ ] kvar\n> citat")
        self.assertIn(("h1", "# Titel"), tags)
        self.assertIn(("syntax", "# "), tags)  # Hidden away from the cursor's line.
        self.assertIn(("marker", "- "), tags)  # List dashes always show.
        self.assertIn(("check", "- [x] "), tags)
        self.assertIn(("done", "klar"), tags)
        self.assertNotIn(("done", "kvar"), tags)
        self.assertIn(("quote", "> citat"), tags)

    def test_inline_and_fenced_code(self):
        tags = self.tags("**fet** och *kursiv* och `kod` och [länk](https://x)\n```py\nx = *y*\n```")
        for pair in (("bold", "fet"), ("italic", "kursiv"), ("code", "kod"), ("link", "länk"), ("code", "x = *y*")):
            self.assertIn(pair, tags)
        self.assertNotIn(("italic", "y"), tags)  # Nothing inside a code block is formatted.
        self.assertNotIn(("italic", "*fet*"), tags)
        self.assertIn(("syntax", "**"), tags)
        self.assertIn(("syntax", "](https://x)"), tags)

    def test_a_line_alone_says_the_same_as_in_the_page(self):
        # Anteckningar formats only the lines that were edited: one line and where it stands is enough.
        lines = ["# Titel", "**fet** text", "```", "# inte en rubrik", "```", "- [x] klar", "> citat"]
        self.assertEqual(notes.fences(lines), [False, False, False, True, True, False, False])
        self.assertEqual(notes.line_spans("# x", True), [("code", 0, 3)])
        whole, offset = [], 0
        for line, fenced in zip(lines, notes.fences(lines)):
            whole += [(tag, offset + a, offset + b) for tag, a, b in notes.line_spans(line, fenced)]
            offset += len(line) + 1
        self.assertEqual(notes.spans("\n".join(lines)), whole)

    def test_offsets_cover_unicode_and_many_lines(self):
        text = "å\n## Rubrik med ö"
        self.assertIn(("h2", "## Rubrik med ö"), self.tags(text))

    def test_lists_continue_and_end(self):
        self.assertEqual(notes.continuation("- köp mjölk"), "- ")
        self.assertEqual(notes.continuation("  * a"), "  * ")
        self.assertEqual(notes.continuation("- [x] klar"), "- [ ] ")
        self.assertEqual(notes.continuation("3. tre"), "4. ")
        self.assertEqual(notes.continuation("- "), "")
        self.assertEqual(notes.continuation("- [ ] "), "")
        self.assertIsNone(notes.continuation("vanlig text"))

    def test_boxes_and_headings_toggle(self):
        self.assertEqual(notes.toggle_check("- [ ] a"), "- [x] a")
        self.assertEqual(notes.toggle_check("- [x] a"), "- [ ] a")
        self.assertEqual(notes.toggle_check("- a"), "- [ ] a")
        self.assertEqual(notes.toggle_check("  text"), "  - [ ] text")
        self.assertEqual(notes.heading("text", 2), "## text")
        self.assertEqual(notes.heading("## text", 2), "text")
        self.assertEqual(notes.heading("# text", 3), "### text")

    def test_words(self):
        self.assertEqual(notes.words("Hej på dig, 3 gånger!"), 5)


if __name__ == "__main__":
    unittest.main()
