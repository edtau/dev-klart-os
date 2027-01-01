"""Files and folders dragged with a real mouse in Utforskaren: into a folder, the side panel, the path, a tab and
Papperskorgen, in the grid and the list, several at once, and to and from another program. On Labwc
(tests/gui.sh) and on Wayfire (wayfire-probe.yml)."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "desktop"), str(HERE)]

OTHER = """
import sys, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk
win = Gtk.Window(title='Annat program', default_width=1180, default_height=120)
area = Gtk.EventBox(); win.add(area)
kind = [Gtk.TargetEntry.new('text/uri-list', 0, 0)]
if sys.argv[1] == 'tar':
    area.drag_dest_set(Gtk.DestDefaults.ALL, kind, Gdk.DragAction.COPY)
    area.connect('drag-data-received', lambda _w, _c, _x, _y, data, *_: (print('\\n'.join(data.get_uris()), flush=True), Gtk.main_quit()))
else:
    area.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, kind, Gdk.DragAction.COPY | Gdk.DragAction.MOVE)
    area.connect('drag-data-get', lambda _w, _c, data, *_: data.set_uris(sys.argv[2:]))
    area.connect('drag-begin', lambda *_: print('tagen', flush=True))
win.show_all(); Gtk.main()
"""


def other(*arguments):
    """The other program, and its window in the middle of the screen."""
    run = subprocess.Popen([sys.executable, "-c", OTHER, *arguments], stdout=subprocess.PIPE, text=True, cwd="/")
    wait(lambda: "Annat program" in subprocess.run(["wlrctl", "toplevel", "list"], capture_output=True, text=True).stdout, "the other program", 20)
    turn(.6)
    return run


work = tempfile.TemporaryDirectory()
HOME = Path(work.name).resolve()
os.environ.update(HOME=str(HOME), XDG_CONFIG_HOME=str(HOME / ".config"), XDG_CACHE_HOME=str(HOME / ".cache"),
                  XDG_DATA_HOME=str(HOME / ".local/share"), XDG_STATE_HOME=str(HOME / ".local/state"))
DESK = HOME / "Arbete"
for folder in ("Dokument", "Bilder", "Arbete/Arkiv", "Arbete/Böcker", ".config"):
    (HOME / folder).mkdir(parents=True)
(HOME / ".config/user-dirs.dirs").write_text('XDG_DOCUMENTS_DIR="$HOME/Dokument"\nXDG_PICTURES_DIR="$HOME/Bilder"\n')
for name in ("ett.txt", "två.txt", "tre med mellanslag.txt"):
    (DESK / name).write_text(name)

import ui  # noqa: E402
from gi.repository import Gdk, Gtk  # noqa: E402
import dragging  # noqa: E402
import folder as folderpage  # noqa: E402
from pointer import Mouse  # noqa: E402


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
        subprocess.run(["grim", f"evidence/drag-{name}.png"], check=True)


app = ui.Session()
app.register(None)
app.change(language="sv", appearance="light", dark=False, view="grid")
ui.style()
screen = Gdk.Display.get_default().get_monitor(0).get_geometry()
mouse = Mouse(screen.width, screen.height)
app.open_view(["files", str(DESK)])
win = app.last
win.maximize()
turn(1)
page = win.current()
wait(lambda: page.monitor is not None and len(page.store) == 5, "the folder")


def origin():
    """Where the window's corner is on the screen: Wayland says only where the pointer is in the window."""
    device = win.get_display().get_default_seat().get_pointer()
    mouse.at(screen.width / 2, screen.height / 2 + 3)
    turn(.1)
    mouse.at(screen.width / 2, screen.height / 2)
    turn(.3)
    _win, x, y, _keys = win.get_window().get_device_position(device)
    return screen.width / 2 - x, screen.height / 2 - y


corner = origin()
print("the window's corner", corner)


def middle(widget, x=None, y=None):
    """A point in a widget, on the screen."""
    area = widget.get_allocation()
    at = widget.translate_coordinates(win, area.width / 2 if x is None else x, area.height / 2 if y is None else y)
    return corner[0] + at[0], corner[1] + at[1]


def item(name):
    """Where a file's name is in the view that shows."""
    place = next(row.path for row in page.store if row[4] == name)
    if page.view() is page.grid:
        _found, area = page.grid.get_cell_rect(place, None)
        return middle(page.grid, area.x + area.width / 2, area.y + area.height / 2)
    area = page.tree.get_cell_area(place, page.tree.get_column(0))
    x, y = page.tree.convert_bin_window_to_widget_coords(area.x + 30, area.y + area.height / 2)
    return middle(page.tree, x, y)


def named(parent, name):
    """A button by what it is called."""
    todo = [parent]
    while todo:
        widget = todo.pop()
        if isinstance(widget, Gtk.Button) and widget.get_accessible().get_name() == name:
            return widget
        if isinstance(widget, Gtk.Container):
            todo += widget.get_children()
    raise AssertionError(name)


def choose(*names):
    page.unselect_all()
    for row in page.store:
        if row[4] in names:
            page.select_path(row.path)
    turn(.1)


def there(folder, *names):
    return all((folder / name).is_file() for name in names)


def settled(*names, folder=DESK):
    """The view shows the folder as it is."""
    wait(lambda: not app.transferring and page.history.path == folder and {row[4] for row in page.store} == {p.name for p in folder.iterdir()}, "the view after")
    turn(.3)


def back(*names):
    """Ctrl + Z puts them back."""
    assert app.undo, "nothing to take back"
    page.undo()
    wait(lambda: there(DESK, *names), "taken back")
    settled()


ALL = ("ett.txt", "två.txt", "tre med mellanslag.txt")
for view in ("grid", "list"):
    app.change(view=view)
    turn(.4)
    # A click on one of several that are marked leaves that one.
    choose(*ALL)
    mouse.click(item("två.txt"), turn)
    assert [path.name for path in page.selection()] == ["två.txt"], page.selection()
    # Several at once, into a folder in the same view. Nothing moves before the button is let go.
    choose("ett.txt", "två.txt")
    said = []
    mouse.drag(item("ett.txt"), item("Arkiv"), turn, lambda: (said.append(dragging.Held.now.what.get_text()), shot(f"{view}-over")))
    wait(lambda: there(DESK / "Arkiv", "ett.txt", "två.txt"), f"two files into a folder in the {view}")
    assert said == ["Flytta till Arkiv"] and not (DESK / "ett.txt").exists(), said
    settled()
    assert "Ctrl + Z" in page.count.get_text() and page.status.get_visible(), page.count.get_text()
    shot(f"{view}-after")
    back("ett.txt", "två.txt")
    # A folder into another, and one that is not marked before.
    page.unselect_all()
    mouse.drag(item("Böcker"), item("Arkiv"), turn)
    wait(lambda: (DESK / "Arkiv/Böcker").is_dir(), f"a folder into a folder in the {view}")
    settled()
    page.undo()
    wait(lambda: (DESK / "Böcker").is_dir(), "the folder back")
    settled()
    # Let go where it came from, or on a file: nothing happens.
    mouse.drag(item("ett.txt"), item("två.txt"), turn)
    settled()
    assert there(DESK, *ALL) and app.undo is None
    print(f"PASS the {view}: one of several marked, several into a folder, a folder into a folder, and Ctrl + Z")
app.change(view="grid")
turn(.4)

# Ctrl held: a copy, and the original stays. The key is held before the drag begins: Labwc and Wayfire tell
# nobody about keys while something is dragged.
choose("ett.txt")
keys = subprocess.Popen(["wtype", "-M", "ctrl", "-s", "3500", "-m", "ctrl"])
turn(.4)
said = []
mouse.drag(item("ett.txt"), item("Arkiv"), turn, lambda: said.append(dragging.Held.now.what.get_text()))
keys.wait()
wait(lambda: there(DESK / "Arkiv", "ett.txt"), "a copy with Ctrl")
assert there(DESK, "ett.txt") and said == ["Kopiera till Arkiv"], said
settled()
(DESK / "Arkiv/ett.txt").unlink()
app.undo = None
print("PASS Ctrl copies")

# Outside the view: the side panel, the path, Papperskorgen.
mouse.drag(item("tre med mellanslag.txt"), middle(page.links[HOME / "Bilder"]), turn, lambda: shot("sidopanel"))
wait(lambda: there(HOME / "Bilder", "tre med mellanslag.txt"), "a file on Bilder in the side panel")
settled()
back("tre med mellanslag.txt")
mouse.drag(item("ett.txt"), middle(named(page.crumbs, "Hem")), turn)
wait(lambda: there(HOME, "ett.txt"), "a file on Hem in the path")
settled()
back("ett.txt")
with patch.object(folderpage, "message", lambda _win, text, ask=False: asked.append((text, ask)) and False):
    asked = []
    mouse.drag(item("ett.txt"), middle(named(page.sidebar, "Papperskorg")), turn)
    wait(lambda: asked, "the question before Papperskorgen")
assert asked == [("Flytta ”ett.txt” till papperskorgen?", True)] and there(DESK, "ett.txt"), asked
print("PASS the side panel, the path, and Papperskorgen asks first")

# A tab: dropped on its name, and held over it until it comes to the front.
tab = win.page("files", HOME / "Dokument")
win.tabs.set_current_page(0)
wait(lambda: page.head.place.get_visible() and tab.monitor is not None, "two tabs")
turn(.3)
mouse.drag(item("ett.txt"), middle(tab.head.name), turn)
wait(lambda: there(HOME / "Dokument", "ett.txt"), "a file on a tab")
win.tabs.set_current_page(0)
settled()
back("ett.txt")
start = item("två.txt")
mouse.at(*start)
turn(.1)
mouse.button(True)
turn(.1)
mouse.glide(start, middle(tab.head.name), turn)
wait(lambda: win.current() is tab, "the tab comes to the front when a file is held over it")
inside = middle(tab.grid)
mouse.glide(start, inside, turn)
turn(.2)
shot("flik")
mouse.button(False)
wait(lambda: there(HOME / "Dokument", "två.txt"), "a file in a tab that came to the front")
win.tabs.set_current_page(0)
settled()
back("två.txt")
win.close_page(tab)
turn(.3)
print("PASS a tab takes files, and comes to the front when one is held over it")

# Another program's window behind Utforskaren, wider than it: given to, and taken from. Its files are copied.
win.destroy()
app.undo = None
app.open_view(["files", str(DESK)])  # A new window stands in the middle of the screen, where origin() looks for it.
win = app.last
page = win.current()
wait(lambda: page.monitor is not None and page.grid.get_mapped(), "a window of its usual size")
turn(1)
corner = origin()
settled()
choose("ett.txt", "tre med mellanslag.txt")
spot = screen.width / 2 + 540, screen.height / 2 + 20
start = item("ett.txt")
run = other("tar")
mouse.drag(start, spot, turn, lambda: shot("annat-program"))
got = run.communicate(timeout=10)[0].split()
assert got == [(DESK / name).as_uri() for name in ("ett.txt", "tre med mellanslag.txt")], got
assert there(DESK, *ALL)
outside = HOME / ".config/utifrån.txt"
outside.write_text("utifrån")
run = other("ger", outside.as_uri(), "https://klart.se/")
empty = middle(page.grid, page.grid.get_allocated_width() - 40, page.grid.get_allocated_height() - 60)
mouse.drag(spot, empty, turn)
run.terminate()
wait(lambda: there(DESK, "utifrån.txt"), "a file from another program")
assert outside.exists(), "another program's file is copied, not moved"
settled()
assert "Kopierade utifrån.txt till Arbete" in page.count.get_text(), page.count.get_text()
page.undo()
wait(lambda: (HOME / ".local/share/Trash/files/utifrån.txt").is_file(), "the copy in Papperskorgen")
settled()
print("PASS files to another program, and a copy from one")

# Empty space still marks what the pointer is pulled over.
page.unselect_all()
area = page.grid.get_cell_rect(Gtk.TreePath.new_first(), None)[1]
mouse.drag(empty, middle(page.grid, 4, 4), turn)
assert len(page.selection()) == 5, page.selection()
print("PASS pulled over empty space, files are marked as before")
assert sorted(p.name for p in DESK.iterdir()) == sorted([*ALL, "Arkiv", "Böcker"])
