"""What the vision's probes share: the desktop in a headless session, waiting, keys and pictures."""
import atexit
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import ui
from ui import Gtk, HOME

assert HOME == Path("/home/klart") and os.getuid() != 0 and os.environ.get("WLR_BACKENDS") == "headless"
WAYFIRE = os.environ.get("XDG_CURRENT_DESKTOP") == "wayfire"
# A headless session has no keyboard, so no window has the focus. This one stays and does nothing: a
# keyboard that comes and goes with every wtype is gone before the window has heard of it.
KEYBOARD = subprocess.Popen(["wtype", "-s", "3600000"])
atexit.register(KEYBOARD.kill)


def desktop(name):
    app = ui.Session()
    app.set_application_id(f"se.klart.{name}")
    assert app.register() and not app.get_is_remote()
    app.hold()
    return app


def whole(name):
    """The desktop with its background and its window order, as the session has it."""
    app = desktop(name)
    app.set_background()
    app.desktop = ui.Switcher()
    import resume
    app.desk = resume.Desk(app)
    settle(.6)
    return app


def wait(done, what, seconds=15):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if done():
            return
        time.sleep(.01)
    raise AssertionError(what)


def settle(seconds=.5):
    end = time.monotonic() + seconds
    wait(lambda: time.monotonic() > end, "settle", seconds + 5)


def shot(name):
    settle()
    subprocess.run(["grim", f"evidence/{name}.png"], check=True)


KEYMAP = ("-s", "120")  # Every wtype has letters of its own: the window must have heard of them first.


def write(text):
    subprocess.run(["wtype", *KEYMAP, "-d", "15", text], check=True)
    settle(.3)


def press(*keys):
    """press("ctrl", "End"): the modifiers first."""
    held = keys[:-1]
    args = [part for key in held for part in ("-M", key)] + ["-k", keys[-1]] + [part for key in held for part in ("-m", key)]
    subprocess.run(["wtype", *KEYMAP, *args], check=True)
    settle(.2)
