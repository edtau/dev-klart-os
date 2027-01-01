"""Sök in real windows: the panel opens over a window with the keyboard in it, answers letter by letter,
never moves its field, opens what is picked, and has another search in reserve. Run only in gui.yml's
headless Labwc (tests/gui.sh)."""
import atexit
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import Mock, patch

ROOT = Path(tempfile.mkdtemp(prefix="klart-sok-"))
HOME = ROOT / "hem"
for name in ("CONFIG", "CACHE", "DATA", "STATE"):
    os.environ[f"XDG_{name}_HOME"] = str(ROOT / name.lower())
os.environ["HOME"] = str(HOME)
(ROOT / "data/applications").mkdir(parents=True)
(ROOT / "data/applications/prov.desktop").write_text(
    f"[Desktop Entry]\nType=Application\nName=Provprogram\nKeywords=specialord;\nMimeType=text/plain;\n"
    f"Exec=sh -c 'echo \"$1\" >> {ROOT}/opened' sh %f\n")
(ROOT / "config").mkdir()
(ROOT / "config/mimeapps.list").write_text("[Default Applications]\ntext/plain=prov.desktop\n")
for name in ("Dokument/Årsredovisning.txt", "Dokument/Ekonomi/Budget 2027.txt", "Dokument/Ekonomi/Budget 2026.txt",
             *[f"Bilder/bild {n}.jpg" for n in range(1, 31)]):
    (HOME / name).parent.mkdir(parents=True, exist_ok=True)
    (HOME / name).write_text(name)
sys.path.insert(0, os.environ.get("KLART_DESKTOP", str(Path(__file__).resolve().parents[1] / "desktop")))
import design  # noqa: E402
import findex  # noqa: E402
import search  # noqa: E402
import ui  # noqa: E402
from ui import Gtk  # noqa: E402

app = ui.Session()
app.set_application_id("se.klart.SokProbe")
app.register()
app.hold()
ui.use_style()
index = findex.index_path(HOME)
findex.write(index, findex.scan([HOME])[0])
# A keyboard that stays: headless Labwc has none, and the first key of a new one may be lost.
keyboard = subprocess.Popen(["wtype", "-s", "600000", "-k", "Shift_R"], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
atexit.register(keyboard.kill)


def pump(done, seconds=5):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if done():
            return True
        time.sleep(.004)
    return done()


def press(*keys):
    sent = subprocess.Popen(["wtype", *keys, "-k", "Shift_R"])
    assert pump(lambda: sent.poll() is not None), "wtype did not finish"
    pump(lambda: False, .06)


def rows():
    return [row.name.get_text() for row in panel.rows if row.get_visible()]


def current():
    return [row.name.get_text() for row in panel.rows if row.get_visible() and row.get_style_context().has_class("current")]


def frame(name):
    pump(lambda: False, .15)
    if os.path.isdir("evidence"):
        subprocess.call(["grim", f"evidence/sok-{name}.png"])  # Not run(): a test replaces it.


front = app.window("files", HOME)
pump(lambda: front.is_active(), 3)
start = time.monotonic()
app.open_view(["search"])
panel = app.sok
assert pump(panel.window.get_mapped), "the panel is shown"
print(f"METRIC sok_panel_forsta_ms {(time.monotonic() - start) * 1000:.0f}", flush=True)
assert pump(lambda: panel.active and not panel.loading), "the panel has the keyboard, and the names are read"
assert rows()[:3] == ["Utforskaren", "Terminal", "Anteckningar"] and len(rows()) == design.HITS, rows()
assert current() == ["Utforskaren"]
assert panel.hint.get_visible() and panel.hint.get_text().startswith("Sök program"), "what can be typed is said"
frame("tom")
print("PASS Sök opens over the window in front, with KLART's own and the keyboard in the field")

# ---------------------------------------------------------------- the answer
field = panel.entry.translate_coordinates(panel.window, 0, 0)
margin = panel.layer.get_margin(panel.window, panel.layer.Edge.TOP)
tall = panel.window.get_allocated_height()
press("arsr")
assert panel.entry.get_text() == "arsr" and rows() == ["Årsredovisning.txt"], (panel.entry.get_text(), rows())
assert pump(lambda: panel.window.get_allocated_height() < tall), "as high as its answer"
assert panel.entry.translate_coordinates(panel.window, 0, 0) == field
assert panel.layer.get_margin(panel.window, panel.layer.Edge.TOP) == margin, "the field stays where it is"
assert panel.rows[0].note.get_text() == "Dokument" and not panel.hint.get_visible()
frame("traff")
panel.entry.set_text("bugdet")
assert rows() == ["Budget 2026.txt", "Budget 2027.txt"], rows()
panel.entry.set_text("specialord")
assert rows() == ["Provprogram"], rows()
panel.entry.set_text("finns inte alls")
assert rows() == [] and panel.silence.get_visible() and "?" in panel.silence.get_text()
frame("inget")
panel.entry.set_text("? hur byter jag skrivare")
assert rows() == ["Fråga AI"] and not panel.silence.get_visible()
print("PASS answers for each letter: without dots, with a slip, by another word, none, and a question to the AI")

# ---------------------------------------------------------------- the keys
panel.entry.set_text("bild ")
seen = panel.found
assert len(seen) > design.HITS
press("-k", "Down")
assert panel.selected == 1 and current() == [seen[1].title]
press("-k", "Page_Down")
assert panel.selected == 1 + design.HITS and current() == [seen[1 + design.HITS].title], "the list follows the marked row"
press("-k", "Up", "-k", "Page_Up")
assert panel.selected == 0 and rows()[0] == seen[0].title
press("-k", "Up")
assert panel.selected == len(seen) - 1, "around at the top"
press("-k", "Tab")
assert panel.selected == 0
press("-k", "Escape")
assert pump(lambda: not panel.is_open()), "Esc closes"
assert pump(front.is_active, 3), "the window in front has the keyboard again"
print("PASS ↑ ↓, Page Up and Down, Tab and Esc")

# ---------------------------------------------------------------- what is opened
app.open_view(["search"])
assert pump(lambda: panel.active)
press("2027", "-k", "Return")  # Typed and sent before the names may have been read.
assert pump(lambda: (ROOT / "opened").exists() and (ROOT / "opened").read_text()), "Enter opens the file"
assert (ROOT / "opened").read_text() == str(HOME / "Dokument/Ekonomi/Budget 2027.txt") + "\n"
assert not panel.is_open()
memory = search.memory_path()
assert "Budget 2027.txt" in memory.read_text() and memory.stat().st_mode & 0o777 == 0o600
app.open_view(["search"])
assert pump(lambda: panel.active and not panel.loading)
assert rows()[0] == "Budget 2027.txt", "what was opened last, first"
panel.entry.set_text("budget")
assert rows()[0] == "Budget 2027.txt", "what is opened often comes before its equal"
with patch.object(app, "asked") as asked:
    press("-M", "ctrl", "-k", "Return", "-m", "ctrl")
    asked.assert_called_once_with(["files", str(HOME / "Dokument/Ekonomi")])
app.open_view(["search"])
assert pump(lambda: panel.active and not panel.loading)
panel.entry.set_text("arsr")
(HOME / "Dokument/Årsredovisning.txt").unlink()
press("-k", "Return")
assert panel.is_open() and rows() == [] and panel.silence.get_visible(), "a file that has gone is said, not opened"
with patch.object(app, "asked") as asked:
    panel.entry.set_text("? vad är klockan")
    press("-k", "Return")
    asked.assert_called_once_with(["ai", str(HOME), "?vad är klockan"])
assert "klockan" not in memory.read_text(), "a question is never remembered"
print("PASS Enter opens with the usual program, Ctrl + Enter shows the folder, a file that has gone is said, ? asks the AI")

# ---------------------------------------------------------------- what is open already
app.desktop = ui.Switcher()
desk = app.desktop
other = [subprocess.Popen(["foot", "--title", name, "sleep", "60"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
         for name in ("Budget 2026.txt - Provprogram",)]
assert pump(lambda: any(w.get_name() == "Budget 2026.txt - Provprogram" for w in desk.windows())), "the other window"
front.present()
assert pump(lambda: desk.front() is not None and "Budget" not in desk.front().get_name(), 3), desk.front()
(ROOT / "opened").unlink()
app.open_view(["search"])
assert pump(lambda: panel.active and not panel.loading)
panel.entry.set_text("budget 2026")
assert rows() == ["Budget 2026.txt"], rows()  # One row for the file and its window.
assert panel.rows[0].note.get_text().startswith("öppen  ·  Super + "), panel.rows[0].note.get_text()
frame("oppen")
press("-k", "Return")
assert pump(lambda: desk.front() is not None and "Budget 2026" in desk.front().get_name(), 3), "Enter goes to the window"
assert not (ROOT / "opened").exists(), "and does not open the file again"
assert app.change(titles=False)
app.open_view(["search"])
assert pump(lambda: panel.active and not panel.loading)
panel.entry.set_text("budget 2026")
assert panel.rows[0].note.get_text() == "Dokument/Ekonomi", "window titles kept to themselves"
panel.close()
app.change(titles=True)
for proc in other:
    proc.terminate()
app.desktop = None
front.present()
pump(front.is_active, 3)
print("PASS an open file is one row, and Enter goes to its window instead of opening it again")

# ---------------------------------------------------------------- Fortsätt
import resume  # noqa: E402
app.desktop = ui.Switcher()
app.desk = resume.Desk(app)  # What the desktop has: it opens the work (tests/thread_probe.py tries the places).
page = front.page("files")
page.load(HOME / "Dokument/Ekonomi")
assert pump(lambda: page.history.path == HOME / "Dokument/Ekonomi")
(ROOT / "opened").unlink(missing_ok=True)
page.open_path("Budget 2026.txt")  # Opened in Utforskaren, the other one in Sök earlier.
assert pump(lambda: (ROOT / "opened").exists())
(ROOT / "opened").unlink()
app.open_view(["search"])
assert pump(lambda: panel.active and not panel.loading)
panel.entry.set_text("ekonomi")
assert "project" not in [item.kind for item in panel.found], "never unless asked for"
panel.entry.set_text("fortsätt")
assert rows()[0] == "Ekonomi" and panel.rows[0].note.get_text() == "Budget 2026.txt, Budget 2027.txt", (rows(), panel.rows[0].note.get_text())
frame("fortsatt")
press("-k", "Return")
both = {str(HOME / f"Dokument/Ekonomi/Budget {year}.txt") for year in (2026, 2027)}
assert pump(lambda: (ROOT / "opened").exists() and set((ROOT / "opened").read_text().split("\n")) - {""} == both), "both files again"
with patch.object(app, "asked") as asked:
    app.open_view(["search"])
    assert pump(lambda: panel.active and not panel.loading)
    panel.entry.set_text("fortsätt eko")
    press("-M", "ctrl", "-k", "Return", "-m", "ctrl")
    asked.assert_called_once_with(["files", str(HOME / "Dokument/Ekonomi")])
print("PASS fortsätt opens the latest project's files again, from Sök and Utforskaren both, and only when it is typed")

app.desk.open_things = lambda: []  # The next ones have no desktop, and its program opens no window.
app.desktop = app.desk = None

# ---------------------------------------------------------------- Ström, its question, and the menu
def hinted():
    return panel.hint.get_text()


with patch.object(app, "end_with") as ended:
    start = time.monotonic()
    app.open_view(["power"])
    assert pump(panel.window.get_mapped)
    print(f"METRIC strom_ms {(time.monotonic() - start) * 1000:.0f}", flush=True)
    assert pump(lambda: panel.active), "Ström has the keyboard"
    assert rows() == ["Vänteläge", "Logga ut", "Starta om", "Stäng av"] and hinted().startswith("Ström"), (rows(), hinted())
    assert panel.entry.translate_coordinates(panel.window, 0, 0) == field, "in the same place as Sök"
    assert panel.layer.get_margin(panel.window, panel.layer.Edge.TOP) == margin
    frame("strom")
    press("stä")
    assert rows() == ["Stäng av", "Starta om"], rows()  # The dots tell them apart.
    press("-k", "Return")
    assert rows() == ["Avbryt", "Stäng av"] and hinted() == "Stäng av?" and current() == ["Avbryt"], (rows(), hinted())
    frame("strom-fraga")
    press("-k", "Return")
    assert not panel.is_open() and not ended.called, "Enter twice by mistake turns nothing off"
    app.open_view(["power", "Starta om"])  # Chosen in Sök: only the question is left.
    assert pump(lambda: panel.active) and rows() == ["Avbryt", "Starta om"], rows()
    press("-k", "Down", "-k", "Return")
    assert not panel.is_open(), "closed before it is done"
    ended.assert_called_once_with(("systemctl", "reboot"))
    app.open_view(["logout"])
    assert pump(lambda: panel.active) and hinted() == "Logga ut?" and rows() == ["Avbryt", "Logga ut"]
    press("-k", "Escape")
    assert pump(lambda: not panel.is_open()) and ended.call_count == 1
    app.open_view(["power", "Vänteläge"])  # Nothing is lost by it, so nothing is asked.
    assert not panel.is_open() and ended.call_args.args[0] == ("systemctl", "suspend")
app.open_view(["meny"])
assert pump(lambda: panel.active) and rows()[:3] == ["Sök …", "Utforskaren", "Program"] and hinted() == "Meny"
assert rows()[-1] == "Ström …", f"the menu is not shown whole: {rows()}"
assert pump(lambda: panel.window.get_allocated_height() > tall), "the panel has not grown"
screen = panel.window.get_display().get_monitor(0).get_geometry().height
assert margin + panel.window.get_allocated_height() <= screen, \
    f"the panel reaches below the screen: {margin} + {panel.window.get_allocated_height()} of {screen}"
assert panel.layer.get_margin(panel.window, panel.layer.Edge.TOP) == margin, "and still in the same place"
frame("meny")
app.open_view(["meny"])
assert not panel.is_open(), "Super + Escape once more closes it"
with patch.object(app, "asked") as asked:
    app.open_view(["meny"])
    assert pump(lambda: panel.active)
    press("inst", "-k", "Return")
    asked.assert_called_once_with(["settings"])
app.open_view(["meny"])
press("-k", "Up", "-k", "Return")
assert pump(lambda: panel.is_open() and rows() == ["Vänteläge", "Logga ut", "Starta om", "Stäng av"], 2), "the last one is Ström"
pump(lambda: False, .6)
assert panel.is_open() and panel.active, "one list after another stays open, with the keyboard"
press("st")
assert rows() == ["Starta om", "Stäng av"], rows()
app.open_view(["search"])
assert pump(lambda: panel.active and not panel.loading) and hinted().startswith("Sök program") and len(rows()) == design.HITS == panel.room, \
    "Super + Mellanslag goes on to Sök"
panel.close()
with patch.object(panel, "offer", side_effect=RuntimeError("prov")), patch.object(ui.subprocess, "Popen") as started:
    assert app.open_view(["power", "Stäng av"]) == 0
    assert started.call_args.args[0] == ["klart", "power", "Stäng av"] and started.call_args.kwargs["env"]["KLART_RESERV"] == "1"
app.sok = panel
print("PASS Ström, its question with Avbryt first, and the menu come in Sök's place, with fuzzel in reserve")

# Stäng av asks the windows first, as Logga ut does. One that stays: nothing ends, and it is said.
import leave  # noqa: E402


def program(name, closes):
    window = Mock(get_name=lambda: name)
    window.close.side_effect = lambda *_: closes and open_now.remove(window)
    return window


open_now = [program("Brev.odt - Writer", True)]
app.desktop = Mock(windows=lambda: list(open_now))
with patch.object(ui.subprocess, "run", return_value=Mock(returncode=0)) as ran, patch.object(leave, "PATIENCE", 400):
    app.end_with(("systemctl", "poweroff"))
    assert pump(lambda: ran.called) and ran.call_args.args[0] == ("systemctl", "poweroff") and not open_now
    ran.reset_mock()
    open_now[:] = [program("Budget.ods - Calc", False), program("Brev.odt - Writer", True)]
    app.end_with(("systemctl", "reboot"))
    assert pump(lambda: app.stay_word is not None and app.stay_word.window is not None), "nothing says why the computer stays on"
    assert len(open_now) == 1 and not ran.called, "it ended over a window that would not close"
    app.desktop.order.show.assert_called_once_with(open_now[0])
    frame("strom-kvar")
    app.open_view(["power", "Starta om"])
    assert hinted() == "Starta om?  ·  Budget.ods är kvar" and rows() == ["Avbryt", "Starta om"], hinted()
    frame("strom-anda")
    panel.pick(1)
    assert pump(lambda: ran.called) and ran.call_args.args[0] == ("systemctl", "reboot"), "asked for again, it ends anyway"
    ran.reset_mock()
    app.stayed = (open_now[0], app.stayed[1] - 121)
    app.open_view(["power", "Starta om"])
    assert hinted() == "Starta om?", "an old answer is not remembered"
    pump(lambda: False, .5)  # Seen before it closes, as by a person: Labwc 0.8 else leaves the keyboard with it.
    panel.close()
app.stay_word.hide()
app.desktop = None
print("PASS Stäng av and Starta om ask the windows first, and end anyway only when asked again")

# ---------------------------------------------------------------- the first start's one button
def first_start():
    """The sheet, shown. Not is_active(): with no keyboard but wtype's own nothing has the focus between keys."""
    shown = app.welcome()
    assert pump(lambda: shown.get_mapped() and shown.get_focus() is shown.start, 3), "its one button has the keyboard"
    pump(lambda: False, .5)
    return shown


pump(lambda: False, .5)
assert not panel.is_open() and first_start().start.get_label() == "Öppna Sök"
frame("valkommen")
press("-k", "Return")
assert pump(lambda: panel.is_open() and panel.choice is None and panel.active), "Enter opens Sök with the keyboard in it"
press("ström")
assert panel.entry.get_text() == "ström" and rows()[0] == "Ström", (panel.entry.get_text(), rows())
frame("fran-valkommen")
with patch.object(app, "end_with") as ended:
    press("-k", "Return")
    assert pump(lambda: panel.active and hinted().startswith("Ström")) and rows()[0] == "Vänteläge" and not ended.called, \
        "Ström is opened, and nothing in it is chosen"
    panel.close()
# Whoever does not read Swedish finds English here, and Öppna Sök is still first for the keyboard.
swedish = first_start()
words = [child for child in swedish.start.get_parent().get_children()[0].get_children()]
assert [word.get_label() for word in words] == ["English"], [word.get_label() for word in words]
words[0].clicked()
assert pump(lambda: any(getattr(win, "welcome", False) and win is not swedish for win in app.get_windows()), 3)
english = next(win for win in app.get_windows() if getattr(win, "welcome", False))
assert english.get_title() == "Welcome to KLART" and english.start.get_label() == "Open Search"
frame("first-start")
english.start.get_parent().get_children()[0].get_children()[0].clicked()  # Svenska, back again.
assert pump(lambda: any(getattr(win, "welcome", False) and win is not english for win in app.get_windows()), 3)
assert next(win for win in app.get_windows() if getattr(win, "welcome", False)).start.get_label() == "Öppna Sök"
pump(lambda: False, .5)
press("-k", "Escape")
assert pump(lambda: not any(getattr(win, "welcome", False) for win in app.get_windows())) and not panel.is_open(), \
    "Esc leaves the desktop as it is"
print("PASS the first start opens Sök with the keyboard in it, and Ström is a place and not a deed")

# ---------------------------------------------------------------- settings, once more, and in reserve
assert app.change(search_memory=False) and not memory.exists(), "off: nothing is kept"
app.open_view(["search"])
assert pump(lambda: panel.active and not panel.loading) and rows()[0] == "Utforskaren"
assert app.change(theme="c64")
pump(lambda: False, .2)
frame("c64")
app.change(theme="", search_memory=True)
app.open_view(["search"])
assert pump(lambda: not panel.is_open()), "Super + Mellanslag again closes it"
assert app.change(index_files=False)
app.open_view(["search"])
assert pump(lambda: panel.active and not panel.loading)
panel.entry.set_text("budget")
assert not any(item.path for item in panel.found), "no files when they are not searched"
panel.close()
panel.let_go()
assert panel.files is None and panel.engine is None, "the names are let go of"
times = []
app.change(index_files=True)
for _ in range(8):
    start = time.monotonic()
    app.open_view(["search"])
    assert pump(panel.window.get_mapped)
    times.append((time.monotonic() - start) * 1000)
    pump(lambda: panel.active and not panel.loading)
    panel.close()
    pump(lambda: False, .05)
print(f"METRIC sok_panel_ms {sorted(times)[len(times) // 2]:.0f}", flush=True)
with patch.object(panel, "toggle", side_effect=RuntimeError("prov")), patch.object(ui.subprocess, "Popen") as started:
    assert app.open_view(["search"]) == 0
    assert started.call_args.args[0] == ["klart", "search"] and started.call_args.kwargs["env"]["KLART_RESERV"] == "1"
assert app.sok is None, "a new panel next time"
print("PASS the memory and the file search can be turned off, themes, once more closes, and fuzzel is in reserve")
