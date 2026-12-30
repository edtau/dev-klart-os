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
            "smb.nes": ["mednafen", f"{h}/smb.nes"],
            "zelda.sfc": ["mednafen", f"{h}/zelda.sfc"],
            "tetris.gb": ["mednafen", f"{h}/tetris.gb"],
            "metroid.gba": ["mednafen", f"{h}/metroid.gba"],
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
        self.assertEqual(len(cmd), 2)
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

    def test_playstation_needs_the_bios_that_klart_cannot_ship(self):
        with self.assertRaisesRegex(retro.Missing, r"scph5502.bin \(Europa\).*~/.mednafen/firmware"):
            self.run_for("spel.cue")
        firmware = self.home / ".mednafen/firmware"
        firmware.mkdir(parents=True)
        (firmware / "SCPH5502.BIN").touch()
        self.assertEqual(self.run_for("spel.cue"), ["mednafen", f"{self.home}/spel.cue"])
        self.assertIsNone(retro.game("album.cue"))  # Music rips use .cue too.

    def test_missing_programs_and_files_are_explained(self):
        with self.assertRaisesRegex(retro.Missing, "sudo apt install fs-uae"):
            self.run_for("a.adf", which=lambda name, path=None: None)
        games = lambda name, path=None: "/usr/games/blastem" if path == retro.GAMES else None  # noqa: E731
        self.assertEqual(self.run_for("sonic.gen", which=games)[0], "blastem")
        with self.assertRaisesRegex(retro.Missing, "sudo apt install mednafen"):
            self.run_for("a.gba", which=lambda name, path=None: None if name == "mednafen" else "/usr/bin/" + name)
        with self.assertRaisesRegex(retro.Missing, "finns inte längre"):
            retro.command(self.home / "borta.nes", home=self.home, which=EVERYTHING)
        with self.assertRaisesRegex(retro.Missing, "Inget spel KLART känner igen"):
            self.run_for("brev.odt")

    def test_a_missing_emulator_is_a_heading_a_command_and_a_package(self):
        with self.assertRaises(retro.Missing) as caught:
            self.run_for("giana.d64", which=lambda name, path=None: None)
        err = caught.exception
        self.assertEqual(err.title, "Commodore 64 behöver VICE")
        self.assertEqual((err.code, err.package, err.folder), ("sudo apt install vice", "vice", None))
        self.assertIn("Installera det här", err.text)
        import catalog
        self.assertIn(err.package, catalog.BY_KEY)  # The store's helper can install it.
        for system in retro.SYSTEMS:
            self.assertIn(system.package, retro.EMULATORS)
            self.assertIn(system.package, catalog.BY_KEY)
            self.assertEqual(catalog.BY_KEY[system.package].command, system.program)

    def test_missing_firmware_points_at_its_folder(self):
        with self.assertRaises(retro.Missing) as caught:
            self.run_for("giana.d64")
        self.assertEqual(caught.exception.folder, self.home / ".local/share/vice/C64")
        self.assertEqual(caught.exception.code, "~/.local/share/vice/C64")
        self.assertEqual(caught.exception.package, "")

    def test_main(self):
        said, started = [], []
        nes = self.home / "smb.nes"
        nes.write_bytes(b"x")
        with patch("shutil.which", EVERYTHING), patch.object(retro, "command",
                                                            lambda p: retro.System.command(retro.BY_EXTENSION["nes"], p)):
            self.assertEqual(retro.main(["--dry-run", str(nes)], tell=said.append, show=said.append), 0)
            self.assertEqual(retro.main([str(nes)], run=lambda *a: started.append(a), tell=said.append), 0)
        self.assertIn("mednafen ", said[0])
        self.assertEqual(started[0][0], "/usr/bin/mednafen")
        self.assertEqual(started[0][1][0], "mednafen")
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
            findex.write(findex.index_path(home, env), [findex.line(name) for name in files])
            K["file_choices"].__globals__["sys"].path.insert(0, str(ROOT / "desktop"))
            found = K["file_choices"](home, {"index_files": True}, env)
        self.assertEqual(found, {
            "Turrican.adf  ·  Amiga": ("klart-spela", files[0]),
            "smb.nes  ·  NES": ("klart-spela", files[1]),
            "plan.md  ·  Dokument": ("xdg-open", files[2]),
        })

    def test_extra_commodore_models_are_hidden(self):
        self.assertTrue({"x128.desktop", "xcbm2.desktop", "xpet.desktop", "xplus4.desktop"} <= K["HIDDEN"])
        self.assertNotIn("x64sc.desktop", K["HIDDEN"])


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
        packages = " ".join((ROOT / "live/config/package-lists" / name).read_text()
                            for name in ("klart.list.chroot", "retro.list.chroot")).split()
        for package in ("fs-uae", "vice", "dosbox-x", "mednafen", "blastem", "stella"):
            self.assertIn(package, packages)
        deb = (ROOT / "scripts/desktop-deb").read_text()
        for part in ("retro.py", "usr/bin/klart-spela", "klart-spela.desktop", "klart-retro.xml"):
            self.assertIn(part, deb)
        # Updates bring the emulators, except VICE: installed systems lack contrib.
        D = runpy.run_path(str(ROOT / "scripts/desktop-deb"))
        self.assertIn("mednafen", D["DEPENDS"].split(", "))
        for heavy in ("retroarch", "retroarch-assets", "fonts-noto-extra"):
            self.assertNotIn(heavy, D["DEPENDS"].split(", ") + packages)
        self.assertNotIn("vice", D["DEPENDS"].split(", "))
        readme = (ROOT / "live/config/includes.chroot/etc/skel/Spel/LÄS MIG.txt").read_text()
        for system in {s.name for s in retro.SYSTEMS}:
            self.assertIn(system, readme)


class Library(TestCase):
    """emu is the game window. KLART points it at ~/Spel once and never overwrites the user's config."""

    def test_first_run_writes_config_and_system_folders_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self.assertTrue(retro.first_run(home, {}))
            config = home / ".config/emu/config.toml"
            sys.path.insert(0, str(ROOT / "vendor/emu"))
            from emu.core.config import Config
            loaded = Config.load(config, env={"HOME": str(home)})
            self.assertEqual(loaded.library, (Path("~/Spel").expanduser(),))
            for name in retro.LIBRARY:
                self.assertTrue((home / "Spel" / name).is_dir(), name)
            config.write_text('library = ["~/Games/roms"]\n')
            self.assertFalse(retro.first_run(home, {}))
            self.assertEqual(config.read_text(), 'library = ["~/Games/roms"]\n')
            self.assertTrue(retro.first_run(home, {"XDG_CONFIG_HOME": str(home / "annan")}))
            self.assertTrue((home / "annan/emu/config.toml").is_file())

    def test_library_folders_are_emu_systems_that_klart_can_play(self):
        sys.path.insert(0, str(ROOT / "vendor/emu"))
        from emu.core import systems
        from emu.core.detect import EmulatorDetector
        for name in retro.LIBRARY:
            self.assertIsNotNone(systems.find(name), name)
        with tempfile.TemporaryDirectory() as tmp:
            programs = {s.program for s in retro.SYSTEMS}
            found = EmulatorDetector(which=lambda exe: f"/usr/bin/{exe}" if exe in programs else None,
                                     flatpak_apps=set, core_dirs=[Path(tmp)]).detect()
        covered = {sid for e in found for sid in (e.cores or e.spec.systems)}
        self.assertLessEqual(set(retro.LIBRARY), covered)

    def test_libadwaita_follows_klart_light_or_dark(self):
        self.assertEqual(retro.emu_environment({"dark": True}, {}), {"ADW_DEBUG_COLOR_SCHEME": "prefer-dark"})
        self.assertEqual(retro.emu_environment({"dark": False}, {}), {"ADW_DEBUG_COLOR_SCHEME": "prefer-light"})
        self.assertEqual(retro.emu_environment({"dark": True}, {"ADW_DEBUG_COLOR_SCHEME": "default"}), {})

    def test_vendored_copy_is_pinned_and_clean(self):
        vendor = ROOT / "vendor/emu"
        import re
        self.assertRegex((vendor / "VENDOR.md").read_text(), r"Commit: `[0-9a-f]{40}`")
        self.assertEqual([p for p in vendor.rglob("__pycache__")], [])
        deb = (ROOT / "scripts/desktop-deb").read_text()
        self.assertIn('"usr/bin/emu"', deb)
        self.assertIn("gir1.2-adw-1", deb)
        self.assertIn('"$(CURDIR)/vendor:/src/vendor:ro"', (ROOT / "Makefile").read_text())
        desktop = (ROOT / "packaging/klart-spel.desktop").read_text()
        self.assertTrue(re.search(r"^Exec=emu gtk$", desktop, re.M))

class Message(TestCase):
    """klart-spela tells what is missing in a fuzzel box: every word must be visible."""

    def test_long_messages_wrap_instead_of_being_cut(self):
        text = "Commodore 64 kräver paketet vice. Installera med: sudo apt install vice"
        lines, size = retro.message_lines(text)
        self.assertEqual(" ".join(lines), text)
        self.assertTrue(all(len(line) <= 52 for line in lines))
        self.assertEqual(size, ["--lines", str(len(lines)), "--width", "56"])
        self.assertGreater(len(lines), 1)
        self.assertEqual(retro.message_lines(""), ([""], ["--lines", "1", "--width", "56"]))

    def test_the_script_shows_a_window_and_falls_back_to_a_sized_box(self):
        script = (Path(__file__).resolve().parents[1] / "packaging/klart-spela").read_text()
        self.assertIn("gamemessage.show(err", script)
        self.assertLess(script.index("lang.use("), script.index("retro.main("))  # English before any text.
        self.assertIn('["fuzzel", "--dmenu", *look(), *size]', script)

    def test_main_hands_the_whole_message_over(self):
        said = []
        self.assertEqual(retro.main(["/nowhere/x.d64"], run=lambda *a: None, tell=said.append), 1)
        self.assertIsInstance(said[0], retro.Missing)
        self.assertIn("finns inte längre", str(said[0]))

