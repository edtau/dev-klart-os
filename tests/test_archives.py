"""Packa upp (desktop/archives.py): every kind, and what a hostile archive tries."""
import gzip
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import archives
import catalog
import entries
import search


class Unpack(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "här"
        self.dir.mkdir()

    def zip(self, name, files):
        path = self.dir / name
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            for member, data in files:
                archive.writestr(member, data)
        return path

    def tree(self, place=None):
        place = place or self.dir
        return sorted(str(p.relative_to(place)) for p in place.rglob("*") if p.is_file())

    def test_zip_and_tar_go_the_way_they_always_do(self):
        """tests/test_unpack.py tries them; here only that they come there, and say how far they are."""
        heard = []
        made = archives.unpack(self.zip("Semester.zip", [("a", "1"), ("b", "2")]), heard.append)
        self.assertEqual((made.name, self.tree(made), heard[-1]), ("Semester", ["a", "b"], 1))

    def test_letters_from_dos_and_from_a_mac(self):
        for raw in ("Räkning från Åsa.txt".encode("cp437"), "Räkning från Åsa.txt".encode("utf-8")):
            path = self.zip("x.zip", [("N" * len(raw), "1")])
            path.write_bytes(path.read_bytes().replace(b"N" * len(raw), raw))
            self.assertEqual(archives.unpack(path).name[:16], "Räkning från Åsa")

    def test_one_file_alone(self):
        (self.dir / "logg.txt.gz").write_bytes(gzip.compress(b"rad"))
        self.assertEqual(archives.unpack(self.dir / "logg.txt.gz").read_bytes(), b"rad")
        self.assertEqual(archives.unpack(self.dir / "logg.txt.gz").name, "logg 2.txt")
        cut = self.dir / "halv.txt.gz"
        cut.write_bytes(gzip.compress(os.urandom(5000))[:900])
        before = sorted(os.listdir(self.dir))
        with self.assertRaisesRegex(ValueError, "inte färdighämtad"):
            archives.unpack(cut)
        self.assertEqual(sorted(os.listdir(self.dir)), before)

    def test_the_others_need_the_program_in_the_store(self):
        (self.dir / "a.rar").write_bytes(b"Rar!")
        with patch("archives.reader", return_value=None), self.assertRaises(archives.Missing):
            archives.unpack(self.dir / "a.rar")
        offer = catalog.BY_KEY["xarchiver"]
        self.assertTrue({"7zip", "unar", "unzip"} <= set(offer.packages))
        self.assertEqual(archives.reader(".rar", lambda c: c == "unar")[0], "unar")
        self.assertEqual(archives.reader(".7z", lambda c: c == "unar")[0], "unar")

    @unittest.skipUnless(shutil.which("7z"), "7-Zip is not here")
    def test_7z_and_a_password(self):
        (self.dir / "ett.txt").write_text("1")
        (self.dir / "två.txt").write_text("2")
        for name, lock in (("öppen.7z", ()), ("låst.7z", ("-phemligt", "-mhe=on"))):
            subprocess.run(["7z", "a", *lock, name, "ett.txt", "två.txt"], cwd=self.dir, check=True, capture_output=True)
        self.assertEqual(self.tree(archives.unpack(self.dir / "öppen.7z")), ["ett.txt", "två.txt"])
        with self.assertRaises(archives.Locked):
            archives.unpack(self.dir / "låst.7z")

    @unittest.skipUnless(shutil.which("unar"), "The Unarchiver is not here")
    def test_rar(self):
        """Only rar itself writes rar, and it is not free: two stored files, header by header (RAR 4)."""
        def head(kind, flags, rest):
            body = struct.pack("<BHH", kind, flags, 7 + len(rest)) + rest
            return struct.pack("<H", zlib.crc32(body) & 0xffff) + body

        def member(name, data):
            return head(0x74, 0x8000, struct.pack("<IIBIIBBHI", len(data), len(data), 3, zlib.crc32(data), 0x5a210000, 20,
                                                  0x30, len(name), 0o100644) + name) + data
        (self.dir / "Bok.rar").write_bytes(b"Rar!\x1a\x07\0" + head(0x73, 0, bytes(6)) + member(b"ett.txt", b"kapitel 1")
                                           + member(b"tva.txt", b"kapitel 2") + head(0x7b, 0x4000, b""))
        made = archives.unpack(self.dir / "Bok.rar")
        self.assertEqual((made.name, self.tree(made)), ("Bok", ["ett.txt", "tva.txt"]))
        self.assertEqual((made / "tva.txt").read_text(), "kapitel 2")

    @unittest.skipUnless(shutil.which("7z") and shutil.which("zstd"), "7-Zip or zstd is not here")
    def test_tar_zst(self):
        if "zstd" not in subprocess.run(["7z", "i"], capture_output=True, text=True).stdout.lower():
            self.skipTest("this 7-Zip is older than Debian 13's and knows no zstd")
        (self.dir / "a").mkdir()
        for name in ("ett.txt", "två.txt"):
            (self.dir / "a" / name).write_text("x")
        subprocess.run(["sh", "-c", "tar c -C a ett.txt två.txt | zstd -q -o p.tar.zst"], cwd=self.dir, check=True)
        self.assertEqual(self.tree(archives.unpack(self.dir / "p.tar.zst")), ["ett.txt", "två.txt"])

    def test_what_is_an_archive(self):
        for name, kind in (("a.zip", ".zip"), ("A.TAR.GZ", ".tar.gz"), ("x.7z", ".7z"), ("bok.odt", None), (".zip", None), ("gz", None)):
            self.assertEqual(archives.ending(name), kind, name)


class Found(unittest.TestCase):
    """What a person types when a file has to be unpacked."""

    def test_in_the_store(self):
        rows = catalog.entries([], lambda command: False)
        for typed in ("packa upp", "extrahera", "zip", "rar", "7z", "extract", "winrar"):
            self.assertIn("Xarchiver", [row.name for row in rows if catalog.matches(row, typed)], typed)

    def test_in_sok(self):
        app = ("xarchiver.desktop", "Xarchiver", "Archive manager", "", "/usr/bin/xarchiver")
        for typed in ("packa upp", "extrahera", "extract"):
            with_it = search.Search(entries.items([app])).find(typed)
            self.assertEqual(with_it[0].title, "Xarchiver", typed)
            self.assertEqual(search.Search(entries.items([])).find(typed)[0].title, "Program", typed)
