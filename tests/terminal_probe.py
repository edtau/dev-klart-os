"""KLART Terminal in a real Wayland session: it starts a shell in the folder asked for, runs what is
typed, shows tabs only once there are two, names the window after the folder, follows light and
dark, and with --hold stays until Enter."""
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import terminal  # noqa: E402
from terminal import Gtk, Gdk  # noqa: E402

HOME = Path.home()


def wait(check, what, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if check():
            return
        time.sleep(0.02)
    raise AssertionError("waited for " + what)


def text(page):
    term = page.term
    if hasattr(term, "get_text_format"):
        got = term.get_text_format(terminal.Vte.Format.TEXT)
    else:
        got = term.get_text(None, None)
    return (got[0] if isinstance(got, tuple) else got) or ""


def type_line(page, line):
    page.term.feed_child((line + "\n").encode())


app = terminal.App()
app.register(None)  # Runs do_startup: KLART's CSS and the light/dark watch.
(HOME / "Projekt").mkdir(exist_ok=True)
win = app.window(str(HOME / "Projekt"))
page = win.current()
wait(lambda: page.pid is not None, "the shell")
assert win.tabs.get_show_tabs() is False, "one tab: no tab bar"
type_line(page, "echo KLART-$((40+2))")
wait(lambda: "KLART-42" in text(page), "the shell's answer")
wait(lambda: win.get_title() == "Projekt · Terminal", "the folder in the title: " + win.get_title())
print("PASS shell in the folder asked for, title", win.get_title())

second = win.tab(page.folder())
wait(lambda: second.pid is not None, "the second shell")
assert win.tabs.get_show_tabs() is True, "two tabs: the tab bar shows"
type_line(second, "cd ~")
wait(lambda: win.get_title() == "Hem · Terminal", "Hem in the title: " + win.get_title())
win.close_tab(second)
wait(lambda: win.tabs.get_n_pages() == 1 and not win.tabs.get_show_tabs(), "back to one tab")
print("PASS tabs only once there are two")

win.restyle()  # What follow() runs when the desktop turns light or dark.
print("PASS restyle")

type_line(page, "sleep 30")
wait(lambda: page.busy(), "a program in the foreground")
type_line(page, "\x03")
wait(lambda: not page.busy(), "the shell again")
print("PASS knows when a program runs (asks before closing)")

held = app.window(str(HOME), ["sh", "-c", "echo hållen"], True, "Prov")
hp = held.current()
wait(lambda: "hållen" in text(hp) and hp.waiting, "the held command to finish")
assert held.get_title() == "Prov · Terminal", held.get_title()
event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
event.keyval = Gdk.KEY_Return
hp.key(hp.term, event)
wait(lambda: held.get_parent() is None and not held.get_visible(), "Enter to close the held window")
print("PASS --hold stays until Enter")
win.destroy()
print("PASS terminal probe")
