import sys
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).parents[1] / "desktop"))
import icons  # noqa: E402
import model  # noqa: E402


class Pictures(unittest.TestCase):
    def test_every_picture_is_valid_svg(self):
        for dark in (False, True):
            for kind in icons.KINDS:
                root = ET.fromstring(icons.svg(kind, dark, "PDF"))
                self.assertEqual(root.get("viewBox"), "0 0 48 48")

    def test_thin_lines_in_the_text_colour_without_fill(self):
        from palette import colors
        for dark in (False, True):
            for kind in icons.KINDS:
                picture = icons.svg(kind, dark, "TXT")
                self.assertNotIn('fill="#', picture.replace(f'fill="{colors(dark)["muted"]}"', ""))
                self.assertIn(f'stroke="{colors(dark)["muted"]}"', picture)
                self.assertIn('stroke-width="1.5"', picture)

    def test_letters_come_from_the_extension_and_are_escaped(self):
        self.assertEqual(icons.label("rapport.pdf", "file"), "PDF")
        self.assertEqual(icons.label("bild.jpeg", "file"), "JPEG")
        self.assertEqual(icons.label("arkiv.tar.gz", "file"), "GZ")
        self.assertEqual(icons.label("README", "file"), "")
        self.assertEqual(icons.label("Bilder", "folder"), "")
        self.assertEqual(icons.label("x.<b>", "file"), "")
        self.assertNotIn("<script", icons.svg("file", False, "<scr"))

    def test_each_picture_is_drawn_once(self):
        made = []
        pictures = icons.Pictures(lambda text, size: made.append(size) or object())
        first = pictures.get("a.txt", "file", False, 48)
        self.assertIs(pictures.get("b.txt", "file", False, 48), first)
        self.assertIsNot(pictures.get("c.pdf", "file", False, 48), first)
        self.assertIsNot(pictures.get("a.txt", "file", True, 48), first)
        pictures.get("odd", "socket", False, 48)
        self.assertEqual(len(made), 4)


class Photos(unittest.TestCase):
    def test_photos_get_previews_within_limits(self):
        self.assertTrue(icons.is_photo("Sjö.JPG", 2_000_000))
        self.assertTrue(icons.is_photo("a.webp", 1))
        self.assertFalse(icons.is_photo("a.webp", 0))
        self.assertFalse(icons.is_photo("panorama.tif", icons.PREVIEW_LIMIT + 1))
        self.assertFalse(icons.is_photo("rapport.pdf", 100))


class View(unittest.TestCase):
    def test_grid_is_the_default_and_only_two_choices(self):
        self.assertEqual(model.DEFAULTS["view"], "grid")
        self.assertTrue(model.valid("view", "list"))
        self.assertFalse(model.valid("view", "tiles"))


if __name__ == "__main__":
    unittest.main()


class Tiles(unittest.TestCase):
    def test_a_card_with_the_name_inside_in_both_modes(self):
        for dark in (False, True):
            card = icons.tile_svg("pictures", dark, "Bilder")
            self.assertIn(f'width="{icons.TILE_W}" height="{icons.TILE_H}"', card)
            self.assertIn(">Bilder</text>", card)
            self.assertIn(f'fill="{icons.colors(dark)["ink"]}"', card)
        self.assertIn("Hämtningarna…", icons.tile_svg("downloads", False, "Hämtningarna här"))
        self.assertIn("&amp;", icons.tile_svg("games", False, "A & B"))
