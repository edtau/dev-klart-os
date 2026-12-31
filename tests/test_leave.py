import json
import os
from pathlib import Path
import runpy
import signal
import socket
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import leave  # noqa: E402

KLART = ROOT / "live/config/includes.chroot/usr/local/bin/klart"
SESSION = ROOT / "live/config/includes.chroot/usr/local/bin/klart-session"


class Windows(unittest.TestCase):
    def setUp(self):
        self.open, self.asked, self.said, self.later = ["brev", "kalkyl"], [], [], []
        self.leave = leave.Leave(lambda: list(self.open), self.asked.append, lambda: self.said.append("slut"),
                                 lambda w: self.said.append(w), lambda ms, call: self.later.append(call))

    def tick(self):
        self.later.pop(0)()

    def test_the_session_ends_when_every_window_has_closed(self):
        self.leave.start()
        self.assertEqual(self.asked, ["brev", "kalkyl"])
        self.assertEqual(self.said, [])  # Never before the windows are gone.
        self.open.remove("brev")
        self.tick()
        self.assertEqual(self.said, [])
        self.open.clear()
        self.tick()
        self.assertEqual((self.said, self.later), (["slut"], []))

    def test_a_window_that_asks_about_saving_stops_it_and_comes_forward(self):
        self.leave.start()
        self.open.remove("kalkyl")
        while self.later:
            self.tick()
        self.assertEqual(self.said, ["brev"])
        self.assertEqual(self.leave.waited, leave.PATIENCE)

    def test_nothing_open_ends_at_once(self):
        self.open.clear()
        self.leave.start()
        self.assertEqual((self.said, self.later), (["slut"], []))


class End(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.env = {"XDG_RUNTIME_DIR": folder.name, "WAYLAND_DISPLAY": "wayland-9"}
        self.mark = Path(folder.name) / leave.ENDED
        self.line = socket.socket(socket.AF_UNIX)
        self.addCleanup(self.line.close)
        self.line.bind(folder.name + "/wayland-9")
        self.line.listen(1)
        self.killed = []

    def end(self, name):
        return leave.end(self.env, lambda *a: self.killed.append(a), lambda _pid: name)

    def test_the_process_behind_the_sessions_own_display(self):
        self.assertEqual(leave.compositor(self.env), os.getpid())

    def test_the_compositor_is_asked_to_end_and_it_is_written_down(self):
        self.assertEqual(self.end("wayfire"), 0)
        self.assertEqual(self.killed, [(os.getpid(), signal.SIGTERM)])
        self.assertTrue(self.mark.exists())

    def test_never_another_desktop_and_never_without_a_display(self):
        self.assertEqual(self.end("gnome-shell"), 1)
        self.assertEqual(leave.end({}, lambda *a: self.killed.append(a)), 1)
        self.assertEqual((self.killed, self.mark.exists()), ([], False))


class Launcher(unittest.TestCase):
    def setUp(self):
        self.klart = runpy.run_path(str(KLART))
        self.scope = self.klart["logout"].__globals__
        self.shown, self.ran = [], []

    def answers(self, *labels):
        labels = list(labels)

        def choose(entries, title, **_kw):
            self.shown.append(list(entries))
            return labels.pop(0)
        self.scope["choose"] = choose

    def test_strom_has_it_in_every_session(self):
        self.assertEqual(list(self.klart["POWER"]), ["Vänteläge", "Logga ut", "Starta om", "Stäng av"])
        english = json.loads((ROOT / "desktop/en.json").read_text(encoding="utf-8"))
        self.assertTrue(all(name in english for name in self.klart["POWER"]))

    def test_it_asks_once_with_avbryt_first(self):
        self.answers("Avbryt")
        self.assertEqual(self.klart["logout"](lambda c: self.ran.append(c) or 0), 0)
        self.assertEqual((self.shown, self.ran), ([["Avbryt", "Logga ut"]], []))
        self.answers("Logga ut")
        self.klart["logout"](lambda c: self.ran.append(c) or 0)
        self.assertIn("leave", self.ran[0])  # The running desktop closes the windows.

    def test_from_strom_the_question_is_not_asked_twice(self):
        self.answers("Logga ut")
        self.scope["subprocess"] = type("S", (), {"call": staticmethod(lambda c: self.ran.append(c) or 0),
                                                  "TimeoutExpired": TimeoutError})
        self.assertEqual(self.klart["main"]("power"), 0)
        self.assertEqual((len(self.shown), self.ran), (1, [("klart", "logout")]))
        self.answers("Stäng av", "Avbryt")
        self.klart["main"]("power")
        self.assertEqual(self.ran, [("klart", "logout")])  # The others still ask.


class InThePanel(unittest.TestCase):
    """The running desktop shows Ström in Sök's panel (searchwindow.py, tests/sok_probe.py)."""

    def test_the_desktop_is_asked_first_and_fuzzel_only_in_reserve(self):
        from unittest.mock import patch
        klart = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
        asked = []
        with patch.dict(klart["at_once"].__globals__, ask_desktop=lambda *args: asked.append(args) or True), \
                patch.dict("os.environ"):
            import os
            os.environ.pop("KLART_RESERV", None)
            for args in (("power",), ("power", "Stäng av"), ("logout",), ("menu",)):
                self.assertTrue(klart["at_once"](*args))
            self.assertEqual(asked, [("power",), ("power", "Stäng av"), ("logout",), ("meny",)])
            os.environ["KLART_RESERV"] = "1"  # The panel could not open: no asking it once more.
            self.assertFalse(klart["at_once"]("power"))
            self.assertEqual(len(asked), 4)

    def test_every_choice_asks_and_does_what_it_says(self):
        import power
        done = []
        options = power.options(done.append)
        self.assertEqual([title for title, _act, _ask in options], ["Vänteläge", "Logga ut", "Starta om", "Stäng av"])
        self.assertEqual([title for title, _act, ask in options if not ask], ["Vänteläge"])  # Nothing is lost by it.
        for _title, act, _ask in options:
            act()
        self.assertEqual(done, [("systemctl", "suspend"), ("klart", "logout"), ("systemctl", "reboot"), ("systemctl", "poweroff")])


class SessionScript(unittest.TestCase):
    """A session shorter than 20 seconds means Wayfire could not draw, unless someone logged out."""

    def run_session(self, wayfire):
        with tempfile.TemporaryDirectory() as folder:
            place = Path(folder)
            (place / "run").mkdir()
            for name, body in (("wayfire", wayfire), ("labwc", 'echo labwc >> "$HOME/started"')):
                (place / name).write_text("#!/bin/sh\necho " + name + ' >> "$HOME/started"\n' + body + "\n")
                (place / name).chmod(0o755)
            env = {"PATH": f"{folder}:/usr/bin:/bin", "HOME": folder, "XDG_RUNTIME_DIR": folder + "/run"}
            code = subprocess.run(["sh", str(SESSION)], env=env, capture_output=True, timeout=30).returncode
            return code, (place / "started").read_text().split()

    def test_logging_out_early_does_not_start_labwc(self):
        self.assertEqual(self.run_session('touch "$XDG_RUNTIME_DIR/klart-utloggad"; kill -TERM $$'),
                         (0, ["wayfire"]))

    def test_a_wayfire_that_cannot_draw_still_falls_back(self):
        self.assertEqual(self.run_session("exit 1")[1][:2], ["wayfire", "labwc"])


if __name__ == "__main__":
    unittest.main()
