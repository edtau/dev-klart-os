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
from types import SimpleNamespace
import weakref
from unittest.mock import patch

ROOT = Path(tempfile.mkdtemp(prefix="klart-menu-"))
os.environ["XDG_CONFIG_HOME"] = str(ROOT / "config")
os.environ["XDG_CACHE_HOME"] = str(ROOT / "cache")
os.environ["XDG_DATA_HOME"] = str(ROOT / "data")
# Two programs of our own that write down what they were asked to open, for Öppna med.
(ROOT / "data/applications").mkdir(parents=True)
for program, kinds in (("Alfa", "text/plain;"), ("Beta", "text/plain;"), ("Gamma", "image/png;")):
    (ROOT / f"data/applications/{program.lower()}.desktop").write_text(
        f"[Desktop Entry]\nType=Application\nName={program}\nMimeType={kinds}\n"
        f"Exec=sh -c 'echo {program} \"$1\" >> {ROOT}/opened' sh %f\n")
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
    """Real keys, through the compositor to the window in front, as from a keyboard. wtype makes up a
    keyboard of the keys it is asked for, and GTK's key bindings miss the last of them: one more."""
    sent = subprocess.Popen(["wtype", *keys, "-k", "Shift_R"])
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
for _ in range(3):  # The first key gives a session without a keyboard one, and may be lost on the way.
    press("-k", "Right")
    if pump(lambda: notes.view.has_focus(), 1):
        break
assert notes.view.has_focus(), "the text does not have the keyboard"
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
# The notebook that is open: renamed with its page, then to the trash, from its name in the header.
notes.books.grab_focus()
press(*MENU)
menu = opened(["Byt namn", "Ta bort anteckningsbok"], "a notebook")
menu.deactivate()
menu = None
notes.text.insert_at_cursor("osparat ")
with patch.object(notes, "ask", return_value="Ny bok"):
    notes.rename_folder(notes.notebook, "Byt namn på anteckningsbok")
assert notes.page == base / "Ny bok/Allmänt/Ett.md" and "osparat" in notes.page.read_text(), notes.page
assert not (base / "Bok").exists() and notes.books.get_active_text() == "Ny bok"
(base / "Annan/Allmänt").mkdir(parents=True)
(base / "Annan/Allmänt/Sida.md").write_text("# Sida\n")
with patch.object(notesapp, "message", return_value=True), patch.object(notesapp.Gio.File, "new_for_path") as trash:
    trash.return_value.trash.side_effect = lambda _c: shutil.rmtree(base / "Ny bok")
    notes.remove(notes.notebook, "anteckningsboken")
assert notes.notebook == base / "Annan" and notes.page.stem == "Sida", notes.page
print("PASS a notebook is renamed with what was being written, and removed", flush=True)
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
# ---------------------------------------------------------------- Sortera
app.change(view="grid")
for name, size, age in (("Sida 10.txt", 5, 1), ("Sida 2.txt", 900, 3), ("Öl.txt", 40, 2), ("Ärta.txt", 70, 5), ("Ål.txt", 1, 4)):
    (place / name).write_bytes(b"x" * size)
    os.utime(place / name, (time.time() - age * 86400,) * 2)
for name in ("a.txt", "b.txt", "c.txt"):
    (place / name).unlink()
folder.reload()


def names():
    return [row[0].removesuffix(".txt") for row in folder.store]


BY_NAME = ["Sida 2", "Sida 10", "Ål", "Ärta", "Öl"]
assert pump(lambda: names() == BY_NAME), names()
# All of it from the keyboard: the menu, two rows up to Sortera, in to its own menu, and up to its last row.
folder.view().grab_focus()
pump(window.is_active)
folder.unselect_all()
step = ("-s", "150", "-k")
press("-k", "Shift_L", "-s", "300", "-k", "Menu", "-s", "300", *step, "Up", *step, "Up",
      "-s", "500", "-k", "Return", "-s", "300", *step, "Up", *step, "Return")
assert pump(lambda: names() == BY_NAME[::-1]), "Omvänd ordning is not reached from the keyboard"
assert [title for title, _run in filter(None, folder.sort_rows())] == ["Namn  ✓", "Storlek", "Ändrad", "Omvänd ordning  ✓"]
app.change(sort_reverse=False)
folder.sort("size")
assert pump(lambda: names() == ["Sida 2", "Ärta", "Öl", "Sida 10", "Ål"]), names()  # The largest first.
folder.sort("modified")
assert names() == ["Sida 10", "Öl", "Sida 2", "Ål", "Ärta"], names()  # The latest first.
folder.sort("modified")
assert names() == ["Ärta", "Ål", "Sida 2", "Öl", "Sida 10"], names()
second = app.window("files", place)
assert pump(lambda: len(second.current().listing) == 5)
assert [row[0] for row in second.current().store] == [row[0] for row in folder.store], "a new window forgets the order"
second.destroy()
folder.sort("name")
assert names() == BY_NAME
print("PASS Sortera: in the grid, the way a person sorts names, and kept for the next window", flush=True)
# ---------------------------------------------------------------- Öppna med, Snabbvisning
import openwith  # noqa: E402

file = place / "Ål.txt"
titles = [title.split("   ")[0] for title, _run in folder.item_actions([file])]
assert titles[:3] == ["Öppna", "Öppna med …", "Snabbvisning"], titles
fitting, others, usual = openwith.programs("text/plain")
assert {"Alfa", "Beta"} <= {name for name, _app in fitting} and "Gamma" in {name for name, _app in others}


def written():
    return (ROOT / "opened").read_text().splitlines() if (ROOT / "opened").exists() else []


for always in (False, True):
    dialog = openwith.show(window, file)
    beta = next(row for row in dialog.list.get_children() if getattr(row, "app", None) and row.app.get_id() == "beta.desktop")
    dialog.list.select_row(beta)
    dialog.always.set_active(always)
    pump(lambda: False, .3)
    dialog.open.clicked()
    assert pump(lambda: len(written()) == 1 + always), written()
assert written() == [f"Beta {file}"] * 2, written()
assert openwith.programs("text/plain")[2].get_id() == "beta.desktop", "Öppna alltid is not kept"
folder.open_path("Ål.txt")
assert pump(lambda: len(written()) == 3) and written()[2] == f"Beta {file}"
(place / "okänd.klartprov").write_bytes(bytes(range(256)))
with patch.object(openwith, "show") as asked:
    folder.open_path("okänd.klartprov")
assert asked.call_args[0][1] == place / "okänd.klartprov", "a file no program opens is not asked about"
(place / "okänd.klartprov").unlink()
print("PASS Öppna med: once, always, and for a file that no program opens", flush=True)
# ---------------------------------------------------------------- Packa upp
import zipfile  # noqa: E402
import folder as folderpage  # noqa: E402
import unpack  # noqa: E402

for name, files in (("Resa.zip", ("a.txt", "b.txt")), ("En.zip", ("ensam.txt",)), ("bok.epub", ("mimetype",))):
    with zipfile.ZipFile(place / name, "w") as archive:
        for inside in files:
            archive.writestr(inside, inside)
shown = names()
pump(lambda: "Resa.zip" in names())
# An editor chosen for zip files, as it was on the first computer: they are unpacked all the same.
editor = ROOT / "data/applications/codium.desktop"
editor.write_text((ROOT / "data/applications/beta.desktop").read_text().replace("Beta", "Editor").replace("text/plain", "application/zip"))
(ROOT / "config/mimeapps.list").write_text("[Default Applications]\napplication/zip=codium.desktop\n")
pump(lambda: False, .5)
opened_before = len(written())
for view in ("grid", "list"):
    app.change(view=view)
    pump(lambda: False, .3)
    folder.open_path("Resa.zip")
    made = "Resa" if view == "grid" else "Resa 2"
    assert pump(lambda: [p.name for p in folder.selection()] == [made]), (view, names(), folder.selection())
    assert sorted(p.name for p in (place / made).iterdir()) == ["a.txt", "b.txt"]
    assert folder.count.get_text() == f"Packade upp {made}   ·   Ctrl + Z ångrar", folder.count.get_text()
    if os.path.isdir("evidence"):
        pump(lambda: False, .4)
        subprocess.run(["grim", f"evidence/packa-upp-{view}.png"], check=True)
app.change(view="grid")
assert len(written()) == opened_before, "the editor got the zip file"
# KLART's own table again. An .epub is a zip file inside, and no program opens it here: a choice, never unpacked.
packing = ROOT / "data/applications" / unpack.DESKTOP
packing.write_text(editor.read_text().replace("Editor", "Packa upp") + "NoDisplay=true\n")
editor.unlink()
(ROOT / "config/mimeapps.list").write_text(f"[Default Applications]\napplication/zip={unpack.DESKTOP}\n")
pump(lambda: False, .5)
assert [app_.get_id() for _n, app_ in openwith.programs("application/zip")[0]] == [unpack.DESKTOP]  # The way back to it.
with patch.object(folder, "unpack") as asked, patch.object(openwith, "show") as choice:
    folder.open_path("bok.epub")
    assert not asked.called and choice.call_args[0][1] == place / "bok.epub"
    folder.open_path("En.zip")
    assert asked.call_args[0][0] == place / "En.zip"
titles = [title.split("   ")[0] for title, _run in folder.item_actions([place / "En.zip"])]
assert titles[:2] == ["Packa upp", "Öppna med …"], titles
assert not pump(lambda: app.transferring, .1)
with patch.object(folderpage, "message") as said:  # Half a download.
    (place / "halv.zip").write_bytes((place / "Resa.zip").read_bytes()[:60])
    folder.open_path("halv.zip")
    assert pump(lambda: said.called) and "inte färdighämtad" in said.call_args[0][1], said.call_args
    assert not app.transferring and "Packar upp" not in folder.count.get_text()
# From another program, as Firefox's list of downloads: klart unpack.
before = set(app.get_windows())
app.open_view(["unpack", str(place / "En.zip")])
new = next(win for win in app.get_windows() if win not in before)
assert pump(lambda: [p.name for p in new.current().selection()] == ["ensam.txt"]), new.current().selection()
new.destroy()
for name in ("Resa.zip", "En.zip", "bok.epub", "halv.zip", "ensam.txt"):
    (place / name).unlink()
for name in ("Resa", "Resa 2"):
    shutil.rmtree(place / name)
packing.unlink()
assert pump(lambda: names() == shown), names()
print("PASS a zip file is unpacked beside itself and marked, in the grid and the list, whatever editor was chosen", flush=True)
# ---------------------------------------------------------------- the window's own menu, where the compositor has none
with patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "wayfire"}):
    window.klart_header.window_menu(None)
menu = opened(["Minimera   Super + M", "Maximera   Super + ↑", "Helskärm   Super + F", "Stäng   Alt + F4"], "the header")
next(item for item in menu.get_children() if item.get_label().startswith("Maximera")).activate()
menu.deactivate()
menu = None
assert pump(window.is_maximized), "Maximera in the window's menu does nothing"
window.unmaximize()
pump(lambda: not window.is_maximized())
print("PASS the window's menu where the compositor has none", flush=True)
for _ in range(3):  # Opened and closed: none left over.
    folder.menu()
    assert pump(menus), "no menu"
    menus()[0].deactivate()
    pump(lambda: not menus())
pump(lambda: gc.collect() is None, .3)
left = [w for w in Gtk.Window.list_toplevels() if isinstance(w.get_child(), Gtk.Menu)]
assert not left, f"{len(left)} closed menus are still there"
print("PASS closed menus leave nothing behind", flush=True)
# Logga ut with a menu open: GTK would keep the window open, and nothing would seem to happen.
folder.menu()
assert pump(menus), "no menu"
with patch.object(app, "desktop", create=True) as desktop, patch.object(app, "end") as ended:
    entry = SimpleNamespace(close=lambda _time: window.close())
    desktop.windows = lambda: [entry] if window in app.get_windows() else []
    app.leave()
    assert pump(lambda: ended.called), "Logga ut waits for a window that has a menu open"
print("PASS Logga ut closes an open menu first", flush=True)
shutil.rmtree(ROOT)
