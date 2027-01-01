"""Undan on Wayfire: a chapter in the middle, a picture and a page in the edges behind glass. The keys and a
click bring them in, two are compared, and turned off every window stands where it did."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from onscreen import HOME, WAYFIRE, programs, settle, shot, ui, wait, whole
from ui import Gio
import aside
import compositor
import notes
import xdg

assert WAYFIRE
NOVEL = HOME / "Dokument/Romanen"
CHAPTER, LIGHT = NOVEL / "Kapitel 3.odt", HOME / "Bilder/fyren.jpg"
PEOPLE = notes.root(HOME) / "Romanen/Allmänt/Personer.md"
for path in (CHAPTER, LIGHT, PEOPLE):
    path.parent.mkdir(parents=True, exist_ok=True)
CHAPTER.write_text("Fyren var släckt när hon kom. Hon stod kvar i båten och lyssnade. Vattnet slog mot stenen, två slag "
                   "och en paus, som om någon räknade.\n\nIngen hade sagt det till henne. Det hade stått i tidningen, sa "
                   "mannen på bryggan, men han såg inte på henne.\n\n– Och nyckeln? frågade hon.")
subprocess.run(["cp", "desktop/gryning.png", str(LIGHT)], check=True)
PEOPLE.write_text("Mannen på bryggan\nAnna, som skrev breven\nDen som räknade\n")
programs()
app = whole("AsideProbe")
ui.PREFS.change(appearance="light", dark=False, aside=False, language="sv")
ui.style()
wayfire = compositor.Wayfire()
views = lambda: {view["title"].split(" ")[0].split(".")[0]: view for view in wayfire.views()}
place = lambda name: compositor.box(views()[name]["geometry"])

Gio.AppInfo.launch_default_for_uri(LIGHT.as_uri(), None)
wait(lambda: "fyren" in views(), "the picture")
Gio.AppInfo.launch_default_for_uri(CHAPTER.as_uri(), None)
wait(lambda: "Kapitel" in views(), "the chapter")
app.asked(["notes", str(PEOPLE)])
wait(lambda: "Personer" in views(), "the page")
wayfire.focus(views()["Kapitel"]["id"])
settle(1)
STOOD = {name: compositor.box(view["geometry"]) for name, view in views().items()}
SCREEN = next(iter(wayfire.screens().values()))
MIDDLE = aside.middle(SCREEN)

app.change(aside=True)
ini = (xdg.config() / "klart/wayfire.ini").read_text()
assert "binding_aside_left = <super> KEY_LEFT" in ini and "slot_l" not in ini
wait(lambda: place("Kapitel") == MIDDLE, f"the chapter in the middle: {place('Kapitel')} {MIDDLE}")
settle(.6)
edge = aside.edge(SCREEN)
assert place("fyren")[0] + place("fyren")[2] == edge, place("fyren")
assert place("Personer")[0] == SCREEN[2] - edge, place("Personer")
left, right = app.edges.edges
assert (left.name.get_text(), right.name.get_text()) == ("← fyren.jpg", "Personer →"), (left.name.get_text(), right.name.get_text())
shot("undan-1-kapitlet")

app.edges.key(1)  # Super + →
wait(lambda: place("Personer") == MIDDLE and next(iter(views())) == "Personer", "the page comes in")
settle(.8)
assert (left.name.get_text(), right.window.get_visible()) == ("← Kapitel 3.odt", False)
shot("undan-2-personer")
app.edges.key(0)
app.edges.key(0)
wait(lambda: place("fyren") == MIDDLE, "two steps to the left")
settle(.5)
subprocess.run(["wlrctl", "pointer", "move", "-9000", "-9000"], check=True)
subprocess.run(["wlrctl", "pointer", "move", str(SCREEN[2] - 40), "300"], check=True)
settle(.3)
subprocess.run(["wlrctl", "pointer", "click", "left"], check=True)
wait(lambda: place("Kapitel") == MIDDLE, "a click in the right edge brings the chapter back")
settle(.5)
app.edges.key(3)  # Super + Shift + →
wait(lambda: place("Personer")[2] < MIDDLE[2] and place("Kapitel")[0] < place("Personer")[0], "side by side")
settle(.6)
x, _y, width, _height = place("Kapitel")
assert x >= 0 and place("Personer")[0] == x + width + 16
shot("undan-3-jamfor")
app.edges.key(3)
wait(lambda: place("Kapitel") == MIDDLE, "and back to one")

ui.PREFS.change(motion=True)
app.edges.key(1)
wait(lambda: place("Personer") == MIDDLE, "it glides there too")
ui.PREFS.change(motion=False)
wayfire.ask("window-rules/close-view", id=views()["Personer"]["id"])
wait(lambda: place("Kapitel") == MIDDLE, "one closes and the one beside it comes in")
app.change(aside=False)
settle(1)
for name in ("Kapitel", "fyren"):
    assert place(name) == STOOD[name], (name, place(name), STOOD[name])
assert "slot_l = <super> KEY_LEFT" in (xdg.config() / "klart/wayfire.ini").read_text()
app.change(aside=True, appearance="dark", dark=True)
settle(1.5)
shot("undan-4-morkt")
app.change(aside=False, appearance="light", dark=False)
print("PASS Undan: the middle and its neighbours, the keys, a click, two side by side, and all of it back")
