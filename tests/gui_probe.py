"""Run only with the ephemeral HOME and headless Wayland display set by gui.yml."""
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import ui
from ui import GLib, Gtk, HOME

assert HOME == Path("/home/klart") and ui.os.getuid() != 0 and ui.os.environ.get("WLR_BACKENDS") == "headless"
app = ui.Session()
app.set_application_id("se.klart.WorkspaceProbe")
assert app.register() and not app.get_is_remote()
app.hold()
errors = []


def wait(condition, why):
    end = time.monotonic() + 6
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        GLib.MainContext.default().iteration(False)
        if condition():
            return
        time.sleep(0.02)
    raise AssertionError((why, errors))


def ready(page):
    wait(lambda: page.monitor is not None, "file monitor did not start")


def frame(name):
    until = time.monotonic() + 0.4
    wait(lambda: time.monotonic() > until, "frame timeout")
    subprocess.run(["grim", "evidence/" + name + ".png"], check=True)


def check():
    win = app.window("files")
    home = win.current()
    ready(home)
    win.duplicate()
    work = win.current()
    ready(work)
    work.load(HOME / "Projekt")
    wait(lambda: work.history.path.name == "Projekt", "open")
    assert home.history.path == HOME
    source = HOME / "Läs mig.txt"
    home.copy(source)
    work.paste()
    target = HOME / "Projekt" / source.name
    wait(lambda: target.exists() and len(work.store) == 1, "copy")
    assert source.read_bytes() == target.read_bytes()
    target.write_text("Behåll")
    work.paste()
    wait(lambda: len(errors) == 1, "overwrite not rejected")
    assert "används" in errors.pop() and target.read_text() == "Behåll"
    with patch.object(work, "prompt", return_value="Ändrad.txt"):
        work.rename(target)
    changed = target.with_name("Ändrad.txt")
    wait(lambda: changed.exists() and not target.exists(), "rename")
    with patch.object(work, "prompt", return_value="Underlag"):
        work.mkdir()
    wait(lambda: len(work.store) == 2, "create folder")
    work.search.set_text("ändr")
    wait(lambda: len(work.store) == 1, "search")
    work.clear_search()
    work.step(-1)
    wait(lambda: work.history.path == HOME, "back")
    work.step(1)
    wait(lambda: work.history.path.name == "Projekt", "forward")
    win.settings()
    settings = win.current()
    win.settings()
    assert settings == win.current() and win.tabs.get_n_pages() == 3
    for name in settings.links:
        settings.select(name)
    settings.select("Skrivbord")
    controls = [w for row in settings.content.get_children() if isinstance(row, Gtk.Box)
                for w in row.get_children() if isinstance(w, Gtk.Switch)]
    dark = next(w for w in controls if w.get_accessible().get_name().startswith("Mörkt"))
    dark.set_active(True)
    wait(lambda: ui.P["dark"], "dark preference")
    assert ui.Preferences(ui.PREFS.path).values["dark"]
    frame("dark")
    dark.set_active(False)
    wait(lambda: not ui.P["dark"], "reset")
    frame("light")
    win.page("apps")
    assert win.tabs.get_n_pages() == 4
    win.close_page(win.current())
    assert win.tabs.get_n_pages() == 3
    app.desktop = ui.Desktop()
    desk = app.desktop
    wait(lambda: any(w.is_active() for w in desk.screen.get_windows()), "active window")
    win.iconify()
    wait(lambda: desk.shelf.get_visible() and desk.items.get_children(), "minimize")
    first = desk.items.get_children()[0].get_children()[0]
    assert not first.get_has_tooltip() and "Utforskaren" in first.get_accessible().get_name()
    first.clicked()
    wait(lambda: not desk.shelf.get_visible(), "click shelf to restore")
    wait(lambda: any(w.is_active() for w in desk.screen.get_windows()), "focus restored")
    print("PASS shelf minimized and restored through GTK button")
    win.destroy()
    assert not errors, errors
    print("PASS independent tabs, navigation, copy, conflict, rename, mkdir, search, settings, style and apps")


with patch.object(ui, "message", side_effect=lambda _, text, *args: errors.append(text)):
    check()
app.release()
