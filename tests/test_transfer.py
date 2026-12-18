from pathlib import Path
import tempfile
import runpy
import os
from unittest import TestCase
from unittest.mock import patch

model = runpy.run_path(str(Path(__file__).resolve().parents[1] / "desktop/model.py"))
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
