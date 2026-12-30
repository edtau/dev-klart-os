"""Program shows every program on the computer at once: the ISO's own list in a new window, without
scrolling and without a shortened name, in Swedish and English, on a small screen and a big one.
Run in the headless session (tests/gui.sh)."""
import os
import subprocess
import sys
import time
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../desktop"))
import ui  # noqa: E402
from gi.repository import Gtk, Pango  # noqa: E402
import design  # noqa: E402
import programspage  # noqa: E402

# The programs of the ISO (tests/iso-program.tsv) that Program lists, with their menu categories.
ISO = {"libreoffice-calc": "Office;", "libreoffice-draw": "Office;", "libreoffice-impress": "Office;",
       "libreoffice-math": "Office;", "libreoffice-startcenter": "Office;", "libreoffice-writer": "Office;",
       "firefox-esr": "Network;", "mypaint": "Graphics;", "org.pencil2d.Pencil2D": "Graphics;",
       "org.pitivi.Pitivi": "AudioVideo;", "se.klart.Terminal": "System;", "vim": "TextEditor;",
       "com.visualstudio.CodeOSS": "Development;", "mpv": "AudioVideo;", "org.xfce.ristretto": "Graphics;",
       "klart-amiga": "Game;", "klart-spel": "Game;", "blastem": "Game;", "com.dosbox_x.DOSBox-X": "Game;",
       "mednaffe": "Game;", "stella": "Game;", "x64": "Game;", "x128": "Game;", "xvic": "Game;", "xcbm2": "Game;",
       "xpet": "Game;", "xplus4": "Game;", "blueman-manager": "Settings;", "org.pulseaudio.pavucontrol": "Settings;",
       "nm-connection-editor": "Settings;", "system-config-printer": "Settings;", "network.cycles.wdisplays": "Settings;",
       "klart-anteckningar": "", "klart-ai": ""}
COMMAND = {"org.pulseaudio.pavucontrol": "pavucontrol", "network.cycles.wdisplays": "wdisplays"}


def apps():
    return [(name + ".desktop", name, "", kinds, COMMAND.get(name, name)) for name, kinds in ISO.items()]


def wait(ready, why, seconds=6):
    end = time.monotonic() + seconds
    while not ready():
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        assert time.monotonic() < end, why
        time.sleep(0.01)


def settle(seconds=0.4):
    end = time.monotonic() + seconds
    wait(lambda: time.monotonic() > end, "time")


def labels(widget):
    if isinstance(widget, Gtk.Label):
        return [widget]
    return [found for child in widget.get_children() for found in labels(child)] if isinstance(widget, Gtk.Container) else []


def shot(name):
    if os.path.isdir("evidence"):
        settle()
        subprocess.run(["grim", f"evidence/{name}.png"], check=True)


def look(page, what):
    """Every program is inside what the page shows, whole and with its whole name."""
    items = page.overview.items()
    assert len(items) == len(ISO), (what, len(items))
    room = page.views.get_visible_child().get_vadjustment()
    assert room.get_upper() <= room.get_page_size(), f"{what}: {room.get_upper()} high in {room.get_page_size()}"
    for item in items:
        assert item.get_mapped(), (what, item.entry.name)
        for text in labels(item):
            assert not text.get_layout().is_ellipsized(), f"{what}: {text.get_text()} is shortened"
    for head, _items in page.overview.groups:
        assert head.get_layout().get_pixel_size()[0] <= head.get_allocated_width(), (what, head.get_text())
    lefts = {item.get_allocation().x for item in items}
    assert len(lefts) == page.overview.shape[0], (what, sorted(lefts))  # Straight columns.
    print(f"PASS {what}: {len(items)} programs in {len(lefts)} columns, "
          f"{int(room.get_upper())} of {int(room.get_page_size())} px, no scrolling")


def main():
    assert Pango  # Loaded with GTK: is_ellipsized is Pango's.
    app = ui.Session()
    app.register(None)
    ui.PREFS.change(appearance="light", dark=False)
    ui.style()
    with patch.object(programspage, "installed_apps", apps):
        for language in ("sv", "en"):
            app.change(language=language)
            settle()
            app.open_view(["files"])
            win = app.last
            page = win.page("apps")  # Beside Hem: the row of tabs takes its height too.
            wait(lambda: page.overview.items() and page.overview.items()[-1].get_mapped(), "Program")
            settle()
            look(page, f"Program in {language}, 900 × 720")
            shot(f"program-{language}")
            # The keyboard goes between them, and the first is where it starts.
            items = page.overview.items()
            assert win.get_focus() is items[0]
            win.present()
            wait(win.is_active, "the window in use")
            for way, name in ((Gtk.DirectionType.RIGHT, 1), (Gtk.DirectionType.DOWN, 1 + design.programs(716)[0])):
                win.emit("move-focus", way)
                assert win.get_focus() is items[name], (way, win.get_focus().entry.name)
            # A narrow window: fewer columns, the same programs, the keyboard still where it was.
            kept = win.get_focus()
            win.resize(560, 640)
            wait(lambda: page.overview.shape[0] < 4, "fewer columns")
            settle()
            assert win.get_focus() is kept and len(page.overview.items()) == len(ISO)
            win.resize(900, 720)
            wait(lambda: page.overview.shape[0] == 4, "four columns again")
            win.destroy()
            settle()
        app.change(language="sv")
        subprocess.run(["wlr-randr", "--output", "HEADLESS-1", "--custom-mode", "2560x1440"], check=True)
        settle(1)
        app.open_view(["apps"])
        win = app.last
        page = win.current()
        win.maximize()
        wait(lambda: win.klart_sheet.shown and page.overview.roomy, "the sheet", 10)
        settle(0.8)
        look(page, "Program on a 32 inch screen")
        shot("program-stor")
        opened = []
        page.infos = {"stella.desktop": None}
        with patch.object(app, "asked", opened.append):
            for item in page.overview.items():
                if item.entry.key in programspage.catalog.OWN:
                    item.clicked()
        assert opened == [["notes"], ["ai", str(ui.HOME)]], opened
        print("PASS Anteckningar and AI are among the programs, and open")
        win.destroy()
        subprocess.run(["wlr-randr", "--output", "HEADLESS-1", "--custom-mode", "1280x800"], check=True)


main()
