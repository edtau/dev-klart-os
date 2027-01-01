"""What a drop does, without a window: never into itself, never Dokument moved by mistake, another disk copies."""
import os
from pathlib import Path
import sys
import tempfile
from unittest import TestCase, main, mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import model  # noqa: E402
from model import COPY, MOVE, TRASH, drop_action  # noqa: E402
import termopts  # noqa: E402


class Drop(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        for name in ("Dokument", "Bilder", "Arbete/Arkiv"):
            (self.home / name).mkdir(parents=True)
        self.file = self.home / "Arbete/ett.txt"
        self.file.write_text("ett")

    def test_the_same_disk_moves_and_the_keys_choose(self):
        bilder = self.home / "Bilder"
        self.assertEqual(drop_action((self.file,), bilder), MOVE)
        self.assertEqual(drop_action((self.file,), bilder, copy=True), COPY)
        self.assertEqual(drop_action((self.file,), bilder, move=True), MOVE)

    def test_another_disk_copies_unless_shift_is_held(self):
        here = os.stat(self.home).st_dev
        real = Path.stat

        def stat(path, **more):
            found = real(path, **more)
            return mock.Mock(st_dev=here + 1) if path.name == "Bilder" else found
        with mock.patch.object(Path, "stat", stat):
            self.assertEqual(drop_action((self.file,), self.home / "Bilder"), COPY)
            self.assertEqual(drop_action((self.file,), self.home / "Bilder", move=True), MOVE)

    def test_where_it_already_is_and_into_itself_is_nothing(self):
        work = self.home / "Arbete"
        self.assertIsNone(drop_action((self.file,), work))
        self.assertIsNone(drop_action((self.file,), work, copy=True))
        self.assertIsNone(drop_action((work,), work))
        self.assertIsNone(drop_action((work,), work / "Arkiv"))
        self.assertIsNone(drop_action((self.home / "Bilder", work), work / "Arkiv", copy=True))
        link = self.home / "Länk"
        link.symlink_to(work)
        self.assertIsNone(drop_action((self.file,), link))  # The same folder by another way.

    def test_everyones_folders_are_copied_never_moved_or_thrown_away(self):
        kept = {self.home / "Dokument": "Dokument"}
        paths = (self.file, self.home / "Dokument")
        self.assertEqual(drop_action(paths, self.home / "Bilder", kept=kept), COPY)
        self.assertEqual(drop_action(paths, self.home / "Bilder", move=True, kept=kept), COPY)
        self.assertIsNone(drop_action(paths, TRASH, kept=kept))

    def test_papperskorgen_and_other_programs(self):
        self.assertEqual(drop_action((self.file,), TRASH), TRASH)
        self.assertIsNone(drop_action(None, TRASH))  # Another program's file is not thrown away here.
        self.assertEqual(drop_action(None, self.home / "Bilder"), COPY)
        self.assertEqual(drop_action(None, self.home / "Bilder", move=True), COPY)

    def test_a_folder_that_cannot_be_written_takes_nothing(self):
        with mock.patch.object(model.os, "access", return_value=False):
            self.assertIsNone(drop_action((self.file,), self.home / "Bilder"))


class Terminal(TestCase):
    def test_a_dropped_file_is_one_quoted_word_and_never_runs(self):
        self.assertEqual(termopts.dropped(["file:///home/a/tre%20med%20mellanslag.txt", "https://klart.se/", "file:///home/a/r%C3%A4kning.pdf"]),
                         "'/home/a/tre med mellanslag.txt' '/home/a/räkning.pdf' ")
        self.assertEqual(termopts.dropped(["file:///tmp/a%3Brm%20-rf%20%24HOME"]), "'/tmp/a;rm -rf $HOME' ")
        self.assertEqual(termopts.dropped(["file:///tmp/a%0Als"]), "")  # A line break would run what stands before it.
        self.assertEqual(termopts.dropped(None), "")


if __name__ == "__main__":
    main()
