from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import os
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import wallpapers  # noqa: E402


class Wallpapers(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "hem"
        self.here = Path(self.tmp.name) / "klart"
        (self.home / "Bilder").mkdir(parents=True)
        self.here.mkdir()
        for _, name in wallpapers.BUILTIN:
            (self.here / name).write_bytes(b"inbyggd")
        self.env = {}

    def tearDown(self):
        self.tmp.cleanup()

    def adopt(self, path, check=lambda p: None):
        return wallpapers.adopt(path, self.home, self.here, check, self.env)

    def test_ships_four_wallpapers(self):
        self.assertEqual([t for t, _ in wallpapers.builtin(ROOT / "desktop")], ["Gryning", "Kväll", "Natt", "Fjäll"])
        for _, path in wallpapers.builtin(ROOT / "desktop"):
            self.assertLess(path.stat().st_size, 3 * 2**20, path)

    def test_a_pick_is_copied_and_survives_the_original(self):
        photo = self.home / "Bilder/Semester Åre.JPEG"
        photo.write_bytes(b"jpeg-data")
        kept = self.adopt(photo)
        self.assertEqual(kept.parent, self.home / ".local/share/klart/bakgrund")
        self.assertTrue(kept.name.startswith("bakgrund-") and kept.suffix == ".jpg")
        self.assertEqual(kept.stat().st_mode & 0o777, 0o644)
        photo.unlink()
        self.assertEqual(kept.read_bytes(), b"jpeg-data")
        self.assertTrue(wallpapers.kept(kept, self.home, self.here, self.env))

    def test_same_picture_is_one_copy_and_tidy_keeps_only_the_current(self):
        a, b = self.home / "a.png", self.home / "b.webp"
        a.write_bytes(b"A")
        b.write_bytes(b"B")
        first, again = self.adopt(a), self.adopt(a)
        self.assertEqual(first, again)
        second = self.adopt(b)
        wallpapers.tidy(self.home, second, self.env)
        self.assertEqual(list(second.parent.iterdir()), [second])
        wallpapers.tidy(self.home, None, self.env)
        self.assertEqual(list(second.parent.iterdir()), [])

    def test_builtin_and_existing_copies_are_used_where_they_are(self):
        natt = self.here / "natt.jpg"
        self.assertEqual(self.adopt(natt), natt)
        self.assertFalse(wallpapers.folder(self.home, self.env).exists())

    def test_refusals_leave_nothing_behind(self):
        for name, text in (("dokument.pdf", "PNG, JPEG eller WebP"), ("borta.png", "finns inte")):
            if name.endswith(".pdf"):
                (self.home / name).write_bytes(b"x")
            with self.assertRaisesRegex(ValueError, text):
                self.adopt(self.home / name)
        big = self.home / "stor.png"
        big.write_bytes(b"x" * 11)
        with patch.object(wallpapers, "LIMIT", 10), self.assertRaisesRegex(ValueError, "64 MB"):
            self.adopt(big)
        broken = self.home / "trasig.png"
        broken.write_bytes(b"inte en bild")
        def check(path):
            raise ValueError("Bilden kunde inte läsas")
        with self.assertRaisesRegex(ValueError, "kunde inte läsas"):
            self.adopt(broken, check)
        folder = wallpapers.folder(self.home, self.env)
        self.assertEqual(list(folder.iterdir()) if folder.exists() else [], [])

    def test_data_folder_follows_xdg(self):
        self.assertEqual(wallpapers.folder(Path("/h"), {"XDG_DATA_HOME": "/d"}), Path("/d/klart/bakgrund"))
        self.assertEqual(wallpapers.folder(Path("/h"), {"XDG_DATA_HOME": "rel"}), Path("/h/.local/share/klart/bakgrund"))

    def test_usable(self):
        (self.home / "x.WEBP").write_bytes(b"x")
        self.assertTrue(wallpapers.usable(self.home / "x.WEBP"))
        self.assertFalse(wallpapers.usable(self.home / "Bilder"))
        self.assertFalse(wallpapers.usable(self.home / "saknas.png"))
