"""Klarspråk in Inställningar: Tab to a word, type another, Enter; Ctrl + Z takes it back. Run on a
headless Labwc or Wayfire, with the sound, the network and the printer played by plain's own parsers."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from onscreen import desktop, press, settle, shot, ui, wait, write
import test_plain
import plain
from widgets import P

machine = test_plain.Computer()
gather = plain.gather
plain.gather = lambda run=None: gather(machine)
plain.heard.__defaults__ = plain.online.__defaults__ = (machine,)
plain.paragraphs.__defaults__ = (None, machine)
app = desktop("PlainProbe")
ui.PREFS.change(appearance="light", dark=False, language="sv")
ui.lang.use("sv")  # The last run left it in English.
ui.style()
win = app.window("files")
page = win.page("settings")
assert page.current == "Datorn"
plainly = page.plain
wait(lambda: plainly.facts, "the computer has answered")
settle()
words = lambda: {button.word.key: button for button in plainly.words}
assert list(words())[:4] == ["appearance", "warm", "scale", "theme"], list(words())


def keys(*typed):
    for key in typed:
        press(key) if len(key) > 1 else write(key)


words()["appearance"].grab_focus()
settle(.3)
keys(*["Tab"] * list(words()).index("sink"))  # One more where the windows can step aside (edges.py).
assert win.get_focus().word.key == "sink", win.get_focus().word.key
shot("klarsprak-1-ord")
keys("s", "k")
shot("klarsprak-2-skriver")
assert win.get_focus().get_label() == "sk"
keys("Return")
wait(lambda: "wpctl set-default 55" in machine.told, "the sound moves to the screen")
settle()
words()["appearance"].grab_focus()
keys("m", "ö", "r", "k", "Down", "Return")
wait(lambda: P["appearance"] == "dark" and P["dark"], "it gets dark")
settle()
assert win.get_focus().word.key == "appearance", "the word keeps the focus"
assert len(win.get_focus().choices.get_children()) == 3, "and all its choices"
shot("klarsprak-3-morkt")
plainly.undo()
wait(lambda: P["appearance"] == "light" or not P["dark"], "Ctrl + Z")
ui.PREFS.change(appearance="light", dark=False)
app.change(language="en")
settle(1)
win = app.get_windows()[0]
page = win.page("settings")
wait(lambda: page.plain.facts, "in English")
shot("klarsprak-4-engelska")
win.resize(480, 620)
settle(1)
shot("klarsprak-5-smalt")
print("PASS Klarspråk: a word is gone to, typed over and taken back")
