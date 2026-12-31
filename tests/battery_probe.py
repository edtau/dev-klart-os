"""The battery's words on a real screen (battery.py, notice.py), with a battery this file plays.

What matters is that they come without taking the keyboard from the person who is writing, that a
click or the charger takes them away, and that they can be read in light and dark. Run in the
headless session (tests/gui.sh)."""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../desktop"))
import ui  # noqa: E402
from gi.repository import GLib, Gtk  # noqa: E402
import battery  # noqa: E402
import notice  # noqa: E402


def turn():
    while Gtk.events_pending():
        Gtk.main_iteration_do(False)
    time.sleep(0.01)


def wait(ready, why, seconds=8):
    end = time.monotonic() + seconds
    while not ready():
        assert time.monotonic() < end, why
        turn()


def pause(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        turn()


def types(entry, text, why):
    sent = subprocess.Popen(["wtype", text, "-k", "Shift_R"])
    wait(lambda: sent.poll() is not None, "wtype did not finish")
    wait(lambda: entry.get_text() == text, why)


def shot(name):
    if os.path.isdir("evidence"):
        subprocess.run(["grim", f"evidence/{name}.png"], check=True)


def main():
    # A headless session has no keyboard of its own: this one stays, and says nothing.
    keyboard = subprocess.Popen(["wtype", "-s", "600000", "-k", "Shift_R"], stdout=subprocess.DEVNULL)
    try:
        run()
    finally:
        keyboard.terminate()


def run():
    app = ui.Session()
    app.register(None)
    ui.use_style()
    window = Gtk.Window(title="Manus")
    entry = Gtk.Entry()
    window.add(entry)
    window.set_default_size(700, 300)
    window.show_all()
    pause(0.5)
    types(entry, "a", "the window has no focus")
    now, slept = [battery.Battery(80, False)], []
    word = notice.Notice()
    battery.Guard(lambda: now[0], word.show, word.hide, lambda: slept.append(1),
                  lambda wait_s, call: GLib.timeout_add(100 if wait_s < battery.NOTICE else 1500, lambda: call() and False))
    pause(0.5)
    assert word.window is None, "a word although the battery is fine"

    for look, level in (("light", 15), ("dark", 5)):
        app.change(appearance=look)
        now[0] = battery.Battery(level, False, hours=level / 40)
        # The clock between two looks is a minute; the probe does not wait for it.
        wait(lambda: word.window is not None, f"no word at {level} %", 70)
        pause(0.6)
        shot(f"batteri-{level}")
        entry.set_text("")
        types(entry, "hej", "the word took the keyboard")
        if level == 15:
            area = word.window.get_allocation()
            assert area.width < 700 and area.height < 160, (area.width, area.height)
            word.window.get_child().emit("button-release-event", ui.Gdk.Event.new(ui.Gdk.EventType.BUTTON_RELEASE))
            wait(lambda: word.window is None, "a click does not take it away")
    now[0] = battery.Battery(5, True, True)
    wait(lambda: word.window is None, "the charger does not take it away")
    assert not slept
    now[0] = battery.Battery(3, False)
    wait(lambda: word.window is not None, "no word at 3 %", 70)
    shot("batteri-3")
    wait(lambda: slept, "the computer did not go to sleep")
    assert word.window is None, "the word is still there when the computer wakes"
    print("PASS the battery's words come once, without the keyboard, and go with a click or the charger")


main()
