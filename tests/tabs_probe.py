"""Tabs in the header, in a real window: no row of their own, the one in front is the place itself, names
scroll when they do not fit, and a tab can be moved, closed and reached from the keyboard. Run only in
gui.yml's headless Labwc (tests/gui.sh)."""
import gc
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import Mock

ROOT = Path(tempfile.mkdtemp(prefix="klart-flikar-"))
HOME = ROOT / "hem"
for name in ("CONFIG", "CACHE", "DATA", "STATE"):
    os.environ[f"XDG_{name}_HOME"] = str(ROOT / name.lower())
os.environ["HOME"] = str(HOME)
LONG = "En mapp med ett mycket långt namn"
for name in ("Dokument/Ekonomi", f"Dokument/{LONG}", "Bilder", "Musik"):
    (HOME / name).mkdir(parents=True)
sys.path.insert(0, os.environ.get("KLART_DESKTOP", str(Path(__file__).resolve().parents[1] / "desktop")))
import tabstrip  # noqa: E402
import ui  # noqa: E402
from ui import Gdk, Gtk  # noqa: E402

app = ui.Session()
app.set_application_id("se.klart.TabsProbe")
app.register()
app.hold()
ui.use_style()


def turn(seconds=.3):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.004)


def frame(name):
    turn()
    if os.path.isdir("evidence"):
        subprocess.run(["grim", f"evidence/flikar-{name}.png"], check=False)


def below(page):
    return page.translate_coordinates(win, 0, 0)[1]


def names():
    """What the header says in the tabs, in order."""
    return [head.caption.get_text() if head.name.get_mapped() else f"[{head.caption.get_text()}]" for head in win.strip.row.get_children()]


def seen(head):
    """Whether all of the tab is in view."""
    view, area = win.strip.scroller.get_hadjustment(), head.get_allocation()
    return view.get_value() <= area.x and area.x + area.width <= view.get_value() + view.get_page_size() + 1


app.open_view(["files"])
turn(.6)
win = app.get_windows()[0]
first = win.current()
first.load(HOME / "Dokument/Ekonomi")
turn()
top = below(first)
middle = win.strip.translate_coordinates(win, 0, 0)[0] + win.strip.get_allocated_width() / 2
assert abs(middle - first.translate_coordinates(win, 0, 0)[0] - first.get_allocated_width() / 2) < 12, "alone: in the middle"
assert not first.head.shut.get_mapped() and not win.plus.get_mapped() and tabstrip.program_names(win.strip)[0].get_mapped()
second = win.page("files", HOME / "Bilder")
turn()
assert below(second) == top, f"a second tab moved the page from {top} to {below(second)}"
assert names() == ["Ekonomi", "[Bilder]"] and win.plus.get_mapped() and second.head.shut.get_mapped(), names()
assert not any(label.get_mapped() for label in tabstrip.program_names(win.strip)), "the program's name beside tabs"
frame("tva")
print("PASS tabs take no row of their own, and the one in front is its place")

start = first.head.translate_coordinates(win, 0, 0)[0]
settings = win.page("settings")
turn()
assert first.head.translate_coordinates(win, 0, 0)[0] == start, "a name moved because the tab in front has no ← →"
first.head.name.clicked()
turn()
assert win.current() is first and names() == ["[Ekonomi]", "Bilder", "Inställningar"], names()
win.key(win, Mock(keyval=Gdk.KEY_Tab, state=Gdk.ModifierType.CONTROL_MASK))
turn()
assert win.current() is second
print("PASS a click on a name and Ctrl + Tab go there, and no name moves by itself")

# ---------------------------------------------------------------- moved with the mouse
strip, last = win.strip, []


def drag(head, to):
    """A press in the middle of the tab and a pull to the x, in steps as a hand does it."""
    begin = next(a + (b - a) / 2 for h, a, b in strip.spans() if h is head)
    gesture = Mock(get_start_point=lambda: (True, begin, 10))
    strip.press(gesture, begin, 10)
    for part in range(1, 21):
        strip.pull(gesture, (to - begin) * part / 20, 0)
        last.append(names())
    turn(.1)
    return gesture


assert not drag(first.head, first.head.get_allocated_width() / 2 + 8).set_state.called and names()[0] == "Ekonomi", "a click is not a move"
assert drag(first.head, strip.spans()[-1][2] - 2).set_state.called
assert names() == ["[Bilder]", "Inställningar", "Ekonomi"] and win.tabs.page_num(first) == 2, names()
drag(first.head, 4)
assert names() == ["Ekonomi", "[Bilder]", "Inställningar"], names()
changes = [step for before, step in zip(last, last[1:]) if before != step]
assert len(changes) <= 5, f"tabs jump to and fro while one is moved: {changes}"
print("PASS a tab is moved with the mouse, once past each neighbour")

# ---------------------------------------------------------------- more than there is room for
for _ in range(3):
    win.page("files", HOME / "Musik")
long = win.page("files", HOME / "Dokument" / LONG)
turn()
assert seen(long.head) and long.head.shut.get_mapped() and win.plus.get_mapped()
controls = win.klart_header.maximise_button()
assert win.plus.translate_coordinates(win, 0, 0)[0] < controls.translate_coordinates(win, 0, 0)[0], "+ is beside the controls"
frame("manga")
win.resize(480, 480)
turn(.6)
assert win.klart_header.bar.get_preferred_width()[0] <= 380, "the tabs hold the window open"
for page in win.tabs.get_children():
    win.tabs.set_current_page(win.tabs.page_num(page))
    turn(.15)
    assert seen(page.head) or page.head.get_allocated_width() > strip.scroller.get_allocated_width(), (names(), page.title)
win.tabs.set_current_page(0)
frame("smalt")
place = first.crumbs.get_children()[-1]  # Ekonomi, the end of the path.
x = place.translate_coordinates(strip.scroller, 0, 0)[0]
assert 0 <= x and x + place.get_allocated_width() <= strip.scroller.get_allocated_width() + 1, "the folder itself is in view"
print("PASS more tabs than there is room for scroll, with the one in front in view, also in a narrow window")

while win.tabs.get_n_pages() > 1:
    win.current().head.shut.clicked() if win.tabs.get_n_pages() % 2 else win.close_page(win.current())
    turn(.05)
turn()
assert win.strip.heads().keys() == {win.current()} and not win.plus.get_mapped() and not win.current().head.shut.get_mapped()
print("PASS × and Ctrl + W close, and the last one is alone in the middle again")
del first, second, settings, long, page, place
last.clear()
strip.held = None  # The made-up gesture never says that it ended.
turn()
gc.collect()
left = [type(found).__name__ for found in gc.get_objects() if type(found).__name__ in ("Folder", "Settings", "Head")]
assert len(left) <= 2, f"closed tabs are still in memory: {left}"
print("PASS a closed tab leaves nothing behind")
