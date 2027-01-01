"""Prova datorn in a real window: what the computer does alone, the keys it asks for, the questions, and the report.
The keys are stood in for by what they do to the window: the real ones are for the person. Run only in gui.yml's
headless Labwc (tests/gui.sh)."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(tempfile.mkdtemp(prefix="klart-prov-"))
DESKTOP = Path(os.environ.get("KLART_DESKTOP", str(Path(__file__).resolve().parents[1] / "desktop")))
sys.path.insert(0, str(DESKTOP))
import selftest  # noqa: E402
import xdg  # noqa: E402

home = selftest.make_home(ROOT / "hem", {"language": "sv", "glass": True}, [DESKTOP / f"{n}" for n in ("gryning.png", "kvall.jpg", "natt.jpg", "fjall.jpg")])
known = {"documents": str(ROOT / "Dokument"), "state": str(ROOT / "state"), "home": str(home), "own": {"HOME": os.environ.get("HOME")}}
os.environ.update(xdg.another_home(home), KLART_PROV=json.dumps(known))
import selftestapp  # noqa: E402
from selftestapp import Gdk, Gtk, Window  # noqa: E402
import rest  # noqa: E402
import sound  # noqa: E402

locked = [False]
rest.locked = lambda: locked[0]
selftest.at_rest = lambda: (selftest.YES, "400 MiB")  # Eight quiet seconds are for a real computer.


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
    raise AssertionError(f"{what}: {win.heading.get_text()!r}, {win.step}")


def frame(name):
    turn(.4)
    if os.path.isdir("evidence"):
        subprocess.run(["grim", f"evidence/prov-{name}.png"], check=False)


def step(name):
    wait(lambda: win.step and win.step.key == name, "the step " + name)


app = selftestapp.session()
app.hold()
win = Window(app, known)
wait(win.get_visible, "the window")
frame("valkommen")
win.first.clicked()
wait(lambda: win.trial and win.get_visible() and "din tur" in win.heading.get_text(), "what it does alone", 180)
results = win.trial.results
bad = {key: result.said for key, result in results.items() if result.state == selftest.NO}
assert set(bad) <= {"grafik", "nat", "aisvar"}, bad  # No graphics card, network or good model is promised here.
assert list(results) == [one.key for one in selftest.ALONE]
pictures = [Path(path) for result in results.values() for path, _caption in result.pictures]
assert len(pictures) >= 12 and all(path.stat().st_size > 5000 for path in pictures), pictures
frame("din-tur")
assert not win.trial.stage.words, "still says that nothing may be touched"
print(f"PASS the computer tries itself: {selftest.summary(results)}, {len(pictures)} pictures")

win.first.clicked()
step("bokstaver")
win.entry.set_text("å ä ")
turn(.2)
assert win.step.key == "bokstaver"
frame("tangent")
win.entry.set_text("å ä ö")
step("super_e")
win.press(1)  # Hoppa över: no desktop runs here.
step("super_sok")
win.press(1)
step("halva")
area = win.trial.monitor().get_geometry()
size = win.get_size()
win.resize(area.width // 2, area.height)
wait(lambda: "↓" in win.heading.get_text(), "half the screen")
win.resize(*size)
step("hela")
win.fullscreen()
wait(lambda: "igen" in win.heading.get_text(), "the whole screen")
win.unfullscreen()
step("gomma")
win.press(0)  # Det händer inget.
step("alttab")
assert results["gomma"].state == selftest.NO and results["hela"].state == results["halva"].state == selftest.YES
win.press(1)
volume, heard = [(40, False)], (sound.read, sound.set_volume, sound.set_mute)
sound.read, sound.set_volume, sound.set_mute = lambda *_: volume[0], lambda _d, now: volume.__setitem__(0, (now, False)), lambda *_: None
step("volym")
turn(.3)
volume[0] = (45, False)
step("usb")
assert results["volym"].said == "40 → 45 %" and volume[0] == (40, False), (results["volym"], volume)  # Put back.
sound.read, sound.set_volume, sound.set_mute = heard
win.press(1)
step("ljud")
if os.environ.get("KLART_LJUD"):  # PipeWire runs here, with a sound card of the test's own.
    wait(lambda: "två toner" in win.heading.get_text(), "the tones on their way to the sound card")
    win.press(0)
    assert results["ljud"].state == selftest.YES
    print("PASS the tones reach the sound card, and then the person is asked")
else:  # No sound card: the step answers itself, and a person who skips it just then must not lose the next question.
    wait(lambda: "ljud" in results, "the computer without a sound card")
    win.press(0)
    turn(.6)
step("text")
print("PASS the keys it asks for are seen by what they do, and the volume is put back")

assert win.first.get_label() == "Ja"
frame("fraga")
win.press(0)
step("glaskansla")
win.key(win, type("Key", (), {"keyval": Gdk.KEY_Delete})())
assert win.heading.get_text() == "Vad var fel?" and win.entry.get_visible()
win.entry.set_text("Suddig text")
win.entry.activate()
step("snabbt")
assert results["glaskansla"].said == "Suddig text"
win.press(0)
step("las")
turn(.2)
locked[0] = True
turn(.3)
assert win.step.key == "las"
locked[0] = False
step("vila")
frame("vila")
win.press(1)
wait(lambda: "gick bra" in win.heading.get_text(), "the report", 60)
assert results["las"].state == selftest.YES and results["vila"].state == selftest.SKIPPED
report, = (ROOT / "Dokument/KLART prov").glob("*.pdf")
listed, = (ROOT / "Dokument/KLART prov").glob("*.md")
data, text = report.read_bytes(), listed.read_text()
assert data.startswith(b"%PDF") and data.rstrip().endswith(b"%%EOF") and data.count(b"/DCTDecode") >= 12, len(data)
assert "- [x] Sidopanelerna är lika breda" in text and "- [x] Lösenord vid inloggning" in text and "**Gick inte:** Suddig text" in text
assert "Suddig text" in win.text.get_text()
frame("klar")
print(f"PASS the report: {len(data) // 1024} kB with the list and the pictures, and the list ticked by the line")
win.destroy()
