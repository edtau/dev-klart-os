"""The right-click menus in real windows: reached from the keyboard too, chosen rows that run, a closed
menu that leaves memory, and Kompakta rader seen at once in a folder that is open. Run only in
gui.yml's headless Labwc (tests/gui.sh). KLART_DESKTOP=folder tests another copy of KLART."""
import gc
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import weakref

ROOT = Path(tempfile.mkdtemp(prefix="klart-menu-"))
os.environ["XDG_CONFIG_HOME"] = str(ROOT / "config")
os.environ["XDG_CACHE_HOME"] = str(ROOT / "cache")
sys.path.insert(0, os.environ.get("KLART_DESKTOP", str(Path(__file__).resolve().parents[1] / "desktop")))
import ui  # noqa: E402
import notesapp  # noqa: E402
from ui import Gtk  # noqa: E402

app = ui.Session()
app.set_application_id("se.klart.MenuProbe")
app.register()
app.hold()


def pump(done, seconds=5):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if done():
            return True
        time.sleep(.005)
    return done()


def menus():
    """The menus that are open, by their rows. A closed one is hidden and then gone."""
    return [w.get_child() for w in Gtk.Window.list_toplevels()
            if isinstance(w.get_child(), Gtk.Menu) and w.get_child().get_mapped()]


def rows(menu):
    return [item.get_label() for item in menu.get_children() if item.get_label()]


def press(*keys):
    """Real keys, through the compositor to the window in front, as from a keyboard."""
    sent = subprocess.Popen(["wtype", *keys])
    assert pump(lambda: sent.poll() is not None), "wtype did not finish"
    assert sent.returncode == 0


def opened(expected, what):
    assert pump(menus), f"{what}: no menu from the keyboard"
    assert rows(menus()[0]) == expected, (what, rows(menus()[0]))
    return menus()[0]


MENU = ("-M", "shift", "-k", "F10", "-m", "shift")
# ---------------------------------------------------------------- Anteckningar
base = ROOT / "Anteckningar"
for section, pages in (("Allmänt", ("Ett", "Två")), ("Resor", ("Rom",))):
    (base / "Bok" / section).mkdir(parents=True)
    for page in pages:
        (base / "Bok" / section / f"{page}.md").write_text(f"# {page}\n\nEn rad.\n")
notes = notesapp.show(app, base, [str(base / "Bok/Allmänt/Ett.md")])
press("-k", "Right")  # The first key also gives a session without a keyboard one.
assert pump(lambda: notes.view.has_focus()), "the text does not have the keyboard"
press("-k", "Escape")
assert pump(lambda: notes.list.get_focus_child() is not None), "Esc does not go from the text to the list of pages"
press(*MENU)
menu = opened(["Öppna", "Byt namn", "Visa i Utforskaren", "Ta bort sida"], "a page")
gone = weakref.ref(menu)
next(item for item in menu.get_children() if item.get_label() == "Byt namn").activate()
menu.deactivate()
menu = None
assert pump(lambda: notes.heading.has_focus()), "Byt namn does not go to the page's name"
assert pump(lambda: gc.collect() is not None and gone() is None), "a closed menu stays in memory"
notes.list.get_selected_row().grab_focus()
press("-k", "Escape")
assert pump(lambda: notes.view.has_focus()), "Esc does not go back to the text"
tab = next(t for t in notes.tabs.get_children() if t.get_label() == "Resor")
tab.grab_focus()
press("-k", "Menu")
menu = opened(["Byt namn", "Ta bort avsnitt"], "a section")
menu.deactivate()
menu = tab = None
print("PASS Anteckningar: the menus for a page and a section from the keyboard, Esc to the list and back", flush=True)
notes.destroy()
# ---------------------------------------------------------------- Kompakta rader
place = ROOT / "mapp"
place.mkdir()
for name in ("a.txt", "b.txt", "c.txt"):
    (place / name).touch()
app.change(view="list", compact=False)
window = app.window("files", place)
folder = window.current()
assert pump(lambda: len(folder.listing) == 3), "the folder was not read"


def height():
    return folder.tree.get_background_area(Gtk.TreePath.new_first(), folder.tree.get_column(0)).height


pump(lambda: False, .4)
wide = height()
app.change(compact=True)
assert pump(lambda: height() < wide, 2), f"Kompakta rader does nothing in an open folder: {wide} and still {height()}"
app.change(compact=False)
assert pump(lambda: height() == wide, 2), "and it does not go back"
print("PASS Kompakta rader changes the folder that is open", flush=True)
app.change(view="grid")
for _ in range(3):  # Opened and closed: none left over.
    folder.menu()
    assert pump(menus), "no menu"
    menus()[0].deactivate()
    pump(lambda: not menus())
pump(lambda: gc.collect() is None, .3)
left = [w for w in Gtk.Window.list_toplevels() if isinstance(w.get_child(), Gtk.Menu)]
assert not left, f"{len(left)} closed menus are still there"
print("PASS closed menus leave nothing behind", flush=True)
window.destroy()
shutil.rmtree(ROOT)
