"""The program store: programs in categories instead of one long list, and safe installs."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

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


class Store(unittest.TestCase):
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
        self.assertEqual([r.name for r in catalog.entries(apps, lambda c: True) if r.installed], ["Foot"])

    def test_an_offer_found_on_the_computer_is_not_offered(self):
        rows = catalog.entries([], lambda command: command == "git")
        self.assertNotIn("Git", [r.name for r in rows])

    def test_search_in_both_languages_and_counts(self):
        rows = catalog.entries(self.APPS, lambda command: False, "en")
        self.assertTrue(any(r.text == "Kart racing, alone or together." for r in rows))
        games = [r.name for r in rows if catalog.matches(r, "games")]
        self.assertEqual(set(games), {"Spel", "SuperTuxKart"})
        installed, present, offers = catalog.counts(rows)
        self.assertEqual(installed["games"], 1)  # Spel; SuperTuxKart is in the store.
        self.assertEqual(installed["office"], 1)
        self.assertIn("internet", present)  # Only Thunderbird, from the store: still a place to go.
        self.assertEqual(installed["internet"], 0)
        self.assertEqual(offers, sum(not r.installed for r in rows))
        installed, present, offers = catalog.counts(rows, "zzz")
        self.assertEqual((sum(installed.values()), present, offers), (0, set(), 0))
        self.assertEqual([r.name for r in rows if catalog.matches(r, "", store=True, category="games")], ["SuperTuxKart"])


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

    def test_store_programs_can_be_removed_others_not(self):
        apps = [("gimp.desktop", "GIMP", "", "Graphics;", "/usr/bin/gimp"),
                ("firefox-esr.desktop", "Firefox", "", "Network;", "/usr/bin/firefox-esr")]
        rows = {r.name: r for r in catalog.entries(apps, lambda c: False) if r.installed}
        self.assertEqual(rows["GIMP"].offer, "gimp")
        self.assertEqual(rows["Firefox"].offer, "")


class SecurityUpdates(unittest.TestCase):
    """Debian's security updates install by themselves on an installed KLART, never on the live USB."""

    def test_status_text(self):
        import os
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
