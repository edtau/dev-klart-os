"""Anteckningar in a real window: what is written is saved in every language and never lost in
silence, an edit formats the page as if it was formatted from the start, and the lists and the
search do not stand in the way. Run only in gui.yml's headless Labwc (tests/gui.sh)."""
import os
from pathlib import Path
import random
import shutil
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(tempfile.mkdtemp(prefix="klart-notes-"))
os.environ["XDG_CONFIG_HOME"] = str(ROOT / "config")
sys.path.insert(0, os.environ.get("KLART_DESKTOP", str(Path(__file__).resolve().parents[1] / "desktop")))
import ui  # noqa: E402
import lang  # noqa: E402
import notes  # noqa: E402
import notesapp  # noqa: E402
from ui import Gtk  # noqa: E402

app = ui.Session()
app.set_application_id("se.klart.NotesProbe")
app.register()
app.hold()


def pump(done=lambda: False, seconds=5.0):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if done():
            return True
        time.sleep(.003)
    return done()


base = ROOT / "Anteckningar"
section = base / "Bok" / "Allmänt"
section.mkdir(parents=True)
(base / "Bok" / "Resor").mkdir()
(base / "Bok" / "Resor" / "Rom.md").write_text("# Rom\n")
for n in range(40):
    (section / f"Sida {n:02d}.md").write_text(f"# Sida {n}\n\nnål{n} i höstacken\n")
page = section / "Sida 00.md"

# ---------------------------------------------------------------- saved, in every language
for code in ("sv", "en"):
    lang.use(code)
    win = notesapp.show(app, base, [str(page)])
    pump(lambda: win.page == page)
    win.text.insert(win.text.get_end_iter(), f"skrivet på {code}\n")
    assert pump(lambda: f"skrivet på {code}" in page.read_text(), 3), f"nothing is saved with the language {code}"
    win.text.insert(win.text.get_end_iter(), f"stängt på {code}\n")
    win.close()
    assert pump(lambda: f"stängt på {code}" in page.read_text(), 3), f"closing the window loses the last words in {code}"
lang.use("sv")
print("PASS what is written is saved, in Swedish and in English, also when the window closes at once", flush=True)

win = notesapp.show(app, base, [str(page)])
pump(lambda: win.page == page)
asked = []
with patch.object(notes, "save", side_effect=OSError("No space left on device")), \
        patch.object(notesapp, "confirm", side_effect=lambda *a: asked.append(a[1]) or len(asked) > 1):
    win.text.insert(win.text.get_end_iter(), "får inte plats\n")
    win.open(section / "Sida 01.md")
    assert asked == ["Sidan kunde inte sparas"] and win.page == page, "another page took the place of unsaved words"
    assert "får inte plats" in win.contents()
win.flush()
assert "får inte plats" in page.read_text(), "and they are saved once there is room"
print("PASS a page that cannot be saved is not left without a question", flush=True)


# ---------------------------------------------------------------- formatting
def tags():
    """{tag: [(start, end), …]} for the whole page."""
    found = {}
    for name in ("h1", "h2", "h3", "marker", "syntax", "syntax-here", "check", "done", "quote", "code", "bold",
                 "italic", "link", "picture"):
        tag, at, spans = win.text.get_tag_table().lookup(name), win.text.get_start_iter(), []
        while True:
            if not at.has_tag(tag) and not (at.forward_to_tag_toggle(tag) and at.has_tag(tag)):
                break
            start = at.get_offset()
            if not at.forward_to_tag_toggle(tag):
                at = win.text.get_end_iter()
            spans.append((start, at.get_offset()))
        found[name] = spans
    return found


LINES = ("# Rubrik", "## Mindre", "vanlig text", "**fet** och *kursiv*", "- punkt", "- [ ] kvar", "- [x] klar",
         "> citat", "```", "kod = [länk](https://x)", "[länk](https://x) och `kod`", "", "å ä ö")
chance = random.Random(7)
win.text.set_text("\n".join(chance.choice(LINES) for _ in range(60)))
win.restyle(True)
for turn in range(400):
    for _ in range(chance.choice((1, 1, 1, 3))):  # Several edits before the formatting follows, as in fast typing.
        size = win.text.get_char_count()
        at = win.text.get_iter_at_offset(chance.randint(0, size))
        kind = chance.random()
        if kind < .5:
            win.text.insert(at, chance.choice(("x", "*", "\n", "`", "#", *(line + "\n" for line in LINES), "\n".join(LINES))))
        elif kind < .85:
            win.text.delete(at, win.text.get_iter_at_offset(min(size, at.get_offset() + chance.choice((1, 2, 30)))))
        else:
            win.text.place_cursor(at)
    win.restyle()
    edited, words = tags(), sum(win.counts)
    win.restyle(True)
    assert edited == tags(), f"edit {turn} is formatted as {edited}, not as {tags()}"
    assert words == notes.words(win.contents()), f"edit {turn}: {words} words"
    here = win.text.get_iter_at_mark(win.text.get_insert()).get_line()
    for start, _end in edited["syntax-here"]:
        assert win.text.get_iter_at_offset(start).get_line() == here, "signs show on another line than the cursor's"
print("PASS 400 edits: the lines that changed are formatted as the whole page would be", flush=True)
win.text.set_text("# A\n\n**b** *c*\n")
win.restyle(True)
for line, shown in ((0, 1), (2, 4), (1, 0), (0, 1)):
    win.text.place_cursor(win.text.get_iter_at_line(line))
    assert len(tags()["syntax-here"]) == shown and len(tags()["syntax"]) == 5 - shown, (line, tags())
print("PASS the Markdown signs show on the cursor's line only, and hide when it leaves", flush=True)
win.flush()

# ---------------------------------------------------------------- lists and search
assert pump(lambda: len(win.list.get_children()) == 40), "the whole list does not show"
rows = win.list.get_children()
tab = next(t for t in win.tabs.get_children() if t.section == section)
win.open(section / "Sida 05.md")
assert win.list.get_children() == rows and win.list.get_selected_row().note == win.page, "the list was built anew"
assert tab in win.tabs.get_children(), "the sections were built anew"
(section / "Utifrån.md").write_text("ny\n")
win.refresh_lists()
assert pump(lambda: len(win.list.get_children()) == 41), "a page from another program does not show"
other = next(t for t in win.tabs.get_children() if t.section.name == "Resor")
other.clicked()
assert win.section.name == "Resor" and other in win.tabs.get_children() and other.get_active()
assert [row.note.stem for row in win.list.get_children()] == ["Rom"]
win.search.set_text("nål17")
win.search.emit("activate")  # Enter at once, before the pages have been read.
assert pump(lambda: win.page.stem == "Sida 17"), "Enter does not wait for the search"
assert [row.note.stem for row in win.list.get_children()] == ["Sida 17"]
win.search.set_text("finns inte")
win.fill_pages()
assert pump(lambda: not any(hasattr(row, "note") for row in win.list.get_children())), "no answer to a search without hits"
before = win.page
win.search.emit("activate")  # Nothing to open.
assert win.page == before and not win.page_menu(win.list.get_children()[0]) and not win.page_menu(win.view)
win.search.set_text("nål")
win.fill_pages()
win.destroy()  # The answer comes to a window that is gone.
pump(seconds=.5)
print("PASS the lists are kept while they are the same, and a search is read beside the window", flush=True)
shutil.rmtree(ROOT)
