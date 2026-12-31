"""The volume key, from the key itself to the bar on the screen and away again (wayfire.MEDIA, rc.xml,
ui.show_level, notice.Level). Run in a real session, Labwc in tests/gui.sh and Wayfire in
wayfire-probe.yml, with KLART's own key bindings. The sound itself is played by this file."""
import atexit
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../desktop"))
import ui  # noqa: E402
from gi.repository import Gtk  # noqa: E402
import level  # noqa: E402
import notice  # noqa: E402

keyboard = subprocess.Popen(["wtype", "-s", "600000", "-k", "Shift_R"], stdout=subprocess.DEVNULL)
atexit.register(keyboard.kill)


def wait(ready, why, seconds=8):
    end = time.monotonic() + seconds
    while not ready():
        assert time.monotonic() < end, why
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(0.005)


def press(*keys):
    """wtype numbers its keys from 1 in the order they come. Labwc goes by the key's name, Wayfire by
    its number: there the job has put volume_up on number 4, KEY_3 (wayfire-probe.yml)."""
    if keys[0].startswith("XF86"):
        keys = ("Shift_R", "Shift_L", "Control_R", *keys)
    sent = subprocess.Popen(["wtype", *(word for key in keys for word in ("-k", key))])
    wait(lambda: sent.poll() is not None, "wtype did not finish")


def main():
    app = ui.Session()
    app.register(None)
    ui.use_style()
    app.desktop = True  # The keys are answered when the desktop is up. The rest of it is not needed here.
    now = [(40, False)]
    asked = []

    def heard(_device):
        asked.append(1)
        return now[0]
    real = level.read
    level.read = lambda kind: real(kind, heard=heard)
    window = Gtk.Window(title="Manus")
    entry = Gtk.Entry()
    window.add(entry)
    window.set_default_size(700, 300)
    window.show_all()
    end = time.monotonic() + 1
    wait(lambda: time.monotonic() > end, "time")
    press("a", "Shift_R")
    wait(lambda: entry.get_text() == "a", "the window has no focus")

    press("XF86AudioRaiseVolume", "Shift_R")
    wait(lambda: app.level and app.level.window, "the volume key shows nothing")
    assert (app.level.name.get_text(), app.level.words.get_text()) == ("Volym", "40 %")
    assert abs(app.level.bar.get_fraction() - .4) < .01
    first = app.level.window
    now[0] = (45, False)
    press("XF86AudioRaiseVolume", "Shift_R")
    wait(lambda: app.level.window and app.level.words.get_text() == "45 %", "the bar does not follow")
    assert app.level.window is first, "a new window for every press"
    if os.path.isdir("evidence"):
        end = time.monotonic() + .3
        wait(lambda: time.monotonic() > end, "time")
        subprocess.run(["grim", "evidence/volym.png"], check=True)
    press("b", "Shift_R")
    wait(lambda: entry.get_text() == "ab", "the bar took the keyboard")
    wait(lambda: app.level.window is None, "the bar stays", notice.MOMENT / 1000 + 2)
    now[0] = (45, True)
    press("XF86AudioMute", "Shift_R")
    wait(lambda: app.level.window and app.level.name.get_text() == "Ljudet är av", "mute is not said")
    # Held down: many questions, few answers, and the last one is right.
    del asked[:]
    for step in range(40):
        now[0] = (step, False)
        app.show_level("volume")
    wait(lambda: app.level.window and app.level.words.get_text() == "39 %", "the last level is not the one shown")
    assert len(asked) <= 3, f"{len(asked)} questions for a key held down"
    wait(lambda: app.level.window is None, "the bar stays")
    print("PASS the volume key shows its level for a moment, without the keyboard")


main()
