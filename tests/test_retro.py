from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import runpy
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import retro  # noqa: E402
import findex  # noqa: E402
K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
EVERYTHING = lambda name, path=None: "/usr/bin/" + name  # noqa: E731


def roms(folder):
    folder.mkdir(parents=True)
    for name in ("kernal-901227-03.bin", "basic-901226-01.bin", "chargen-901225-01.bin"):
        (folder / name).write_bytes(b"\0")


class Commands(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.shared = self.home / "usr-share-vice"
        cores = self.home / "libretro"
        cores.mkdir()
        for core in ("nestopia", "bsnes_mercury_balanced", "gambatte", "mgba"):
            (cores / f"{core}_libretro.so").touch()
        patcher = patch.object(retro, "CORES", cores)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.cores = cores

    def tearDown(self):
        self.tmp.cleanup()

    def run_for(self, name, which=EVERYTHING):
        path = self.home / name
        if not path.exists():
            path.write_bytes(b"x")
        return retro.command(path, home=self.home, which=which, shared=self.shared)

    def test_each_system_gets_its_emulator(self):
        roms(self.home / ".local/share/vice/C64")
        h = str(self.home)
        expect = {
            "Turrican II.ADF": ["fs-uae", f"--floppy_drive_0={h}/Turrican II.ADF"],
            "giana.d64": ["x64sc", "-autostart", f"{h}/giana.d64"],
            "uridium.prg": ["x64sc", "-autostart", f"{h}/uridium.prg"],
            "spel.crt": ["x64sc", "-cartcrt", f"{h}/spel.crt"],
            "smb.nes": ["retroarch", "-L", f"{self.cores}/nestopia_libretro.so", f"{h}/smb.nes"],
            "zelda.sfc": ["retroarch", "-L", f"{self.cores}/bsnes_mercury_balanced_libretro.so", f"{h}/zelda.sfc"],
            "tetris.gb": ["retroarch", "-L", f"{self.cores}/gambatte_libretro.so", f"{h}/tetris.gb"],
            "metroid.gba": ["retroarch", "-L", f"{self.cores}/mgba_libretro.so", f"{h}/metroid.gba"],
            "sonic.gen": ["blastem", f"{h}/sonic.gen"],
            "pitfall.a26": ["stella", f"{h}/pitfall.a26"],
            "KEEN.EXE": ["dosbox-x", "-fastlaunch", f"{h}/KEEN.EXE"],
        }
        for name, cmd in expect.items():
            self.assertEqual(self.run_for(name), cmd, name)
        (self.home / "Doom").mkdir()
        self.assertEqual(self.run_for("Doom"), ["dosbox-x", "-fastlaunch", f"{h}/Doom"])

    def test_paths_are_single_arguments(self):
        cmd = self.run_for("a; rm -rf ~ $(x).nes")
        self.assertEqual(cmd[-1], f"{self.home}/a; rm -rf ~ $(x).nes")
        self.assertEqual(len(cmd), 4)
        cmd = self.run_for("--help.adf")
        self.assertEqual(cmd, ["fs-uae", f"--floppy_drive_0={self.home}/--help.adf"])
        self.assertTrue(self.run_for("-x.gen")[-1].startswith("/"))

    def test_c64_needs_roms_that_klart_cannot_ship(self):
        with self.assertRaisesRegex(retro.Missing, r"kernal, basic och chargen.*~/.local/share/vice/C64"):
            self.run_for("giana.d64")
        partial = self.home / ".local/share/vice/C64"
        partial.mkdir(parents=True)
        (partial / "kernal").touch()
        with self.assertRaises(retro.Missing):
            self.run_for("giana.d64")
        roms(self.shared / "C64")
        self.assertEqual(self.run_for("giana.d64")[0], "x64sc")

    def test_missing_programs_and_files_are_explained(self):
        with self.assertRaisesRegex(retro.Missing, "sudo apt install fs-uae"):
            self.run_for("a.adf", which=lambda name, path=None: None)
        games = lambda name, path=None: "/usr/games/blastem" if path == retro.GAMES else None  # noqa: E731
        self.assertEqual(self.run_for("sonic.gen", which=games)[0], "blastem")
        (self.cores / "mgba_libretro.so").unlink()
        with self.assertRaisesRegex(retro.Missing, "libretro-mgba"):
            self.run_for("a.gba")
        with self.assertRaisesRegex(retro.Missing, "finns inte längre"):
            retro.command(self.home / "borta.nes", home=self.home, which=EVERYTHING)
        with self.assertRaisesRegex(retro.Missing, "känner inte igen"):
            self.run_for("brev.odt")

    def test_main(self):
        said, started = [], []
        nes = self.home / "smb.nes"
        nes.write_bytes(b"x")
        with patch("shutil.which", EVERYTHING), patch.object(retro, "command",
                                                            lambda p: retro.System.command(retro.BY_EXTENSION["nes"], p)):
            self.assertEqual(retro.main(["--dry-run", str(nes)], tell=said.append, show=said.append), 0)
            self.assertEqual(retro.main([str(nes)], run=lambda *a: started.append(a), tell=said.append), 0)
        self.assertIn("retroarch -L", said[0])
        self.assertEqual(started[0][0], "/usr/bin/retroarch")
        self.assertEqual(started[0][1][0], "retroarch")
        self.assertEqual(retro.main([], tell=said.append), 2)
        self.assertEqual(retro.main([str(self.home / "x.odt")], run=started.append, tell=said.append), 1)
        self.assertEqual(len(started), 1)


class Search(TestCase):
    def test_only_unambiguous_extensions_count_as_games(self):
        self.assertEqual(retro.game("/h/Spel/Turrican.ADF").name, "Amiga")
        self.assertEqual(retro.game("/h/Spel/smb.nes").name, "NES")
        for plain in ("/h/README.md", "/h/cert.crt", "/h/setup.exe", "/h/run.bat", "/h/x.tap",
                      "/h/.nes", "/h/a.nes/fil", "/h/brev.odt", "/h/utan"):
            self.assertIsNone(retro.game(plain), plain)

    def test_games_are_labelled_and_started_through_klart_spela(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            env = {"XDG_CACHE_HOME": str(home / ".cache")}
            files = [f"{home}/Spel/Turrican.adf", f"{home}/Spel/smb.nes", f"{home}/Dokument/plan.md"]
            findex.write(findex.index_path(home, env), files)
            K["file_choices"].__globals__["sys"].path.insert(0, str(ROOT / "desktop"))
            found = K["file_choices"](home, {"index_files": True}, env)
        self.assertEqual(found, {
            "Spel · Amiga · Spel/Turrican.adf": ("klart-spela", files[0]),
            "Spel · NES · Spel/smb.nes": ("klart-spela", files[1]),
            "Fil · Dokument/plan.md": ("xdg-open", files[2]),
        })

    def test_extra_commodore_models_are_hidden(self):
        self.assertEqual(K["HIDDEN"], {"x128.desktop", "xcbm2.desktop", "xpet.desktop", "xplus4.desktop"})


class Packaging(TestCase):
    def test_mime_types_match_the_rules_and_never_claim_shared_extensions(self):
        ns = {"m": "http://www.freedesktop.org/standards/shared-mime-info"}
        tree = ET.parse(ROOT / "packaging/klart-retro.xml")
        claimed = {g.get("pattern")[2:]: t.get("type")
                   for t in tree.getroot().findall("m:mime-type", ns) for g in t.findall("m:glob", ns)}
        games = {e for s in retro.SYSTEMS if s.game for e in s.extensions}
        self.assertEqual(set(claimed), games)
        self.assertFalse({"md", "crt", "exe", "com", "bat", "tap"} & set(claimed))
        desktop = (ROOT / "packaging/klart-spela.desktop").read_text()
        mimeapps = (ROOT / "packaging/labwc-mimeapps.list").read_text()
        for kind in set(claimed.values()):
            self.assertIn(kind + ";", desktop)
            self.assertIn(f"{kind}=klart-spela.desktop;", mimeapps)
        self.assertIn("Exec=klart-spela %f", desktop)

    def test_iso_and_package_carry_the_retro_parts(self):
        build = (ROOT / "scripts/build").read_text()
        self.assertIn('--archive-areas "main contrib non-free-firmware"', build)
        packages = (ROOT / "live/config/package-lists/retro.list.chroot").read_text().split()
        for package in ("fs-uae", "vice", "dosbox-x", "retroarch", "blastem", "stella",
                        *{s.package for s in retro.SYSTEMS if s.core}):
            self.assertIn(package, packages)
        deb = (ROOT / "scripts/desktop-deb").read_text()
        for part in ("retro.py", "usr/bin/klart-spela", "klart-spela.desktop", "klart-retro.xml"):
            self.assertIn(part, deb)
        # Emulators stay optional for installed systems, which may lack contrib.
        self.assertNotIn("vice", deb.split("DEPENDS")[1].split("def build")[0])
        readme = (ROOT / "live/config/includes.chroot/etc/skel/Spel/LÄS MIG.txt").read_text()
        for system in {s.name for s in retro.SYSTEMS}:
            self.assertIn(system, readme)
