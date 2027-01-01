"""Tråden on Wayfire: a novel is a chapter, a picture and a page, open side by side. All of it is closed,
and "fortsätt" in Sök puts it back, each where it stood, with the cursor on the same line."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from onscreen import HOME, WAYFIRE, programs, settle, shot, wait, whole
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

programs()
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
