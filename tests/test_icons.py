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
        self.assertIn("Dokumentarkiv…", icons.tile_svg("documents", False, "Dokumentarkivet i år"))
        self.assertIn("&amp;", icons.tile_svg("games", False, "A & B"))


class Mockup(unittest.TestCase):
    """KLART LUFT mockup for Utforskaren: six cards on top, photos as even portrait cards."""

    def test_six_cards_and_downloads_and_desktop_among_the_own_folders(self):
        self.assertEqual(icons.ROLES, ("documents", "pictures", "music", "videos", "projects", "games"))
        home = Path("/home/eddie")
        special = {"documents": home / "Dokument", "videos": home / "Videoklipp"}
        self.assertEqual(icons.role_of(home / "Videoklipp", special, home), "videos")
        self.assertIsNone(icons.role_of(home / "Hämtade filer", special, home))
        self.assertIsNone(icons.role_of(home / "Skrivbord", special, home))

    def test_cards_have_a_discreet_colour_and_symbol_each(self):
        # The first mockup: Dokument blue, Bilder warm, Musik green and so on, square and soft.
        for dark in (False, True):
            cards = {role: icons.tile_svg(role, dark, "Namn") for role in icons.ROLES}
            for role, card in cards.items():
                ET.fromstring(card)
                fill, front, _symbol = icons.CARDS[role][dark]
                self.assertIn(f'fill="{fill}"', card)
                self.assertIn(f'fill="{front}"', card)
                self.assertIn(icons.GLYPHS[icons.ROLE_GLYPH[role]], card)
                self.assertNotIn(' rx="', card)  # Square, as every KLART surface.
            self.assertEqual(len({icons.CARDS[r][dark][0] for r in icons.ROLES}), len(icons.ROLES))
        with self.assertRaises(KeyError):
            icons.tile_svg("downloads", False)

    def test_colours_stay_discreet_and_names_readable(self):
        from palette import _rgb

        def luminance(color):
            parts = [v / 255 for v in _rgb(color)]
            r, g, b = (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in parts)
            return 0.2126 * r + 0.7152 * g + 0.0722 * b

        def contrast(a, b):
            high, low = sorted((luminance(a), luminance(b)), reverse=True)
            return (high + 0.05) / (low + 0.05)
        for role in icons.ROLES:
            for dark in (False, True):
                card, front, symbol = icons.CARDS[role][dark]
                for color in (card, front):
                    r, g, b = _rgb(color)
                    self.assertLessEqual(max(r, g, b) - min(r, g, b), 52, (role, color))
                self.assertGreaterEqual(contrast(icons.colors(dark)["ink"], card), 7, (role, dark))
                self.assertGreaterEqual(contrast(symbol, front), 2.2, (role, dark))

    def test_photos_fill_a_portrait_card_cropped_from_the_middle(self):
        w, h = icons.PREVIEW_W, icons.PREVIEW_H
        self.assertGreater(h, w)
        sw, sh, x, y = icons.cover(1600, 1200)  # Landscape: as tall as the card, cut at the sides.
        self.assertEqual(sh, h)
        self.assertEqual(x, (sw - w) // 2)
        self.assertEqual(y, 0)
        sw, sh, x, y = icons.cover(600, 1800)  # Very tall: as wide as the card, cut top and bottom.
        self.assertEqual((sw, x), (w, 0))
        self.assertGreaterEqual(sh - y, h)
        self.assertEqual(icons.cover(0, 0), (w, h, 0, 0))
        for size in ((1, 1), (5000, 10), (10, 5000), (w, h)):
            sw, sh, x, y = icons.cover(*size)
            self.assertTrue(sw >= w + x and sh >= h + y and x >= 0 and y >= 0, size)

    def test_photo_captions_drop_the_extension_only(self):
        self.assertEqual(icons.caption("Morgonljus.jpg", True), "Morgonljus")
        self.assertEqual(icons.caption("Höst vid sjön.JPEG", True), "Höst vid sjön")
        self.assertEqual(icons.caption("rapport.pdf", True), "rapport.pdf")
        self.assertEqual(icons.caption(".jpg", True), ".jpg")
        self.assertEqual(icons.caption("Morgonljus.jpg", False), "Morgonljus.jpg")


class Desktop(unittest.TestCase):
    """KLART shows no files on the desktop: an empty Skrivbord goes, one with files stays."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.ran = []

    def tearDown(self):
        self.tmp.cleanup()

    def retire(self, desktop):
        return model.retire_desktop(self.home, desktop, self.ran.append)

    def test_an_empty_desktop_folder_is_removed_and_pointed_at_home(self):
        (self.home / "Skrivbord").mkdir()
        self.assertTrue(self.retire(self.home / "Skrivbord"))
        self.assertFalse((self.home / "Skrivbord").exists())
        self.assertEqual(self.ran, [["xdg-user-dirs-update", "--set", "DESKTOP", str(self.home)]])

    def test_a_missing_folder_is_only_pointed_at_home(self):
        self.assertTrue(self.retire(self.home / "Skrivbord"))
        self.assertEqual(len(self.ran), 1)

    def test_files_on_the_desktop_are_never_touched(self):
        for name in ("anteckning.txt", ".dold"):
            folder = self.home / "Skrivbord"
            folder.mkdir(exist_ok=True)
            (folder / name).write_text("kvar")
            self.assertFalse(self.retire(folder))
            self.assertEqual((folder / name).read_text(), "kvar")
            (folder / name).unlink()
        self.assertEqual(self.ran, [])

    def test_home_none_links_and_files_are_left_alone(self):
        self.assertFalse(self.retire(None))
        self.assertFalse(self.retire(self.home))
        (self.home / "mål").mkdir()
        (self.home / "Skrivbord").symlink_to(self.home / "mål")
        self.assertFalse(self.retire(self.home / "Skrivbord"))
        (self.home / "Desktop").write_text("fil")
        self.assertFalse(self.retire(self.home / "Desktop"))
        self.assertTrue((self.home / "mål").is_dir())
        self.assertEqual(self.ran, [])
