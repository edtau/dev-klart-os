"""A maximised KLART window on a 32" screen: a sheet in the middle, veiled around it, and none of it
on a laptop. Run only in gui.yml's headless Labwc (tests/gui.sh); the screen changes size here."""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import ui
from ui import Gtk, HOME
import aiwindow
import design
import notesapp

assert HOME == Path("/home/klart") and ui.os.getuid() != 0 and ui.os.environ.get("WLR_BACKENDS") == "headless"
app = ui.Session()
app.set_application_id("se.klart.BigScreenProbe")
assert app.register() and not app.get_is_remote()
app.hold()
# Not in HOME: the first page is written in this language, and the language probes come after.
NOTES = Path(tempfile.mkdtemp()) / "Anteckningar"
OUTPUT = subprocess.run(["wlr-randr"], capture_output=True, text=True, check=True).stdout.split()[0]


def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.01)


def wait(condition, why, seconds=6):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        pump(.03)
        if condition():
            return
    raise AssertionError(why)


def screen(width, height):
    subprocess.run(["wlr-randr", "--output", OUTPUT, "--custom-mode", f"{width}x{height}"], check=True)
    monitor = ui.Gdk.Display.get_default().get_monitor(0)
    wait(lambda: (monitor.get_geometry().width, monitor.get_geometry().height) == (width, height), f"no {width}x{height}")


def frame(name):
    pump(.5)
    subprocess.run(["grim", f"evidence/{name}.png"], check=True)


def veiled(win):
    return win.get_style_context().has_class("veiled")


def place(win):
    """Where the content is in the window: (x, y, width, height)."""
    a = win.get_child().get_child().get_allocation()
    return a.x, a.y, a.width, a.height


def walk(widget):
    yield widget
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            yield from walk(child)


def maximised(win, size, widest):
    """Maximise and expect the sheet: in the middle, almost as high as the screen."""
    win.maximize()
    wait(lambda: veiled(win) and win.get_allocated_width() == size[0], "no sheet on a big screen")
    expected = design.sheet(*size, widest)
    wait(lambda: place(win) == expected, f"the sheet is at {place(win)}, not {expected}")
    x, y, width, height = expected
    assert abs(x - (size[0] - x - width)) <= 1 and y == size[1] - y - height, "not in the middle"


big = (2560, 1440)
screen(*big)
win = app.window("settings")
pump(.5)
own = place(win)
assert not veiled(win), "an ordinary window has a veil"
maximised(win, big, design.WIDE)
page = win.current()
row = next(w for w in walk(page.content) if w.get_style_context().has_class("setting"))
assert row.get_allocated_width() <= design.COLUMN, "a setting's name and its control far apart"
side = page.sidebar.get_allocated_width()
assert side == design.SIDEBAR_ROOMY, side
for w in walk(page.sidebar):
    if isinstance(w, Gtk.Label) and w.get_mapped():
        assert not w.get_layout().is_ellipsized(), f"{w.get_text()} is cut on the sheet"
frame("stor-installningar")
print("PASS maximised on 2560 x 1440: a sheet in the middle, rows no wider than their content, larger text")

# Super + F is still every pixel, and back again is the sheet.
win.fullscreen()
wait(lambda: not veiled(win) and place(win) == (0, 0, *big), "full screen does not fill the screen")
win.unfullscreen()
wait(lambda: veiled(win) and place(win) == design.sheet(*big, design.WIDE), "no sheet after full screen")
# A double-click on the veil goes back to the window's own size, one in the sheet does not.
subprocess.run(["wlrctl", "pointer", "move", "-9000", "-9000"], check=True)
subprocess.run(["wlrctl", "pointer", "move", "1280", "1300"], check=True)
subprocess.run("wlrctl pointer click left; wlrctl pointer click left", shell=True, check=True)
pump(.6)
assert win.is_maximized(), "a double-click in the sheet closed it"
subprocess.run(["wlrctl", "pointer", "move", "-1000", "0"], check=True)
subprocess.run("wlrctl pointer click left; wlrctl pointer click left", shell=True, check=True)
wait(lambda: not win.is_maximized() and not veiled(win), "a double-click on the veil does nothing")
wait(lambda: place(win)[2:] == own[2:], f"not back at its own size: {place(win)}, was {own}")
print("PASS Super + F fills the screen, a double-click on the veil goes back to the window's own size")

maximised(win, big, design.WIDE)
# A new colour theme opens Utforskaren's windows again: still maximised, still a sheet.
app.change(theme="skog")
wait(lambda: app.last is not win, "no new window after the theme")
win = app.last
wait(lambda: win.is_maximized() and veiled(win) and place(win) == design.sheet(*big, design.WIDE),
     f"after a new theme: maximised {win.is_maximized()}, the sheet at {place(win)}")
app.change(theme="")
wait(lambda: app.last is not win, "no new window after the theme")
win = app.last
app.change(dark=True, appearance="dark")
maximised(win, big, design.WIDE)
home = win.page("files", HOME)
wait(lambda: home.grid.get_item_width() == design.CELL_ROOMY, "the grid's cells did not grow with the text")
frame("stor-utforskaren")
win.unmaximize()
wait(lambda: not veiled(win), "still veiled")
wait(lambda: home.grid.get_item_width() == design.CELL, "the grid's cells are still wide")
for name, make in (("stor-anteckningar", lambda: notesapp.show(app, NOTES, [])),
                   ("stor-ai", lambda: aiwindow.show(app, []))):
    other = make()
    pump(.4)
    maximised(other, big, design.READ)
    frame(name)
    other.destroy()
app.change(dark=False, appearance="light")
# A window that opens maximised, as after a change of colour theme, is on no screen yet.
other = notesapp.Window(app, NOTES)
other.maximize()
other.present()
wait(lambda: veiled(other) and place(other) == design.sheet(*big, design.READ), "opened maximised without its sheet")
other.destroy()
print("PASS Anteckningar and AI: a narrower sheet, for text")

# A 24" screen gets it too, a laptop never: there a maximised window fills the screen as before.
screen(1920, 1080)
maximised(win, (1920, 1080), design.WIDE)
screen(1366, 768)
wait(lambda: not veiled(win) and place(win) == (0, 0, 1366, 768), f"a laptop's screen is not filled: {place(win)}")
frame("laptop-maximerat")
win.unmaximize()
screen(1280, 720)
print("PASS 1920 x 1080 gets the sheet, 1366 x 768 is filled")
