"""Photograph every KLART window view for review. Only for the headless Labwc in screenshots.yml."""
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import ui  # noqa: E402
from ui import GLib, Gtk, HOME  # noqa: E402

assert ui.os.environ.get("WLR_BACKENDS") == "headless" and ui.os.getuid() != 0
OUT = Path(sys.argv[1])
app = ui.Session()
app.set_application_id("se.klart.Tour")
assert app.register() and not app.get_is_remote()
app.hold()


def wait(condition, why, seconds=8):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if condition():
            return
        time.sleep(0.02)
    raise AssertionError(why)


def shot(name):
    until = time.monotonic() + 0.6
    wait(lambda: time.monotonic() > until, "settle")
    subprocess.run(["grim", str(OUT / f"{name}.png")], check=True)
    print("SHOT", name)


def slug(text):
    text = text.lower().translate(str.maketrans("åäö", "aao"))
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


win = app.window("files")
home = win.current()
wait(lambda: home.monitor is not None, "explorer")
win.resize(1000, 620)
shot("10-utforskaren")
home.load(HOME / "Projekt")
wait(lambda: home.monitor is not None and len(home.store) > 0, "folder")
shot("11-utforskaren-projekt")
win.page("apps")
shot("12-program")
win.close_page(win.current())
win.settings()
settings = win.current()
for number, name in enumerate(settings.links, 20):
    settings.select(name)
    if name == "System":
        settings.measure()
    shot(f"{number}-installningar-{slug(name)}")
assert app.change(dark=True)
settings.select("Skrivbord")
shot("40-morkt-installningar")
win.tabs.set_current_page(0)
shot("41-morkt-utforskaren")
assert app.change(dark=False)
win.resize(380, 610)
wait(lambda: win.get_allocated_width() <= 420, "narrow window")
win.tabs.set_current_page(win.tabs.page_num(settings))
shot("42-smalt-fonster")
win.destroy()
print("TOUR done")
