"""AI-modeller in real windows, with an Ollama of its own that answers as the real one does: what is offered,
several fetched at once, stopped, removed and chosen, in the store, the AI window and Inställningar. Nothing is
asked of the internet. Run only in gui.yml's headless Labwc (tests/gui.sh)."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch

ROOT = Path(tempfile.mkdtemp(prefix="klart-modeller-"))
for name in ("CONFIG", "CACHE", "DATA", "STATE"):
    os.environ[f"XDG_{name}_HOME"] = str(ROOT / name.lower())
os.environ["HOME"] = str(ROOT / "hem")
(ROOT / "hem").mkdir()
sys.path.insert(0, os.environ.get("KLART_DESKTOP", str(Path(__file__).resolve().parents[1] / "desktop")))
import ai  # noqa: E402

here = {"qwen3.5:2b": 2.7e9, "hf.co/egen/Viking-7B-GGUF:Q4_K_M": 4.4e9}
slow, asked = threading.Event(), []


class Server(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def say(self, *lines):
        self.send_response(200)
        self.end_headers()
        for line in lines:
            self.wfile.write(json.dumps(line).encode() + b"\n")
            self.wfile.flush()

    def body(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")

    def do_GET(self):
        self.say({"version": "prov"} if self.path == "/api/version" else
                 {"models": [{"name": name, "size": size} for name, size in here.items()]})

    def do_DELETE(self):
        here.pop(self.body()["model"])
        self.say({})

    def do_POST(self):
        body = self.body()
        if self.path == "/api/pull":
            self.say({"status": "pulling", "completed": 30, "total": 100})
            try:
                while not slow.wait(.05):
                    self.wfile.write(json.dumps({"status": "pulling", "completed": 42, "total": 100}).encode() + b"\n")
                    self.wfile.flush()
                here[body["model"]] = 1.6e9
                self.wfile.write(b'{"status": "success"}\n')
            except OSError:
                pass  # Stopped by the one who asked.
        elif self.path == "/api/show":
            self.say({"capabilities": ["completion"]})
        else:
            asked.append(body)
            self.say({"message": {"content": "Svar från " + body["model"]}, "done": True})


server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
ai.Ollama.__init__.__defaults__ = (f"http://127.0.0.1:{server.server_port}", None)
real = ai.read_hardware
ai.read_hardware = lambda *args: ai.Hardware(7.6, 4, True, 90.0, "Prov", [])
import aiwindow  # noqa: E402
import modelspage  # noqa: E402
import models  # noqa: E402
import ui  # noqa: E402
from ui import Gdk, Gtk  # noqa: E402

app = ui.Session()
app.set_application_id("se.klart.ModelsProbe")
app.register()
app.hold()
ui.use_style()


def wait(done, what, seconds=5):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if done():
            return
        time.sleep(.004)
    raise AssertionError(what)


def turn(seconds=.3):
    until = time.monotonic() + seconds
    wait(lambda: time.monotonic() > until, "", seconds + 1)


def frame(name):
    turn()
    if os.path.isdir("evidence"):
        subprocess.call(["grim", f"evidence/modeller-{name}.png"])


def rows():
    return {row.model.key: row for row in page.list.get_children()}


def headings():
    return [row.heading.get_text() for row in page.list.get_children() if hasattr(row, "heading")]


app.open_view(["models"])
win = app.get_windows()[0]
page = win.current()
wait(lambda: page.ready, "the models on the computer")
assert headings() == ["På datorn", "Passar den här datorn", "Kräver mer minne"], headings()
assert list(rows())[:2] == ["qwen3.5:2b", "hf.co/egen/Viking-7B-GGUF:Q4_K_M"], "what is here, also from elsewhere"
assert rows()["qwen3.5:2b"].action.get_label() == "Ta bort" and "Används i Skriva, Samtal, Bild" in rows()["qwen3.5:2b"].about.get_text()
assert list(rows())[2] == "qwen2.5-coder:1.5b" and "Rekommenderas" in rows()["qwen2.5-coder:1.5b"].about.get_text()
assert "minst 12 GB minne" in rows()["dolphin3:8b"].size.get_text()
frame("alla")
page.links["fri"].clicked()
assert all("fri" in row.model.uses for row in rows().values()) and len(rows()) >= 3
frame("utan-sparrar")
print("PASS the store: what is here first, then what fits, then what asks for more, and by use")

rows()["dolphin-phi:2.7b"].action.clicked()
page.links["kod"].clicked()
rows()["qwen2.5-coder:1.5b"].action.clicked()  # Two at once.
wait(lambda: "42 %" in rows()["qwen2.5-coder:1.5b"].about.get_text(), "how far it has come")
assert rows()["qwen2.5-coder:1.5b"].action.get_label() == "Avbryt" and rows()["qwen2.5-coder:1.5b"].bar.get_mapped()
frame("hamtas")
again = win.page("apps") and win.page("models")  # The page closed and opened anew.
page = again
wait(lambda: page.ready, "the page again")
assert rows()["dolphin-phi:2.7b"].bar.get_visible(), "a page opened later shows what is on its way"
rows()["qwen2.5-coder:1.5b"].action.clicked()
wait(lambda: not modelspage.FETCHING.busy("qwen2.5-coder:1.5b"), "stopped")
turn()  # The server notices that nobody listens.
slow.set()
wait(lambda: rows()["dolphin-phi:2.7b"].here, "fetched")
wait(lambda: rows()["qwen2.5-coder:1.5b"].action.get_label() == "Hämta", "and the stopped one can be fetched again")
assert "qwen2.5-coder:1.5b" not in here
print("PASS several fetched at once, seen from every page, and stopped")

with patch.object(modelspage, "message", return_value=False) as question:
    rows()["qwen3-coder:30b"].action.clicked()
    assert "minst 32 GB" in question.call_args.args[1] and not modelspage.FETCHING.now, "too large is asked about first"
    ai.read_hardware = lambda *args: ai.Hardware(7.6, 4, True, 1.0, "Prov", [])
    rows()["ministral-3:3b"].action.clicked()
    assert "är ledigt" in question.call_args.args[1] and not modelspage.FETCHING.now, "a full disk is said"
    ai.read_hardware = lambda *args: ai.Hardware(7.6, 4, True, 90.0, "Prov", [])
with patch.object(modelspage, "message", return_value=True):
    rows()["hf.co/egen/Viking-7B-GGUF:Q4_K_M"].action.clicked()
wait(lambda: "hf.co/egen/Viking-7B-GGUF:Q4_K_M" not in rows(), "removed")
page.finder.type("mistral")
wait(lambda: rows() and all("Mistral" == row.model.maker for row in rows().values()), "found by its maker")
page.search.set_text("svenska")
wait(lambda: page.elsewhere.get_visible() and "svenska" in page.elsewhere.get_label(), "asked for elsewhere")
answer = [{"name": "hf.co/ai-sweden/GPT-SW3-1.3B-GGUF:Q4_K_M", "repo": "ai-sweden/GPT-SW3-1.3B-GGUF", "size_gb": 0.9, "downloads": 5}]
with patch.object(modelspage.hf, "search", return_value=answer) as search:
    page.search.emit("activate")
    wait(lambda: "hf.co/ai-sweden/GPT-SW3-1.3B-GGUF:Q4_K_M" in rows(), "an answer from Hugging Face")
    search.assert_called_once_with("svenska", 7.6)
assert "ai-sweden" in rows()["hf.co/ai-sweden/GPT-SW3-1.3B-GGUF:Q4_K_M"].about.get_text()
frame("hugging-face")
print("PASS asked before too large, a full disk said, removed, and Hugging Face only when it is asked for")

# ---------------------------------------------------------------- chosen in the AI window and in Inställningar
chat = aiwindow.show(app, [])
wait(lambda: chat.ready and chat.has, "the AI window")


def chosen():
    shown = []
    with patch.object(aiwindow, "menu", side_effect=lambda _owner, entries, **_kw: shown.append(entries)):
        chat.choose_model()
        wait(lambda: shown, "the models to choose among")
    return [entry for entry in shown[0] if entry]


names = [text for text, _act in chosen()]
assert names == ["Qwen 3.5 liten   används", "Dolphin Phi   ", "Fler modeller …"], names
next(act for text, act in chosen() if text.startswith("Dolphin"))()
assert ui.P["ai_text"] == "dolphin-phi:2.7b" and chat.model() == "dolphin-phi:2.7b"
assert "Dolphin Phi" in chat.model_label.get_text()
wait(lambda: chat.has.get("dolphin-phi:2.7b"), "it is there")
chat.entry.get_buffer().set_text("Hej")
chat.send()
wait(lambda: chat.last_answer(), "an answer")
assert asked[-1]["model"] == "dolphin-phi:2.7b" and chat.last_answer() == "Svar från dolphin-phi:2.7b"
chat.switch("bild")
assert chat.model() == "qwen3.5:2b", "a model that cannot see is never asked about a picture"
assert [text for text, _act in chosen()] == ["FLUX.2 klein   används", "Fler modeller …"], "with no picture one is made"
chat.set_picture(str(Path(modelspage.__file__).with_name("gryning.png")))
assert [text for text, _act in chosen()][:-1] == ["Qwen 3.5 liten   används"], "and with one it is looked at"
chat.switch("samtal")
assert chat.model() == "dolphin-phi:2.7b"
next(act for text, act in chosen() if text.startswith("Qwen 3.5"))()
assert (ui.P["ai_text"], ui.P["ai_talk"]) == ("dolphin-phi:2.7b", "qwen3.5:2b"), "each mode has its own"
assert ("Dolphin Phi   ", "Qwen 3.5 liten   används") == tuple(sorted(text for text, _act in chosen()[:-1])), "recommended is KLART's own only"
frame("samtal")
menu = []
with patch.object(aiwindow, "menu", side_effect=lambda *args, **kw: menu.append(ui.widgets.menu(*args, **kw))):
    chat.window_key(chat, type("Key", (), {"keyval": Gdk.KEY_m, "state": Gdk.ModifierType.CONTROL_MASK})())
    wait(lambda: menu, "Ctrl + M")
frame("valj")
menu[0].cancel()
chat.destroy()
print("PASS the AI window chooses among those that can do it, one for each mode, and answers with it")

settings = win.page("settings")
settings.select("AI")
turn()
found = []


def look(widget):
    if isinstance(widget, Gtk.ComboBoxText):
        found.append((widget.get_accessible().get_name(), widget.get_active_text()))
    elif isinstance(widget, Gtk.Container):
        widget.forall(look)


look(settings.content)
assert dict(found) == {"Modell för Skriva": "Dolphin Phi", "Modell för Samtal": "Qwen 3.5 liten",
                       "Modell för Kod": "Qwen Coder liten (rekommenderad)", "Modell för Bilder": "Qwen 3.5 liten (rekommenderad)"}, found
frame("installningar")
print("PASS Inställningar shows and keeps the same choice")
assert models.BY_KEY and real
