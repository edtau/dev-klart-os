"""Arket: figures that count themselves, and everything that is not a sum left as it was written. No GTK."""
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import notes  # noqa: E402
import strokes  # noqa: E402
import sums  # noqa: E402

BOAT = "Diesel  620 kr\nMat  980 kr\nHamnar  340 kr\nTillsammans =\n\nDelat på fyra blir det Tillsammans / 4 = var.\n"


def plain(text):
    return text.replace("\u00a0", " ")


def seen(text):
    """The page as it is read when the cursor is somewhere else."""
    hidden = [(a, b) for tag, a, b in notes.spans(text) if tag == "syntax"]
    return plain("".join(char for n, char in enumerate(text) if not any(a <= n < b for a, b in hidden)))


class Sums(unittest.TestCase):
    def test_the_boat(self):
        page = sums.refresh(BOAT)
        self.assertEqual(plain(page).split("\n")[3:6], ["Tillsammans = 1 940 kr", "", "Delat på fyra blir det Tillsammans / 4 = 485 kr var."])
        self.assertEqual(seen(page).split("\n")[3:6], ["Tillsammans 1 940 kr", "", "Delat på fyra blir det 485 kr var."])
        self.assertEqual(sums.refresh(page), page)  # Right already: nothing to write.
        self.assertEqual(plain(sums.refresh(page.replace("980", "1 180"))).split("\n")[5], "Delat på fyra blir det Tillsammans / 4 = 535 kr var.")

    def test_what_is_understood(self):
        for asked, answer in (("25% * 300 kr", "75 kr"), ("(12 + 3) * 2", "30"), ("10 / 4", "2,5"), ("7 / 3 kr", "2,33 kr"), ("5 -3", "2"),
                              ("-4 + 1", "−3"), ("1 200,50 + 0,5", "1 201"), ("2 × 3", "6"), ("100 kr / 3", "33,33 kr"), ("1 000 000 * 2", "2 000 000")):
            self.assertEqual(plain(sums.refresh(asked + " =")), f"{asked} = {answer}")

    def test_what_is_left_alone(self):
        for line in ("x = 4", "a == b", "år 1999 =", "url?a=3&b=4", "a - b = 3", "1 / 0 =", "=", " = 5", "Tillsammans =", "text =", "__import__('os') =",
                     "9 ** 9 ** 9 ** 9 =", "f(3) =", "`2 + 2 =`", "1,2,3 ="):
            self.assertEqual(sums.refresh(line), line)
            self.assertNotIn("answer", [tag for tag, _a, _b in notes.spans(line)], line)
        code = "```\n1 + 1 =\n```"
        self.assertEqual(sums.refresh(code), code)

    def test_what_a_figure_is(self):
        for line, wanted in (("Diesel 620 kr", ("Diesel", 620, "kr")), ("- [ ] Mat: 1 980,50 kr", ("Mat", 1980.5, "kr")), ("- Ägg 12 st", ("Ägg", 12, "st")),
                             ("Rabatt −50 kr", ("Rabatt", -50, "kr")), ("Vi sågs på kaféet klockan 12", None), ("Klart.", None), ("2027-01-01", None), ("08-123 45 67", None)):
            found = sums.figure(line)
            self.assertEqual(found and (found.name, found.number, found.unit), wanted, line)

    def test_every_sum_has_its_own_figures(self):
        page = plain(sums.refresh("A  1\nB  2\nSumma =\nSnitt =\n\nC  10\nD  20\n\nE  5\nSumma =\nHej.\nF  7\nSumma ="))
        self.assertEqual([line for line in page.split("\n") if "=" in line], ["Summa = 3", "Snitt = 1,5", "Summa = 35", "Summa = 7"])

    def test_a_page_with_a_decimal_point_gets_one(self):
        self.assertEqual(plain(sums.refresh("Diesel  1.5 l\nMore  2.25 l\nTotal =")).split("\n")[2], "Total = 3.75 l")

    def test_typed_at_once(self):
        lines = BOAT.split("\n")
        self.assertEqual(plain(sums.here(lines, 3, "Tillsammans ")), " 1 940 kr")
        self.assertEqual(plain(sums.here(lines, 4, "Halva maten: Mat / 2 ")), " 490 kr")
        self.assertIsNone(sums.here(lines, 4, "namn "))

    def test_figures_under_each_other_stand_straight(self):
        lines = sums.refresh(BOAT + "Kapitel 3\n").split("\n")
        gaps = sums.columns(lines)
        self.assertEqual({lines[n][a:b] for n, (a, b) in gaps.items()}, {"  ", " = "})
        self.assertEqual(sorted(gaps), [0, 1, 2, 3])

    def test_it_is_quick_on_a_long_page(self):
        import time
        text = "\n".join(f"Det var en gång en rad nummer {n} som var ungefär så här lång, och så var det med det." for n in range(3000)) + "\n" + BOAT
        start = time.perf_counter()
        sums.refresh(text)
        self.assertLess(time.perf_counter() - start, .5)


class Strokes(unittest.TestCase):
    WAVE = [(10 + n, 60 + 30 * math.sin(n / 12)) for n in range(300)]

    def test_a_stroke_is_few_points_and_the_same_curve(self):
        kept = strokes.fewer(self.WAVE)
        self.assertLess(len(kept), 60)
        self.assertEqual((kept[0], kept[-1]), (self.WAVE[0], self.WAVE[-1]))

    def test_written_and_read_again(self):
        text = strokes.write([self.WAVE, [(5, 5)]])
        again = strokes.read(text)
        self.assertEqual((len(again), again[1]), (2, [(5.0, 5.0)]))
        self.assertTrue(strokes.ours(text) and text.startswith("<svg") and "klart" not in text.lower())
        self.assertEqual(strokes.read(strokes.write(again))[1], again[1])
        self.assertFalse(strokes.ours('<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/></svg>'))

    def test_a_long_scribble_does_not_stop_it(self):
        self.assertLess(len(strokes.fewer([(n % 7, n % 11) for n in range(20000)])), 20001)
        self.assertEqual(strokes.fewer([(1, 1)] * 50), [(1, 1), (1, 1)])
