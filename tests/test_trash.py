"""Utforskaren's own trash, following the freedesktop.org Trash specification."""
from datetime import datetime
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import trash  # noqa: E402


class Trash(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.home = self.root / "home"
        self.bin = trash.home_trash({"XDG_DATA_HOME": str(self.home / ".local/share")}, self.home)
        (self.bin / "files").mkdir(parents=True)
        (self.bin / "info").mkdir()

    def put(self, origin, name=None, when="2026-12-20T08:30:00", folder=None, top=None):
        folder = folder or self.bin
        name = name or Path(origin).name
        target = folder / "files" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("innehåll")
        (folder / "info").mkdir(exist_ok=True)
        (folder / "info" / (name + ".trashinfo")).write_text(
            trash.info_text(origin, top, datetime.fromisoformat(when)))
        return target

    def test_info_files_round_trip_with_spaces_and_swedish(self):
        origin = self.home / "Dokument/min rapport å.txt"
        text = trash.info_text(origin, None, datetime(2026, 12, 20, 8, 30))
        self.assertIn("Path=" + str(self.home).replace(" ", "%20") + "/Dokument/min%20rapport%20%C3%A5.txt", text)
        self.assertEqual(trash.parse(text, None), (origin, datetime(2026, 12, 20, 8, 30)))

    def test_bad_info_files_are_refused(self):
        for text in ("", "[Trash Info]\n", "[Trash Info]\nPath=relativ.txt\n", "[Trash Info]\nPath=/a/../../etc/passwd\n"):
            with self.assertRaises(ValueError):
                trash.parse(text, None)
        path, when = trash.parse("[Trash Info]\nPath=/a\nDeletionDate=igår\n", None)
        self.assertIsNone(when)

    def test_listing_newest_first_and_skipping_orphans(self):
        self.put(self.home / "gammal.txt", when="2026-01-01T10:00:00")
        self.put(self.home / "Bilder/ny.png", when="2026-12-20T10:00:00")
        (self.bin / "info" / "borta.txt.trashinfo").write_text(trash.info_text(self.home / "borta.txt", None, datetime.now()))
        items = trash.read(trash.places(self.bin, []))
        self.assertEqual([i.origin.name for i in items], ["ny.png", "gammal.txt"])
        self.assertEqual(trash.describe(items[0], self.home), ("ny.png", "Bilder", "2026-12-20  10:00"))
        self.assertEqual(trash.describe(items[1], self.home)[1], "Hem")

    def test_restore_recreates_folder_and_never_replaces(self):
        self.put(self.home / "Dokument/plan.md")
        item, = trash.read(trash.places(self.bin, []))
        self.assertEqual(trash.restore(item), self.home / "Dokument/plan.md")
        self.assertEqual((self.home / "Dokument/plan.md").read_text(), "innehåll")
        self.assertEqual(trash.read(trash.places(self.bin, [])), [])
        self.put(self.home / "Dokument/plan.md")
        item, = trash.read(trash.places(self.bin, []))
        with self.assertRaises(FileExistsError):
            trash.restore(item)
        self.assertTrue(item.file.exists() and item.info.exists())

    def test_purge_removes_files_and_folders(self):
        folder = self.bin / "files" / "mapp"
        folder.mkdir()
        (folder / "x").write_text("x")
        (self.bin / "info" / "mapp.trashinfo").write_text(trash.info_text(self.home / "mapp", None, datetime.now()))
        self.put(self.home / "a.txt")
        items = trash.read(trash.places(self.bin, []))
        self.assertTrue(any(i.folder for i in items))
        self.assertEqual(trash.purge(items), 2)
        self.assertEqual(list((self.bin / "files").iterdir()), [])
        self.assertEqual(list((self.bin / "info").iterdir()), [])

    def test_usb_disk_trash_uses_paths_relative_to_the_disk(self):
        usb = self.root / "media/usb"
        own = usb / ".Trash-1000"
        self.put(usb / "Foton/bild.jpg", folder=own, top=usb)
        self.assertIn("Path=Foton/bild.jpg", (own / "info/bild.jpg.trashinfo").read_text())
        found = trash.places(self.bin, [usb, self.root / "saknas"], uid=1000)
        self.assertEqual(found, [(self.bin, None), (own, usb)])
        item, = trash.read(found)
        self.assertEqual(item.origin, usb / "Foton/bild.jpg")
        trash.restore(item)
        self.assertTrue((usb / "Foton/bild.jpg").is_file())

    def test_shared_trash_needs_the_sticky_bit(self):
        usb = self.root / "usb"
        shared = usb / ".Trash"
        (shared / "1000/info").mkdir(parents=True)
        self.assertEqual(trash.places(self.bin, [usb], uid=1000), [(self.bin, None)])
        shared.chmod(0o1777)
        self.assertEqual(trash.places(self.bin, [usb], uid=1000), [(self.bin, None), (shared / "1000", usb)])


if __name__ == "__main__":
    unittest.main()
