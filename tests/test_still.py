"""Stilla and Klart: the sentence that is lit, a text that is read on any picture, and what a page becomes. No GTK."""
import tempfile
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import lang  # noqa: E402
import palette  # noqa: E402
import still  # noqa: E402

TEXT = "Hon gick uppför trappan. Däruppe luktade det, t.ex. fotogen och kl. 12 kom han. Loggboken låg där!\nDå tände hon fyren"


class Sentence(unittest.TestCase):
    def lit(self, at, text=TEXT):
        start, end = still.sentence(text, at)
        return text[start:end]

    def test_the_one_at_the_cursor(self):
        self.assertEqual(self.lit(3), "Hon gick uppför trappan.")
        self.assertEqual(self.lit(30), "Däruppe luktade det, t.ex. fotogen och kl. 12 kom han.")
        self.assertEqual(self.lit(len(TEXT)), "Då tände hon fyren")

    def test_short_words_end_nothing(self):
        for at in (50, 60, 75):
            self.assertIn("kl. 12 kom han.", self.lit(at))

    def test_the_space_after_belongs_to_what_comes(self):
        self.assertEqual(self.lit(5, "En. "), "")  # Ready for the next one: what is written is dimmed.
        self.assertEqual(self.lit(3, "En."), "En.")

    def test_speech_and_an_empty_page(self):
        self.assertEqual(self.lit(0, ""), "")
        self.assertEqual(self.lit(22, "– Och nyckeln? frågade hon."), "– Och nyckeln? frågade hon.")
        self.assertEqual(self.lit(20, "”Kom hit.” Han kom inte."), "Han kom inte.")


class Readable(unittest.TestCase):
    """Rule: at least 4.5 : 1, on every picture and in the light as in the dark."""
    PICTURES = {"white": (255, 255, 255), "black": (0, 0, 0), "grey": (119, 119, 119), "red": (255, 40, 30), "sea": (10, 60, 90)}

    def test_every_picture(self):
        for dark in (False, True):
            for top in self.PICTURES.values():
                for under in self.PICTURES.values():
                    rows = [[top] * 50] * 6 + [[under] * 50] * 6
                    veils, ink, dim = still.readable(rows, dark)
                    for row, veil in zip(rows, veils):
                        behind = still.mix(still.VEIL[dark], row[0], veil)
                        self.assertGreaterEqual(palette.contrast(ink, behind), 7, (dark, top, under))
                        self.assertGreaterEqual(palette.contrast(dim, behind), 4.5, (dark, top, under))

    def test_no_more_veil_than_it_takes(self):
        self.assertEqual(still.readable([[(250, 250, 250)]] * 3, False)[0], [0, 0, 0])
        self.assertEqual(still.readable([[(5, 8, 10)]] * 3, True)[0], [0, 0, 0])
        veils = still.readable([[(250, 250, 250)]] * 6 + [[(0, 0, 0)]] * 6, False)[0]
        self.assertEqual(veils[:5], [0] * 5)  # The sky stays as it is over the dark water.
        self.assertGreater(veils[-1], .5)

    def test_a_grain_is_not_the_picture(self):
        self.assertEqual(still.worst([(0, 0, 0)] + [(200, 200, 200)] * 500, False), (200, 200, 200))


class Kind(unittest.TestCase):
    def setUp(self):
        lang.use("sv")

    def test_what_it_turns_into(self):
        for text, kind, title in (
                ("Kära Anna,\n\nNu är den klar.", still.LETTER, "Brev till Anna"),
                ("Hej Erik!\nKommer du?", still.LETTER, "Brev till Erik"),
                ("Hej på er alla som läser det här brevet", still.PAGE, "Hej på er alla som läser"),
                ("Handla:\nmjölk\nbröd", still.LIST, "Handla"),
                ("- ett\n- två\n- tre", still.LIST, "Lista"),
                ("Diesel  620 kr\nMat  980 kr\nTillsammans = 1 600 kr", still.SUM, "Uträkning"),
                ("Båten i sommar\nDiesel  620 kr\nMat  980 kr", still.SUM, "Båten i sommar"),
                ("Det var en gång en båt som låg vid sundet.", still.PAGE, "Det var en gång en båt"),
                ("# En rubrik\nText", still.PAGE, "En rubrik"),
                ("", still.PAGE, "Ny sida")):
            with self.subTest(text=text):
                self.assertEqual((still.kind(text)[0], still.title(text)), (kind, title))

    def test_the_section_it_belongs_in(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            self.assertEqual(still.place(base, "Kära Anna,\nhej"), base / "Min anteckningsbok/Brev")
            (base / "Romanen").mkdir()
            self.assertEqual(still.place(base, "Det var en gång").parent, base / "Romanen")


class OnlyALetterBegins(unittest.TestCase):
    """The rule in blank.begins(), read from the source: no space, nothing with Ctrl, Alt or Super."""

    def test_the_rule_is_there(self):
        code = (ROOT / "desktop/blank.py").read_text()
        for word in ("CONTROL_MASK", "MOD1_MASK", "SUPER_MASK", "letter > 32"):
            self.assertIn(word, code)


if __name__ == "__main__":
    unittest.main()
