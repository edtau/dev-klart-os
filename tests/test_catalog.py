"""The program store: programs in categories instead of one long list, and safe installs."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import catalog  # noqa: E402


class Categories(unittest.TestCase):
    def test_programs_land_where_a_person_looks_for_them(self):
        cases = {
            ("Office;WordProcessor;", "libreoffice-writer.desktop"): "office",
            ("Network;WebBrowser;", "firefox.desktop"): "internet",
            ("Game;Emulator;", "klart-spel.desktop"): "games",
            ("Game;ArcadeGame;Graphics;", "x.desktop"): "games",
            ("Development;IDE;TextEditor;Utility;", "y.desktop"): "code",
            ("Graphics;2DGraphics;RasterGraphics;", "mypaint.desktop"): "create",
            ("AudioVideo;Player;", "mpv.desktop"): "media",
            ("GTK;Settings;HardwareSettings;", "pavucontrol.desktop"): "system",
            ("", "odd.desktop"): "other",
            (None, "odd"): "other",
        }
        for (categories, app_id), want in cases.items():
            self.assertEqual(catalog.category_of(categories, app_id), want, (categories, app_id))

    def test_known_programs_are_placed_by_hand(self):
        self.assertEqual(catalog.category_of("AudioVideo;Video;", "pitivi.desktop"), "create")
        self.assertEqual(catalog.category_of("Utility;TextEditor;Development;IDE;", "codium.desktop"), "code")
        self.assertEqual(catalog.category_of("System;TerminalEmulator;", "foot.desktop"), "code")

    def test_every_category_has_two_languages(self):
        self.assertEqual(len(catalog.KEYS), len(set(catalog.KEYS)))
        for key in catalog.KEYS:
            self.assertTrue(catalog.title(key, "sv") and catalog.title(key, "en"))
        self.assertEqual(catalog.title("games", "en"), "Games")
        self.assertEqual(catalog.title("games"), "Spel")


class Once(unittest.TestCase):
    def test_installera_starts_only_once(self):
        """Eddie, 29 Dec: Installera could be pressed several times. A click on the row started apt
        again while the button was grey, and the terminal way never stopped anything."""
        page = (Path(__file__).resolve().parents[1] / "desktop/programspage.py").read_text()
        self.assertIn("BUSY = {}", page)
        self.assertIn("if offer_key(entry) in BUSY:", page, "a click or Enter on the row")
        self.assertIn("if entry.key in BUSY:", page)
        self.assertIn("for key in BUSY:\n            self.show_busy(key)", page, "a list built anew")
        self.assertIn('BUSY[key] = {"action": action, "fraction": None, "note": T("Installeras i terminalen …")}', page)
        probe = (Path(__file__).resolve().parents[1] / "tests/gui_probe.py").read_text()
        self.assertIn("assert started.call_count == 1, started.call_count", probe)


class Store(unittest.TestCase):
    def test_alla_program_is_what_is_on_the_computer_in_category_order(self):
        """Every program at once, with what it is in a word or two, and nothing that has to be
        installed first."""
        apps = [("firefox-esr.desktop", "Firefox ESR", "", "Network;WebBrowser;", "firefox-esr"),
                ("libreoffice-writer.desktop", "LibreOffice Writer", "", "Office;", "libreoffice"),
                ("eget.desktop", "Eget", "Ett eget program.", "Office;", "eget"),
                *((own, own, "", "", "klart") for own in catalog.OWN)]
        groups = catalog.groups(catalog.entries(apps, lambda c: False))
        self.assertEqual([(key, [e.name for e in entries]) for key, entries in groups],
                         [("office", ["Anteckningar", "Eget", "Writer"]), ("internet", ["Firefox"]), ("create", ["AI"])])
        kinds = {e.name: e.kind for _key, entries in groups for e in entries}
        self.assertEqual(kinds["Firefox"], "webbläsare")
        self.assertEqual(kinds["Eget"], "Ett eget program.")  # Not one KLART knows: its own words.
        english = catalog.groups(catalog.entries(apps, lambda c: False, "en"))
        self.assertEqual(english[1][1][0].kind, "web browser")

    def test_klarts_own_programs_open_in_the_desktop(self):
        ui = (ROOT / "desktop/ui.py").read_text()
        for app, page in catalog.OWN.items():
            self.assertIn(app, catalog.NAMES)
            self.assertIn(f'"{page}"', ui)

    def test_offers_are_debian_packages_in_known_categories(self):
        keys = [offer.key for offer in catalog.STORE]
        self.assertEqual(len(keys), len(set(keys)))
        for offer in catalog.STORE:
            self.assertIn(offer.category, catalog.KEYS)
            self.assertTrue(offer.sv.endswith(".") and offer.en.endswith("."), offer)
            for package in offer.packages:
                self.assertRegex(package, r"^[a-z0-9][a-z0-9.+-]+$")
        # KLART LUFT: one program per task, no calculator, nothing the ISO already has.
        names = {p for offer in catalog.STORE for p in offer.packages}
        self.assertFalse(names & {"galculator", "geany", "codium", "firefox-esr", "libreoffice-writer", "mypaint"})

    def test_apt_never_removes_and_still_asks(self):
        command = catalog.install_command(catalog.BY_KEY["gimp"])
        self.assertEqual(command[:4], ["sudo", "apt-get", "--no-remove", "install"])
        self.assertNotIn("-y", command)
        self.assertNotIn("--yes", command)

    def test_the_terminal_script_takes_names_as_arguments_only(self):
        offer = catalog.BY_KEY["thunderbird"]
        with patch("termopts.terminal", return_value="foot"):  # Not what this computer has.
            argv = catalog.terminal_command(offer, "en")
        self.assertEqual(argv[:4], ["foot", "--title", "Thunderbird", "bash"])
        self.assertNotIn("thunderbird", catalog.SCRIPT)
        self.assertIn("Done. Press Enter to close.", argv)
        with tempfile.TemporaryDirectory() as tmp:
            # A fake sudo records what it would run; "read" gets its Enter from stdin.
            log = Path(tmp) / "log"
            fake = Path(tmp) / "sudo"
            fake.write_text(f'#!/bin/sh\necho "$@" >> {log}\n')
            fake.chmod(0o755)
            env = {**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}"}
            out = subprocess.run(argv[3:], input="\n", capture_output=True, text=True, env=env, timeout=10)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn("Done. Press Enter to close.", out.stdout)
            self.assertEqual(log.read_text().splitlines(),
                             ["apt-get update", "apt-get --no-remove install thunderbird thunderbird-l10n-sv-se"])
            fake.write_text("#!/bin/sh\nexit 1\n")
            out = subprocess.run(argv[3:], input="\n", capture_output=True, text=True, env=env, timeout=10)
            self.assertIn("That did not work.", out.stdout)


class Rows(unittest.TestCase):
    APPS = [
        ("org.gnome.Calc.desktop", "Calc", "Räkna", "Office;Spreadsheet;", "/usr/bin/localc"),
        ("klart-spel.desktop", "Spel", "Spelbibliotek", "Game;Emulator;", "emu"),
        ("gimp.desktop", "GIMP", "Bilder", "Graphics;", "/usr/bin/gimp"),
        ("codium.desktop", "VSCodium", "Kod", "Development;IDE;", "/usr/share/codium/codium"),
    ]

    def test_installed_first_then_the_store_in_each_category_and_no_duplicates(self):
        rows = catalog.entries(self.APPS, lambda command: False)
        names = [r.name for r in rows]
        self.assertEqual(names.count("GIMP"), 1)  # Already installed, so not offered.
        self.assertEqual(rows[0].category, "office")
        create = [r for r in rows if r.category == "create"]
        self.assertTrue(create[0].installed and not create[-1].installed)
        order = [catalog.KEYS.index(r.category) for r in rows]
        self.assertEqual(order, sorted(order))

    def test_terminal_helpers_are_not_listed(self):
        apps = [("org.codeberg.dnkl.foot.desktop", "Foot", "", "System;TerminalEmulator;", "foot"),
                ("org.codeberg.dnkl.footclient.desktop", "Foot Client", "", "System;TerminalEmulator;", "footclient"),
                ("org.codeberg.dnkl.foot-server.desktop", "Foot Server", "", "System;TerminalEmulator;", "foot")]
        without = lambda c: c != "klart-terminal"
        self.assertEqual([r.name for r in catalog.entries(apps, without) if r.installed], ["Foot"])
        # With KLART Terminal there, one Terminal is enough: foot is a reserve, out of sight.
        mine = [("se.klart.Terminal.desktop", "Terminal", "", "System;TerminalEmulator;", "klart-terminal")]
        rows = [r for r in catalog.entries(apps + mine, lambda c: True) if r.installed]
        self.assertEqual([(r.name, r.category, r.text) for r in rows], [("Terminal", "code", "Kommandon i en terminal.")])

    def test_iso_programs_without_swedish_text_get_it(self):
        apps = [("org.mypaint.MyPaint.desktop", "MyPaint", "Painting program for digital artists", "Graphics;", "mypaint"),
                ("org.pitivi.Pitivi.desktop", "Pitivi", "Create and edit your own movies", "AudioVideo;", "/usr/bin/pitivi")]
        sv = {r.name: r.text for r in catalog.entries(apps, lambda c: True) if r.installed}
        self.assertEqual(sv, {"MyPaint": "Måla digitalt med penslar.", "Pitivi": "Klipp och redigera film."})
        en = {r.name: r.text for r in catalog.entries(apps, lambda c: True, "en") if r.installed}
        self.assertEqual(en["Pitivi"], "Cut and edit films.")  # KLART's own English, not the entry's.
        self.assertIn("klipp", [r for r in catalog.entries(apps, lambda c: True) if r.name == "Pitivi"][0].search)

    def test_every_program_on_the_iso_has_klarts_name_in_both_languages(self):
        # tests/iso-program.tsv is the ISO inventory's program.tsv; the inventory checks the same
        # against every new ISO, so a new program with an English name stops there.
        import csv
        rows = list(csv.DictReader((ROOT / "tests/iso-program.tsv").open(encoding="utf-8"), delimiter="\t"))
        shown = [r["Startfil"] for r in rows if "NoDisplay=true" not in r["Villkor"]]
        self.assertGreater(len(shown), 35)
        self.assertEqual([app for app in shown if app not in catalog.NAMES and not catalog.hidden(app, lambda c: True)], [])
        for app, (sv, kind, text, en, en_kind, en_text) in catalog.NAMES.items():
            self.assertTrue(all((sv, kind, text, en, en_kind, en_text)), app)
            self.assertTrue(text.endswith(".") and en_text.endswith("."), app)
            self.assertTrue(text[0].isupper() and en_text[0].isupper(), app)

    def test_klarts_names_in_program_and_the_search(self):
        apps = [("firefox-esr.desktop", "Firefox ESR Web Browser", "Browse the World Wide Web", "Network;WebBrowser;",
                 "/usr/lib/firefox-esr/firefox-esr"),
                ("org.pulseaudio.pavucontrol.desktop", "Volymkontroll", "Justera volymen", "AudioVideo;Audio;", "pavucontrol")]
        sv = {r.name: r.text for r in catalog.entries(apps, lambda c: True) if r.installed}
        self.assertEqual(sv, {"Firefox": "Webben, med KLART:s utseende.",
                              "Ljud": "Volym, högtalare och mikrofon för varje program."})
        en = {r.name: r.text for r in catalog.entries(apps, lambda c: True, "en") if r.installed}
        self.assertEqual(en["Sound"], "Volume, speakers and microphone for each program.")
        sound = next(r for r in catalog.entries(apps, lambda c: True) if r.name == "Ljud")
        self.assertIn("volymkontroll", sound.search)  # The program's own name still finds it.
        self.assertIn("pavucontrol", sound.search)
        self.assertEqual(catalog.search_title("firefox-esr.desktop", "Firefox ESR"), "Firefox  ·  webbläsare")
        self.assertEqual(catalog.search_title("firefox-esr.desktop", "Firefox ESR", "en"), "Firefox  ·  web browser")
        self.assertEqual(catalog.search_title("okänd.desktop", "Okänd"), "Okänd")
        # Ljud  ·  systemverktyg is KLART's own search line for pavucontrol: the same words, so once.
        klart = (ROOT / "live/config/includes.chroot/usr/local/bin/klart").read_text()
        self.assertIn('"Ljud" + SEP + "systemverktyg": ("pavucontrol",)', (ROOT / "desktop/entries.py").read_text())
        self.assertEqual(catalog.search_title("org.pulseaudio.pavucontrol.desktop", "Volymkontroll"), "Ljud  ·  systemverktyg")
        self.assertIn("continue  # KLART's own line is this program", klart)

    def test_an_offer_found_on_the_computer_is_not_offered(self):
        rows = catalog.entries([], lambda command: command == "git")
        self.assertNotIn("Git", [r.name for r in rows])

    def test_search_in_both_languages_and_counts(self):
        rows = catalog.entries(self.APPS, lambda command: False, "en")
        self.assertTrue(any(r.text == "Kart racing, alone or together." for r in rows))
        games = [r.name for r in rows if catalog.matches(r, "games")]
        self.assertEqual(set(games), {"Games", "SuperTuxKart", "Godot", "Unity"})  # The last two make games.
        installed, present, offers = catalog.counts(rows)
        self.assertEqual(installed["games"], 1)  # Spel; SuperTuxKart is in the store.
        self.assertEqual(installed["office"], 1)
        self.assertIn("internet", present)  # Only Thunderbird, from the store: still a place to go.
        self.assertEqual(installed["internet"], 0)
        self.assertEqual(offers, sum(not r.installed for r in rows))
        installed, present, offers = catalog.counts(rows, "zzz")
        self.assertEqual((sum(installed.values()), present, offers), (0, set(), 0))
        self.assertEqual([r.name for r in rows if catalog.matches(r, "", store=True, category="games")], ["SuperTuxKart"])


class SystemTools(unittest.TestCase):
    def test_raw_system_tools_are_last_in_system_and_marked(self):
        """pavucontrol, wdisplays, Skrivare and the others keep Debian's own look and words: Program
        lists them last in System, says they are system tools, and Sök says so too. qt5ct, which only
        undoes KLART's look, is not listed at all."""
        apps = [("org.pulseaudio.pavucontrol.desktop", "Volume Control", "", "AudioVideo;Audio;Mixer;", "/usr/bin/pavucontrol"),
                ("network.cycles.wdisplays.desktop", "wdisplays", "", "Settings;HardwareSettings;", "/usr/bin/wdisplays"),
                ("blueman-manager.desktop", "Bluetooth Manager", "", "Settings;HardwareSettings;", "/usr/bin/blueman-manager"),
                ("xarchiver.desktop", "Xarchiver", "", "Utility;Archiving;", "/usr/bin/xarchiver"),
                ("qt5ct.desktop", "Qt5 Settings", "", "Settings;DesktopSettings;Qt;", "/usr/bin/qt5ct"),
                ("firefox-esr.desktop", "Firefox", "", "Network;WebBrowser;", "/usr/bin/firefox-esr")]
        rows = [r for r in catalog.entries(apps, lambda c: False) if r.installed]
        names = [r.name for r in rows]
        self.assertNotIn("Qt-färger", names)
        system = [r for r in rows if r.category == "system"]
        self.assertEqual([r.name for r in system], ["Xarchiver", "Bluetooth", "Ljud", "Skärmar"])
        self.assertEqual([r.tool for r in system], [False, True, True, True])
        self.assertIn("systemverktyg", system[1].search)
        self.assertEqual(catalog.search_title("network.cycles.wdisplays.desktop", "x"), "Skärmar  ·  systemverktyg")
        self.assertEqual(catalog.search_title("network.cycles.wdisplays.desktop", "x", "en"), "Displays  ·  system tool")
        self.assertTrue(catalog.system_tool(("klart-terminal", "--hold", "klart-hardware")))
        self.assertTrue(catalog.system_tool("/usr/bin/pavucontrol"))
        self.assertFalse(catalog.system_tool(("klart", "settings")))
        settings = (ROOT / "desktop/settingspage.py").read_text()
        self.assertIn("if catalog.system_tool((command, *args)):", settings)
        self.assertIn('label(T("Systemverktyg"), "small", raw=True)', (ROOT / "desktop/programspage.py").read_text())


class SearchHidesWhatProgramHides(unittest.TestCase):
    def test_qt_colours_are_not_in_search_and_system_tools_say_so(self):
        """Sök lists the same programs as Program: what catalog.HIDDEN hides (qt5ct and qt6ct, which
        only undo KLART's look) is not offered, and Debian's raw tools are system tools there too."""
        import runpy
        import types

        class App:
            def __init__(self, app_id, name):
                self.app_id, self.name = app_id, name

            def get_id(self):
                return self.app_id

            def get_display_name(self):
                return self.name

            def should_show(self):
                return True
        gio = types.SimpleNamespace(AppInfo=types.SimpleNamespace(get_all=lambda: [
            App("qt5ct.desktop", "Qt5 Settings"), App("qt6ct.desktop", "Qt6 Settings"),
            App("firefox-esr.desktop", "Firefox ESR")]))
        repository = types.ModuleType("gi.repository")
        repository.Gio = gio
        launcher = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
        search = launcher["search_entries"]
        search.__globals__["preferences"] = lambda: {"language": "sv", "index_files": False}
        search.__globals__["file_choices"] = lambda home, prefs: {}
        with patch.dict(sys.modules, {"gi.repository": repository}):
            _entries, apps = search()
        names = " ".join(apps)
        self.assertNotIn("Qt", names)
        self.assertIn("Firefox", names)
        sep = launcher["SEP"]
        for name in ("Hårdvara", "Processer och minne"):
            self.assertIn(name + sep + "systemverktyg", launcher["SETTINGS"])
            self.assertNotIn(name + sep + "inställning", launcher["SETTINGS"])
        self.assertTrue(catalog.system_tool(launcher["SETTINGS"]["Hårdvara" + sep + "systemverktyg"]))
        self.assertTrue(catalog.system_tool(launcher["SETTINGS"]["Processer och minne" + sep + "systemverktyg"]))


class EnglishNames(unittest.TestCase):
    def test_a_swedish_word_as_a_name_has_its_english(self):
        """Diskar is a word, not a product name: in English the store says Disks, and either finds it."""
        rows = {r.key: r for r in catalog.entries([], lambda c: False, "en") if not r.installed}
        self.assertEqual(rows["disks"].name, "Disks")
        self.assertIn("diskar", rows["disks"].search)
        sv = {r.key: r for r in catalog.entries([], lambda c: False, "sv") if not r.installed}
        self.assertEqual(sv["disks"].name, "Diskar")
class DownloadSize(unittest.TestCase):
    def test_how_much_an_install_fetches(self):
        """The game message says how much VICE fetches: apt-get --print-uris, no password, nothing
        changed, the sizes of the files it would fetch added up."""
        out = ("'http://deb.debian.org/debian/pool/main/v/vice/vice_3.9.deb' vice_3.9_amd64.deb 9600000 SHA256:ab\n"
               "'http://deb.debian.org/debian/pool/main/libx/libxa.deb' libxa_1_amd64.deb 2400000 SHA256:cd\n")
        calls = []

        def run(command, **kw):
            calls.append((command, kw.get("env")))
            return subprocess.CompletedProcess(command, 0, out, "")
        self.assertEqual(catalog.download_mb(("vice",), run), 12)
        self.assertEqual(calls[0][0], ["apt-get", "--print-uris", "-qq", "install", "vice"])
        self.assertEqual(calls[0][1]["LC_ALL"], "C")
        self.assertEqual(catalog.download_mb(("vice",), lambda c, **k: subprocess.CompletedProcess(c, 0, "", "")), 0)
        self.assertIsNone(catalog.download_mb(("vice",), lambda c, **k: subprocess.CompletedProcess(c, 100, "", "E")))

        def missing(command, **_kw):
            raise FileNotFoundError(command[0])
        self.assertIsNone(catalog.download_mb(("vice",), missing))
        note = (ROOT / "desktop/gamemessage.py").read_text()
        self.assertIn('T("Inte nu") if can_install else T("Stäng")', note)
        self.assertIn("catalog.download_mb(offer.packages)", note)
        self.assertIn('self.lead = add(page, wrapped(first_sentence(err.text)))', note)


if __name__ == "__main__":
    unittest.main()


class Helper(unittest.TestCase):
    """klart-program: installs and removes store programs as root, and nothing else."""

    def setUp(self):
        import runpy
        self.H = runpy.run_path(str(ROOT / "packaging/klart-program"))
        self.calls = []

    def fake_run(self, args, **kw):
        self.calls.append(args)

        class Done:
            returncode = 0
            stdout = self.plan
        return Done()

    def fake_apt(self, args):
        self.calls.append(["APT", *args])
        return 0, ""

    def main(self, *argv, plan=""):
        import io
        import contextlib
        self.plan = plan
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.H["main"](list(argv), catalog, self.fake_run, self.fake_apt)
        return code, out.getvalue().splitlines()

    def test_only_store_keys_and_two_actions(self):
        self.assertEqual(self.main("install", "bash")[0], 2)
        self.assertEqual(self.main("purge", "gimp")[0], 2)
        self.assertEqual(self.main("install")[0], 2)
        self.assertEqual(self.main("install", "gimp; rm -rf /")[0], 2)
        self.assertEqual(self.calls, [])

    def test_install_never_removes_and_reports_done(self):
        code, lines = self.main("install", "thunderbird")
        self.assertEqual(code, 0)
        self.assertEqual(self.calls[-1], ["APT", "install", "-y", "--no-remove", "thunderbird", "thunderbird-l10n-sv-se"])
        self.assertEqual(lines[-1], "klart")
        self.assertEqual(catalog.progress_line(lines[-1]), ("done",))

    def test_install_without_network_says_so(self):
        """The image has no package lists, so apt knows nothing until the update works."""
        def offline_run(args, **kw):
            self.calls.append(args)
            return type("Done", (), {"returncode": 100, "stdout": ""})()
        import io, contextlib
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.H["main"](["install", "thunderbird"], catalog, offline_run, lambda args: (100, "E: Unable to locate package"))
        self.assertEqual(code, 1)
        self.assertEqual(catalog.progress_line(out.getvalue().splitlines()[-1]), ("failed", self.H["OFFLINE"]))
        # With the network, apt's own last line is what the row shows.
        self.plan = ""
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.H["main"](["install", "thunderbird"], catalog, self.fake_run, lambda args: (100, "E: No space left"))
        self.assertEqual(catalog.progress_line(out.getvalue().splitlines()[-1]), ("failed", "E: No space left"))

    def test_helper_lines_follow_the_desktop_language(self):
        import lang
        self.assertIn(self.H["OFFLINE"], catalog.HELPER_TEXTS)
        lang.use("en")
        try:
            self.assertEqual(catalog.helper_text("Hämtar … 12 av 80 MB"), "Downloading … 12 of 80 MB")
            self.assertEqual(catalog.helper_text(self.H["OFFLINE"]),
                             "Could not fetch the package lists. Is the computer connected to the internet?")
            self.assertEqual(catalog.helper_text("Installing gimp"), "Installing gimp")
        finally:
            lang.use("sv")
        self.assertEqual(catalog.helper_text("Packar upp …"), "Packar upp …")
        helper = (ROOT / "packaging/klart-program").read_text()
        import re
        for text in re.findall(r'say\((?:"fel"|\d+), "([^"{]+)"\)', helper):
            if not text.startswith("Användning"):
                self.assertIn(text, catalog.HELPER_TEXTS)

    def test_remove_stops_when_apt_would_take_more(self):
        code, lines = self.main("remove", "gimp", plan="Remv gimp [2.10]\nRemv libgimp2.0 [2.10]\n")
        self.assertEqual(code, 1)
        self.assertNotIn(["APT", "remove", "-y", "gimp"], self.calls)
        self.assertEqual(catalog.progress_line(lines[-1])[0], "failed")
        code, lines = self.main("remove", "gimp", plan="Remv gimp [2.10]\n")
        self.assertEqual(code, 0)
        self.assertEqual(self.calls[-1], ["APT", "remove", "-y", "gimp"])
        self.assertEqual(self.main("remove", "gimp", plan="")[0], 1)  # Nothing to remove is not success.

    def test_apt_status_becomes_progress(self):
        self.assertEqual(self.H["progress"]("dlstatus:gimp:50.0:Hämtar gimp\n"), (20, "Hämtar gimp"))
        self.assertEqual(self.H["progress"]("pmstatus:gimp:50:Installing gimp"), (70, "Installing gimp"))
        self.assertIsNone(self.H["progress"]("media-change:x"))
        self.assertIsNone(self.H["progress"]("pmstatus:gimp:x:y"))
        self.assertEqual(catalog.progress_line("70\tInstalling gimp"), ("progress", 70, "Installing gimp"))
        self.assertEqual(catalog.progress_line("fel\tNo space"), ("failed", "No space"))
        self.assertIsNone(catalog.progress_line("junk"))

    def test_policy_asks_for_the_password_and_names_the_helper(self):
        policy = (ROOT / "packaging/se.klart.program.policy").read_text()
        self.assertIn("<allow_active>auth_admin_keep</allow_active>", policy)
        self.assertIn("<allow_any>no</allow_any>", policy)
        self.assertIn('key="org.freedesktop.policykit.exec.path">/usr/sbin/klart-program<', policy)
        self.assertEqual(catalog.helper_command("remove", "gimp"), ["pkexec", "/usr/sbin/klart-program", "remove", "gimp"])
        with self.assertRaises(ValueError):
            catalog.helper_command("install", "../etc")

    def test_godot_comes_pinned_from_its_own_project(self):
        offer = catalog.BY_KEY["godot"]
        self.assertEqual(offer.packages, ())
        self.assertEqual(offer.category, "code")
        d = offer.download
        self.assertRegex(d.sha512, r"^[0-9a-f]{128}$")
        self.assertTrue(d.url.startswith("https://github.com/godotengine/godot/releases/download/"))
        self.assertTrue(d.url.endswith(f"/{d.version}-stable/{d.member}.zip"))
        self.assertEqual(catalog.install_command(offer), ["sudo", "/usr/sbin/klart-program", "install", "godot"])
        for name in ("godot.desktop", "godot.svg", "LOGO-LICENSE.txt"):
            self.assertTrue((ROOT / "packaging/godot" / name).is_file(), name)
        entry = (ROOT / "packaging/godot/godot.desktop").read_text()
        self.assertIn("Exec=godot %f", entry)
        self.assertIn("Icon=klart-godot", entry)

    def test_unity_comes_from_its_makers_archive_and_nothing_else_does(self):
        import io
        import contextlib
        import tempfile
        offer = catalog.BY_KEY["unity"]
        self.assertEqual(catalog.install_command(offer), ["sudo", "/usr/sbin/klart-program", "install", "unity"])
        key = ROOT / "packaging/unity" / offer.archive.key
        shown = subprocess.run(["gpg", "--show-keys", "--with-colons", str(key)], capture_output=True, text=True)
        if shown.returncode == 0:  # The key itself, as its owner has it, not only a file by that name.
            self.assertIn("A08CA7CD4D006A4128EC2850BE3E6EA534E8243F", shown.stdout)
        with tempfile.TemporaryDirectory() as root:
            def run(action, apt, plan=""):
                self.plan, out = plan, io.StringIO()
                with contextlib.redirect_stdout(out):
                    return self.H["main"]([action, "unity"], catalog, self.fake_run, apt, Path(root)), out.getvalue().splitlines()
            source, pin = Path(root, "etc/apt/sources.list.d/unityhub.sources"), Path(root, "etc/apt/preferences.d/klart-unity")

            def install(args):
                text = source.read_text()  # There before apt is asked.
                self.assertIn("URIs: https://hub.unity3d.com/linux/repos/deb\n", text)
                self.assertIn("Signed-By: /usr/share/klart/unity/unityhub.asc\n", text)
                self.assertEqual(args, ["install", "-y", "--no-remove", "unityhub"])
                return 0, ""
            self.assertEqual(run("install", install)[0], 0)
            rules = pin.read_text().split("\n\n")
            self.assertEqual(rules[0], 'Package: *\nPin: origin "hub.unity3d.com"\nPin-Priority: -1')
            self.assertEqual(rules[1], 'Package: unityhub\nPin: origin "hub.unity3d.com"\nPin-Priority: 500\n')
            code, lines = run("remove", lambda args: (0, ""), "Remv unityhub [4.0.4]\n")
            self.assertEqual((code, source.exists(), pin.exists()), (0, False, False), lines)
            # An installation that did not work leaves no source behind: apt would ask it for ever.
            self.assertEqual(run("install", lambda args: (100, "E: No space left"))[0], 1)
            self.assertFalse(source.exists() or pin.exists())

    def test_spark_has_webgpu_in_a_profile_of_its_own(self):
        offer = catalog.BY_KEY["spark"]
        self.assertTrue(offer.kit and not offer.local)
        script = (ROOT / "packaging/spark/klart-unity-spark").read_text()
        self.assertIn('--user-data-dir="${XDG_DATA_HOME:-$HOME/.local/share}/klart/unity-spark"', script)
        self.assertIn("--enable-unsafe-webgpu --app=https://spark.unity.com/", script)
        self.assertNotIn("--no-sandbox", script)
        self.assertNotIn("--ignore-gpu-blocklist ", script)
        entry = (ROOT / "packaging/spark/spark.desktop").read_text()
        self.assertIn("Exec=klart-unity-spark\nIcon=klart-spark\n", entry)
        # Chromium is Flutter's and its own too: taking Spark away leaves it to them.
        self.assertEqual(self.H["own_packages"](offer, catalog), ())

    def download_offer(self, data):
        import hashlib
        import types
        d = catalog.Download("9.9", "https://example.org/prog.zip", hashlib.sha512(data).hexdigest(), "prog.x86_64", len(data))
        offer = catalog.Offer("prog", "Prog", "code", "Prov.", "Test.", "prog", (), d)
        return offer, types.SimpleNamespace(BY_KEY={"prog": offer})

    def run_download(self, root, share, fake, *argv, zipped=None):
        import io
        import contextlib
        out = io.StringIO()

        def get(url, dest, size):
            self.calls.append(["GET", url])
            Path(dest).write_bytes(zipped)
        with contextlib.redirect_stdout(out):
            code = self.H["main"](list(argv), fake, self.fake_run, self.fake_apt, Path(root), Path(share), get)
        return code, out.getvalue().splitlines()

    def test_download_is_checked_then_placed_and_removed_again(self):
        import io
        import tempfile
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("prog.x86_64", b"#!/bin/sh\necho prog\n")
            zf.writestr("../../etc/evil", b"no")
        zipped = buf.getvalue()
        offer, fake = self.download_offer(zipped)
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as share:
            (Path(share) / "prog").mkdir()
            (Path(share) / "prog/prog.desktop").write_text("[Desktop Entry]\nExec=prog\n")
            (Path(share) / "prog/prog.svg").write_text("<svg/>")
            code, lines = self.run_download(root, share, fake, "install", "prog", zipped=zipped)
            self.assertEqual(code, 0, lines)
            self.assertEqual(lines[-1], "klart")
            self.assertNotIn("APT", [c[0] for c in self.calls])
            program = Path(root) / "opt/klart/prog/prog"
            self.assertEqual(program.read_bytes(), b"#!/bin/sh\necho prog\n")
            self.assertTrue(os.access(program, os.X_OK))
            link = Path(root) / "usr/local/bin/prog"
            self.assertEqual(os.readlink(link), "/opt/klart/prog/prog")
            self.assertTrue((Path(root) / "usr/local/share/applications/klart-prog.desktop").is_file())
            self.assertTrue((Path(root) / "usr/local/share/icons/hicolor/scalable/apps/klart-prog.svg").is_file())
            self.assertFalse((Path(root) / "etc/evil").exists())
            self.assertEqual(list((Path(root) / "var/cache/klart-program").iterdir()), [])
            code, lines = self.run_download(root, share, fake, "remove", "prog")
            self.assertEqual(code, 0)
            left = sorted(str(f.relative_to(root)) for f in Path(root).rglob("*") if not f.is_dir())
            self.assertEqual(left, [])

    def test_a_download_that_does_not_match_installs_nothing(self):
        import tempfile
        offer, fake = self.download_offer(b"the real zip")
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as share:
            code, lines = self.run_download(root, share, fake, "install", "prog", zipped=b"something else")
            self.assertEqual(code, 1)
            self.assertEqual(catalog.progress_line(lines[-1])[0], "failed")
            self.assertIn("kontrollsumman", lines[-1])
            self.assertEqual([f for f in Path(root).rglob("*") if f.is_file()], [])

    def test_removing_keeps_a_link_that_is_not_klarts(self):
        import tempfile
        offer, fake = self.download_offer(b"x")
        with tempfile.TemporaryDirectory() as root:
            link = Path(root) / "usr/local/bin/prog"
            link.parent.mkdir(parents=True)
            link.symlink_to("/home/someone/prog")
            self.assertEqual(self.run_download(root, root, fake, "remove", "prog")[0], 0)
            self.assertTrue(link.is_symlink())

    def test_store_programs_can_be_removed_others_not(self):
        apps = [("gimp.desktop", "GIMP", "", "Graphics;", "/usr/bin/gimp"),
                ("firefox-esr.desktop", "Firefox", "", "Network;", "/usr/bin/firefox-esr")]
        rows = {r.name: r for r in catalog.entries(apps, lambda c: False) if r.installed}
        self.assertEqual(rows["GIMP"].offer, "gimp")
        self.assertEqual(rows["Firefox"].offer, "")


class SecurityUpdates(unittest.TestCase):
    """Debian's security updates install by themselves on an installed KLART, never on the live USB."""

    def test_status_text(self):
        import tempfile
        from model import security_status
        with tempfile.TemporaryDirectory() as tmp:
            stamp, reboot = Path(tmp) / "stamp", Path(tmp) / "reboot"
            self.assertEqual(security_status(stamp, reboot, True)[0][0], "Sker på en installerad dator, inte i livesystemet")
            self.assertEqual(security_status(stamp, reboot, False), [("Automatiska", {}), ("inte körda än", {})])
            stamp.touch()
            now = stamp.stat().st_mtime
            self.assertEqual(security_status(stamp, reboot, False, now + 60)[1], ("i dag", {}))
            self.assertEqual(security_status(stamp, reboot, False, now + 86400 * 1.5)[1], ("i går", {}))
            self.assertEqual(security_status(stamp, reboot, False, now + 86400 * 5)[1], ("för {n} dagar sedan", {"n": 5}))
            reboot.touch()
            self.assertEqual(security_status(stamp, reboot, False, now)[-1], ("starta om för att slutföra", {}))

    def test_on_by_default_without_restarts_and_off_live(self):
        base = ROOT / "live/config/includes.chroot/etc"
        conf = (base / "apt/apt.conf.d/52klart-auto-upgrades").read_text()
        self.assertIn('APT::Periodic::Unattended-Upgrade "1";', conf)
        self.assertIn('Unattended-Upgrade::Automatic-Reboot "false";', conf)
        for unit in ("apt-daily", "apt-daily-upgrade"):
            drop = (base / f"systemd/system/{unit}.service.d/klart-live.conf").read_text()
            self.assertIn("ConditionPathExists=!/run/live/medium", drop)
        import runpy
        D = runpy.run_path(str(ROOT / "scripts/desktop-deb"))
        depends = {d.strip() for d in D["DEPENDS"].split(",")}
        self.assertTrue({"unattended-upgrades", "pkexec"} <= depends)
        self.assertIn("etc/apt/apt.conf.d/52klart-auto-upgrades", D["CONF"])
        self.assertIn("usr/sbin/klart-program", D["EXTRA"])
