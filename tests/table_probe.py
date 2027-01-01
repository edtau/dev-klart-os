"""Samma bord: a chapter is open in Anteckningar while it is written on from another computer, and shown on a phone.
The other computer is a process of its own on this one (other_computer.py). Needs Python 3.13. On Wayfire."""
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from onscreen import HOME, press, settle, shot, ui, wait, whole, write
import link
import notes
import notesapp
import rings
import tableside

if not link.possible():
    print("SKIP: no TLS with known keys in this Python")
    raise SystemExit(0)
ui.PREFS.change(appearance="light", dark=False, language="sv", begin=False)
ui.lang.use("sv")
app = whole("TableProbe")
ui.style()
link.CALL, link.own_name = 47999, lambda: "skrivbordet"
link.places = lambda: ["127.255.255.255"]
tableside.KNOWN.unlink(missing_ok=True)
base = notes.root(HOME)
shutil.rmtree(base / "Romanen", ignore_errors=True)
name = "Romanen/Kapitel/Kapitel 14.md"
page = base / name
page.parent.mkdir(parents=True)
START = "Hon gick uppför trappan utan att räkna stegen. Däruppe luktade det fotogen.\n\nLoggboken låg uppslagen på"
page.write_text(START)
win = notesapp.show(app, base, [str(page)])
settle(.6)
win.view.grab_focus()
win.text.place_cursor(win.text.get_end_iter())

other = subprocess.Popen([sys.executable, "-B", str(Path(__file__).with_name("other_computer.py")), tempfile.mkdtemp(), str(link.CALL), name],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)


def tell(what, words=None):
    """The other computer does it, while this one's windows go on."""
    other.stdin.write(what + (" " + json.dumps(words) if words is not None else "") + "\n")
    other.stdin.flush()
    answer = ui.widgets.POOL.submit(other.stdout.readline)
    wait(answer.done, "the other computer answers", 20)
    return json.loads(answer.result())


# They are made known to each other in Inställningar.
settings = ui.Explorer(app)
settings.show_all()
sheet = settings.page("settings")
settle(.6)
sheet.select("Nätverk")
settle(.5)
table_ = app.table or tableside.side(app)
table_.talk.call_port = link.CALL
table_.talk.call_to = link.places


def inside(widget):
    yield widget
    for child in widget.get_children() if isinstance(widget, ui.Gtk.Container) else ():
        yield from inside(child)


button = next(child for child in inside(sheet) if isinstance(child, ui.Gtk.Button) and child.get_accessible().get_name() == "Visa en kod för en annan dator")
button.clicked()
settle(.4)
code = next(child for child in inside(sheet) if isinstance(child, ui.Gtk.Label) and child.get_style_context().has_class("code-shown")).get_text()
assert link.right_form(code), code
button = next(child for child in inside(sheet) if isinstance(child, ui.Gtk.Label) and child.get_style_context().has_class("code-shown"))
sheet.scroll_to(next(child for child in inside(sheet) if getattr(child, "inner", None) == "Samma bord"), 20)
settle(.4)
shot("bord-1-koden")
assert tell("code", code) == "skrivbordet"
wait(lambda: table_.talk.known.pairs, "known to each other")
wait(lambda: tell("read") == START, "the chapter is on the other computer")
settle(.5)
shot("bord-2-samma-bord")
print("PASS a code makes two computers known to each other, and the chapter is on both", flush=True)

# The sentence is ended on the other one, and it is seen here, with the cursor after it.
settings.hide()
settle(.5)
win.used -= 60
tell("add", " sista sidan. ")
wait(lambda: win.contents() == START + " sista sidan. ", "what is written there is seen here")
settle(.3)
assert win.cursor() == len(win.contents()), win.cursor()
assert not win.dirty and page.read_text() == win.contents()
win.view.grab_focus()
settle(.5)
write("Hon läste den stående.")
wait(lambda: tell("read").endswith("Hon läste den stående."), "and what is written here is there")
assert tell("theirs")["open"] == name
shot("bord-3-mitt-i-meningen")
print("PASS a sentence begun on one is ended on the other, and the cursor goes along", flush=True)

# Apart: both write, and both change the same word.
tell("apart")
settle(.3)
now = win.contents()
win.text.set_text(now.replace("fotogen", "tjära"))
win.flush()
settle(.3)
tell("write", now.replace("fotogen", "olja") + "\n\nSkrivet på tåget.")
time.sleep(.1)
tell("home")
wait(lambda: "Skrivet på tåget." in win.contents() and "olja" in win.contents(), "the differences meet")
wait(lambda: tell("read") == win.contents(), "the same on both")
layer = next(ring for ring in rings.read(page) if ring.name == "det skrivbordet skrev")
assert "tjära" in layer.text
print("PASS apart and together again: both are kept, and what gave way is a layer under the page", flush=True)

# The phone.
switch = next(child for child in inside(sheet) if isinstance(child, ui.Gtk.Switch) and child.get_accessible().get_name() == "Visa på telefonen")
settings.show()
switch.set_active(True)
settle(.8)
assert app.table.phone
shot("bord-4-telefonen")
root = f"http://127.0.0.1:{app.table.phone.port}/{app.table.phone.secret}/"
seen = json.load(urllib.request.urlopen(root + "nu?0", timeout=5))
assert seen["name"] == "Kapitel 14" and "Loggboken låg uppslagen" in seen["page"] and "<i></i>" in seen["page"], seen
settings.hide()
settle(.5)
win.view.grab_focus()
press("ctrl", "End")
write(" Slut.")
settle(1.2)
assert "Slut." in json.load(urllib.request.urlopen(root + f"nu?{seen['number']}", timeout=5))["page"]
(Path("evidence") / "telefon.html").write_bytes(urllib.request.urlopen(root, timeout=5).read())
print("PASS the phone shows the same chapter and follows", flush=True)
switch.set_active(False)
settle(.3)
assert app.table.phone is None
ui.PREFS.change(appearance="dark", dark=True)
ui.style()
settings.show()
settle(.5)
shot("bord-5-morkt")
other.stdin.close()
app.table.stop()
