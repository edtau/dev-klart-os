import collections
import sys
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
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


class Mockup(unittest.TestCase):
    """Utforskaren: the folders everyone has under Systemmappar, photos as even portrait cards."""

    def test_six_cards_and_downloads_and_desktop_among_the_own_folders(self):
        self.assertEqual(icons.ROLES, ("documents", "pictures", "music", "videos", "projects", "games"))
        home = Path("/home/eddie")
        special = {"documents": home / "Dokument", "videos": home / "Videoklipp"}
        self.assertEqual(icons.role_of(home / "Videoklipp", special, home), "videos")
        self.assertIsNone(icons.role_of(home / "Hämtade filer", special, home))
        self.assertIsNone(icons.role_of(home / "Skrivbord", special, home))

    def test_system_folders_are_the_same_thin_folder_as_the_rest(self):
        """KLART LUFT 2.0: no coloured cards behind Dokument, Bilder and the rest; every folder in
        Utforskaren is one monochrome symbol, about 40 px, with its name beneath."""
        import design
        self.assertFalse(hasattr(icons, "tile_svg") or hasattr(icons, "CARDS"))
        folder = (ROOT / "desktop/folder.py").read_text()
        self.assertIn('self.pictures.get(name, "folder", dark, design.SYMBOL)', folder)
        self.assertEqual(folder.count("= name_cell()"), 2)  # The name beneath, the same cell in both grids.
        self.assertNotIn("pictures.tile(", folder)
        self.assertEqual(design.FOLDER, 40)
        self.assertAlmostEqual(design.SYMBOL * 34 / 48, design.FOLDER, delta=0.5)
        for dark in (False, True):
            picture = icons.svg("folder", dark)
            ET.fromstring(picture)
            self.assertIn(f'stroke="{icons.colors(dark)["muted"]}"', picture)
            self.assertNotIn("fill=\"#", picture.replace('fill="none"', ""))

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

    def test_a_long_name_takes_two_lines_before_it_is_cut(self):
        def lines(name, room=13):
            return icons.two_lines(name, collections.defaultdict(lambda: 1), room)
        self.assertEqual(lines("Planering.txt"), "Planering.txt")
        self.assertEqual(lines("Budget 2027.ods"), "Budget\n2027.ods")
        self.assertEqual(lines("IMG_20261224_183015.jpg"), "IMG_20261224_\n183015.jpg")
        self.assertEqual(lines("Sammanfattningen.odt"), "Sammanfattnin\ngen.odt")  # No place to break: all of it shows.
        self.assertEqual(lines("Brev - kopia.txt"), "Brev -\nkopia.txt")
        # Too long for two lines: the first is whole, GTK shortens the second in its middle.
        self.assertEqual(lines("Semesterbilder från Kroatien 2024.jpg", 14), "Semesterbilder\nfrån Kroatien 2024.jpg")
        self.assertEqual(lines("x" * 40), "x" * 13 + "\n" + "x" * 27)
        self.assertEqual(lines("två\nrader som är långa"), "två\nrader som är långa")
        self.assertEqual(lines("Wi", 0), "Wi")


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
