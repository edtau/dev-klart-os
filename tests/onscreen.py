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
    subprocess.run(["wtype", *KEYMAP, "-d", "15", "--", text], check=True)
    settle(.3)


def press(*keys):
    """press("ctrl", "End"): the modifiers first."""
    held = keys[:-1]
    pause = ["-s", "60"] if held else []
    args = [part for key in held for part in ("-M", key)] + pause + ["-k", keys[-1]] + pause + [part for key in held for part in ("-m", key)]
    subprocess.run(["wtype", *KEYMAP, *args], check=True)
    settle(.2)


VIEWER = """
import sys, time
import gi; gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, GdkPixbuf
name, path = sys.argv[1], sys.argv[2]
time.sleep(3 if name == "Skrivaren" else 0)
GLib.set_prgname(name.lower())
win = Gtk.Window(title=f"{path.rpartition('/')[2]} — {name}", default_width=640, default_height=420)
if path.endswith("jpg"):
    win.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 300, 200, False)))
else:
    win.add(Gtk.Label(label=open(path).read(), xalign=0, yalign=0, margin=30, wrap=True))
win.connect("destroy", Gtk.main_quit); win.show_all(); Gtk.main()
"""


def programs():
    """Two programs that are not KLART's, Skrivaren for .odt, as slow as Writer, and Bildvisaren for
    pictures. They know nothing of any of this."""
    from ui import Gio
    apps = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share")) / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    viewer = HOME / "visare.py"
    viewer.write_text(VIEWER)
    kinds = (("Skrivaren", ("application/vnd.oasis.opendocument.text",)), ("Bildvisaren", ("image/png", "image/jpeg")))
    for name, types in kinds:
        (apps / f"{name.lower()}.desktop").write_text(
            f"[Desktop Entry]\nType=Application\nName={name}\nExec=python3 {viewer} {name} %f\nMimeType={';'.join(types)};\n")
    subprocess.run(["update-desktop-database", str(apps)], check=False)
    for name, types in kinds:
        program = Gio.DesktopAppInfo.new(f"{name.lower()}.desktop")
        assert program, name
        for kind in types:
            program.set_as_default_for_type(kind)
