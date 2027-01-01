"""Packa upp: a click on a zip or tar in Utforskaren. Made-up archives in a folder of their own. The window
itself is tried in tests/menu_probe.py."""
import io
import os
from pathlib import Path
import runpy
import stat
import sys
import tarfile
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import unpack  # noqa: E402

KINDS = ("application/zip", "application/x-tar", "application/x-compressed-tar", "application/x-bzip-compressed-tar",
         "application/x-bzip2-compressed-tar", "application/x-xz-compressed-tar")


def entry(name, mode=0o100644, when=(2019, 7, 6, 12, 30, 0)):
    info = zipfile.ZipInfo(name, when)
    info.create_system, info.external_attr = 3, mode << 16
    return info


class Unpack(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def zip(self, name, files):
        with zipfile.ZipFile(self.root / name, "w", zipfile.ZIP_DEFLATED) as archive:
            for info, data in files:
                archive.writestr(info, data)
        return self.root / name

    def names(self):
        return sorted(p.name for p in self.root.iterdir())

    def test_several_files_get_a_folder_with_the_archives_name(self):
        path = self.zip("Resa & bilder (2019).zip", [("å.txt", "hej"), ("under/ö.txt", "då")])
        made = unpack.unpack(path)
        self.assertEqual(made, self.root / "Resa & bilder (2019)")
        self.assertEqual((made / "under/ö.txt").read_text(), "då")
        self.assertEqual(self.names(), ["Resa & bilder (2019)", "Resa & bilder (2019).zip"])  # No .klart- left.

    def test_one_folder_or_file_comes_out_as_it_is(self):
        self.assertEqual(unpack.unpack(self.zip("v1.zip", [("spel/a", "1"), ("spel/b", "2")])).name, "spel")
        self.assertEqual(unpack.unpack(self.zip("v2.zip", [("bok.odt", "1")])).name, "bok.odt")

    def test_nothing_is_replaced(self):
        path = self.zip("v.zip", [("a.b.txt", "ny")])
        (self.root / "a.b.txt").write_text("min")
        self.assertEqual(unpack.unpack(path).name, "a.b 2.txt")
        self.assertEqual(unpack.unpack(path).name, "a.b 3.txt")
        self.assertEqual((self.root / "a.b.txt").read_text(), "min")
        folder = self.zip("w.zip", [("spel 1.0/a", ""), ("spel 1.0/b", "")])
        (self.root / "spel 1.0").mkdir()
        self.assertEqual(unpack.unpack(folder).name, "spel 1.0 2")

    def test_names_that_climb_out_stay_inside(self):
        made = unpack.unpack(self.zip("ond.zip", [("../../ute.txt", "x"), ("/etc/y", "x"), ("z", "x")]))
        self.assertEqual(made.parent, self.root)
        self.assertFalse((self.root.parent / "ute.txt").exists())
        self.assertEqual(sorted(str(p.relative_to(made)) for p in made.rglob("*") if p.is_file()),
                         ["etc/y", "ute.txt", "z"])

    def test_a_broken_archive_says_so_and_leaves_nothing(self):
        path = self.zip("halv.zip", [("a", os.urandom(4000)), ("b", os.urandom(4000))])
        whole = path.read_bytes()
        bad = bytearray(whole)
        bad[200] ^= 255  # The list of contents is whole, and a file in it is not.
        for data in (whole[:5000], b"", b"inte en zip", bytes(bad)):
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "halv.zip är skadad eller inte färdighämtad"):
                unpack.unpack(path)
            self.assertEqual(self.names(), ["halv.zip"])

    def test_what_it_cannot_do_is_said(self):
        path = self.zip("låst.zip", [("a", "x")])
        data = bytearray(path.read_bytes())
        data[data.rindex(b"PK\x01\x02") + 8] |= 1  # As one with a password says in its list of contents.
        path.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "lösenord"):
            unpack.unpack(path)
        with self.assertRaisesRegex(ValueError, "är tom"):
            unpack.unpack(self.zip("tom.zip", []))
        with patch.object(unpack.shutil, "disk_usage") as disk:
            disk.return_value.free = 2
            with self.assertRaisesRegex(OSError, "får inte plats"):
                unpack.unpack(self.zip("stor.zip", [("a", "xxx")]))

    def test_dates_programs_and_links_are_kept(self):
        made = unpack.unpack(self.zip("p.zip", [
            (entry("p/spel.sh", 0o100755), "#!/bin/sh"), (entry("p/läs.txt"), "x"), (entry("p/lib.so", 0o120777), "lib.so.1"),
            (entry("p/lib.so.1"), "kod"), (entry("p/ut", 0o120777), "../../hemligt"), (entry("p/rot", 0o120777), "/etc/passwd")]))
        self.assertTrue(os.access(made / "spel.sh", os.X_OK))
        self.assertFalse((made / "läs.txt").stat().st_mode & 0o111)
        self.assertEqual(time.localtime((made / "läs.txt").stat().st_mtime)[:5], (2019, 7, 6, 12, 30))
        self.assertEqual((made / "lib.so").read_text(), "kod")
        self.assertTrue((made / "lib.so").is_symlink())
        self.assertFalse((made / "ut").is_symlink() or (made / "rot").is_symlink())

    def test_a_macs_own_files_are_left_out(self):
        made = unpack.unpack(self.zip("mac.zip", [("Bok/a.txt", "x"), ("Bok/.DS_Store", "x"), ("__MACOSX/Bok/._a.txt", "x")]))
        self.assertEqual((made.name, [p.name for p in made.iterdir()]), ("Bok", ["a.txt"]))

    def test_tar_in_every_form(self):
        for end, mode in ((".tar", "w"), (".tar.gz", "w:gz"), (".tgz", "w:gz"), (".tar.bz2", "w:bz2"), (".TAR.XZ", "w:xz")):
            path = self.root / ("kod-1.2" + end)
            with tarfile.open(path, mode) as archive:
                for name in ("a", "b"):
                    info = tarfile.TarInfo(name)
                    info.size = 3
                    archive.addfile(info, io.BytesIO(b"hej"))
            made = unpack.unpack(path)
            self.assertEqual((made / "b").read_text(), "hej")
            self.assertTrue(made.name.startswith("kod-1.2") and "tar" not in made.name.lower(), made.name)

    def test_a_tar_that_climbs_out_is_refused(self):
        with tarfile.open(self.root / "ond.tar", "w") as archive:
            archive.addfile(tarfile.TarInfo("../ute"))
        with self.assertRaisesRegex(ValueError, "utanför mappen"):
            unpack.unpack(self.root / "ond.tar")
        self.assertEqual(self.names(), ["ond.tar"])

    def test_the_folder_can_be_read_by_those_who_could_read_others(self):
        made = unpack.unpack(self.zip("v.zip", [("a", "x"), ("b", "x")]))
        (self.root / "vanlig").mkdir()
        self.assertEqual(stat.S_IMODE(made.stat().st_mode), stat.S_IMODE((self.root / "vanlig").stat().st_mode))

    def test_how_far_it_has_come(self):
        # Also in the middle of one large file, as a disk image.
        path = self.zip("v.zip", [("skiva.iso", os.urandom(5 << 20))])
        with tarfile.open(self.root / "v.tar.gz", "w:gz", compresslevel=1) as archive:
            archive.add(path, "skiva")
        for archive in (path, self.root / "v.tar.gz"):
            heard = []
            unpack.unpack(archive, heard.append)
            self.assertGreaterEqual(len(heard), 5)
            self.assertEqual(heard, sorted(heard))
            self.assertTrue(heard[0] < .5 and heard[-1] == 1, heard)


class Opens(unittest.TestCase):
    def test_only_archives_and_not_what_is_one_inside(self):
        with tempfile.TemporaryDirectory() as base:
            for name, yes in (("a.zip", True), ("A.ZIP", True), ("a.tar.gz", True), ("a.txz", True), ("bok.epub", False),
                              ("brev.odt", False), ("app.apk", False), ("a.gz", False), ("a.zip.part", False), ("zip", False)):
                Path(base, name).write_bytes(b"PK")
                self.assertEqual(unpack.usable(Path(base, name)), yes, name)
            Path(base, "mapp.zip").mkdir()
            self.assertFalse(unpack.usable(Path(base, "mapp.zip")))

    def test_a_chosen_program_is_kept_but_never_an_editor(self):
        for app in (None, unpack.DESKTOP, "com.visualstudio.CodeOSS.desktop", "codium.desktop"):
            self.assertTrue(unpack.ours(app), app)
        self.assertFalse(unpack.ours("xarchiver.desktop"))

    def test_other_programs_open_archives_with_klart_too(self):
        table = dict(line.split("=", 1) for line in (ROOT / "packaging/labwc-mimeapps.list").read_text().splitlines()
                     if "=" in line)
        entry = (ROOT / "packaging/klart-packa-upp.desktop").read_text()
        self.assertIn("Exec=klart unpack %f", entry)
        for kind in KINDS:
            self.assertEqual(table[kind], unpack.DESKTOP + ";")
            self.assertIn(kind + ";", entry)
        K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
        self.assertEqual(K["command"](["unpack", "a.zip"]), ["unpack", "a.zip"])
        self.assertEqual(K["page"]("unpack", ["a.zip"]), [os.path.abspath("a.zip")])

    def test_the_table_of_programs_holds_in_wayfire_as_in_labwc(self):
        # Gio reads <the session's name>-mimeapps.list. KLART's was only read in the reserve, Labwc.
        D = runpy.run_path(str(ROOT / "scripts/desktop-deb"), run_name="klart_desktop_deb")
        session = (ROOT / "live/config/includes.chroot/usr/local/bin/klart-session").read_text()
        for name in ("wayfire", "labwc"):
            self.assertIn(f"XDG_CURRENT_DESKTOP={name}", session)
            self.assertIn(f"usr/share/applications/{name}-mimeapps.list", (*D["EXTRA"], *D["SAME"]))
        self.assertIn("unpack.py", D["ASSETS"])


if __name__ == "__main__":
    unittest.main()
