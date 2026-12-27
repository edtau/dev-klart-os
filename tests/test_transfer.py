from pathlib import Path
import tempfile
import runpy
import sys
import os
from unittest import TestCase
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))  # model.py imports lang.
model = runpy.run_path(str(ROOT / "desktop/model.py"))
transfer = model["transfer"]


class Transfers(TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.dest = self.root / "mål"
        self.dest.mkdir()
        self.tree = self.root / "mappar"
        self.tree.mkdir()
        (self.tree / ".dold").write_text("ÅÄÖ")
        (self.tree / "cykel").symlink_to(self.tree)
        self.note = self.root / "läs mig"
        self.note.write_text("test")

    def test_batch_copy_then_move_preserves_links(self):
        broken = self.root / "broken"
        broken.symlink_to("saknas")
        result = transfer([self.tree, self.note, broken], self.dest)
        self.assertEqual(len(result), 3)
        self.assertTrue(result[2].is_symlink())
        self.assertTrue((result[0] / "cykel").is_symlink())
        self.assertEqual((result[0] / ".dold").read_text(), "ÅÄÖ")
        other = self.root / "other"
        other.mkdir()
        transfer(result, other, True)
        self.assertEqual(list(self.dest.iterdir()), [])
        self.assertTrue(self.note.exists())
        self.assertEqual((other / self.note.name).read_text(), "test")

    def test_preflight_stops_taken_name_and_same_name(self):
        (self.dest / self.note.name).symlink_to("mystery")
        with self.assertRaises(FileExistsError):
            transfer([self.tree,self.note], self.dest, True)
        self.assertTrue(self.tree.exists())
        with self.assertRaises(FileExistsError):
            transfer([self.tree,self.tree], self.dest)
        self.assertFalse((self.dest / self.tree.name).exists())

    def test_reject_recursion_through_link_and_fifo(self):
        link = self.root / "alias"
        link.symlink_to(self.tree)
        for move in (False, True):
            with self.assertRaises(ValueError):
                transfer([self.tree],link,move)
        fifo = self.root / "fifo"
        os.mkfifo(fifo)
        with self.assertRaises(ValueError):
            transfer([fifo],self.dest)

    def test_concurrent_writer_cannot_be_replaced(self):
        def race(src, dest, **kw):
            Path(dest).write_text("copy")
            (self.dest / self.note.name).write_text("other")
        with patch("shutil.copy2", side_effect=race), self.assertRaises(FileExistsError):
            transfer([self.note], self.dest)
        self.assertEqual((self.dest / self.note.name).read_text(), "other")
        self.assertEqual(len(list(self.dest.iterdir())), 1)

    def test_disk_full_does_not_leave_half_a_file(self):
        def error(src, dest, **kw):
            Path(dest).write_text("part")
            raise OSError("disk full")
        with patch("shutil.copy2", side_effect=error), self.assertRaises(OSError):
            transfer([self.note], self.dest)
        self.assertEqual(list(self.dest.iterdir()), [])


class AcrossDisks(TestCase):
    """/dev/shm is its own file system in CI and here. Thunar is no longer needed for this."""
    def setUp(self):
        here = tempfile.TemporaryDirectory()
        self.addCleanup(here.cleanup)
        self.here = Path(here.name)
        if not Path("/dev/shm").is_dir() or Path("/dev/shm").stat().st_dev == self.here.stat().st_dev:
            self.skipTest("No second file system")
        there = tempfile.TemporaryDirectory(dir="/dev/shm")
        self.addCleanup(there.cleanup)
        self.there = Path(there.name)

    def test_move_folder_and_file_to_another_disk(self):
        folder = self.here / "bilder"
        folder.mkdir()
        (folder / "a.png").write_bytes(b"png")
        (folder / "länk").symlink_to("a.png")
        note = self.here / "not.txt"
        note.write_text("hej")
        result = transfer([folder, note], self.there, True)
        self.assertFalse(folder.exists())
        self.assertFalse(note.exists())
        self.assertEqual((result[0] / "a.png").read_bytes(), b"png")
        self.assertTrue((result[0] / "länk").is_symlink())
        self.assertEqual(result[1].read_text(), "hej")
        self.assertEqual([p.name for p in self.there.iterdir() if p.name.startswith(".klart-")], [])

    def test_taken_name_on_other_disk_keeps_the_original(self):
        note = self.here / "not.txt"
        note.write_text("original")
        (self.there / "not.txt").write_text("annan")
        with self.assertRaises(FileExistsError):
            transfer([note], self.there, True)
        self.assertEqual(note.read_text(), "original")
        self.assertEqual((self.there / "not.txt").read_text(), "annan")


class NoReplaceFallback(TestCase):
    def test_file_systems_without_renameat2_flags_still_refuse_to_replace(self):
        import ctypes, errno
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        (root / "a").write_text("a")
        (root / "b").write_text("b")
        fake = type("Libc", (), {})()
        def renameat2(*args):
            ctypes.set_errno(errno.EINVAL)
            return -1
        fake.renameat2 = renameat2
        rename_new = model["rename_new"]
        with patch("ctypes.CDLL", return_value=fake):
            with self.assertRaises(FileExistsError):
                rename_new(root / "a", root / "b")
            rename_new(root / "a", root / "c")
        self.assertEqual((root / "c").read_text(), "a")
        self.assertEqual((root / "b").read_text(), "b")
