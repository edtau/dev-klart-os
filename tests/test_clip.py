"""Skärmklipp: what is chosen, which pixels that is, and what the file is called."""
from datetime import datetime
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import clip  # noqa: E402
import lang  # noqa: E402
import wayfire  # noqa: E402


class Clip(unittest.TestCase):
    def test_a_rectangle_is_the_same_whichever_way_it_is_drawn(self):
        corners = ((100, 50), (300, 50), (100, 250), (300, 250))
        for start in corners:
            end = (400 - start[0], 300 - start[1])
            self.assertEqual(clip.chosen(start, end, (1280, 800)), (100, 50, 200, 200))

    def test_it_never_leaves_the_screen(self):
        self.assertEqual(clip.chosen((1200, 700), (1500, 900), (1280, 800)), (1200, 700, 80, 100))
        self.assertEqual(clip.chosen((40, 40), (-20, -5), (1280, 800)), (0, 0, 40, 40))

    def test_a_click_is_not_a_clip(self):
        self.assertIsNone(clip.chosen((100, 100), (100, 100), (1280, 800)))
        self.assertIsNone(clip.chosen((100, 100), (102, 400), (1280, 800)))

    def test_the_clip_is_as_sharp_as_the_screen(self):
        # A laptop at 150 %: 1280 wide for the pointer, 1920 real pixels.
        self.assertEqual(clip.pixels((100, 50, 200, 100), (1280, 800), (1920, 1200)), (150, 75, 300, 150))
        self.assertEqual(clip.pixels((0, 0, 1280, 800), (1280, 800), (1920, 1200)), (0, 0, 1920, 1200))
        x, y, width, height = clip.pixels((1276, 796, 4, 4), (1280, 800), (1366, 768))
        self.assertEqual((x + width, y + height), (1366, 768))  # To the very corner, and no further.

    def test_grims_picture_is_read_without_unpacking(self):
        width, height, start = clip.ppm(b"P6\n2 1\n255\n" + bytes(range(6)))
        self.assertEqual((width, height, start), (2, 1, 11))
        self.assertEqual(clip.ppm(b"P6\n255 1\n255\n" + bytes(765))[:2], (255, 1))
        for broken in (b"", b"P5\n2 1\n255\n123456", b"P6\n2 1\n255\n12345", b"P6\n2 1\n65535\n" + bytes(12)):
            with self.assertRaises(ValueError):
                clip.ppm(broken)

    def test_pixels_that_look_like_space_are_pixels(self):
        # The first pixel may be 0x20 or 0x0a, which a careless reader takes for more heading.
        data = b"P6\n2 1\n255\n" + b"\n\n  \n "
        self.assertEqual(data[clip.ppm(data)[2]:], b"\n\n  \n ")

    def test_the_file_is_named_by_the_time_and_nothing_is_replaced(self):
        lang.use("sv")
        now = datetime(2027, 1, 1, 21, 40, 5)
        with tempfile.TemporaryDirectory() as home:
            place = clip.folder(home)
            self.assertEqual(place, Path(home, "Skärmklipp"))
            place.mkdir()
            first = clip.file_for(place, now)
            self.assertEqual(first.name, "Skärmklipp 2027-01-01 21.40.05.png")
            first.write_bytes(b"x")
            self.assertEqual(clip.file_for(place, now).name, "Skärmklipp 2027-01-01 21.40.05 (2).png")

    def test_both_keys_open_it_and_no_other_key_is_taken(self):
        keys = {name: key for name, key, _command in wayfire.COMMANDS}
        self.assertEqual((keys["clip"], keys["clip_print"]), ("<super> <shift> KEY_S", "KEY_SYSRQ"))
        self.assertEqual(len(set(keys.values())), len(keys))


if __name__ == "__main__":
    unittest.main()
