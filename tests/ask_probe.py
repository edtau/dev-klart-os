"""Be: "gör en bok av kapitel 1 till 3, med kartan först" in Sök. What will happen is shown first, nothing has
been done until Enter, and "ångra" takes it back. On a headless Labwc or Wayfire."""
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from onscreen import HOME, press, settle, shot, ui, wait, whole, write
import notes

ui.PREFS.change(appearance="light", dark=False, language="sv", begin=False, index_files=True)
ui.lang.use("sv")
base = notes.root(HOME)
shutil.rmtree(base / "Romanen", ignore_errors=True)
chapters, pictures = base / "Romanen/Kapitel", base / "Romanen/Bilder"
chapters.mkdir(parents=True)
pictures.mkdir()
BOAT = "Båten gick bara en gång i veckan, och den gången hade hon redan missat två. "
for n, text in enumerate((BOAT, "Det låg ett brev i lådan vid bryggan. Det var inte till henne. ", "Fyren var släckt när hon kom. "), 1):
    (chapters / f"Kapitel {n}.md").write_text((text + "Hon stod kvar med väskan mellan fötterna och räknade stolparna ut mot fyren. ") * 3 + "\n\n" + text * 4 + "\n")
(pictures / "Kartan över ön.svg").write_text(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 400" width="300" height="400"><path d="M70 190C40 70 190 30 220 120S250 340 140 340 90 290 70 190Z" '
    'fill="#dfeaed" stroke="#304e58" stroke-width="4"/><path d="M60 380Q120 300 190 300T200 200" fill="none" stroke="#304e58" stroke-width="4" stroke-dasharray="9 9"/>'
    '<circle cx="202" cy="190" r="9" fill="#304e58"/></svg>')
for name, colour in (("IMG_0412", "#5b8fa8"), ("IMG_0413", "#c9a36b")):
    shutil.rmtree(HOME / "Sommaren", ignore_errors=True) if name.endswith("2") else None
    (HOME / "Sommaren").mkdir(exist_ok=True)
    from widgets import GdkPixbuf
    made = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 2400, 1600)
    made.fill(int(colour[1:] + "ff", 16))
    made.savev(str(HOME / "Sommaren" / (name + ".jpg")), "jpeg", [], [])
app = whole("AskProbe")
ui.style()
app.last = None
import findex
findex.write(findex.index_path(HOME), findex.scan([HOME])[0])
opened = []


def asked(text):
    app.search()
    wait(lambda: app.sok.is_open() and not app.sok.loading, "Sök is there")
    settle(.3)
    app.sok.open_file = opened.append
    write(text)
    settle(.6)
    return app.sok


files = lambda: sorted(str(path.relative_to(HOME)) for folder in (base, HOME / "Sommaren") for path in folder.rglob("*") if "/." not in str(path))
before = files()
panel = asked("gör en bok av kapitel 1 till 3, med kartan först")
wait(lambda: panel.plan and len(panel.view.paper.get_children()) == 3, "it is shown before it is done")
assert [path.stem for path in panel.plan.items] == ["Kartan över ön", "Kapitel 1", "Kapitel 2", "Kapitel 3"], panel.plan.items
assert files() == before, "nothing is done by showing it"
shot("be-1-boken")
press("Escape")
settle(.4)
assert files() == before and not app.undo, "Esc leaves it"
print("PASS what will happen is shown, and Esc leaves it", flush=True)

asked("gör en bok av kapitel 1 till 3, med kartan först")
press("Return")
book = chapters / "Romanen.pdf"
wait(book.exists, "the book is made")
wait(lambda: not app.transferring, "and finished")
settle(.4)
assert opened == [str(book)], opened
if shutil.which("pdftotext"):
    text = subprocess.run(["pdftotext", str(book), "-"], capture_output=True, text=True).stdout
    assert text.index("Kapitel 1") < text.index("Kapitel 2") < text.index("Kapitel 3"), text[:300]
shot("be-2-klart")
asked("ångra")
press("Return")
wait(lambda: not book.exists(), "taken back")
settle(.3)
assert files() == before, files()
print("PASS Enter makes the book, and ångra takes it back", flush=True)

ui.PREFS.change(appearance="dark", dark=True)
ui.style()
panel = asked("byt namn på bilderna i Sommaren till Båten")
wait(lambda: panel.plan and len(panel.view.paper.get_children()) == 2, "the pictures are shown with their new names")
shot("be-3-nya-namn-morkt")
press("Return")
wait(lambda: (HOME / "Sommaren/Båten 2.jpg").exists() and not app.transferring, "they have new names")
asked("ångra")
press("Return")
wait(lambda: (HOME / "Sommaren/IMG_0413.jpg").exists() and not app.transferring, "and their old ones")
settle(.3)
asked("gör bilderna i Sommaren mindre")
press("Return")
small = HOME / "Sommaren/Sommaren, mindre/IMG_0412.jpg"
wait(lambda: small.exists() and not app.transferring, "smaller ones, in a folder of their own")
assert GdkPixbuf.Pixbuf.get_file_info(str(small))[1] == 1600
asked("ångra")
press("Return")
wait(lambda: not small.exists() and not app.transferring, "gone again")
settle(.3)
assert files() == before, files()
print("PASS new names and smaller pictures, there and back", flush=True)

ui.PREFS.change(appearance="light", dark=False)
ui.style()
panel = asked("gör en bok av kapitel 7")
assert panel.plan is None and "kapitel 7" in panel.silence.get_text(), panel.silence.get_text()
press("Escape")
panel = asked("kapitel 2")
assert panel.plan is None and panel.found[0].path.endswith("Kapitel 2.md")
press("Escape")
settle(.3)
print("PASS what is not there is said, and a name is still a name", flush=True)

# What a local model answers goes the same way: shown first, and only words that were written.
import ai


class Model:
    def __init__(self, answer):
        self.answer = answer

    def version(self):
        return "1"

    def chat(self, *_args, **_kwargs):
        return self.answer


real = ai.Ollama
text = "jag skulle vilja ha kapitel 1 och 2 som en enda bok"
ai.Ollama = lambda: Model('{"verb": "book", "what": "kapitel 1 och 2"}')
panel = asked(text)
panel.interpret(text)
wait(lambda: panel.plan, "the model's words are a plan")
assert panel.by_model and len(panel.plan.items) == 2 and files() == before
settle(.5)
shot("be-4-av-modellen")
press("Escape")
settle(.3)
ai.Ollama = lambda: Model('{"verb": "trash", "what": "hemligheten"}')
panel = asked(text)
panel.interpret(text)
settle(.6)
assert panel.plan is None and files() == before, "words of its own are not taken"
press("Escape")
ai.Ollama = real
print("PASS a model can propose, and never do", flush=True)
