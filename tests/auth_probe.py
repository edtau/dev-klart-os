"""KLART's password window with the real polkit, its helper and PAM: a wrong password, the right one,
Avbryt, and a program that gives up. Run in the headless session (tests/gui.sh), where gui.yml has
started a system bus and polkit, and given the test person a password.

A container has no login session, so the agent answers for this process and what it starts, instead
of for the session. That is the only difference from auth.start."""
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../desktop"))
import ui  # noqa: E402
from gi.repository import GLib, Gtk  # noqa: E402
import auth  # noqa: E402
import authwindow  # noqa: E402

WORD = os.environ["KLART_PROV_ORD"]


def wait(ready, why, seconds=8):
    end = time.monotonic() + seconds
    while not ready():
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        assert time.monotonic() < end, why
        time.sleep(0.01)


def shot(name):
    end = time.monotonic() + 0.5
    wait(lambda: time.monotonic() > end, "time")
    if os.path.isdir("evidence"):
        subprocess.run(["grim", f"evidence/{name}.png"], check=True)


def main():
    app = ui.Session()
    app.register(None)
    windows, reserve = [], []

    def ask(request):
        windows.append(authwindow.Window(app, request, lambda: None))
    started = int(Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19])
    subject = ("unix-process", {"pid": GLib.Variant("u", os.getpid()), "start-time": GLib.Variant("t", started),
                                "uid": GLib.Variant("i", os.getuid())})
    agent = auth.Agent(ask, lambda request: windows[-1].leave(), lambda: reserve.append(1), subject)
    wait(lambda: agent.owner, "polkit on the bus")
    app.open_view(["apps"])
    shot("losenord-fore")

    def run(*command):
        before = len(windows)
        process = subprocess.Popen(["pkexec", *command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        wait(lambda: len(windows) > before or process.poll() is not None, "a question")
        assert process.poll() is None, process.stdout.read()
        return process, windows[-1]

    for dark in (False, True):
        ui.PREFS.change(appearance="dark" if dark else "light", dark=dark)
        ui.style()
        process, window = run("/usr/sbin/klart-program", "install", "gimp")
        heading = [w for w in window.get_child().get_children() if isinstance(w, Gtk.Label)][0].get_text()
        assert heading == "Installera GIMP", heading
        assert window.get_focus() is window.field and not window.field.get_visibility()
        shot("losenord-mork" if dark else "losenord")
        window.go()  # Nothing typed: nothing happens.
        assert window.field.get_sensitive()
        window.field.set_text("inte ordet")
        window.go()
        assert not window.field.get_text() and not window.field.get_sensitive()
        wait(window.field.get_sensitive, "the answer to a wrong password", 15)
        assert window.status.get_text() == "Fel lösenord. Försök igen.", window.status.get_text()
        assert process.poll() is None
        shot("losenord-fel")
        window.field.set_text(WORD)
        window.field.emit("activate")
        wait(lambda: process.poll() is not None, "the program after the right password", 15)
        assert process.returncode == 0 and process.stdout.read() == "0 install gimp\n"  # As root.
        assert agent.waiting == []
    print("PASS the password window with polkit and PAM: wrong, then right, and the program ran as root")
    process, window = run("/usr/bin/id")
    shot("losenord-annat-program")
    window.emit("delete-event", None)
    wait(lambda: process.poll() is not None, "Avbryt")
    assert process.returncode == 126 and "uid=0" not in process.stdout.read()
    process, window = run("/usr/bin/id")
    process.terminate()
    wait(lambda: agent.waiting == [], "the window goes with the program")
    print("PASS Avbryt runs nothing, and the window goes when the program does")
    assert not reserve
    ui.PREFS.change(appearance="light", dark=False)


main()
