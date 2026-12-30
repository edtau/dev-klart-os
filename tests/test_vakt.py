"""klart-vakt: the desktop's process started again after an error, never in a loop, never after the session."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
VAKT = ROOT / "live/config/includes.chroot/usr/local/bin/klart-vakt"
sys.path.insert(0, str(ROOT / "desktop"))
import restore  # noqa: E402

# A stand-in for klart: each start takes the next exit code and notes whether it was a restart.
FAKE = """#!/bin/sh
[ "$1" = desktop ] || exit 2
n=$(cat "$CODES.n" 2>/dev/null || echo 0)
echo "$KLART_ATERSTART" >> "$CODES.again"
echo $((n + 1)) > "$CODES.n"
code=$(sed -n "$((n + 1))p" "$CODES")
exit "${code:-0}"
"""


class Vakt(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        (self.tmp / "bin").mkdir()
        (self.tmp / "bin/klart").write_text(FAKE)
        (self.tmp / "bin/klart").chmod(0o755)
        self.runtime = self.tmp / "run"
        self.runtime.mkdir()
        self.display = socket.socket(socket.AF_UNIX)
        self.display.bind(str(self.runtime / "wayland-1"))
        self.addCleanup(self.display.close)

    def run_vakt(self, *codes, display=True):
        (self.tmp / "codes").write_text("".join(f"{c}\n" for c in codes))
        env = {"PATH": f"{self.tmp / 'bin'}:/usr/bin:/bin", "HOME": str(self.tmp), "XDG_STATE_HOME": str(self.tmp / "state"),
               "XDG_RUNTIME_DIR": str(self.runtime), "CODES": str(self.tmp / "codes"), "KLART_VAKT_PAUS": "0"}
        if display:
            env["WAYLAND_DISPLAY"] = "wayland-1"
        done = subprocess.run(["sh", str(VAKT)], env=env, timeout=20)
        starts = int((self.tmp / "codes.n").read_text())
        again = (self.tmp / "codes.again").read_text().splitlines()
        log = (self.tmp / "state/klart/session.log")
        return done.returncode, starts, again, log.read_text() if log.exists() else ""

    def test_started_again_after_a_crash(self):
        code, starts, again, log = self.run_vakt(139, 0)
        self.assertEqual((code, starts), (0, 2))
        self.assertEqual(again, ["", "1"], "the second start knows it is a restart")
        self.assertIn("Skrivbordet stannade (139); KLART startar om det.", log)
        self.assertEqual([c for _w, c in restore.restarts(self.tmp / "state")], [139])

    def test_never_in_a_loop(self):
        code, starts, _again, log = self.run_vakt(139, 139, 139, 139, 139, 139)
        self.assertEqual((code, starts), (139, 4))
        self.assertIn("Skrivbordet stannade 4 gånger på en minut (139); KLART slutar starta om det.", log)

    def test_not_after_the_session_or_on_purpose(self):
        self.assertEqual(self.run_vakt(139, 0, display=False)[:2], (139, 1))
        for asked in (143, 129, 0):
            (self.tmp / "codes.n").unlink()
            self.assertEqual(self.run_vakt(asked, 0)[:2], (asked, 1))

    def test_the_session_starts_it(self):
        autostart = (ROOT / "live/config/includes.chroot/etc/xdg/labwc/autostart").read_text()
        self.assertIn('klart-vakt >>"$log" 2>&1 &', autostart)
        self.assertNotIn("\nklart desktop", autostart)
        self.assertTrue(os.access(VAKT, os.X_OK))


class Restore(unittest.TestCase):
    def test_what_was_open_and_when_it_stopped(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(restore.open_kinds(tmp), [])
            restore.opened(tmp, "ai")
            restore.opened(tmp, "notes")
            self.assertEqual(restore.open_kinds(tmp), ["notes", "ai"])
            restore.closed(tmp, "ai")
            self.assertEqual(restore.open_kinds(tmp), ["notes"])
            (Path(tmp) / "klart/omstarter").write_text("2026-12-28 09:00:00 139\nskräp\n2026-12-29 12:30:05 1\n")
            now = datetime(2026, 12, 29, 13, 0)
            self.assertEqual(restore.restarts(tmp, now), [(datetime(2026, 12, 29, 12, 30, 5), 1)])
            self.assertEqual(len(restore.restarts(tmp, now, hours=48)), 2)
        self.assertEqual((restore.why(139), restore.why(1)), ("SIGSEGV", "1"))

    def test_the_desktop_opens_them_again_only_after_an_error(self):
        ui = (ROOT / "desktop/ui.py").read_text()
        self.assertIn('if os.environ.get("KLART_ATERSTART"):', ui)
        self.assertIn("restore.opened(xdg.state(), mode)", ui)
        self.assertIn("restore.closed(xdg.state(), mode)", ui)


class Isolation(unittest.TestCase):
    def test_apart_after_an_error_until_the_next_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            here, state, prefs = Path(tmp) / "klart", Path(tmp) / "state", Path(tmp) / "preferences.json"
            here.mkdir()
            (here / "ui.py").write_text("# build 1\n")
            self.assertFalse(restore.separate(state, prefs, here))
            restore.isolate(state, here)
            self.assertTrue(restore.isolated(state, here))
            self.assertTrue(restore.separate(state, prefs, here))
            os.utime(here / "ui.py", ns=(1, 1))  # An update writes a new ui.py.
            self.assertFalse(restore.separate(state, prefs, here))
            prefs.write_text('{"separate": true}')
            self.assertTrue(restore.separate(state, prefs, here), "Inställningar: always")
            prefs.write_text("skräp")
            self.assertFalse(restore.separate(state, prefs, here))
            self.assertFalse(restore.isolated(state, Path(tmp) / "saknas"))

    def test_every_way_in_asks_first(self):
        ui = (ROOT / "desktop/ui.py").read_text()
        self.assertIn("item.connect(\"activate\", lambda _a, value: self.asked(value.unpack()))", ui, "klart notes and klart ai")
        menu = ui[ui.index("def desktop_command("):ui.index("def asked(")]
        self.assertIn("self.asked(list(command[1:]))", menu, "the desktop's menu")
        self.assertIn("restore.separate(xdg.state(), xdg.preferences())", ui[ui.index("def asked("):ui.index("def open_view(")])
        self.assertIn("restore.isolate(xdg.state())", ui)
        self.assertIn('subprocess.Popen(["klart", kind], start_new_session=True)', ui)
        page = (ROOT / "desktop/settingspage.py").read_text()
        self.assertIn('self.toggle("Som egna program", "separate",', page)
        import model
        self.assertIs(model.DEFAULTS["separate"], False)


class Health(unittest.TestCase):
    def test_datorns_halsa_says_so_with_the_log(self):
        import health
        import lang
        one = health.findings({"restarts": [("12:30", 139)], "home_free_gb": 50, "home_total_gb": 100})
        found = [f for f in one if f.key == "desktop_restart"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].action, "desktop_log")
        self.assertIn("klockan 12.30", found[0].text)
        lang.use("en")
        try:
            many = health.findings({"restarts": [("12:30", 139), ("12:40", 139)], "home_free_gb": 50, "home_total_gb": 100})
            self.assertIn("2 times in the last day", next(f for f in many if f.key == "desktop_restart").text)
        finally:
            lang.use("sv")
        self.assertIn("desktop_log", health.ACTIONS)
        self.assertIn('"klart", "logg"', (ROOT / "desktop/healthsettings.py").read_text())


if __name__ == "__main__":
    unittest.main()
