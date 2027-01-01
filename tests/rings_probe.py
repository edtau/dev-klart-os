"""Årsringar and Ctrl + Z in Anteckningar: an ending is struck out, the layer is found with Alt + ↑, and only
that paragraph comes back. Run on a headless Labwc or Wayfire."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from onscreen import desktop, press, settle, shot, ui, wait, write
import notesapp
import rings

BOOK = "Loggboken låg uppslagen på sista sidan. Hon läste den stående, utan att röra vid pappret."
BOAT = "Hon vände båten och rodde hem i mörkret. Ingen skulle någonsin fråga var hon hade varit."
STAIRS = "Hon gick uppför trappan utan att räkna stegen. Däruppe luktade det fotogen och kall sten."
app = desktop("RingsProbe")
ui.PREFS.change(appearance="light", dark=False, language="sv")
ui.lang.use("sv")
ui.style()
base = Path(tempfile.mkdtemp()) / "Anteckningar"
page = base / "Romanen/Kapitel/Kapitel 14.md"
page.parent.mkdir(parents=True)
page.write_text(f"{STAIRS}\n")
win = notesapp.show(app, base, [str(page)])
settle(1)
win.view.grab_focus()


def text():
    return win.contents().strip()


# Ctrl + Z, a word at a time, and back.
win.text.place_cursor(win.text.get_end_iter())
write("En ny mening.")
assert text().endswith("En ny mening."), text()
press("ctrl", "z")
assert text().endswith("En ny"), text()[-20:]
press("ctrl", "z")
press("ctrl", "z")
assert text() == STAIRS, text()[-30:]
press("ctrl", "shift", "z")
assert text().endswith("En"), text()[-20:]
press("ctrl", "z")
press("ctrl", "b")
assert text().endswith("****")
press("ctrl", "z")
assert text() == STAIRS

# Three sittings, and a name of one's own.
win.rings.over(f"{STAIRS}")
win.text.insert(win.text.get_end_iter(), f"\n{BOOK}\n")
win.flush()
win.rings.over()
win.rings.name(win.rings.all[-1], "när Anna hade läst")
win.text.insert(win.text.get_end_iter(), f"\n{BOAT}\n")
win.flush()
where = win.text.get_iter_at_line(win.text.get_line_count() - 2)
win.text.delete(where, win.text.get_end_iter())
win.flush()
assert [ring.name for ring in rings.read(page)] == ["första utkastet", "när Anna hade läst", "innan du strök slutet"], [r.name for r in rings.read(page)]
win.text.insert(win.text.get_end_iter(), "Då tände hon fyren.\n")
win.view.grab_focus()
press("alt", "Up")
assert win.papers.get_visible_child_name() == "rings"
view = win.layers
assert (view.ring.name, view.blocks and view.ring.text.split("\n")[view.blocks[0][0]]) == ("innan du strök slutet", BOAT)
shot("arsringar-1")
press("Up")
press("Up")
assert view.ring.name == "första utkastet"
press("Up")  # There is nothing older.
shot("arsringar-2-aldst")
press("Down")
press("Down")
press("Return")
wait(lambda: BOAT in text() and win.papers.get_visible_child_name() == "page", "the paragraph is back")
assert "Då tände hon fyren." in text(), "and what was written since is there"
shot("arsringar-3-tillbaka")
press("ctrl", "z")
assert BOAT not in text() and "Då tände hon fyren." in text()
ui.PREFS.change(appearance="dark", dark=True)
ui.style()
press("alt", "Up")
shot("arsringar-4-morkt")
press("Escape")
assert win.papers.get_visible_child_name() == "page"
win.flush()
win.close()
settle()
assert len(rings.read(page)) >= 3
print("PASS Årsringar: the layers, their names, one paragraph back, and Ctrl + Z")
