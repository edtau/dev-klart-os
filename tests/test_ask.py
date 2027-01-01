"""Be: sentences taken apart, files found, and what was asked for done and taken back. Real files in a folder."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest import mock
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import ask  # noqa: E402
import deeds  # noqa: E402
import lang  # noqa: E402
import search  # noqa: E402

FILES = ("Anteckningar/Romanen/Kapitel/Kapitel 1.md", "Anteckningar/Romanen/Kapitel/Kapitel 2.md", "Anteckningar/Romanen/Kapitel/Kapitel 3.md",
         "Anteckningar/Romanen/Kapitel/Kapitel 10.md", "Anteckningar/Romanen/Bilder/Karta över ön.svg", "Dokument/Annat/karta.txt", "Dokument/Annat/Kapitel 1.odt",
         "Hämtat/IMG_1.jpg", "Hämtat/IMG_2.jpg", "Dokument/Rapport och bilaga.odt", "Dokument/Brev.odt", "Bilder/x.png")


class Home(unittest.TestCase):
    def setUp(self):
        lang.use("sv")
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.home = Path(self.folder.name) / "eddie"
        for name in FILES:
            path = self.home / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)
        with zipfile.ZipFile(self.home / "Hämtat/spel.zip", "w") as archive:
            archive.writestr("spel/bana.txt", "1")

    def finder(self, **more):
        return ask.Finder(self.home, folders={"DOWNLOAD": self.home / "Hämtat", "PICTURES": self.home / "Bilder"}, **more)

    def plan(self, text, **more):
        return ask.plan(ask.read(text), self.finder(**more))

    def names(self, text, **more):
        return [path.name for path in self.plan(text, **more).items]

    def all(self):
        return sorted(str(path.relative_to(self.home)) for path in self.home.rglob("*"))


class Sentence(unittest.TestCase):
    def test_the_verbs(self):
        for text, verb, what in (
                ("gör en bok av kapitel 1 till 3, med kartan först", ask.BOOK, "kapitel 1 till 3"),
                ("Kan du göra en bok av kapitel 1", ask.BOOK, "kapitel 1"),
                ("gör en pdf av brevet", ask.BOOK, "brevet"),
                ("slå ihop a.pdf och b.pdf", ask.BOOK, "a.pdf och b.pdf"),
                ("make a book of chapter 1 to 3", ask.BOOK, "chapter 1 to 3"),
                ("packa upp spel.zip", ask.UNPACK, "spel.zip"),
                ("packa kapitel 1 till 3", ask.PACK, "kapitel 1 till 3"),
                ("gör bilderna i Sommaren mindre", ask.SHRINK, "bilderna i Sommaren"),
                ("släng spel.zip", ask.TRASH, "spel.zip"),
                ("flytta kapitel 1 till 3 till Arkiv", ask.MOVE, "kapitel 1 till 3")):
            with self.subTest(text=text):
                wish = ask.read(text)
                self.assertEqual((wish and wish.verb, wish.what if wish else ""), (verb, what))

    def test_what_is_no_request(self):
        for text in ("", "kapitel 3", "gör en kaka", "packa upp", "flytta", "mörkt läge", "hur gör jag en bok", "packlista"):
            self.assertIsNone(ask.read(text), text)

    def test_first_last_and_a_name(self):
        wish = ask.read("gör en bok av kapitel 1, 2 och 3 med kartan först och med brevet sist som heter Fyren")
        self.assertEqual((wish.what, wish.first, wish.last, wish.name), ("kapitel 1, 2 och 3", "kartan", "brevet", "Fyren"))


class Found(Home):
    def test_the_vision(self):
        plan = self.plan("gör en bok av kapitel 1 till 3, med kartan först")
        self.assertEqual([path.name for path in plan.items], ["Karta över ön.svg", "Kapitel 1.md", "Kapitel 2.md", "Kapitel 3.md"])
        self.assertEqual(plan.target, self.home / "Anteckningar/Romanen/Kapitel/Romanen.pdf")
        self.assertEqual(plan.lines, ["Karta över ön ligger på första sidan.", "Kapitel 1, 2 och 3 följer i ordning.", "Boken heter Romanen.pdf och läggs i Kapitel."])

    def test_ways_to_say_which(self):
        for text, names in (
                ("gör en bok av kapitel 1, 2 och 10", ["Kapitel 1.md", "Kapitel 2.md", "Kapitel 10.md"]),
                ("gör en bok av kapitel 3-1", ["Kapitel 3.md", "Kapitel 2.md", "Kapitel 1.md"]),
                ("gör en bok av Romanen", ["Kapitel 1.md", "Kapitel 2.md", "Kapitel 3.md", "Kapitel 10.md"]),
                ("gör en bok av kapitlen i Romanen", ["Kapitel 1.md", "Kapitel 2.md", "Kapitel 3.md", "Kapitel 10.md"]),
                ("gör en pdf av Rapport och bilaga", ["Rapport och bilaga.odt"]),
                ("gör en pdf av brevet", ["Brev.odt"]),
                ("flytta alla bilder i Hämtat till Bilder", ["IMG_1.jpg", "IMG_2.jpg"]),
                ("packa upp spel", ["spel.zip"])):
            with self.subTest(text=text):
                self.assertEqual(self.names(text), names)

    def test_the_same_with_the_index(self):
        paths = [str(path) + ("/" if path.is_dir() else "") for path in self.home.rglob("*")]
        files = search.Files((paths, [0] * len(paths)), self.home)
        self.assertEqual(self.names("gör en bok av kapitel 1 till 3, med kartan först", files=files), ["Karta över ön.svg", "Kapitel 1.md", "Kapitel 2.md", "Kapitel 3.md"])

    def test_what_is_marked_in_the_folder(self):
        chosen = [self.home / "Hämtat/IMG_2.jpg"]
        self.assertEqual(self.names("gör de här mindre", chosen=chosen, here=self.home / "Hämtat"), ["IMG_2.jpg"])
        self.assertEqual(self.names("släng bilderna", here=self.home / "Hämtat"), ["IMG_1.jpg", "IMG_2.jpg"])
        with self.assertRaisesRegex(ask.Doubt, "Markera"):
            self.plan("släng de här")

    def test_doubts_say_what_is_missing(self):
        for text, said in (("gör en bok av kapitel 7", "kapitel 7"), ("flytta bilderna i Ingenstans till Bilder", "Ingenstans"), ("släng bilderna", "I vilken mapp"),
                           ("flytta bilderna i Hämtat till Hämtat", "redan"), ("gör en bok av sida 1 till 9000", "för många")):
            with self.subTest(text=text), self.assertRaisesRegex(ask.Doubt, said):
                self.plan(text)

    def test_a_name_with_the_word_that_parts(self):
        plan = self.plan("byt namn på brevet till Till Anna")
        self.assertEqual((plan.items[0].name, plan.names), ("Brev.odt", ["Till Anna.odt"]))

    def test_never_the_whole_home(self):
        with self.assertRaises(ask.Doubt):
            self.plan("släng eddie")

    def test_quick_on_twenty_thousand_names(self):
        paths = [str(self.home / f"Arkiv/{n % 90}/Fil {n}.txt") for n in range(20000)] + [str(self.home / name) for name in FILES]
        finder = self.finder(files=search.Files((paths, [0] * len(paths)), self.home))
        wish = ask.read("gör en bok av kapitel 1 till 3, med kartan först")
        started = time.perf_counter()
        ask.plan(wish, finder)
        self.assertLess(time.perf_counter() - started, .4)


class Model(Home):
    def test_its_words_go_the_same_way(self):
        text = "jag skulle vilja ha kapitel 1 och 2 som en bok"
        wish = ask.checked(json.dumps({"verb": "book", "what": "kapitel 1 och 2"}), text)
        self.assertEqual([path.name for path in ask.plan(wish, self.finder()).items], ["Kapitel 1.md", "Kapitel 2.md"])

    def test_what_nobody_wrote_is_refused(self):
        for answer in ('{"verb": "trash", "what": "allt i Dokument"}', '{"verb": "none", "what": ""}', '{"verb": "rm -rf", "what": "kapitel 1"}', "inte json", "[]",
                       '{"verb": "move", "what": "kapitel 1", "where": "/etc"}'):
            with self.subTest(answer=answer), self.assertRaises(ask.Doubt):
                ask.checked(answer, "jag vill ha kapitel 1 som en bok")

    def test_it_is_asked_for_a_few_words_only(self):
        client = mock.Mock()
        client.chat.return_value = '{"verb": "book", "what": "kapitel 1"}'
        ask.by_model(client, "modell", "jag vill ha kapitel 1 som en bok")
        self.assertEqual(client.chat.call_args.kwargs["form"], ask.FORM)
        self.assertNotIn(str(self.home), json.dumps(client.chat.call_args.args[1]))


class Done(Home):
    """Each is done, and then everything is as it was. Papperskorgen is stood in for."""

    def setUp(self):
        super().setUp()
        gone = Path(self.folder.name) / "papperskorg"
        gone.mkdir()
        for name, stand_in in (("trash", lambda path: os.rename(path, gone / Path(path).name)),
                               ("untrash", lambda paths: [os.rename(gone / path.name, path) for path in paths])):
            patch = mock.patch.object(deeds, name, stand_in)
            patch.start()
            self.addCleanup(patch.stop)

    def there_and_back(self, text):
        before = self.all()
        out, back = deeds.do(self.plan(text))
        after = self.all()
        self.assertNotEqual(before, after)
        back()
        self.assertEqual(self.all(), before)
        return set(after) - set(before), out

    def test_move(self):
        new, _out = self.there_and_back("flytta bilderna i Hämtat till Bilder")
        self.assertEqual(new, {"Bilder/IMG_1.jpg", "Bilder/IMG_2.jpg"})

    def test_move_to_a_folder_that_is_made(self):
        new, out = self.there_and_back("flytta bilderna i Hämtat till Sommaren 2026")
        self.assertEqual(out, self.home / "Hämtat/Sommaren 2026")
        self.assertIn("Hämtat/Sommaren 2026/IMG_1.jpg", new)

    def test_copy(self):
        self.there_and_back("kopiera brevet till Bilder")

    def test_new_names(self):
        new, _out = self.there_and_back("byt namn på bilderna i Hämtat till Båten")
        self.assertEqual(new, {"Hämtat/Båten 1.jpg", "Hämtat/Båten 2.jpg"})

    def test_new_names_that_are_each_others(self):
        folder = self.home / "Hämtat"
        plan = ask.Plan(ask.RENAME, [folder / "IMG_1.jpg", folder / "IMG_2.jpg"], folder, [], "", ["IMG_2.jpg", "IMG_1.jpg"])
        _out, back = deeds.do(plan)
        self.assertEqual((folder / "IMG_2.jpg").read_text(), "Hämtat/IMG_1.jpg")
        back()
        self.assertEqual((folder / "IMG_1.jpg").read_text(), "Hämtat/IMG_1.jpg")

    def test_a_name_that_was_taken_meanwhile_changes_nothing(self):
        plan = self.plan("byt namn på bilderna i Hämtat till Båten")
        (self.home / "Hämtat/Båten 2.jpg").write_text("annan")
        before = self.all()
        with self.assertRaises(OSError):
            deeds.do(plan)
        self.assertEqual(self.all(), before)
        self.assertEqual((self.home / "Hämtat/Båten 2.jpg").read_text(), "annan")

    def test_pack_and_unpack(self):
        new, out = self.there_and_back("packa kapitel 1 till 3")
        self.assertEqual(out.name, "Romanen.zip")
        new, out = self.there_and_back("packa upp spel.zip")
        self.assertEqual(out.name, "spel")

    def test_trash(self):
        before = self.all()
        _out, back = deeds.do(self.plan("släng brevet"))
        self.assertNotIn("Dokument/Brev.odt", self.all())
        back()
        self.assertEqual(self.all(), before)

    def test_what_is_gone_is_said(self):
        plan = self.plan("släng brevet")
        (self.home / "Dokument/Brev.odt").unlink()
        with self.assertRaisesRegex(OSError, "finns inte"):
            deeds.do(plan)


class Book(Home):
    def setUp(self):
        super().setUp()
        try:
            import bookpdf
        except (ImportError, ValueError):
            self.skipTest("no cairo or GTK here")
        self.pdf = bookpdf

    def test_the_book_is_what_was_shown(self):
        chapter = self.home / "Anteckningar/Romanen/Kapitel/Kapitel 1.md"
        chapter.write_text("Diesel  620 kr\nMat  980 kr\nTillsammans = 1 600 kr\n\n**Nu** var det *tyst*.\n" + "Båten gick en gång i veckan. " * 400)
        (self.home / "Anteckningar/Romanen/Bilder/Karta över ön.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="30" height="40"><path d="M1 1h20"/></svg>')
        plan = self.plan("gör en bok av kapitel 1 till 3, med kartan först")
        pages = len(self.pdf.sheets(self.pdf.parts(plan.items), 100, .2))
        self.assertGreater(pages, 5)  # The map, three chapters, and the long one over several pages.
        out, _back = deeds.do(plan)
        self.assertTrue(out.read_bytes().startswith(b"%PDF"))
        self.assertEqual(self.pdf.typeset(plan.items, self.home / "igen.pdf"), pages)

    def test_signs_are_not_printed(self):
        page = self.home / "Sida.md"
        page.write_text("## Rubrik\n**Nu** var det *tyst*.\n- [x] Boka\n- två\n1. ett\n```\nkod\n```\n> citat\n")
        self.assertEqual([(block.kind, block.text) for block in self.pdf.page(page)],
                         [("h2", "Rubrik"), ("para", "Nu var det tyst."), ("item", "☑ Boka"), ("item", "– två"), ("item", "1. ett"), ("code", "kod"), ("quote", "citat"), ("space", "")])
        self.assertEqual(self.pdf.page(page)[1].marks, [("bold", 0, 2), ("italic", 11, 15)])

    def test_a_chapter_that_says_its_own_name(self):
        page = self.home / "01.md"
        page.write_text("Kapitel 1\n\nBåten gick.")
        title, blocks = self.pdf.parts([page])[0]
        self.assertEqual((title, blocks[0].kind, blocks[0].text), ("", "title", "Kapitel 1"))


if __name__ == "__main__":
    unittest.main()
