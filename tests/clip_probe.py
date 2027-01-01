"""Skärmklipp with a real mouse on a real (headless) screen: pulled, pasted by another program, saved, and
put away. On Labwc (tests/gui.sh) and on Wayfire (wayfire-probe.yml), with wl-paste as the other program."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "desktop")]
work = tempfile.TemporaryDirectory()
HOME = Path(work.name).resolve()
os.environ.update(HOME=str(HOME), XDG_CONFIG_HOME=str(HOME / ".config"), XDG_CACHE_HOME=str(HOME / ".cache"),
                  XDG_DATA_HOME=str(HOME / ".local/share"), XDG_STATE_HOME=str(HOME / ".local/state"))
for folder in ("Dokument", "Bilder", ".config"):
    (HOME / folder).mkdir(parents=True)
(HOME / ".config/user-dirs.dirs").write_text('XDG_DOCUMENTS_DIR="$HOME/Dokument"\nXDG_PICTURES_DIR="$HOME/Bilder"\n')

import ui  # noqa: E402
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402
import clip  # noqa: E402
import switcher  # noqa: E402
from pointer import RIGHT, Mouse  # noqa: E402


def turn(seconds=.2):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.004)


def wait(ready, why, seconds=8):
    end = time.monotonic() + seconds
    while not ready():
        turn(.02)
        assert time.monotonic() < end, why


def shot(name):
    if os.path.isdir("evidence"):
        subprocess.run(["grim", f"evidence/klipp-{name}.png"], check=True)


def pasted():
    """What another program gets, while this one goes on answering."""
    with tempfile.TemporaryFile() as out:
        other = subprocess.Popen(["wl-paste", "--type", "image/png"], stdout=out)
        wait(lambda: other.poll() is not None, "nothing to paste")
        assert other.returncode == 0, "wl-paste"
        out.seek(0)
        loader = GdkPixbuf.PixbufLoader()
        loader.write(out.read())
        loader.close()
        return loader.get_pixbuf()


def same(one, other):
    return (one.get_width(), one.get_height()) == (other.get_width(), other.get_height()) and all(
        a == b for y in range(0, one.get_height(), 7) for x in range(0, one.get_width(), 7)
        for a, b in zip(pixel(one, x, y), pixel(other, x, y)))


def pixel(picture, x, y):
    at = y * picture.get_rowstride() + x * picture.get_n_channels()
    return tuple(contents(picture)[at:at + 3])


READ = {}


def contents(picture):
    """get_pixels copies the whole picture every time: once is enough."""
    if id(picture) not in READ:
        READ[id(picture)] = picture, picture.get_pixels()
    return READ[id(picture)][1]


def screen(area):
    data = switcher.run_grim(clip.grim_args(area))
    width, height, start = clip.ppm(data)
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(data[start:]), GdkPixbuf.Colorspace.RGB, False, 8,
                                           width, height, width * 3)


app = ui.Session()
app.register(None)
app.change(language="sv")
app.open_view(["files"])
wait(lambda: app.last and app.last.get_mapped(), "Utforskaren")
turn(1)
room = Gdk.Display.get_default().get_monitor(0).get_geometry()
SCREEN = room.width, room.height
mouse = Mouse(*SCREEN)
mouse.at(30, 30)
# A headless screen has no keyboard until someone types: one is plugged in, as on every computer.
keyboard = subprocess.Popen(["wtype", "-s", "600000", "-k", "Shift_R"], stdout=subprocess.DEVNULL)
turn(.5)
saved = HOME / "Bilder/Skärmklipp"
AREA = (300, 150, 420, 260)
before = screen(AREA)


def clips():
    """The finished files: one that is being written has a hidden name."""
    return [path for path in saved.glob("*.png") if not path.name.startswith(".")]


def opened():
    begun = time.monotonic()
    app.open_view(["klipp"])
    wait(lambda: app.clipper.screens and app.clipper.screens[0].window.get_mapped(), "the veil")
    took = time.monotonic() - begun
    turn(.5)  # Enter and Esc below show that it has the keyboard.
    return took


took = opened()
print(f"METRIC skärmklipp framme på {took * 1000:.0f} ms")
app.open_view(["klipp"])  # Once more changes nothing.
turn(.2)
assert len(app.clipper.screens) == 1
mouse.drag((720, 410), (300, 150), turn, lambda: shot("drar"))  # Upwards and to the left.
wait(lambda: clips(), "the file")
wait(lambda: app.clipper.word.window and app.clipper.word.window.get_mapped(), "the word")
assert not app.clipper.screens
turn(.4)
shot("klart")
files = clips()
assert len(files) == 1 and files[0].name.startswith("Skärmklipp 20"), files
kept = GdkPixbuf.Pixbuf.new_from_file(str(files[0]))
assert same(kept, before), "the file is not what was on the screen, without veil and edge"
assert same(pasted(), before), "what is pasted is not what was on the screen"
print("PASS a rectangle is saved and pasted by another program, pixel for pixel")

# The word is not in the next clip, and the whole screen comes with Enter.
opened()
subprocess.run(["wtype", "-k", "Return"], check=True)
wait(lambda: len(clips()) == 2, "the whole screen")
wait(lambda: app.clipper.word.window and app.clipper.word.window.get_mapped(), "the word about it")
assert not list(saved.glob(".*")), "an unfinished file is left"
newest = max(clips(), key=lambda p: p.stat().st_mtime_ns)
whole = GdkPixbuf.Pixbuf.new_from_file(str(newest))
assert (whole.get_width(), whole.get_height()) == SCREEN
app.clipper.word.hide()
turn(.4)
assert same(whole, screen((0, 0, *SCREEN))), "KLART's own word is in the picture"
print("PASS Enter takes the whole screen, without KLART's word about the last one")

# None of it: Esc, the right button, and a click that pulled nothing.
opened()
mouse.click((500, 300), turn)
assert app.clipper.screens, "a click is not a clip"
subprocess.run(["wtype", "-k", "Escape"], check=True)
wait(lambda: not app.clipper.screens, "Esc")
opened()
mouse.button(True, RIGHT)
mouse.button(False, RIGHT)
wait(lambda: not app.clipper.screens, "the right button")
turn(.5)
assert len(clips()) == 2 and app.clipper.word.window is None
print("PASS Esc, the right button and a mere click save nothing")

# grim that does not answer.
from unittest.mock import patch  # noqa: E402
with patch.object(switcher.subprocess, "run", side_effect=OSError("ingen grim")):
    app.open_view(["klipp"])
    wait(lambda: app.clipper.word.window is not None, "the word that it failed")
assert not app.clipper.screens and not app.clipper.busy
app.clipper.word.hide()
opened()
subprocess.run(["wtype", "-k", "Escape"], check=True)
wait(lambda: not app.clipper.screens, "Esc after the failure")
print("PASS without a picture KLART says so, and the next try works")
mouse.at(SCREEN[0] - 2, SCREEN[1] - 2)  # Out of the way of the probes that come after.
turn(.3)
keyboard.terminate()
