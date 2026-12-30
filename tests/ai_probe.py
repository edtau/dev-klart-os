"""An AI answer in a real window: it is followed while its end is in view, and never pulls the person
down who is reading further up. No model and no Ollama. Run only in gui.yml's headless Labwc."""
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time

ROOT = Path(tempfile.mkdtemp(prefix="klart-ai-"))
os.environ["XDG_CONFIG_HOME"] = str(ROOT)
sys.path.insert(0, os.environ.get("KLART_DESKTOP", str(Path(__file__).resolve().parents[1] / "desktop")))
import ui  # noqa: E402
import aiwindow  # noqa: E402
from ui import Gtk  # noqa: E402

app = ui.Session()
app.set_application_id("se.klart.AIProbe")
app.register()
app.hold()


def pump(seconds):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.003)


win = aiwindow.show(app, [])
mode, seen = win.mode, win.scroller.get_vadjustment()
earlier = "\n".join(f"Rad {n} i ett tidigare svar." for n in range(120))
win.turns[mode] = [{"role": "user", "content": "hej"}, {"role": "assistant", "content": earlier},
                   {"role": "user", "content": "en fråga till"}]
win.render()
pump(.3)
win.scroll_down()
pump(.2)


def at_end():
    return seen.get_value() + seen.get_page_size() >= seen.get_upper() - 2


def answer(lines):
    for n in range(lines):
        win.stream(mode, f"Ord i rad {n}.\n")
        pump(.02)


win.busy = True
answer(30)
assert at_end(), "the answer runs out of the window"
seen.set_value(200)  # The person reads further up.
answer(30)
assert seen.get_value() == 200, f"the answer pulls the page to {seen.get_value()}"
win.finish(mode, 0, "\n".join(f"Ord i rad {n}." for n in range(60)))
pump(.6)
assert seen.get_value() == 200, f"the finished answer pulls the page to {seen.get_value()}"
win.turns[mode].append({"role": "user", "content": "och en till"})
win.busy = True
seen.set_value(seen.get_upper())  # Back at the end: it is followed again.
pump(.1)
answer(20)
assert at_end(), "the answer is not followed again"
print("PASS an answer is followed from its end only", flush=True)
win.busy = False
win.destroy()
shutil.rmtree(ROOT)
