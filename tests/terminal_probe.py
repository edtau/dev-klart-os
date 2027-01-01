"""KLART Terminal in a real Wayland session: it starts a shell in the folder asked for, runs what is
typed, shows tabs only once there are two, names the window after the folder, follows light and
dark, and with --hold stays until Enter."""
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import tabstrip  # noqa: E402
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
assert not win.tabs.get_show_tabs() and not page.head.shut.get_visible(), "one tab: only its place"
top = page.translate_coordinates(win, 0, 0)[1]
type_line(page, "echo KLART-$((40+2))")
wait(lambda: "KLART-42" in text(page), "the shell's answer")
wait(lambda: win.get_title() == "Projekt · Terminal", "the folder in the title: " + win.get_title())
print("PASS shell in the folder asked for, title", win.get_title())

second = win.tab(page.folder())
wait(lambda: second.pid is not None, "the second shell")
assert page.head.name.get_mapped() and second.head.place.get_mapped() and second.head.shut.get_mapped(), "both in the header"
assert second.translate_coordinates(win, 0, 0)[1] == top, "the text begins where it did: no row of tabs"


def programs_named():
    return [w for w in tabstrip.program_names(win.strip) if w.get_mapped()]


assert not programs_named(), "with tabs the header does not say Terminal again"
type_line(second, "cd ~")
wait(lambda: win.get_title() == "Hem · Terminal", "Hem in the title: " + win.get_title())
assert second.heading.get_text() == "Hem" and page.head.caption.get_text() == "Projekt"
page.head.name.clicked()
wait(lambda: win.current() is page and page.term.has_focus(), "a click on its name goes there, with the keyboard in the terminal")
win.resize(380, 400)
page.heading.set_text("Räkningar och kvitton från hela 2026")
wait(lambda: page.heading.get_tooltip_text() == page.heading.get_text() and page.heading.get_layout().is_ellipsized(),
     "in a narrow window a long name ends in … and has the whole of it as its tooltip")
assert win.strip.rest.get_mapped() and not second.head.get_mapped(), "the other tab is counted"
win.resize(820, 500)
page.heading.set_text("Projekt")
wait(lambda: page.heading.get_tooltip_text() is None and second.head.get_mapped(), "wide again: both names, whole")
win.tabs.set_current_page(1)
win.close_tab(second)
wait(lambda: win.tabs.get_n_pages() == 1 and not page.head.shut.get_visible(), "back to one tab")
wait(lambda: [w.get_text() for w in programs_named()] == ["·  Terminal"], "alone it says which program it is again")
print("PASS tabs only once there are two, and then the header drops the program's name")

win.restyle()  # What follow() runs when the desktop turns light or dark.
print("PASS restyle")

type_line(page, "sleep 30")
wait(lambda: page.busy(), "a program in the foreground")
# Busy is known already when the shell has made the process, before it is sleep. A Ctrl + C just then is the shell's, and lost.
wait(lambda: subprocess.run(["pgrep", "-x", "sleep"], capture_output=True).returncode == 0, "sleep itself")
type_line(page, "\x03")
wait(lambda: not page.busy(), "the shell again")
print("PASS knows when a program runs (asks before closing)")

# Ctrl + Shift + F: the thin search line finds text the terminal has shown, Esc closes it.
type_line(page, "echo NÅL-1; echo annat; echo nål-2")
wait(lambda: "nål-2" in text(page), "lines to search")
page.open_find()
assert page.finder.get_visible() and page.needle.has_focus()
page.needle.set_text("nål-")
assert page.search(-1, again=True), "found, case and å alike"
assert page.term.get_has_selection() and "nål-" in page.selected_text().casefold(), page.selected_text()
wait(lambda: page.search(-1), "the next older one")
page.needle.set_text("finns-inte-alls")
assert not page.search(-1, again=True) and page.found.get_text() == "Hittades inte"
page.close_find()
assert not page.finder.get_visible()
print("PASS Ctrl + Shift + F searches what the terminal has shown")

# Förklara med AI: the selected text goes to klart ai, from the tab's folder.
from unittest.mock import patch
launched = []
class Launcher:
    def __init__(self, flags): pass
    def set_cwd(self, cwd): launched.append(("cwd", cwd))
    def spawnv(self, argv): launched.append(("argv", argv))
type_line(page, "ls /finns-inte")
wait(lambda: "finns-inte" in text(page).split("ls /finns-inte", 1)[-1], "an error to explain")
page.term.select_all()
with patch.object(terminal.Gio.SubprocessLauncher, "new", side_effect=lambda flags: Launcher(flags)):
    argument = page.explain()
assert argument and argument.startswith("förklara:") and "finns-inte" in argument
assert launched[0] == ("cwd", str(HOME / "Projekt")) and launched[1][1][:2] == ["klart", "ai"], launched
page.term.unselect_all()
print("PASS Förklara med AI sends the selection and the folder")

# The Menu key opens the right-click menu, with a key at every row that has one. Shift + F10 is not
# taken from the programs in the terminal.
event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
event.keyval, event.state = Gdk.KEY_F10, Gdk.ModifierType.SHIFT_MASK
assert not win.shortcut(win, event)
event.keyval, event.state = Gdk.KEY_Menu, Gdk.ModifierType(0)
assert win.shortcut(win, event)
shown = Gtk.Menu.get_for_attach_widget(page.term)[-1]
rows = {item.get_label(): item.get_sensitive() for item in shown.get_children() if item.get_label()}
assert list(rows) == ["Kopiera   Ctrl + Shift + C", "Klistra in   Ctrl + Shift + V", "Markera allt   Ctrl + Shift + A",
                      "Sök   Ctrl + Shift + F", "Förklara med AI", "Ny flik   Ctrl + Shift + T",
                      "Öppna mappen i Utforskaren"], rows
assert not rows["Förklara med AI"] and rows["Ny flik   Ctrl + Shift + T"], "nothing is selected, so nothing to explain"
shown.deactivate()
shown = None
print("PASS the terminal's menu from the keyboard")

# Ctrl + click on a path: its folder in Utforskaren; a path that is not there does nothing.
opened = []
with patch.object(terminal.Gio.Subprocess, "new", side_effect=lambda argv, flags: opened.append(argv)):
    assert page.open_path("~/Projekt/")
    assert not page.open_path("/finns/inte")
assert opened == [["klart", "files", str(HOME / "Projekt")]], opened
print("PASS Ctrl + click on a path opens it in Utforskaren")

# A long command that finishes in a tab you are not in gets a small dot, gone when you look.
back = win.tab(page.folder())
wait(lambda: back.pid is not None, "a background tab's shell")
back.finished.long = 0  # Any run ends the test's "long" command; the real limit is 10 s (test_terminal).
type_line(back, "sleep 3")
wait(lambda: back.busy(), "the long command")
win.tabs.set_current_page(win.tabs.page_num(page))
wait(lambda: back.dot.get_visible(), "the dot on the background tab", seconds=8)
assert not page.dot.get_visible()
win.tabs.set_current_page(win.tabs.page_num(back))
wait(lambda: not back.dot.get_visible(), "the dot goes when the tab is shown")
win.close_tab(back)
print("PASS a finished long command marks its background tab")

held = app.window(str(HOME), ["sh", "-c", "echo hållen"], True, "Prov")
hp = held.current()
wait(lambda: "hållen" in text(hp) and hp.waiting, "the held command to finish")
assert held.get_title() == "Prov · Terminal", held.get_title()
event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
event.keyval = Gdk.KEY_Return
hp.key(hp.term, event)
wait(lambda: held.get_parent() is None and not held.get_visible(), "Enter to close the held window")
print("PASS --hold stays until Enter")
# Another terminal comes from the one that is running, in the folder asked for (ui.Session.terminal).
import entries  # noqa: E402
import ui  # noqa: E402
desktop, started = ui.Session(), []
desktop.register(None)
entries.TERM, ui.launch = "klart-terminal", lambda _owner, *args, cwd=None: started.append((args, cwd))
desktop.asked(["terminal", str(HOME / "Projekt")])
wait(lambda: len(app.get_windows()) == 2, "another window from the running terminal")
other = next(w for w in app.get_windows() if w is not win)
wait(lambda: other.current().pid is not None, "its shell")
assert Path(f"/proc/{other.current().pid}/cwd").resolve() == HOME / "Projekt" and not started, started
other.destroy()
Gtk.Application.quit(app)
app.get_dbus_connection().call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ReleaseName",
                                    ui.GLib.Variant("(s)", ("se.klart.Terminal",)), None, 0, 1000, None)
desktop.asked(["terminal", "/finns/inte"])  # None running: the program starts, at home for a folder that is gone.
assert started == [(("klart-terminal",), str(HOME))], started
print("PASS another terminal from the one that is running, and the program itself when none is")
win.destroy()
print("PASS terminal probe")
