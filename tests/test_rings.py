"""Årsringar: when a layer is made, what it is called, what is taken back and what is forgotten. No GTK."""
import json
import lzma
import random
from pathlib import Path
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import lang  # noqa: E402
import notes  # noqa: E402
import rings  # noqa: E402

BOOK = "Loggboken låg uppslagen på sista sidan. Hon läste den stående, utan att röra vid pappret."
BOAT = "Hon vände båten och rodde hem i mörkret. Ingen skulle någonsin fråga var hon hade varit."
STAIRS = "Hon gick uppför trappan utan att räkna stegen. Däruppe luktade det fotogen och kall sten."


class Page(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.page = Path(tmp.name) / "Kapitel 14.md"
        self.page.write_text("")
        self.clock = 1000.0
        self.rings = rings.Rings(self.page, "", lambda: self.clock)

    def write(self, *texts, pause=2):
        for text in texts:
            self.clock += pause
            self.rings.saved(text)

    def names(self):
        return [ring.name for ring in self.rings.all]

    def test_a_first_draft_and_then_what_was_written(self):
        self.write("Hon gick", STAIRS)
        self.assertEqual(self.names(), [])  # Nothing is made while it only grows.
        self.rings.over()
        self.write(f"{STAIRS}\n\n{BOOK}")
        self.rings.over()
        self.rings.over()
        self.assertEqual(self.names(), ["första utkastet", "när du hade skrivit ”Loggboken låg uppslagen på …”"])

    def test_before_the_end_is_struck_out(self):
        self.write(f"{STAIRS}\n\n{BOOK}\n\n{BOAT}", f"{STAIRS}\n\n{BOOK}\n")
        self.assertEqual((self.names(), self.rings.all[0].text[-len(BOAT):]), (["innan du strök slutet"], BOAT))

    def test_what_was_struck_out_has_its_name(self):
        whole = f"{STAIRS}\n\n{BOOK}\n\n{BOAT}"
        for after, name in ((f"{BOOK}\n\n{BOAT}", "innan du strök början"), (f"{STAIRS}\n\n{BOAT}", "innan du strök ”Loggboken låg uppslagen på …”"),
                            ("", "innan du strök allt"), (f"{STAIRS} {BOOK}", "innan du strök slutet")):
            self.rings = rings.Rings(self.page, whole, lambda: self.clock)
            self.write(after)
            self.assertEqual(self.names(), [name])

    def test_a_word_or_a_change_is_no_layer(self):
        self.write(f"{STAIRS}\n{BOOK}", f"{STAIRS}\n{BOOK.replace('uppslagen ', '')}", f"{STAIRS.replace('kall sten', 'sten och tjära')}\n{BOOK}")
        self.assertEqual(self.names(), [])

    def test_striking_out_one_after_another_is_one_layer(self):
        self.write(f"{STAIRS}\n{BOOK}\n{BOAT}", f"{STAIRS}\n{BOOK}", STAIRS, "")
        self.assertEqual(len(self.names()), 1)
        self.assertIn(BOAT, self.rings.all[0].text)
        self.write(f"{BOOK}\n{BOAT}", BOOK, pause=100)
        self.assertEqual(len(self.names()), 2)

    def test_a_long_rest_ends_the_sitting(self):
        self.write(STAIRS)
        self.write(f"{STAIRS}\n{BOOK}", pause=rings.REST + 1)
        self.assertEqual((self.names(), self.rings.all[0].text), (["första utkastet"], STAIRS))

    def test_kept_and_read_again(self):
        self.write(STAIRS)
        self.rings.over()
        self.rings.name(self.rings.all[0], "  när Anna   hade läst ")
        self.rings.keep()
        again = rings.read(self.page)
        self.assertEqual([(ring.name, ring.text, ring.own) for ring in again], [("när Anna hade läst", STAIRS, True)])
        self.assertEqual(json.loads(lzma.decompress(rings.place(self.page).read_bytes()))["text"], STAIRS)
        self.assertEqual(notes.pages(self.page.parent), [self.page])  # Not seen among the pages.

    def test_a_layer_can_be_forgotten_for_good(self):
        self.write(f"{STAIRS}\n{BOOK}\n{BOAT}", STAIRS)
        self.rings.keep()
        self.rings.forget(self.rings.all[0])
        self.rings.keep()
        self.assertFalse(rings.place(self.page).exists())

    def test_it_follows_the_page(self):
        self.write(STAIRS)
        self.rings.over()
        self.rings.keep()
        new = notes.rename(self.page, "Fyren")
        self.assertEqual([ring.text for ring in rings.read(new)], [STAIRS])
        self.assertEqual(rings.read(self.page), [])

    def test_a_broken_file_is_no_layers(self):
        rings.place(self.page).parent.mkdir()
        for data in (b"", b"nej", lzma.compress(b"{}\n"), lzma.compress(b"[1]\n"), lzma.compress(b'{"name": 1')):
            rings.place(self.page).write_bytes(data)
            self.assertEqual(rings.read(self.page), [])

    def test_never_too_many_and_the_named_and_first_stay(self):
        for n in range(200):
            self.clock += 5000 if n % 10 == 0 else 10
            self.rings.add(f"lager {n}", f"text {n}", own=n == 55)
        self.assertEqual(len(self.rings.all), rings.MOST)
        self.assertEqual((self.names()[0], self.names()[-1]), ("lager 0", "lager 199"))
        self.assertIn("lager 55", self.names())

    def test_a_chapter_with_sixty_layers_takes_little_room_and_time(self):
        chance = random.Random(4)
        words = [line.split()[0] for line in (ROOT / "docs/WHITEPAPER.md").read_text().splitlines() if line.split()]
        text = [" ".join(chance.choice(words) for _ in range(60)) for _ in range(120)]  # A long chapter: 45 000 letters.
        for n in range(rings.MOST):
            text[chance.randrange(120)] = " ".join(chance.choice(words) for _ in range(60))
            self.rings.add(f"lager {n}", "\n\n".join(text))
        start = time.perf_counter()
        self.rings.keep()
        took, size = time.perf_counter() - start, rings.place(self.page).stat().st_size
        alone = len(lzma.compress("\n\n".join(text).encode()))
        self.assertLess(size, 3 * alone)  # Sixty of them are not three.
        self.assertLess(took, 3)

    def test_in_english(self):
        lang.use("en")
        try:
            self.write(f"{STAIRS}\n\n{BOAT}", STAIRS)
            self.assertEqual(self.names(), ["before you struck out the end"])
            self.write(f"{STAIRS}\n{BOOK}", STAIRS, pause=3)
            self.assertEqual(len(self.names()), 1)
        finally:
            lang.use("sv")


class Back(unittest.TestCase):
    OLD = f"{STAIRS}\n\n{BOOK}\n\n{BOAT}\n"

    def back(self, old, now):
        return [rings.bring_back(old, now, block)[0] for block in rings.struck(old, now)]

    def test_only_the_paragraph_and_where_it_stood(self):
        for gone in (STAIRS, BOOK, BOAT):
            now = self.OLD.replace(gone + "\n\n", "").replace("\n\n" + gone, "")
            self.assertEqual([text.strip() for text in self.back(self.OLD, now)], [self.OLD.strip()], gone[:20])

    def test_what_was_written_since_stays(self):
        now = f"{STAIRS}\n\n{BOOK}\n\nDå tände hon fyren.\n"
        text, at = rings.bring_back(self.OLD, now, rings.struck(self.OLD, now)[0])
        self.assertIn("Då tände hon fyren.", text)
        self.assertIn(BOAT, text)
        self.assertEqual(text[at:at + len(BOAT)], BOAT)

    def test_to_an_empty_page(self):
        self.assertEqual(self.back(BOAT, ""), [BOAT + "\n"])

    def test_nothing_struck_nothing_to_take_back(self):
        self.assertEqual(rings.struck(self.OLD, self.OLD + "\nmer"), [])
        self.assertEqual(rings.struck(self.OLD, self.OLD.replace("\n\n", "\n")), [])
