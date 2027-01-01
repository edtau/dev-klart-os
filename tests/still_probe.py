"""Stilla: F11 in Anteckningar, and the page lies straight on the landscape. Only the sentence being written is
lit, and everything is as light again when the writing stops. Klart: the same on an empty desktop, where the
page begins with the first letter and gets its name and its section from what it says. On Labwc or Wayfire."""
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from onscreen import HOME, press, settle, shot, ui, wait, whole, write
import notes
import notesapp
import palette
import still
import stillpage

ui.PREFS.change(appearance="light", dark=False, language="sv", begin=True)
ui.lang.use("sv")
app = whole("StillProbe")
ui.style()
GREEK = "Hon gick uppför trappan utan att räkna stegen. Däruppe luktade det fotogen och kall sten. "
base = Path(tempfile.mkdtemp()) / "Anteckningar"
page = base / "Romanen/Kapitel/Kapitel 14.md"
page.parent.mkdir(parents=True)
page.write_text("Fyren var släckt när hon kom. Hon stod kvar i båten och lyssnade.\n\n" + GREEK)


def quiet():
    """The window Stilla is, if it is there."""
    return next((window for window in ui.Gtk.Window.list_toplevels() if isinstance(window, stillpage.Still)), None)


def dimmed(shown):
    """What is dimmed, as text."""
    text = shown.notes.text
    tag, found, at = text.get_tag_table().lookup("dimmed"), [], text.get_start_iter()
    while tag and not at.is_end():
        end = at.copy()
        if not end.forward_to_tag_toggle(tag):
            end = text.get_end_iter()
        if at.has_tag(tag):
            found.append(text.get_text(at, end, False))
        at = end
    return "".join(found)


win = notesapp.show(app, base, [str(page)])
settle(1)
win.view.grab_focus()
win.text.place_cursor(win.text.get_end_iter())
press("F11")
wait(quiet, "Stilla opens")
shown = quiet()
settle(1)
area = shown.get_allocation()
screen = ui.Gdk.Display.get_default().get_monitor(0).get_geometry()
assert (area.width, area.height) == (screen.width, screen.height), (area.width, area.height)
write("Loggboken låg uppslagen på sista sidan")
faint = dimmed(shown)
assert "kall sten." in faint and "Loggboken" not in faint, faint
size = shown.size
ratio = min(palette.contrast(shown.dim, tuple(round(v) for v in still.mix(still.VEIL[False], still.worst(row, False), veil)))
            for row, veil in zip(shown.rows(shown.picture(size[0] * size[2], size[1] * size[2])), shown.veils))
assert ratio >= 4.5, f"what is dimmed is read at {ratio:.1f}"
spot = shown.view.buffer_to_window_coords(ui.Gtk.TextWindowType.WIDGET, 0, shown.view.get_iter_location(
    shown.notes.text.get_iter_at_mark(shown.notes.text.get_insert())).y)[1]
assert abs(spot / area.height - stillpage.HEIGHT) < .06, f"the line stays in the middle: {spot / area.height:.2f}"
shot("stilla-1-skriver")
print(f"PASS only the sentence is lit, the rest is {ratio:.1f} : 1 with a veil of {min(shown.veils):.2f} to {max(shown.veils):.2f}", flush=True)
wait(lambda: not dimmed(shown), "everything is lit when the writing stops", 6)
shot("stilla-2-laser")
write(". Så")
assert dimmed(shown)
press("Up")
settle(.4)
assert not dimmed(shown), "to read is to have it all lit"
ui.PREFS.change(appearance="dark", dark=True)
ui.style()
shown.queue_resize()
press("ctrl", "End")
write(" stod hon där")
shot("stilla-3-morkt")
press("Escape")
wait(lambda: quiet() is None, "Esc goes back")
settle(.5)
assert win.text.get_tag_table().lookup("dimmed") is None or not dimmed(type("S", (), {"notes": win}))
assert page.read_text().rstrip().endswith("Så stod hon där"), page.read_text()
win.destroy()
print("PASS the page is the same one, and Esc goes back to it", flush=True)

# ---------------------------------------------------------------- the empty desktop
ui.PREFS.change(appearance="light", dark=False)
ui.style()
app.listen()
settle(1)
shot("klart-1-tomt")
before = set(notes.root(HOME).rglob("*.md"))
write("Kära Anna,")
wait(quiet, "a letter begins on the empty desktop")
settle(.6)
press("Return")
press("Return")
write("Nu är den klar. Jag skickar den med båten på fredag, så har du den i handen innan isen lägger sig.")
assert quiet().notes.contents().startswith("Kära Anna,\n\nNu är den klar."), quiet().notes.contents()
shot("klart-2-brevet")
press("Escape")
wait(lambda: quiet() is None, "the letter is put away")
settle(.5)
new = set(notes.root(HOME).rglob("*.md")) - before
letter = next(iter(path for path in new if path.stem.startswith("Brev till Anna")))
assert letter.parent.name == "Brev" and "isen lägger sig" in letter.read_text(), new
print("PASS a letter begins with its first letter, and is called", letter.stem, flush=True)

write("Handla:")
wait(quiet, "and a list, right after")
press("Return")
write("mjölk")
press("Return")
write("bröd")
settle(.3)
press("Escape")
wait(lambda: quiet() is None, "the list is put away")
settle(.5)
assert any(path.stem.startswith("Handla") and path.parent.name == "Listor" for path in notes.root(HOME).rglob("*.md"))
count = len(list(notes.root(HOME).rglob("*.md")))
write("j")
wait(quiet, "one letter")
settle(.5)
press("Escape")
wait(lambda: quiet() is None, "nothing")
settle(.5)
assert len(list(notes.root(HOME).rglob("*.md"))) == count, "an elbow on the keyboard leaves no page"
print("PASS a list is a list, and a stray letter is nothing", flush=True)

# Sök over the empty desktop gets what is typed, and the desktop hears the next letter when Sök has closed.
app.search()
settle(.6)
write("antec")
assert quiet() is None and app.sok.entry.get_text() == "antec", app.sok.entry.get_text()
press("Escape")
settle(.5)
write("Nu")
wait(quiet, "the desktop listens after Sök")
settle(.5)
press("Escape")
settle(.5)
print("PASS Sök has the keyboard while it is open", flush=True)

# After the lock as well.
lock = subprocess.Popen(["swaylock", "--color", "203040"], stderr=subprocess.DEVNULL)
settle(1.2)
lock.send_signal(signal.SIGUSR1)
wait(lambda: lock.poll() is not None, "unlocked")
settle(.5)
subprocess.run(["wlrctl", "pointer", "move", "40", "40"], check=True)  # A hand comes back to the mouse.
settle(.6)
write("Natten")
wait(quiet, "the desktop listens after the lock")
settle(.5)
press("Escape")
settle(.5)
print("PASS and after the lock", flush=True)

# A window has the keyboard as always, and the desktop has it back when the window has gone.
win = notesapp.show(app, base, [str(page)])
settle(1)
win.view.grab_focus()
win.text.place_cursor(win.text.get_end_iter())
write(" igen")
assert quiet() is None and win.contents().rstrip().endswith("där igen"), win.contents()[-30:]
win.destroy()
settle(1)
write("Dagen")
wait(quiet, "the desktop listens again")
settle(.5)
press("Escape")
settle(.5)
app.change(begin=False)
settle(.6)
write("Inget")
settle(.5)
assert quiet() is None, "turned off it is only a picture"
print("PASS windows keep the keyboard, and it can be turned off", flush=True)
