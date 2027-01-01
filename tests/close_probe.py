"""Alt + Tab closes windows too: × on a picture with a real mouse, the middle button and Delete for one, Stäng alla
and Shift + Delete for all. A window that asks something stays and comes forward. Real windows on Labwc
(tests/gui.sh), with Alt held all the way, as a hand does."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [os.environ.get("KLART_DESKTOP", str(HERE.parent / "desktop")), str(HERE)]
ROOT = Path(tempfile.mkdtemp(prefix="klart-close-"))
for name in ("CONFIG", "CACHE", "STATE"):
    os.environ[f"XDG_{name}_HOME"] = str(ROOT / name.lower())

# Another program. "frågar" answers × with a question, as one with something to save, and stays.
OTHER = """
import sys, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib
name = sys.argv[1]
GLib.set_prgname('prov.' + name)
win = Gtk.Window(title=name, default_width=420, default_height=300)
win.add(Gtk.Label(label=name))
win.connect('delete-event', lambda *_: name.startswith('frågar'))
win.connect('destroy', Gtk.main_quit)
win.show_all(); Gtk.main()
"""
import ui  # noqa: E402
from gi.repository import Gdk, Gtk  # noqa: E402
import leave  # noqa: E402
from pointer import Mouse  # noqa: E402

leave.PATIENCE = 1500  # Milliseconds, so that the probe does not wait five seconds.
app = ui.Session()
app.set_application_id("se.klart.CloseProbe")
app.register()
app.hold()
app.desktop = desk = ui.Switcher()
geometry = Gdk.Display.get_default().get_monitor(0).get_geometry()
mouse = Mouse(geometry.width, geometry.height)
# A screen without a keyboard gives no window the keyboard: one that lies there, untouched.
keyboard = subprocess.Popen(["wtype", "-s", "300000", "-k", "Shift_L"])
mouse.at(3, 3)


def turn(seconds=.2):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.004)


def wait(ready, why, seconds=10):
    end = time.monotonic() + seconds
    while not ready():
        turn(.02)
        assert time.monotonic() < end, (why, names(), front())


def names(listed=None):
    return [w.get_name() for w in (desk.windows() if listed is None else listed)]


def front():
    window = desk.screen.get_active_window()
    return window.get_name() if window else None


def start(*titles):
    for title in titles:
        subprocess.Popen([sys.executable, "-c", OTHER, title])
        wait(lambda: front() == title, title + " did not open", 20)
    turn(.9)  # The picture of the last one.




def row():
    """A row with Alt held. The keyboard is not wtype's here: what is tried is the row."""
    desk.held = lambda: True
    desk.switch(1)
    wait(lambda: desk.panel.get_mapped() and desk.panel.is_active(), "no row")
    turn(.3)


def spot(widget):
    """The middle of a widget in the row, on the screen: the panel is in the middle of it."""
    area, (x, y) = widget.get_allocation(), widget.translate_coordinates(desk.panel, 0, 0)
    panel = desk.panel.get_allocation()
    return (geometry.width - panel.width) // 2 + x + area.width // 2, (geometry.height - panel.height) // 2 + y + area.height // 2


def shut(n):
    return next(child for child in desk.tiles()[n].get_parent().get_children() if child is not desk.tiles()[n])


def shot(name):
    if os.path.isdir("evidence"):
        subprocess.run(["grim", f"evidence/stang-{name}.png"], check=True)


def key(value, state=0):
    event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    event.keyval, event.state = value, Gdk.ModifierType(state | Gdk.ModifierType.MOD1_MASK)
    desk.key_down(desk.panel, event)


start("ett", "två", "tre", "fyra", "fem")
row()
assert names(desk.choices) == ["fem", "fyra", "tre", "två", "ett"] and desk.selected == 1
assert shut(1).get_style_context().get_property("opacity", 0) == 1, "no × on the marked picture"
assert shut(3).get_style_context().get_property("opacity", 0) == 0, "× on a picture that is not in use"
shot("rad")
x, y = spot(desk.tiles()[3])
mouse.glide((x, y + 60), (x, y), turn)
turn(.2)
assert shut(3).get_style_context().get_property("opacity", 0) == 1, "no × under the pointer"
shot("pekare")
mouse.glide((x, y), spot(shut(3)), turn)
mouse.click(spot(shut(3)), turn)
wait(lambda: len(desk.choices) == 4, "× closed nothing")
assert names(desk.choices) == ["fem", "fyra", "tre", "ett"] and desk.selected == 1 and desk.panel.get_mapped()
print("PASS × under the pointer closes that window, and the row stays", flush=True)

mouse.at(*spot(desk.tiles()[3]))
turn(.1)
mouse.button(True, 0x112)
turn(.05)
mouse.button(False, 0x112)
wait(lambda: len(desk.choices) == 3, "the middle button closed nothing")
key(Gdk.KEY_Delete)  # The marked one, fyra.
wait(lambda: len(desk.choices) == 2, "Delete closed nothing")
assert names(desk.choices) == ["fem", "tre"] and desk.selected == 1
shot("kvar")
desk.held = lambda: False  # Alt is let go.
wait(lambda: not desk.choices and front() == "tre", "the marked window did not come forward")
print("PASS the middle button and Delete; letting go of Alt goes to the marked window", flush=True)

row()  # tre, fem. The window in use is closed, and then Esc.
desk.close(desk.choices[0])
wait(lambda: len(desk.choices) == 1, "the window in use did not close")
key(Gdk.KEY_Escape)
wait(lambda: not desk.panel.get_visible() and front() == "fem", "Esc left no window in front")
row_gone = desk.order.used(desk.windows())
assert names(row_gone) == ["fem"]
print("PASS Esc after the window in use was closed gives the latest one", flush=True)

start("sex", "sju")
desk.screen.get_active_window().set_minimized(True)  # Minimised ones are closed too, and none comes back first.
turn(.4)
row()
mouse.glide((10, 10), spot(desk.every), turn)
shot("alla")
mouse.click(spot(desk.every), turn)
wait(lambda: not desk.windows(), "Stäng alla left windows")
wait(lambda: not desk.leaving, "it still waits for windows")
assert not desk.choices and not desk.panel.get_visible()
print("PASS Stäng alla closes every window, minimised ones too", flush=True)

start("a", "frågar om att spara", "b")
row()
key(Gdk.KEY_Delete, Gdk.ModifierType.SHIFT_MASK)
wait(lambda: names() == ["frågar om att spara"], "Shift + Delete left more than the one that asks")
wait(lambda: not desk.leaving and front() == "frågar om att spara", "the one that asks did not come forward")
start("c")  # Afterwards everything is as usual.
desk.held = ui.Switcher.held.__get__(desk)
desk.switch(1)
wait(lambda: front() == "frågar om att spara", "Alt + Tab does not work afterwards")
print("PASS Shift + Delete closes all but the one that has something to ask, which comes forward", flush=True)
keyboard.terminate()
subprocess.run(["pkill", "-f", "prov\\."], check=False)
