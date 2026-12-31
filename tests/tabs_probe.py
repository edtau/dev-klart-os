"""Tabs in the header, in a real window: no row of their own, the one in front is the place itself, + with
one tab too, names there is no room for in a list, no letter cut without a mark, and a tab can be moved,
closed and reached from the keyboard. Run only in gui.yml's headless Labwc (tests/gui.sh)."""
import gc
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import Mock, patch

ROOT = Path(tempfile.mkdtemp(prefix="klart-flikar-"))
HOME = ROOT / "hem"
for name in ("CONFIG", "CACHE", "DATA", "STATE"):
    os.environ[f"XDG_{name}_HOME"] = str(ROOT / name.lower())
os.environ["HOME"] = str(HOME)
LONG = "En mapp med ett mycket långt namn som inte ryms i rubriken"
for name in ("Dokument/Ekonomi/Kvitton 2026", f"Dokument/{LONG}", "Bilder", "Musik"):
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
    return [head.caption.get_text() if head.name.get_mapped() else f"[{head.caption.get_text()}]" for head in win.strip.row()]


def walk(widget):
    yield widget
    if isinstance(widget, Gtk.Container):
        found = []
        widget.forall(found.append)
        for child in found:
            yield from walk(child)


def left(widget):
    """From the header's own edge: the window has its shadow around it."""
    return widget.translate_coordinates(win.klart_header.bar, 0, 0)[0]


def seen(head):
    """Whether all of the tab is in view."""
    return head.get_mapped() and left(head) >= left(win.strip) and \
        left(head) + head.get_allocated_width() <= left(win.strip) + win.strip.get_allocated_width()


def readable():
    """Every word in the header has room for all its letters, or … and the whole of it as a tooltip, and no
    two parts lie over each other. Measured on the words themselves, not on what holds them."""
    words, ends = [], []
    for item in walk(win.klart_header.bar):
        if isinstance(item, Gtk.ComboBox) and item.get_mapped():
            assert item.get_allocated_width() >= item.get_preferred_width()[1], (item.get_active_text(), "is cut")
            words.append(item.get_active_text())
        if not isinstance(item, Gtk.Label) or not item.get_mapped() or not item.get_text():
            continue
        start, wide = left(item), item.get_layout().get_pixel_size()[0]
        assert wide <= item.get_allocated_width(), (item.get_text(), wide, item.get_allocated_width())
        assert 0 <= start and start + item.get_allocated_width() <= win.klart_header.bar.get_allocated_width(), item.get_text()
        if item.get_layout().is_ellipsized():
            tips = [w.get_tooltip_text() or "" for w in (item, item.get_parent(), item.get_parent().get_parent())]
            assert any(item.get_text() in tip for tip in tips), (item.get_text(), "is cut and says nowhere what it is")
        ends.append((start, start + item.get_allocated_width(), item.get_text()))
        words.append(item.get_text() + ("…" if item.get_layout().is_ellipsized() else ""))
    ends.sort()
    for (_a, end, one), (start, _b, other) in zip(ends, ends[1:]):
        assert start >= end - 1, (one, "lies over", other)
    return words


app.open_view(["files"])
turn(.6)
win = app.get_windows()[0]
first = win.current()
first.load(HOME / "Dokument/Ekonomi")
turn()
top = below(first)


def in_the_middle():
    head = win.current().head
    return abs(left(head) + head.get_allocated_width() / 2 - win.klart_header.bar.get_allocated_width() / 2) < 2


assert in_the_middle(), "alone: in the middle of the window"
assert not first.head.shut.get_mapped() and tabstrip.program_names(win.strip)[0].get_mapped()
assert win.plus.get_mapped() and left(win.plus) >= left(first.head) + first.head.get_allocated_width(), "+ is after the place"
assert win.plus.get_tooltip_text() and win.plus.get_accessible().get_name(), "+ says what it does"
frame("en")
win.plus.clicked()
turn()
second = win.current()
assert win.tabs.get_n_pages() == 2 and second.history.path == HOME / "Dokument/Ekonomi", "+ opens a tab beside the only one"
second.load(HOME / "Bilder")
turn()
assert below(second) == top, f"a second tab moved the page from {top} to {below(second)}"
assert names() == ["Ekonomi", "[Bilder]"] and win.plus.get_mapped() and second.head.shut.get_mapped(), names()
assert not any(label.get_mapped() for label in tabstrip.program_names(win.strip)), "the program's name beside tabs"
frame("tva")
print("PASS + stands beside a single tab too, tabs take no row of their own, and the one in front is its place")

start = left(first.head)
settings = win.page("settings")
turn()
assert left(first.head) == start, "a name moved because the tab in front has no ← →"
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
for _ in range(4):
    win.page("files", HOME / "Musik")
long = win.page("files", HOME / "Dokument" / LONG)
turn()
assert seen(long.head) and long.head.shut.get_mapped() and win.strip.rest.get_mapped()
readable()
frame("manga")
away = [head for head in win.strip.row() if not head.get_mapped()]
assert len(away) == win.strip.away and win.strip.rest.get_label().startswith(str(len(away))), (len(away), win.strip.rest.get_label())
assert win.strip.rest.get_accessible().get_name() == win.strip.rest.get_tooltip_text() != "", "the number says what it counts"
with patch.object(tabstrip, "menu") as listed:
    win.strip.rest.clicked()
rows = listed.call_args.args[1]
assert [title for title, _go in rows] == [head.name.get_tooltip_text() for head in away], rows
rows[0][1]()
turn()
assert win.current() is away[0].page and seen(away[0]), "chosen in the list, it is in front and in view"
print("PASS the tabs there is no room for are counted, and reached from the number")

# ---------------------------------------------------------------- every width, one, two and many tabs
WIDTHS = (380, 400, 900)


def only(*pages):
    for page in win.tabs.get_children():
        if page not in pages:
            win.close_page(page)
    win.tabs.set_current_page(win.tabs.page_num(pages[0]))


def each_width(name):
    """{width: the words in the header}, each checked to be whole or marked."""
    out = {}
    for large in (False, True):  # Large: the text of a window that fills a big screen.
        tabstrip.mark(win, "roomy", large)
        for wide in WIDTHS:
            win.resize(wide, 480)
            turn(.2)
            if not large:
                assert win.klart_header.bar.get_allocated_width() == wide, (name, wide, win.klart_header.bar.get_allocated_width())
                assert win.klart_header.bar.get_allocated_height() == 44, (name, wide)
                out[wide] = readable()
                if wide == 380:
                    frame(f"{name}-{wide}")
            else:
                readable()
            assert seen(win.current().head) and any(w.get_mapped() for w in walk(win.current().head.place)), (name, wide)
    tabstrip.mark(win, "roomy", False)
    return out


each_width("mapp-manga")
settings = next(page for page in win.tabs.get_children() if page.kind == "settings")
win.tabs.set_current_page(win.tabs.page_num(settings))
turn()
words = each_width("installningar-manga")
assert "Skrivbord" in words[380] and "Skrivbord" in words[400] and "Inställningar" in words[900], words
assert not win.plus.get_mapped() or win.klart_header.bar.get_allocated_width() == 900
only(settings, first)
words = each_width("installningar-tva")
assert "Skrivbord" in words[380] and "1 ▾" in words[380] and "Ekonomi" in words[900], words
only(settings)
words = each_width("installningar-en")
assert "Skrivbord" in words[380] and win.plus.get_mapped(), words
first = win.page("files", HOME / "Dokument/Ekonomi/Kvitton 2026")
second = win.page("files", HOME / "Bilder")
turn()
only(first, second)
words = each_width("mapp-tva")
assert words[900][:7] == ["Hem", "›", "Dokument", "›", "Ekonomi", "›", "Kvitton 2026"], words
assert any(word.startswith("Kvitton") for word in words[380]) and "1 ▾" in words[380], words
only(first)
words = each_width("mapp-en")
assert words[380][:3] == ["…", "›", "Kvitton 2026"], ("the way there gives way to …, the folder does not", words)
assert first.crumbs.name.get_tooltip_text() is None, "with room for all of it there is nothing to add"
assert in_the_middle() and win.plus.get_mapped()
win.resize(380, 480)
turn(.4)
assert first.crumbs.name.get_tooltip_text() == str(HOME / "Dokument/Ekonomi/Kvitton 2026")
assert not win.plus.get_mapped() and not first.forward.get_mapped() and first.back.get_mapped() == (len(first.history.paths) > 1)
win.key(win, Mock(keyval=Gdk.KEY_t, state=Gdk.ModifierType.CONTROL_MASK))
turn()
assert win.tabs.get_n_pages() == 2, "without + Ctrl + T still opens a tab"
only(first)
turn()
first.edit_address()
turn()
assert first.address.get_mapped() and seen(first.head) and first.address.get_allocated_width() > 60, "the address can be typed in"
first.reset_address()
first.load(HOME / "Dokument" / LONG)
turn(.4)
words = each_width("mapp-lang")
assert any(word.startswith("En mapp") and word.endswith("…") for word in words[380]) and LONG in words[900], words
win.resize(900, 720)
first.load(HOME / "Dokument/Ekonomi")
turn(.4)
second = win.page("files", HOME / "Bilder")
print("PASS at 380, 400 and 900 with one, two and many tabs no letter is cut without …, and + gives way first")

while win.tabs.get_n_pages() > 1:
    win.current().head.shut.clicked() if win.tabs.get_n_pages() % 2 else win.close_page(win.current())
    turn(.05)
turn()
assert win.strip.heads().keys() == {win.current()} and win.plus.get_mapped() and not win.current().head.shut.get_mapped()
print("PASS × and Ctrl + W close, and the last one is alone in the middle again")
del first, second, settings, long, away, rows, listed
last.clear()
strip.held = None  # The made-up gesture never says that it ended.
turn()
gc.collect()
left = [type(found).__name__ for found in gc.get_objects() if type(found).__name__ in ("Folder", "Settings", "Head")]
assert len(left) <= 2, f"closed tabs are still in memory: {left}"
print("PASS a closed tab leaves nothing behind")
