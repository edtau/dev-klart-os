"""Packa upp (desktop/archives.py): every kind, and what a hostile archive tries."""
import gzip
import io
import os
from pathlib import Path
import shutil
import stat
import struct
import subprocess
import sys
import tarfile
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

    def test_several_files_get_a_folder_with_the_archives_name(self):
        made = archives.unpack(self.zip("Semester.zip", [("å.txt", "a"), ("b/c.txt", "c")]))
        self.assertEqual(made, self.dir / "Semester")
        self.assertEqual(self.tree(made), ["b/c.txt", "å.txt"])
        self.assertEqual(stat.S_IMODE(made.stat().st_mode), 0o755)

    def test_one_folder_or_file_keeps_its_own_name(self):
        self.assertEqual(archives.unpack(self.zip("a.zip", [("Boken/1.txt", "1"), ("Boken/2.txt", "2")])).name, "Boken")
        self.assertEqual(archives.unpack(self.zip("b.zip", [("brev.odt", "x")])).name, "brev.odt")

    def test_nothing_is_replaced(self):
        path = self.zip("Semester.zip", [("a", "ny"), ("b", "ny")])
        (self.dir / "Semester").mkdir()
        (self.dir / "Semester/a").write_text("gammal")
        self.assertEqual(archives.unpack(path).name, "Semester 2")
        self.assertEqual(archives.unpack(path).name, "Semester 3")
        self.assertEqual((self.dir / "Semester/a").read_text(), "gammal")

    def test_names_that_lead_out_of_the_folder(self):
        path = self.zip("ond.zip", [("../ute.txt", "x"), ("/tmp/klart-ute.txt", "x"), ("C:\\ute.txt", "x"),
                                    ("..\\ute.txt", "x"), ("bra.txt", "x"), ("mapp/bra.txt", "x")])
        made = archives.unpack(path)
        self.assertEqual(self.tree(made), ["bra.txt", "mapp/bra.txt"])
        self.assertFalse((self.dir.parent / "ute.txt").exists() or (self.dir / "ute.txt").exists())
        bad = self.dir / "ond.tar"
        with tarfile.open(bad, "w") as archive:
            for name in ("../ute.txt", "bra.txt", "också bra.txt"):
                member = tarfile.TarInfo(name)
                member.size = 1
                archive.addfile(member, io.BytesIO(b"x"))
            link = tarfile.TarInfo("länk")
            link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
            archive.addfile(link)
        made = archives.unpack(bad)
        self.assertEqual(self.tree(made), ["bra.txt", "också bra.txt"])
        self.assertFalse((made / "länk").is_symlink())

    def test_a_link_in_a_zip_is_left_out(self):
        link = zipfile.ZipInfo("länk")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        made = archives.unpack(self.zip("l.zip", [(link, "/etc/passwd"), ("a", "1"), ("b", "2")]))
        self.assertEqual(self.tree(made), ["a", "b"])

    def test_letters_from_dos_and_from_a_mac(self):
        for raw in ("Räkning från Åsa.txt".encode("cp437"), "Räkning från Åsa.txt".encode("utf-8")):
            path = self.zip("x.zip", [("N" * len(raw), "1")])
            path.write_bytes(path.read_bytes().replace(b"N" * len(raw), raw))
            self.assertEqual(archives.unpack(path).name[:16], "Räkning från Åsa")

    def test_a_program_can_still_be_run(self):
        tool = zipfile.ZipInfo("kör.sh")
        tool.external_attr = (stat.S_IFREG | 0o4755) << 16
        made = archives.unpack(self.zip("p.zip", [(tool, "#!/bin/sh\n"), ("läs.txt", "x")]))
        self.assertEqual(stat.S_IMODE((made / "kör.sh").stat().st_mode), 0o755)  # And not setuid.
        self.assertFalse((made / "läs.txt").stat().st_mode & 0o111)

    def test_what_is_wrong_is_said_and_leaves_no_trace(self):
        broken = self.dir / "trasig.zip"
        broken.write_bytes(b"PK\3\4 nej")
        cut = self.zip("halv.tar.gz", [])
        cut.write_bytes(gzip.compress(os.urandom(5000))[:900])
        empty = self.zip("tom.zip", [])
        locked = self.zip("lås.zip", [("a", "1")])
        data = bytearray(locked.read_bytes())
        for sign, at in ((b"PK\1\2", 8), (b"PK\3\4", 6)):
            data[data.index(sign) + at] |= 1
        locked.write_bytes(data)
        before = sorted(os.listdir(self.dir))
        for path, error in ((broken, ValueError), (cut, ValueError), (empty, ValueError), (locked, archives.Locked)):
            with self.assertRaises(error):
                archives.unpack(path)
        self.assertEqual(sorted(os.listdir(self.dir)), before)

    def test_no_room(self):
        path = self.zip("stor.zip", [("a", "1" * 100)])
        with patch("archives.shutil.disk_usage", return_value=type("Disk", (), {"free": archives.ROOM + 99})):
            with self.assertRaises(OSError):
                archives.unpack(path)
        self.assertEqual(os.listdir(self.dir), ["stor.zip"])

    def test_tar_in_every_dress_and_one_file_alone(self):
        for name, mode in (("a.tar", "w"), ("b.tar.gz", "w:gz"), ("c.tgz", "w:gz"), ("d.tar.bz2", "w:bz2"), ("e.tar.xz", "w:xz")):
            with tarfile.open(self.dir / name, mode) as archive:
                for member in ("x.txt", "y.txt"):
                    info = tarfile.TarInfo(member)
                    info.size = 2
                    archive.addfile(info, io.BytesIO(b"hi"))
            made = archives.unpack(self.dir / name)
            self.assertEqual((made.name, self.tree(made)), (name[0], ["x.txt", "y.txt"]))
        (self.dir / "logg.txt.gz").write_bytes(gzip.compress(b"rad"))
        self.assertEqual(archives.unpack(self.dir / "logg.txt.gz").read_bytes(), b"rad")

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
