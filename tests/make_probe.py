"""Pictures and music in real windows: asked for in the AI window and made by an engine of the test's own, which
takes a few moments and paints a real picture. What it needs is offered with its time, the picture grows in the
conversation, is stopped, kept in Bilder, and still made when the window is closed. Nothing is asked of the
internet. Run only in gui.yml's headless Labwc (tests/gui.sh)."""
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(tempfile.mkdtemp(prefix="klart-gora-"))
for name in ("CONFIG", "CACHE", "DATA", "STATE"):
    os.environ[f"XDG_{name}_HOME"] = str(ROOT / name.lower())
os.environ["HOME"] = str(ROOT / "hem")
(ROOT / "hem").mkdir()
sys.path.insert(0, os.environ.get("KLART_DESKTOP", str(Path(__file__).resolve().parents[1] / "desktop")))
import ai  # noqa: E402
import create  # noqa: E402

SOURCE = Path(__file__).resolve().parents[1]
ai.Ollama.__init__.__defaults__ = ("http://127.0.0.1:9", None)  # No Ollama: pictures and music do without it.
ai.start = lambda client, *a, **k: (_ for _ in ()).throw(ai.Unavailable("Ollama svarar inte."))
ai.read_hardware = lambda *args: ai.Hardware(15.6, 16, True, 90.0, "Prov", [])
create.cores = lambda *args: 8
import aimake  # noqa: E402
import aiwindow  # noqa: E402
import modelspage  # noqa: E402
import ui  # noqa: E402
from ui import Gdk, Gtk  # noqa: E402

ENGINE = f"""#!{sys.executable}
import os, sys, time
import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf
args = sys.argv
size = [int(args[args.index(name) + 1]) for name in ("-W", "-H")]
whole = GdkPixbuf.Pixbuf.new_from_file("{SOURCE}/desktop/bakgrunder/sjo-gryning.webp")
steps = int(args[args.index("--steps") + 1])
for n in range(1, steps + 1):
    time.sleep(float(os.environ.get("KLART_PROV_STEG", ".5")))
    small = whole.scale_simple(4 * 2 ** n, 4 * 2 ** n, GdkPixbuf.InterpType.BILINEAR)
    small.savev("steg.del", "png", [], []); os.rename("steg.del", "steg.png")
    sys.stdout.write(f"\\r  |====>    | {{n}}/{{steps}} - 0.5s/it"); sys.stdout.flush()
print()
whole.scale_simple(*size, GdkPixbuf.InterpType.BILINEAR).savev(args[args.index("-o") + 1], "png", [], [])
"""
SINGER = f"""#!{sys.executable}
import sys, time
if "a0.json" in sys.argv[-1]:
    for n in range(1, 9): print(f"[DiT] Step {{n}}/8 t=0.5", flush=True); time.sleep(.05)
    open("a00.mp3", "wb").write((b"\\xff\\xfb\\x94\\x00" + b"\\0" * 380) * 1250)
else:
    open("a0.json", "w").write("{{}}")
"""


def turn(seconds=.3):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.004)


def wait(check, what, seconds=15):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        turn(.03)
        if check():
            return
    said = create.log_file().read_text()[-600:] if create.log_file().exists() else ""
    raise AssertionError((what, said))


def frame(name):
    turn(.4)
    if os.path.isdir("evidence"):
        subprocess.run(["grim", f"evidence/gora-{name}.png"], check=False)


def fetch(kind, progress, cancelled, **_kw):
    """The download, without the internet: the test's engine in its place."""
    for n in range(1, 11):
        progress(n * kind.files[1].size // 10, kind.files[1].size)
        time.sleep(.02)
    engine = create.place(kind, "motor")
    engine.mkdir(parents=True)
    for name, code in (("sd-cli", ENGINE), ("ace-lm", SINGER), ("ace-synth", SINGER)):
        (engine / name).write_text(code)
        (engine / name).chmod(0o755)
    there.add(kind.key)
    return True


there = set()
create.fetch, create.here = fetch, lambda kind: kind.key in there
create.trim = lambda path, until=None: None  # Its silence is all there is.
app = ui.Session()
app.set_application_id("se.klart.MakeProbe")
app.register()
app.hold()
ui.use_style()

# ---------------------------------------------------------------- the store
win = app.window("models", ui.HOME)
win.show_all()
page = win.page("models")
wait(lambda: page.trouble, "the store waits for Ollama for ever")
page.pick("rita")
turn()
rows = {row.model.key: row for row in page.list.get_children()}
assert list(rows) == ["rita"] and rows["rita"].action.get_visible() and "per bild här" in rows["rita"].about.get_text(), "its time is said first"
assert rows["rita"].size.get_text() == "5,2 GB" and "svarar inte" not in page.about.get_text(), page.about.get_text()
frame("butiken")
rows["rita"].action.clicked()
wait(lambda: "rita" in page.here, "fetched")
turn()
assert {row.model.key: row for row in page.list.get_children()}["rita"].action.get_label() == "Ta bort"
page.pick("musik")
turn()
frame("butiken-musik")
print("PASS the store offers what makes pictures and music, with the time it takes here, and without Ollama")

# ---------------------------------------------------------------- a picture
chat = aiwindow.Window(app)
chat.present()
wait(lambda: chat.is_visible(), "the AI window")
chat.window_key(chat, type("Key", (), {"keyval": Gdk.KEY_3, "state": Gdk.ModifierType.CONTROL_MASK})())
turn()
assert chat.mode == "bild" and "per bild här" in chat.guide_model.get_text() and not chat.guide_fetch.get_visible()
assert "FLUX.2 klein" in chat.model_label.get_text() and chat.hint.get_text() == "Beskriv bilden du vill ha"
frame("fore")


def ask(text):
    chat.entry.get_buffer().set_text(text)
    chat.send()


ask("en röd stuga vid en svensk sjö i gryningen")
assert chat.busy and "ungefär" in chat.status.get_text() and "kvar" in chat.status.get_text(), chat.status.get_text()
wait(lambda: chat.maker.now is not None, "the picture is not seen while it grows")
frame("vaxer")
wait(lambda: not chat.busy, "the picture")
made = Path(chat.turns["bild"][-1]["file"])
assert made == ui.HOME / "Bilder/Gjort med AI/En röd stuga vid en svensk sjö.png" and made.stat().st_size > 1000, made
turn()
shown = {name: button.get_label() for name, button in {**chat.made_buttons, **chat.answer_buttons}.items() if button.get_visible()}
assert shown == {"open": "Öppna", "folder": "Visa i mappen", "background": "Använd som bakgrund"}, shown
frame("klar")
with patch.object(aimake, "launch") as launched:
    chat.made_buttons["open"].clicked()
    chat.made_buttons["folder"].clicked()
assert [call.args[1:] for call in launched.call_args_list] == [("xdg-open", str(made)), ("klart", "files", str(made.parent))]
print("PASS a picture is described, grows in the conversation, and is kept in Bilder with its name")

ask("en katt, liggande")
wait(lambda: chat.maker.now is not None, "the second one")
chat.window_key(chat, type("Key", (), {"keyval": Gdk.KEY_Escape, "state": 0})())
wait(lambda: not chat.busy, "Esc does not stop it")
assert chat.entry.get_buffer().get_property("text") == "en katt, liggande" and len(chat.turns["bild"]) == 2, "the words are back in the field"
assert not list(Path(tempfile.gettempdir()).glob("klart-skapa-*")) and len(list(made.parent.iterdir())) == 1
print("PASS Esc stops it at once, the words stay and nothing is left behind")

chat.set_picture(str(made))
turn()
assert chat.maker.kind() is None and "FLUX" not in chat.model_label.get_text(), "a picture that is attached is looked at"
chat.set_picture(None)
turn()
assert chat.maker.kind() is create.PICTURE
print("PASS with a picture attached the same field asks about it instead")

# ---------------------------------------------------------------- music
chat.window_key(chat, type("Key", (), {"keyval": Gdk.KEY_6, "state": Gdk.ModifierType.CONTROL_MASK})())
turn()
assert chat.mode == "musik" and chat.guide_fetch.get_label() == "Hämta ACE-Step 1.5 · 3,3 GB" and chat.guide_fetch.get_visible()
assert not chat.attach.get_visible() and not chat.attach_document.get_visible()
frame("musik-fore")
chat.guide_fetch.clicked()
wait(lambda: "musik" in there and not chat.guide_fetch.get_visible(), "the music engine")
ask("lugn gitarr och mjukt piano")
wait(lambda: not chat.busy, "the tune")
tune = Path(chat.turns["musik"][-1]["file"])
assert tune == ui.HOME / "Musik/Gjort med AI/Lugn gitarr och mjukt piano.mp3" and tune.read_bytes().startswith(b"ID3")
assert chat.made_buttons["open"].get_label() == "Spela" and not chat.made_buttons["background"].get_visible()
frame("musik-klar")
print("PASS a tune is described, made and kept in Musik")

# ---------------------------------------------------------------- the window is closed while it is made
chat.switch("bild")
ask("en stol")
wait(lambda: chat.maker.now is not None, "the third one")
said = []
with patch("notice.Notice.show", lambda self, *words: said.append(words)):
    chat.destroy()
    wait(lambda: said, "nothing says that it is ready")
assert said[0][0] == "Bilden är klar" and (made.parent / "En stol.png").exists(), said
assert aimake.WORK.acquire(blocking=False), "the next one can begin"
aimake.WORK.release()
print("PASS a closed window does not stop it, and it says when it is ready")

app.change(language="en")
english = aiwindow.Window(app)
english.switch("bild")
turn()
assert "per picture here" in english.guide_model.get_text(), english.guide_model.get_text()
english.destroy()
print("PASS and in English")
assert replace and json and modelspage and Gdk
