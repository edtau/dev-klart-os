"""Every window in one language: python3 -B tests/lang_probe.py en|sv [--report].

Run only with the ephemeral HOME and headless Wayland display set by gui.yml. Opens KLART's own
windows (Utforskaren with every page and settings section, Program with every category,
Anteckningar, AI in every mode, Terminal, the first start's sheet, a game message, the health
check, KLART Flow in every mode) in the language given, reads every text a person can see or hear (labels, buttons,
tooltips, placeholders, screen-reader names, window titles, menus), and fails on text in the
other language. With --report it lists what it found and exits 0, for review.
"""
import json
import os
from pathlib import Path
import re
import sys
import time

CODE = sys.argv[1] if len(sys.argv) > 1 else "en"
REPORT = "--report" in sys.argv
ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()
assert HOME == Path("/home/klart") and os.getuid() != 0 and os.environ.get("WLR_BACKENDS") == "headless"

# The language is read when KLART starts, as on a real computer: write it before the import.
PREFS = HOME / ".config/klart/preferences.json"
PREFS.parent.mkdir(parents=True, exist_ok=True)
saved = PREFS.read_text() if PREFS.exists() else None
prefs = json.loads(saved) if saved else {}
PREFS.write_text(json.dumps({**prefs, "language": CODE}))
os.environ["KLART_WELCOME"] = "0"  # The sheet is opened below, on purpose, not on its own.

sys.path.insert(0, str(ROOT / "desktop"))
import ui  # noqa: E402
from ui import Gtk  # noqa: E402
import lang  # noqa: E402

assert lang.current() == CODE, lang.current()
# The English, for the word lists below, and the language's own file when it is not Swedish. Lines
# about the language itself (#namn, #locale, …) are not texts.
EN = {k: v for k, v in json.loads((ROOT / "desktop/en.json").read_text(encoding="utf-8")).items()
      if not k.startswith("#")}
OWN = {} if CODE == "sv" else {k: v for k, v in json.loads((ROOT / f"desktop/{CODE}.json").read_text(
    encoding="utf-8")).items() if not k.startswith("#")}

# Words that are Swedish and never English, and the other way round. Names (KLART, Firefox,
# Wi-Fi) are in neither list.
SWEDISH = set("""och eller inte att för med som till från av ett det den du din ditt dina alla inga
ingen inget finns kan ska nu här välj öppna stäng spara sök hämta visa dölj ny nytt nya ändra fel
mappen mapp filer fil bild bilder datorn dator skärm skärmen språk ljud nätverk fönster fönstret
skrivbord skrivbordet inställningar papperskorg papperskorgen anteckningar anteckning kortkommandon
spel hem avbryt tillbaka framåt starta avsluta hjälp namn storlek ändrad minne sekunder minuter
timmar dagar idag igår sedan utan över efter före mer mindre mycket lite bara också även någon något
några vilken vilket varför hur vad när är på så tangentbord tangenter tryck klicka sökning sidan
mappar programmet installera avinstallera uppdatera uppdatering lås stäng ladda kopiera
klistra flytta byt tom tomt""".split())
ENGLISH = set("""the and or not with from your you this that these open close save delete settings
search files folder folders show hide new cancel error loading install uninstall download update
back next home trash window windows desktop sound network display keyboard shortcuts games notes
copy paste move rename empty choose select remove add none all nothing found ask explain
write code picture computer today yesterday ago minutes seconds hours days""".split())
# And every word KLART writes in Swedish that its English never uses: "Tangentbord", "Svenskt".
_english_words = {w.lower() for v in EN.values() for w in re.findall(r"[A-Za-zÅÄÖåäöÉéü]+", v)}
SWEDISH |= {w.lower() for k in EN for w in re.findall(r"[A-Za-zÅÄÖåäöÉéü]+", k)
            if len(w) > 3 and w.lower() not in _english_words}
# Text that is the same in both languages, or deliberately in both.
BOTH = {"Svenska", "English", "KLART", "KLART OS", "AI",
        "Internet", "System", "OK", "Wi-Fi", "Bluetooth", "VPN", "Terminal", "Program"}
# Keys as the keyboard writes them: Delete is Delete on a Swedish keyboard too.
KEYS = re.compile(r"^(Super|Ctrl|Alt|Shift|Tab|Esc|Enter|Delete|Backspace|F\d+|PrtSc|Home|End|[A-Z0-9]|[←→↑↓]|"
                  r"[\s+/·,]|PgUp|PgDn)+$")
WORD = re.compile(r"[A-Za-zÅÄÖåäöÉéü]+")


def names_on_disk():
    """The person's own files and folders: their names are theirs, in any language."""
    found = set()
    for path in HOME.glob("**/*"):
        found.update({path.name, path.stem})
    return found


def walk(widget):
    """The widget, everything in it, and its menus and popovers."""
    yield widget
    if isinstance(widget, Gtk.MenuButton):
        for extra in (widget.get_popover(), widget.get_popup()):
            if extra is not None:
                yield from walk(extra)
    if isinstance(widget, Gtk.Container):
        children = []
        widget.forall(children.append)  # Internal children too, as in a header bar.
        for child in children:
            yield from walk(child)


def shown(widget):
    """(where, text) for the texts one widget shows or gives a screen reader."""
    out = []
    if isinstance(widget, Gtk.Window):
        out.append(("title", widget.get_title()))
    if isinstance(widget, Gtk.Label):
        out.append(("text", widget.get_text()))
    elif isinstance(widget, Gtk.Button):
        out.append(("text", widget.get_label()))
    if isinstance(widget, Gtk.Entry):
        out.append(("placeholder", widget.get_placeholder_text()))
    if isinstance(widget, Gtk.ComboBoxText):
        model = widget.get_model()
        out += [("choice", row[0]) for row in model] if model is not None else []
    if isinstance(widget, Gtk.MenuItem):
        out.append(("menu", widget.get_label()))
    if isinstance(widget, Gtk.TreeView):
        out += [("column", column.get_title()) for column in widget.get_columns()]
    out.append(("tooltip", widget.get_tooltip_text()))
    accessible = widget.get_accessible()
    if accessible is not None:
        out.append(("screen reader", accessible.get_name()))
    return [(where, t.strip()) for where, t in out if isinstance(t, str) and t.strip()]


def wrong(text, mine):
    """Why a text is in the other language, or None."""
    if (text in BOTH or text in mine or KEYS.match(text) or text.startswith(("/", "~"))
            or re.fullmatch(r"[A-Za-z_]+(/[A-Za-z0-9_+-]+)+", text)):  # A time zone: America/Fort_Nelson.
        return None
    words = [w.lower() for w in WORD.findall(text)]
    if CODE != "sv":  # English or another language: no Swedish (an English line where one is missing is fine).
        if text in OWN and OWN[text] != text:
            return f"Swedish text with a line in {CODE}.json"
        hits = [w for w in words if w in SWEDISH]
        if hits or re.search(r"[åäöÅÄÖ]", text):
            return "Swedish: " + ", ".join(hits or ["åäö"])
        return None
    english = {v for k, v in EN.items() if v != k}
    if text in english and text not in EN:
        return "English line from en.json"
    hits = [w for w in words if w in ENGLISH]
    return ("English: " + ", ".join(hits)) if hits and not any(w in SWEDISH for w in words) else None


def pump(seconds=0.3):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(0.01)


app = ui.Session()
app.set_application_id("se.klart.LanguageProbe")
assert app.register() and not app.get_is_remote()
app.hold()
found = {}


def read(where):
    pump()
    mine = names_on_disk()
    for window in Gtk.Window.list_toplevels():
        if not window.get_visible() and not isinstance(window, (Gtk.Menu, Gtk.Popover)):
            continue
        for widget in walk(window):
            for kind, text in shown(widget):
                why = wrong(text, mine)
                if why:
                    found.setdefault(text, (where, f"{type(widget).__name__} {kind}", why))


skipped = []


def attempt(where, step):
    """One surface. Every surface is tried whatever one does; one that cannot open fails the
    probe at the end, since its texts were never read (--report lists it and goes on)."""
    try:
        step()
        read(where)
    except Exception as err:  # noqa: BLE001 - every window is tried, whatever one does.
        print(f"SKIP {where}: {type(err).__name__}: {err}", flush=True)
        skipped.append(where)


import settingspage  # noqa: E402

win = app.window("files", ui.HOME)
read("Hem")


def folder_menu():
    page = win.current()
    page.menu()


attempt("Hem/meny", folder_menu)
for menu in [w for w in Gtk.Window.list_toplevels() if w.get_visible() and w.get_type_hint() != 0]:
    menu.hide()  # The menu is read; the windows after it are read without it.
for kind in ("trash", "keys"):
    attempt(kind, lambda kind=kind: win.page(kind))
programs = win.page("apps")
pump(2)
import catalog  # noqa: E402
for key in catalog.KEYS:
    attempt(f"Program/{key}", lambda key=key: programs.pick(key))
settings = win.page("settings")
for title in settingspage.SECTIONS:
    attempt(f"Inställningar/{title}", lambda title=title: settings.select(title))


def health():
    settings.select("System")
    if getattr(settings, "health_button", None) is not None:
        settings.health_button.clicked()
        end = time.monotonic() + 30
        while time.monotonic() < end and not settings.health_button.get_sensitive():
            pump(0.2)


attempt("Inställningar/System/hälsa", health)


def store():
    """AI-modeller: each use with its models, an open one, and what is said without Ollama."""
    import models
    page = win.page("models")
    for use in page.links:
        page.pick(use)
        read(f"AI-modeller/{use}")
    for model in models.MODELS:
        for text in (model.name, model.about):
            why = wrong(ui.T(text), set())
            if why:
                found.setdefault(ui.T(text), ("AI-modeller", model.key, why))


attempt("AI-modeller", store)


def narrow():
    """The header with tabs there is no room for, and the way there shortened."""
    for page in win.tabs.get_children():
        win.tabs.set_current_page(win.tabs.page_num(page))
        for width in (380, 700):
            win.resize(width, 600)
            read(f"Smalt/{page.kind}")
    win.resize(900, 700)


attempt("Smalt fönster", narrow)
made = []


def notes():
    import notes as notes_model
    import notesapp
    base = notes_model.root(ui.HOME)
    if not base.exists():
        made.append(base)  # Named in this language; the next run starts without it.
    base.mkdir(exist_ok=True)
    window = notesapp.Window(app, base.resolve())
    window.start(None)
    window.show_all()


def assistant():
    import ai
    import aiwindow
    window = aiwindow.Window(app)
    window.show_all()
    for mode in ai.MODES:
        window.switch(mode)
        read(f"AI/{mode}")


def terminal():
    import terminal as term
    window = term.Window(app)
    window.show_all()


def sok():
    """Sök: the empty panel, a row of every kind, no answer, and a question to the AI."""
    app.open_view(["search"])
    panel = app.sok
    pump()
    for n in range(0, len(panel.found), 8):
        panel.move_to(n)
        read(f"Sök/{n}")
    for text in ("zqzq", "?", "? w"):
        panel.entry.set_text(text)
        read(f"Sök/{text}")
    panel.close()


def power():
    """Ström, the desktop's menu, and each question before something ends."""
    for args in (["power"], ["meny"], ["logout"], ["power", "Starta om"], ["power", "Stäng av"]):
        app.open_view(args)
        read("/".join(args))
        app.sok.close()


def sheet():
    import welcome
    import xdg
    welcome.show(app, xdg.config())


def game():
    from unittest.mock import patch
    import gamemessage
    import retro
    game_file = ui.HOME / "spel.d64"
    game_file.write_bytes(b"\0" * 64)
    try:
        retro.command(game_file, ui.HOME, which=lambda *_a, **_k: None)  # No VICE: KLART's own message.
    except retro.Missing as err:
        with patch.object(gamemessage, "installable", return_value=True):
            gamemessage.GameMessage(err).show_all()
    finally:
        game_file.unlink()


def install():
    import installerapp
    installerapp.Window(app)  # Every page is built at once, so every page is read.


def flow():
    """KLART Flow, as the store installs it: the engine built here, the window in this language."""
    import runpy
    import tempfile
    place = Path(tempfile.mkdtemp(prefix="klart-flow-")) / "flow"
    assert runpy.run_path(str(ROOT / "scripts/desktop-deb"))["build_flow"](place)
    sys.path.insert(0, str(place))
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    import gui as flow_window
    window = flow_window.Window(app)
    window.show_all()
    for mode in range(5):  # Every mode's name and description.
        window.select(mode)
        read(f"Flow/{mode}")
    window.favorites()  # With no favourites yet: the line that says how to save one.


for where, step in (("Sök", sok), ("Ström", power), ("Anteckningar", notes), ("AI", assistant), ("Terminal", terminal),
                    ("Välkommen", sheet), ("Spelbesked", game), ("Installera", install), ("Flow", flow)):
    attempt(where, step)

import shutil  # noqa: E402
for folder in made:
    shutil.rmtree(folder, ignore_errors=True)
if saved is None:
    PREFS.unlink()
else:
    PREFS.write_text(saved)
for text, (where, kind, why) in sorted(found.items(), key=lambda item: item[1]):
    print(f"WRONG-LANGUAGE {CODE} {where} {kind}: {text!r} ({why})", flush=True)
print(f"{len(found)} texts in the wrong language with {CODE}", flush=True)
if (found or skipped) and not REPORT:
    sys.exit(1)
print(f"PASS every text in KLART's windows is in {lang.info(CODE)['#namn']}", flush=True)
