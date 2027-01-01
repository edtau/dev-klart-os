"""Tråden on Wayfire: a novel is a chapter, a picture and a page, open side by side. All of it is closed,
and "fortsätt" in Sök puts it back, each where it stood, with the cursor on the same line."""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from onscreen import HOME, WAYFIRE, settle, shot, ui, wait, whole
from ui import Gio, GLib
import compositor
import notes
import search
import works
import xdg

assert WAYFIRE
NOVEL = HOME / "Dokument/Romanen"
CHAPTER, LIGHT = NOVEL / "Kapitel 3.odt", HOME / "Bilder/fyren.jpg"
PEOPLE = notes.root(HOME) / "Romanen/Allmänt/Personer.md"
for path in (CHAPTER, LIGHT, PEOPLE):
    path.parent.mkdir(parents=True, exist_ok=True)
CHAPTER.write_text("Fyren var släckt när hon kom.")
subprocess.run(["cp", "desktop/gryning.png", str(LIGHT)], check=True)
PEOPLE.write_text("Mannen på bryggan\nAnna, som skrev breven\n" + "\n".join(f"rad {n}" for n in range(60)))

# Two programs that are not KLART's: one slow, as Writer is. They know nothing of any of this.
apps = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share")) / "applications"
apps.mkdir(parents=True, exist_ok=True)
viewer = HOME / "visare.py"
viewer.write_text("""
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
    win.add(Gtk.Label(label=open(path).read(), xalign=0, yalign=0, margin=30))
win.connect("destroy", Gtk.main_quit); win.show_all(); Gtk.main()
""")
for name, kind in (("Skrivaren", "application/vnd.oasis.opendocument.text"), ("Bildvisaren", "image/png;image/jpeg")):
    (apps / f"{name.lower()}.desktop").write_text(
        f"[Desktop Entry]\nType=Application\nName={name}\nExec=python3 {viewer} {name} %f\nMimeType={kind};\n")
subprocess.run(["update-desktop-database", str(apps)], check=False)
for kind, name in (("application/vnd.oasis.opendocument.text", "skrivaren"), ("image/png", "bildvisaren"), ("image/jpeg", "bildvisaren")):
    app_info = Gio.DesktopAppInfo.new(f"{name}.desktop")
    assert app_info, name
    app_info.set_as_default_for_type(kind)

app = whole("ThreadProbe")
desk, wayfire = app.desk, app.desk.wayfire
took = []
for _ in range(20):
    start = GLib.get_monotonic_time()
    desk.open_things()
    took.append((GLib.get_monotonic_time() - start) / 1000)
print(f"a look takes {sorted(took)[10]:.2f} ms")

for path in (LIGHT, CHAPTER):
    search.remember(path, True)
    Gio.AppInfo.launch_default_for_uri(path.as_uri(), None)
app.asked(["notes", str(PEOPLE)])
found = lambda: {Path(thing.path).name: (view, thing) for view, thing in desk.open_things()}
wait(lambda: set(found()) == {"Kapitel 3.odt", "fyren.jpg", "Personer.md"}, "three windows", 30)
PLACES = {"Kapitel 3.odt": (40, 40, 620, 620), "fyren.jpg": (700, 40, 520, 300), "Personer.md": (700, 370, 520, 310)}
for name, where in PLACES.items():
    wayfire.place(found()[name][0]["id"], where)
window = next(win for win in app.get_windows() if hasattr(win, "notebook"))
window.text.place_cursor(window.text.get_iter_at_line(41))
LINE = window.text.get_iter_at_mark(window.text.get_insert()).get_offset()
wayfire.focus(found()["Kapitel 3.odt"][0]["id"])
settle(1)
STOOD = {name: compositor.box(view["geometry"]) for name, (view, _thing) in found().items()}
print("stood", STOOD)
shot("traden-1-fore")
wait(lambda: NOVEL.is_dir() and str(NOVEL) in desk.works.all and len(desk.works.all[str(NOVEL)].things) == 3, "the work is noted", 10)
assert works.Works(xdg.state() / "klart/arbeten.json", HOME).all[str(NOVEL)].things[0].path == str(CHAPTER)

# The evening: one at a time.
for name in ("fyren.jpg", "Personer.md", "Kapitel 3.odt"):
    wayfire.ask("window-rules/close-view", id=found()[name][0]["id"])
    settle(2)
assert not found(), found()
assert len(desk.works.all[str(NOVEL)].things) == 3

# The morning: fortsätt, Enter.
app.asked(["search"])
settle(1)
app.sok.entry.set_text("fortsätt")  # Wayfire takes no keys from wtype here.
settle()
rows = [(item.title, item.note) for item in app.sok.found[:2]]
print("Sök:", rows)
assert rows[0] == ("Romanen", "Kapitel 3.odt, fyren.jpg och sidan Personer"), rows
shot("traden-2-sok")
app.sok.pick(0)
wait(lambda: len(found()) == 3 and not desk.coming, "all of it is back", 30)
settle(1)
back = {name: compositor.box(view["geometry"]) for name, (view, _thing) in found().items()}
print("back ", back)
for name, where in STOOD.items():
    assert all(abs(a - b) <= 2 for a, b in zip(where, back[name])), (name, where, back[name])
assert next(iter(found())) == "Kapitel 3.odt", "the slow one is in front, as it was"
window = next(win for win in app.get_windows() if hasattr(win, "notebook"))
assert window.page == PEOPLE and window.text.get_iter_at_mark(window.text.get_insert()).get_offset() == LINE
shot("traden-3-efter")
print("PASS fortsätt brings a work back: the same windows, the same places, the same line")
