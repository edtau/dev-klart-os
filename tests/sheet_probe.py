"""Arket: a plan for the boat on one page. Figures typed under each other, a sum that follows, an answer in the
middle of a sentence, a picture, and a map drawn with the mouse. Run on a headless Labwc or Wayfire."""
import math
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from onscreen import desktop, press, settle, shot, ui, wait, write
import notes
import notesapp
import strokes

app = desktop("SheetProbe")
ui.PREFS.change(appearance="light", dark=False, language="sv")
ui.lang.use("sv")
ui.style()
base = Path(tempfile.mkdtemp()) / "Anteckningar"
page = base / "Hemma/Resor/Båten i sommar.md"
page.parent.mkdir(parents=True)
page.write_text("Vi är fyra och tar fem dagar. Anna har redan ringt hamnen.\n\n")
win = notesapp.show(app, base, [str(page)])
settle(1)
win.view.grab_focus()
win.text.place_cursor(win.text.get_end_iter())
plain = lambda: win.contents().replace("\u00a0", " ")

write("Diesel  620 kr")
press("Return")
write("Mat  980 kr")
press("Return")
write("Hamnar  340 kr")
press("Return")
write("Tillsammans =")
assert "Tillsammans = 1 940 kr" in plain(), plain()
press("Return")
press("Return")
write("Delat på fyra blir det Tillsammans / 4 =")
write(" var.")
assert "Delat på fyra blir det Tillsammans / 4 = 485 kr var." in plain(), plain()
press("Return")
press("Return")
write("- [x] Boka första natten")
press("Return")
write("Fråga Erik om västarna")
settle(.6)
ends = [win.view.get_iter_location(win.text.get_iter_at_line_offset(n, win.text.get_iter_at_line(n).get_chars_in_line() - 1)).x for n in (2, 3, 4, 5)]
assert max(ends) - min(ends) <= 1, f"the figures stand straight: {ends}"
shot("arket-1")

# The food gets dearer: both sums follow, and one Ctrl + Z takes all of it back.
before = plain()
at = win.text.get_iter_at_line_offset(3, 5)
end = win.text.get_iter_at_line_offset(3, 8)
win.text.begin_user_action()
win.text.delete(at, end)
win.text.insert(at, "1 180")
win.text.end_user_action()
wait(lambda: "Tillsammans = 2 140 kr" in plain() and "= 535 kr var." in plain(), "the sums follow")
win.undo.undo()
wait(lambda: plain() == before, "one step back")

# A map, drawn with the mouse.
win.text.place_cursor(win.text.get_end_iter())
press("Return")
press("Return")
press("ctrl", "d")
assert win.pad is not None
settle(.6)
win.view.scroll_to_mark(win.text.get_insert(), 0, True, 0, 1)
settle(.5)


# No program knows where its window is on a Wayland screen, so the strokes come as the mouse gives them.
def stroke(points):
    for n, (px, py) in enumerate(points):
        (win.pad.move if n else win.pad.down)(win.pad, SimpleNamespace(x=px, y=py, button=1))
    win.pad.up(win.pad, SimpleNamespace(button=1))


stroke([(20 + n, 150 - 12 * math.sin(n / 16)) for n in range(80)])
stroke([(200 + 34 * math.cos(n / 8), 150 + 20 * math.sin(n / 8)) for n in range(52)])
stroke([(300 + 30 * math.cos(n / 8), 60 + 16 * math.sin(n / 8)) for n in range(52)])
for n in range(14):
    stroke([(110 + n * 24, 110 - 46 * math.sin(n / 5)), (118 + n * 24, 108 - 46 * math.sin((n + .4) / 5))])
stroke([(450, 110), (456, 50), (470, 50), (476, 110), (450, 110)])
stroke([(456, 50), (463, 38), (470, 50)])
stroke([(5, 5), (500, 200)])
press("ctrl", "z")  # The last one was a mistake.
assert len(win.pad.strokes) == 19, len(win.pad.strokes)
press("Escape")
wait(lambda: win.pad is None, "done drawing")
settle(.8)
drawing = next(iter((page.parent / ".bilder").glob("*.svg")))
assert len(strokes.read(drawing.read_text())) == 19
assert "![](.bilder/B%C3%A5ten%20i%20sommar" in plain(), plain()
win.flush()
win.set_size_request(980, 690)
settle(.6)
shot("arket-2-karta")

# The page opens again with its drawing, and the drawing can be drawn on.
win.close()
settle()
win = notesapp.show(app, base, [str(page)])
settle(1)
number, path = notes.pictures(page, page.read_text())[0]
assert path == drawing and win.sketch(number) and len(win.pad.strokes) == 19
press("Escape")
wait(lambda: win.pad is None, "nothing changed")
assert win.contents() == page.read_text()
ui.PREFS.change(appearance="dark", dark=True)
ui.style()
win.page = None
win.open(page)
settle(.5)
shot("arket-3-morkt")
assert sorted(path.name for path in page.parent.iterdir() if not path.name.startswith(".")) == ["Båten i sommar.md"]
print("PASS Arket: figures, a sum that follows, an answer in a sentence and a drawing, in one ordinary file")
