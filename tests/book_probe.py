"""Boken in a real window: a manuscript is opened and read by a model of the test's own, paused and gone on with,
its suggestions are answered from the keyboard, and the copy is saved beside it. Nothing is asked of the internet.
Run only in gui.yml's headless Labwc (tests/gui.sh)."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch

ROOT = Path(tempfile.mkdtemp(prefix="klart-bok-"))
for name in ("CONFIG", "CACHE", "DATA", "STATE"):
    os.environ[f"XDG_{name}_HOME"] = str(ROOT / name.lower())
os.environ["HOME"] = str(ROOT / "hem")
(ROOT / "hem/Dokument").mkdir(parents=True)
sys.path.insert(0, os.environ.get("KLART_DESKTOP", str(Path(__file__).resolve().parents[1] / "desktop")))
sys.path.insert(1, str(Path(__file__).resolve().parent))
import ai  # noqa: E402

ai.read_hardware = lambda *args: ai.Hardware(15.6, 8, False, 90.0, "AMD FX-8350", [])
import bookapp  # noqa: E402
import bookjob  # noqa: E402
import create  # noqa: E402
import manuscript  # noqa: E402
import ui  # noqa: E402
from ui import Gdk, Gtk  # noqa: E402
from test_book import heading, writer  # noqa: E402

create.cores = lambda *args: 4
FAULT = re.compile(r"\{([^|]+)\|([^}]+)\}")
MARKED = [part.strip() for part in (Path(__file__).resolve().parent / "prov/kapitel.txt").read_text().split("\n\n") if part.strip()]
RIGHT = {FAULT.sub(r"\1", part): FAULT.sub(r"\2", part) for part in MARKED}


class Model:
    """Ollama with a model that knows this chapter, and takes a moment for every reading."""
    here, pace, readings = set(), .15, None  # readings: how many it does before it waits to be paused. None: all.

    def version(self):
        return "1"

    def has(self, name):
        return name in self.here

    def pull(self, name, progress, _cancelled):
        for n in range(5):
            progress(n, 4, "")
            time.sleep(.03)
        self.here.add(name)

    def chat(self, _model, messages, cancelled=lambda: False, **_more):
        until = time.monotonic() + self.pace
        while (time.monotonic() < until or Model.readings == 0) and not cancelled():
            time.sleep(.01)
        if Model.readings:
            Model.readings -= 1
        return "\n\n".join(RIGHT.get(part, part) for part in messages[-1]["content"].split("\n\n"))


ai.Ollama = Model
bookapp.LOOK = 1
bookapp.Window.is_active = lambda self: True  # Headless: no one has the keyboard.
bookjob.start = lambda: ((bookjob.place() / "paus").unlink(missing_ok=True), threading.Thread(target=bookjob.work, daemon=True).start())


def turn(seconds=.3):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.004)


def wait(check, what, seconds=20):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        turn(.03)
        if check():
            return
    raise AssertionError(what)


def frame(name):
    turn(.4)
    if os.path.isdir("evidence"):
        subprocess.run(["grim", f"evidence/bok-{name}.png"], check=False)


def press(win, key, state=0):
    return win.key(win, type("Key", (), {"keyval": key, "state": Gdk.ModifierType(state)})())


def sound(win):
    """Nothing is cut and nothing stands outside the window."""
    for each in (win.name, win.about, win.how, win.now, win.left, win.note, win.sentence):
        if each.get_mapped():
            assert not each.get_layout().is_ellipsized(), each.get_text()
            assert each.get_allocated_width() <= win.get_allocated_width(), each.get_text()


app = ui.Session()
app.set_application_id("se.klart.BookProbe")
app.register()
app.hold()
ui.use_style()
book = writer(ui.HOME / "Dokument/Huset vid kajen.odt", heading("Regnet", ".odt"), *list(RIGHT)[:9], heading("Breven", ".odt"), *list(RIGHT)[9:])
original = book.read_bytes()

win = bookapp.show(app)
wait(lambda: win.is_visible(), "the window")
assert not win.begin_button.get_visible() and "medan du sover" in win.name.get_text()
frame("valj")
win.open(str(book))
wait(lambda: win.has is False, "the document")
assert win.about.get_text().endswith("på den här datorn") and "488 ord" in win.about.get_text().replace("\u00a0", " "), win.about.get_text()
assert win.begin_button.get_label() == "Hämta Gemma 4 mellan · 6,6 GB", win.begin_button.get_label()
frame("hamta")
win.begin_button.clicked()
wait(lambda: win.has, "the model")
assert win.begin_button.get_label() == "Börja" and win.which.get_label() == "Hela boken  ▾"
win.chapter = "Breven"
win.show_before()
assert "Breven" in win.which.get_label() and "488" not in win.about.get_text()
win.chapter = ""
win.show_before()
sound(win)
frame("fore")
print("PASS a manuscript is opened: its words, the time it takes here, its chapters, and the model it needs")

Model.readings = 1  # A slow computer looks at the window seldom: the second reading waits until it has been seen.
win.begin_button.clicked()
wait(lambda: "Läser Regnet" in win.now.get_text() and win.job.count(), "the reading does not show")
assert "förslag" in win.left.get_text() and "kvar" in win.left.get_text(), win.left.get_text()
sound(win)
frame("laser")
win.rest.clicked()
wait(lambda: not bookjob.alive(), "the pause")
win.show_meanwhile()
assert win.now.get_text() == "Pausad" and win.rest.get_label() == "Fortsätt", win.now.get_text()
before = bookjob.Job.latest().count()
win.destroy()
turn()
win = bookapp.show(app)
turn()
assert win.now.get_text() == "Pausad" and win.job.count() == before
Model.pace, Model.readings = .05, None
win.rest.clicked()
wait(lambda: win.now.get_text() == "Boken är läst", "the end")
assert win.job.count() == 18 and win.go.get_label() == "Gå igenom förslagen" and not win.rest.get_visible(), win.job.count()
frame("last")
print("PASS it is read, paused, found again in a new window, and read to its end")

win.go.clicked()
turn()
assert win.pages.get_visible_child_name() == "review" and win.count.get_text() == "1 av 18" and win.where.get_text() == "Regnet"
assert "regn kappan regnkappan" in win.sentence.get_text(), win.sentence.get_text()
sound(win)
frame("forslag")
press(win, Gdk.KEY_Return)
assert win.count.get_text() == "2 av 18"
press(win, Gdk.KEY_Delete)
press(win, Gdk.KEY_Left)
assert win.count.get_text() == "2 av 18" and win.where.get_text() == "Regnet · hoppas över", win.where.get_text()
press(win, Gdk.KEY_Return)
assert win.count.get_text() == "3 av 18"
press(win, Gdk.KEY_Escape)
assert win.pages.get_visible_child_name() == "meanwhile" and win.go.get_label() == "Gå igenom förslagen"
win.go.clicked()
turn()
assert win.count.get_text() == "3 av 18", "it goes on where it was"
press(win, Gdk.KEY_F2)
turn()
assert win.own.get_visible() and win.own.get_text() == "köksbordet" and not press(win, Gdk.KEY_Return), "the field has the keys"
frame("egen")
press(win, Gdk.KEY_Escape)
assert not win.own.get_visible() and win.count.get_text() == "3 av 18"
press(win, Gdk.KEY_F2)
win.own.set_text("bordet")
win.own.activate()
press(win, Gdk.KEY_Left)
assert "kök bordet bordet" in win.sentence.get_text() and win.where.get_text() == "Regnet · tas med", win.sentence.get_text()
press(win, Gdk.KEY_Delete)
for _ in range(15):
    press(win, Gdk.KEY_Return)
turn()
assert win.now.get_text() == "Boken är genomgången" and "17 tas med" in win.left.get_text(), (win.now.get_text(), win.left.get_text())
frame("genomgangen")
print("PASS the suggestions are answered with Enter and Delete, one after the other, and back with the left arrow")

win.go.clicked()
wait(lambda: win.saved, "the copy")
turn()
assert win.saved == book.with_name("Huset vid kajen rättad.odt") and book.read_bytes() == original
wanted = [RIGHT[text] for text in RIGHT]
there = [text for text in manuscript.Manuscript(win.saved).paragraphs if text not in ("Regnet", "Breven")]
different = [(a, b) for a, b in zip(there, wanted) if a != b]
assert len(different) == 1 and "kök bordet" in different[0][0], different
sound(win)
frame("sparad")
with patch.object(bookapp, "launch") as launched:
    win.go.clicked()
assert launched.call_args.args[1:] == ("xdg-open", str(win.saved))
win.stop.clicked()
turn()
assert win.pages.get_visible_child_name() == "before" and bookjob.Job.latest() is None
print("PASS the copy has every yes and no no, the manuscript is the same byte for byte")

# The same in the dark and in a narrow window.
ui.PREFS.change(theme="", dark=True) if "dark" in ui.P else None
ui.use_style()
win.open(str(book))
wait(lambda: win.book is not None, "once more")
win.begin_button.clicked()
wait(lambda: win.now.get_text() == "Boken är läst", "once more to the end")
win.resize(440, 520)
win.go.clicked()
turn()
sound(win)
frame("smal")
win.destroy()
print("PASS in a narrow window too")
