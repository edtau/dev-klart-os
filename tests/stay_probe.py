"""A window that has been moved stays where it is, whatever is changed in Inställningar. Utforskaren
opened a new window for a new colour theme, and new windows open in the middle of the screen.
Run in the headless Labwc of gui.yml (tests/gui.sh) and on Wayfire (wayfire-probe.yml)."""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import ui
from ui import Gtk, HOME
import xdg
from model import DEFAULTS

assert HOME == Path("/home/klart") and ui.os.getuid() != 0 and ui.os.environ.get("WLR_BACKENDS") == "headless"
app = ui.Session()
app.set_application_id("se.klart.StayProbe")
assert app.register() and not app.get_is_remote()
app.hold()
AT = 420, 300  # On the window in the middle of a 1280 x 720 screen, and on the left half.
CHANGES = [{"theme": "skog"}, {"theme": "c64"}, {"language": "en"}, {"language": "sv"}, {"appearance": "dark"},
           {"glass": False, "compact": True, "tint": False, "flat": True}]
CHANGES.append({key: DEFAULTS[key] for change in CHANGES for key in change})  # And all of it back.


def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.01)


def aside(win, kind):
    """The window away from the middle. Wayfire takes no shortcuts from wtype, so there it opens again,
    in the corner. The first change of theme writes KLART's own wayfire.ini back, with the middle."""
    if ui.os.environ.get("XDG_CURRENT_DESKTOP") != "wayfire":
        subprocess.run(["wtype", "-M", "logo", "-k", "Left", "-m", "logo"], check=True)
        pump(1)
        return win
    win.destroy()
    ini = xdg.config() / "klart/wayfire.ini"
    assert ini.read_text().count("mode = center") == 1
    ini.write_text(ini.read_text().replace("mode = center", "mode = cascade"))
    pump(1)
    win = app.window(kind)
    pump(1)
    return win


def corner(win):
    """Where the window itself is on the screen: Wayland says only where the pointer is in its surface, and
    that has the shadow too, which is wider in the dark. Without that this failed every evening after seven."""
    device = win.get_display().get_default_seat().get_pointer()
    subprocess.run(["wlrctl", "pointer", "move", "-9000", "-9000"], check=True)
    subprocess.run(["wlrctl", "pointer", "move", *map(str, AT)], check=True)
    pump(.4)
    _surface, x, y, _mask = win.get_window().get_device_position(device)
    left, top = win.get_titlebar().translate_coordinates(win, 0, 0)
    return AT[0] - x + left, AT[1] - y + top


folder = Path(tempfile.mkdtemp())
for n in range(200):
    (folder / f"fil {n:03}.txt").write_text("x")
for kind in ("settings", "files"):
    win = app.window(kind)
    pump(1)
    middle = corner(win)
    win = aside(win, kind)
    if kind == "files":
        win.current().load(folder)
        pump(.6)
    moved = corner(win), win.get_size()
    print(f"{kind}: {middle} in the middle, {moved} aside", flush=True)
    assert moved[0] != middle, "the window is still in the middle"
    page = win.current()
    adjustment = (page.grid if kind == "files" else page.sw).get_vadjustment()
    if kind == "files":
        page.select_path(Gtk.TreePath.new_from_indices([90]))
    adjustment.set_value(150)
    pump(.2)
    for updates in CHANGES:
        assert app.change(**updates)
        pump(.7)
        assert app.get_windows() == [win], f"{updates} opened another window"
        now = corner(win), win.get_size()
        assert now == moved, f"{updates} moved the window from {moved} to {now}"
        if "language" in updates:
            continue  # The tabs are built again in the new language.
        if kind == "files" and win.current() is page:
            assert [path.name for path in page.selection()] == ["fil 090.txt"], (updates, page.selection())
            assert adjustment.get_value() == 150, f"{updates} moved the list to {adjustment.get_value()}"
    if kind == "files":
        assert win.current().history.paths == [HOME, folder], "Bakåt has forgotten where it was"
    win.destroy()
    pump(.3)
print("PASS a new colour theme, language or other setting leaves the window where it is")
