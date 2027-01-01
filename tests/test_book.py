"""A whole book corrected by the local AI: what is suggested, how it is written in the document, and a work that
takes several nights. Real models are tried by book_trial.py, and LibreOffice itself by tracked_trial.py."""
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest import TestCase
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import ai  # noqa: E402
import bookjob  # noqa: E402
import lang  # noqa: E402
import manuscript  # noqa: E402
import proof  # noqa: E402

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
ODF = " ".join(f'xmlns:{name}="urn:oasis:names:tc:opendocument:xmlns:{name}:1.0"' for name in ("office", "text", "style", "table", "draw"))


def word(path, *paragraphs):
    """A .docx of paragraphs given as XML, or as plain words."""
    body = "".join(p if p.startswith("<") else f'<w:p><w:r><w:t xml:space="preserve">{p}</w:t></w:r></w:p>' for p in paragraphs)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as out:
        out.writestr("[Content_Types].xml", "<Types/>")
        out.writestr("word/document.xml", f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document {W}><w:body>{body}<w:sectPr/></w:body></w:document>')
        out.writestr("word/styles.xml", "<styles/>")
    return Path(path)


def writer(path, *paragraphs):
    body = "".join(p if p.startswith("<") else f'<text:p text:style-name="P1">{p}</text:p>' for p in paragraphs)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as out:
        out.writestr("mimetype", "application/vnd.oasis.opendocument.text", zipfile.ZIP_STORED)
        out.writestr("content.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<office:document-content {ODF}><office:body><office:text>'
                     f"{body}</office:text></office:body></office:document-content>")
    return Path(path)


def heading(text, suffix):
    return f'<w:p><w:pPr><w:pStyle w:val="Rubrik1"/></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>' if suffix == ".docx" else \
        f'<text:h text:outline-level="1">{text}</text:h>'


def xml(path):
    with zipfile.ZipFile(path) as archive:
        return archive.read("word/document.xml" if Path(path).suffix == ".docx" else "content.xml").decode()


class Base(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        lang.use("sv")


class Suggestions(TestCase):
    def found(self, before, after, **more):
        got = proof.suggestions(before, after, **more)
        return None if got is None else [(change.old, change.new) for change in got]

    def test_faults_put_right_are_suggested_as_whole_words(self):
        for before, after, expected in (
                ("Hon satte på sig regn kappan.", "Hon satte på sig regnkappan.", [("regn kappan", "regnkappan")]),
                ("Dem gick hem.", "De gick hem.", [("Dem", "De")]),
                ("Hon gick gick hem.", "Hon gick hem.", [(" gick", "")]),
                ("Det var ett stor hus.", "Det var ett stort hus.", [("stor", "stort")]),
                ("Han sa att att hon var sen", "Han sa att hon var sen.", [(" att", ""), ("", ".")]),
                ("He did'nt know.", "He didn't know.", [("did'nt", "didn't")])):
            self.assertEqual(self.found(before, after), expected, before)

    def test_what_the_model_would_rather_have_written_is_not(self):
        """Small models make the sentence better, change a number or give someone another name."""
        text = "Maja var trettiotvå år och hade bott på Storgatan 12 sedan 1994, sa hon."
        for after in ("Maja var trettiotvå år och hade bott på Storgatan 14 sedan 1994, sa hon.",
                      "Maja var trettiotvå år och hade bott på Storgatan 12 sedan 1994, viskade hon.",
                      "Maria var trettiotvå år och hade bott på Storgatan 12 sedan 1994, sa hon.",
                      "Maja var trettiotvå år gammal nu och hade bott på Storgatan 12 sedan 1994, sa hon."):
            self.assertEqual(self.found(text, after, names=frozenset({"Maja"})), [], after)
        self.assertIsNone(self.found(text, "Här är den rättade texten."))
        self.assertIsNone(self.found(text, ""))

    def test_the_books_own_quotes_and_dashes_stay(self):
        self.assertEqual(self.found("”Kom”, sa hon – och gick …", '"Kom", sa hon - och gick ...'), [])

    def test_a_word_is_only_taken_away_when_it_stands_twice(self):
        self.assertEqual(self.found("Hon var inte glad i dag.", "Hon var glad i dag."), [])

    def test_paragraphs_keep_their_places_when_the_model_loses_count(self):
        paragraphs = ["Dem kom.", "", "* * *", "Hon gick gick hem."]
        self.assertEqual(proof.readings(paragraphs), [[0, 3]])

        def chat(messages):
            asked = messages[-1]["content"]
            return {"Dem kom.": "De kom.", "Hon gick gick hem.": "```\nHon gick hem.\n```"}.get(asked, "De kom. Hon gick hem.")
        found = proof.read(paragraphs, [0, 3], chat)
        self.assertEqual({index: [(c.start, c.old, c.new) for c in changes] for index, changes in found.items()},
                         {0: [(0, "Dem", "De")], 3: [(3, " gick", "")]})


class Documents(Base):
    def make(self, suffix, *paragraphs):
        return (word if suffix == ".docx" else writer)(self.folder / f"Boken{suffix}", *paragraphs)

    def fix(self, book, index, old, new, tracked=True):
        at = book.paragraphs[index].index(old)
        return {index: [(proof.Change(at, at + len(old), old, new), tracked)]}

    def test_a_change_goes_over_looks_and_only_touches_its_own_words(self):
        for suffix, paragraph, around in (
                (".docx", '<w:p w:rsidR="1"><w:r><w:t xml:space="preserve">Hon tog regn </w:t></w:r><w:r><w:rPr><w:i/></w:rPr><w:t>kappan &amp; gick</w:t></w:r></w:p>', "<w:rPr><w:i/></w:rPr>"),
                (".odt", '<text:p text:style-name="P1">Hon tog regn <text:span text:style-name="T1">kappan &amp; gick</text:span></text:p>', '<text:span text:style-name="T1">')):
            source = self.make(suffix, "Före.", paragraph, "Efter.")
            book = manuscript.Manuscript(source)
            self.assertEqual(book.paragraphs, ["Före.", "Hon tog regn kappan & gick", "Efter."])
            clean = book.save(self.folder / f"klar{suffix}", self.fix(book, 1, "regn kappan", "regnkappan", False))
            self.assertEqual(manuscript.Manuscript(clean).paragraphs[1], "Hon tog regnkappan & gick")
            self.assertIn(around, xml(clean))
            shown = book.save(self.folder / f"sparad{suffix}", self.fix(book, 1, "regn kappan", "regnkappan"))
            text = xml(shown)
            self.assertIn("KLART", text)
            self.assertTrue(text.startswith(xml(source).split("Hon tog")[0].split("<office:text>")[0]))
            self.assertTrue(text.endswith(xml(source).partition("Efter")[2]))
            with self.assertRaisesRegex(manuscript.Trouble, "spårade ändringar"):
                manuscript.Manuscript(shown)
            with zipfile.ZipFile(source) as before, zipfile.ZipFile(shown) as after:
                self.assertEqual(before.namelist(), after.namelist())

    def test_spaces_that_would_be_lost_are_kept(self):
        source = self.make(".odt", 'Hon gick<text:s text:c="3"/>gick hem.')
        book = manuscript.Manuscript(source)
        self.assertEqual(book.paragraphs, ["Hon gick   gick hem."])
        saved = book.save(self.folder / "b.odt", self.fix(book, 0, "   gick", "", False))
        self.assertEqual(manuscript.Manuscript(saved).paragraphs, ["Hon gick hem."])
        saved = book.save(self.folder / "c.odt", self.fix(book, 0, "gick hem", "gick  hem", False))
        self.assertEqual(manuscript.Manuscript(saved).paragraphs, ["Hon gick   gick  hem."])

    def test_notes_fields_and_tables_of_contents_are_left_alone(self):
        contents = '<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText>TOC</w:instrText></w:r><w:r><w:t>Kapitel 1</w:t></w:r></w:p>'
        note = '<w:p><w:r><w:t>Ord</w:t></w:r><w:r><w:footnoteReference w:id="2"/></w:r><w:r><w:tab/><w:t xml:space="preserve"> ett</w:t></w:r></w:p>'
        book = manuscript.Manuscript(self.make(".docx", contents, note))
        self.assertEqual(book.paragraphs, ["Ord\t ett"])
        self.assertFalse(book.fits(0, proof.Change(0, 5, "Ord\t ", "Ord ")))  # Over the tab.
        saved = book.save(self.folder / "b.docx", self.fix(book, 0, "ett", "en"))
        self.assertIn('<w:footnoteReference w:id="2"/>', xml(saved))
        note = '<text:p>Ord<text:note><text:note-citation>1</text:note-citation><text:note-body><text:p>Noten</text:p></text:note-body></text:note> sist</text:p>'
        contents = "<text:table-of-content><text:index-body><text:p>Kapitel 1</text:p></text:index-body></text:table-of-content>"
        self.assertEqual(manuscript.Manuscript(self.make(".odt", contents, note)).paragraphs, ["Ord sist"])

    def test_chapters_by_headings_or_by_lines_that_look_like_them(self):
        text = "ord " * 30
        for suffix in (".docx", ".odt"):
            book = manuscript.Manuscript(self.make(suffix, "Titeln", heading("Ett", suffix), text, heading("Två", suffix), text, text))
            self.assertEqual(book.chapters(), [("Titeln", 0, 1), ("Ett", 1, 3), ("Två", 3, 6)])
        book = manuscript.Manuscript(self.make(".odt", "Kapitel 1", text, "KAPITEL 2", text))
        self.assertEqual([title for title, _a, _b in book.chapters()], ["Kapitel 1", "KAPITEL 2"])
        self.assertEqual(manuscript.Manuscript(self.make(".odt", text)).chapters(), [("Boken", 0, 1)])

    def test_what_cannot_be_used_is_said(self):
        (self.folder / "a.txt").write_text("x")
        (self.folder / "b.docx").write_bytes(b"PK trasig")
        for name, words in (("a.txt", "inget dokument"), ("b.docx", "kunde inte läsas"), ("c.odt", "kunde inte läsas")):
            with self.assertRaisesRegex(manuscript.Trouble, words):
                manuscript.Manuscript(self.folder / name)
        with self.assertRaisesRegex(manuscript.Trouble, "ingen text"):
            manuscript.Manuscript(self.make(".docx", "<w:p/>"))

    def test_nothing_is_saved_when_the_text_does_not_come_back(self):
        book = manuscript.Manuscript(self.make(".docx", "Dem kom."))
        with patch.object(manuscript.Word, "without", staticmethod(lambda text: text.replace("kom", "gick"))):
            with self.assertRaisesRegex(manuscript.Trouble, "Originalet är orört"):
                book.save(self.folder / "b.docx", self.fix(book, 0, "Dem", "De"))
        self.assertEqual([path.name for path in self.folder.iterdir()], ["Boken.docx"])


class Client:
    """Puts "Dem" right, a second for each reading, and can be stopped after so many."""
    def __init__(self, work, stop=99):
        self.work, self.left, self.asked = work, stop, []

    def version(self):
        return "1"

    def chat(self, _model, messages, cancelled=lambda: False, **_more):
        self.asked.append(messages[-1]["content"])
        self.left -= 1
        if self.left < 0:
            bookjob.pause()
        self.work.clock += 1
        return messages[-1]["content"].replace("Dem ", "De ")


class Nights(Base):
    def setUp(self):
        super().setUp()
        self.clock = 0
        change = patch.dict(os.environ, KLART_BOK=str(self.folder / "jobb"))
        change.start()
        self.addCleanup(change.stop)
        self.text = [f"Dem kom till hus nummer {n}. " + "Det var sent och ingen sa något. " * 12 for n in range(6)]
        self.book = writer(self.folder / "Boken.odt", "Kapitel 1", *self.text[:3], "Kapitel 2", *self.text[3:])

    def work(self, client):
        return bookjob.work(client, clock=lambda: self.clock)

    def test_it_goes_on_where_it_was_and_the_book_is_never_touched(self):
        before = self.book.read_bytes()
        bookjob.Job.new(self.book, "", "gemma4:e4b")
        first = Client(self, stop=2)
        job = self.work(first)
        self.assertEqual((job.over, job.count(), bookjob.paused(), bookjob.unfinished()), (False, 4, True, False))
        (bookjob.place() / "paus").unlink()
        self.assertTrue(bookjob.unfinished())
        second = Client(self)
        job = self.work(second)
        self.assertEqual((job.over, job.count(), job.part, job.left), (True, 6, 1, 0))
        self.assertEqual(len(second.asked), 1)  # Only what was left.
        self.assertFalse(bookjob.unfinished() or bookjob.alive())
        self.assertEqual(self.book.read_bytes(), before)
        self.assertEqual([part["chapter"] for part in job.found], ["Kapitel 1"] * 3 + ["Kapitel 2"] * 3)

    def test_a_computer_that_loses_power_loses_one_reading(self):
        bookjob.Job.new(self.book, "", "gemma4:e4b")

        class Gone(Client):
            def chat(self, *args, **more):
                if len(self.asked) == 1:
                    raise KeyboardInterrupt
                return super().chat(*args, **more)
        with self.assertRaises(KeyboardInterrupt):
            self.work(Gone(self))
        self.assertTrue(bookjob.unfinished())
        self.assertEqual(bookjob.Job.latest().count(), 2)

    def test_an_ollama_that_falls_over_is_asked_again(self):
        bookjob.Job.new(self.book, "", "gemma4:e4b")

        class Falls(Client):
            falls = 3

            def chat(self, *args, **more):
                if self.falls:
                    self.falls -= 1
                    raise ai.Unavailable("Ollama svarar inte.")
                return super().chat(*args, **more)
        waited = []
        self.assertTrue(bookjob.work(Falls(self), rest=waited.append).over)
        self.assertEqual(waited, [bookjob.REST] * 3)
        bookjob.Job.new(self.book, "", "gemma4:e4b")
        gone = Falls(self)
        gone.falls = 99
        with self.assertRaises(ai.Unavailable):
            bookjob.work(gone, rest=waited.append)
        self.assertEqual(bookjob.Job.latest().trouble, "Ollama svarar inte.")

    def test_one_chapter(self):
        job = bookjob.Job.new(self.book, "Kapitel 2", "gemma4:e4b")
        self.assertEqual({part["chapter"] for part in self.work(Client(self)).found}, {"Kapitel 2"})
        job = bookjob.Job.new(self.book, "Kapitel 9", "gemma4:e4b")
        with self.assertRaisesRegex(manuscript.Trouble, "Kapitel 9"):
            self.work(Client(self))
        job = bookjob.Job.latest()
        self.assertIn("Kapitel 9", job.trouble)
        self.assertFalse(bookjob.unfinished())  # Nothing to try again by itself.

    def test_the_writer_goes_on_writing_meanwhile(self):
        bookjob.Job.new(self.book, "", "gemma4:e4b")
        self.work(Client(self, stop=2))
        (bookjob.place() / "paus").unlink()
        changed = ["Nytt stycke. Dem stannade där.", *self.text[:1], self.text[1] + "Och mer.", *self.text[2:]]
        writer(self.book, "Kapitel 1", *changed)
        job = self.work(Client(self))
        answers = bookjob.Answers(job)
        for name, _part, _change in answers.all():
            answers.say(name, True)
        path, lost = bookjob.save(job)
        self.assertEqual((path.name, lost), ("Boken rättad.odt", 1))  # The one paragraph that was changed after it was read.
        self.assertEqual(manuscript.Manuscript(path).paragraphs[1:], [text.replace("Dem ", "De ") for text in changed])
        self.assertEqual(bookjob.copy_name(self.book).name, "Boken rättad 2.odt")

    def test_yes_no_and_nothing_yet(self):
        bookjob.Job.new(self.book, "Kapitel 1", "gemma4:e4b")
        job = self.work(Client(self))
        names = [name for name, _part, _change in bookjob.Answers(job).all()]
        bookjob.Answers(job).say(names[0], True)
        bookjob.Answers(job).say(names[1], False)
        self.assertEqual((bookjob.Answers(job).waiting(), bookjob.Answers(job).taken()), (names[2:], 1))
        path, _lost = bookjob.save(job)
        text = xml(path)
        self.assertIn("De kom till hus nummer 0", text)
        self.assertIn("Dem kom till hus nummer 1", text)
        self.assertEqual(text.count("<text:changed-region"), 2)  # Writer asks about the third.
        bookjob.Answers(job).say(names[2], "Ni")  # The place was right, but not the word.
        path, _lost = bookjob.save(job)
        self.assertIn("Ni kom till hus nummer 2", xml(path))
        self.assertEqual(bookjob.Answers(job).taken(), 2)

    def test_one_book_at_a_time(self):
        import fcntl
        bookjob.Job.new(self.book, "", "gemma4:e4b")
        with open(bookjob.place() / "lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertTrue(bookjob.alive())
            with self.assertRaisesRegex(manuscript.Trouble, "läses redan"):
                bookjob.Job.new(self.book, "", "gemma4:e4b")
            with self.assertRaisesRegex(manuscript.Trouble, "läses redan"):
                self.work(Client(self))
        self.assertFalse(bookjob.alive())

    def test_the_time_is_this_computers_own_once_it_is_known(self):
        guess = bookjob.pace("gemma4:e4b")
        bookjob.Job.new(self.book, "", "gemma4:e4b")
        with patch.object(proof, "ROOM", 200):
            self.work(Client(self))
        self.assertNotEqual(bookjob.pace("gemma4:e4b"), guess)
        self.assertGreater(bookjob.pace("gemma4:e4b"), 300)

    def test_the_language_is_the_books(self):
        self.assertEqual(bookjob.language("The man and the dog was of the sort that went to sea."), "en")
        self.assertEqual(bookjob.language("Mannen och hunden var av det slag som for till sjöss och att det gick."), "sv")

    def test_it_runs_in_the_persons_systemd_or_else_by_itself(self):
        ran, spawned = [], []

        def run(command, **_more):
            ran.append(command)
            return type("Done", (), {"returncode": len(ran) - 1})
        bookjob.start(run, lambda *a, **k: spawned.append(a[0]))
        bookjob.start(run, lambda *a, **k: spawned.append(a[0]))
        self.assertEqual(ran[0][:2] + ran[0][-2:], ["systemd-run", "--user", "bok", "fortsatt"])
        self.assertEqual([command[-2:] for command in spawned], [["bok", "fortsatt"]])


class Asked(TestCase):
    def test_from_utforskaren_and_sok(self):
        import aiactions
        self.assertEqual(aiactions.request("bok:/a/Min bok.odt"), ("bok", "/a/Min bok.odt"))
        self.assertEqual(aiactions.request("bok"), ("bok", ""))

    def test_the_model_fits_the_memory(self):
        import models
        for memory in (4, 8, 16, 32):
            self.assertIn(proof.model(memory), models.BY_KEY)
        self.assertIn(proof.model(16), bookjob.PACE)
        self.assertTrue(all(name in ai.SIZES or name in models.BY_KEY for name, _memory in proof.MODELS))


if __name__ == "__main__":
    unittest.main()
