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
from pointer import Mouse  # noqa: E402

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


def strip(x, y, width=1):
    """The colours of some points beside each other on the screen, three bytes each."""
    done = subprocess.run(["grim", "-t", "ppm", "-g", f"{round(x)},{round(y)} {width}x1", "-"], capture_output=True, check=True)
    return done.stdout[-3 * width:]


def only_words(win, mouse, widget, rest, what):
    """Under the pointer the name and its line change colour, and nothing behind the words: a filled
    row was as wide as the whole column. rest: another program, where the pointer waits first."""
    def middle(of, across):
        size = of.get_allocation()
        return of.translate_coordinates(win, round(size.width * across), size.height // 2)
    mouse.at(600, 300)
    settle(.2)
    mouse.at(602, 302)
    settle(.2)
    where = win.get_window().get_device_position(win.get_display().get_default_seat().get_pointer())
    left, top = 602 - where[1], 302 - where[2]

    def point(of, across):
        x, y = middle(of, across)
        return left + x, top + y
    mouse.at(*point(rest, .9))
    settle()
    edge, (start, height) = point(widget, .97), point(widget, 0)

    def look():
        """Far from the words, and the line: somewhere in the first few points, before the name begins."""
        return strip(*edge), strip(start - 2, height, 7)
    before = look()
    mouse.at(*point(widget, .9))
    settle()
    assert widget.get_state_flags() & Gtk.StateFlags.PRELIGHT, f"{what}: the pointer is not there"
    after = look()
    assert after[0] == before[0], f"{what}: filled under the pointer, {before[0].hex()} became {after[0].hex()}"
    assert after[1] != before[1], f"{what}: nothing shows where the pointer is"
    print(f"PASS {what}: only the line and the name change under the pointer")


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
        settle(1)
        # Last, with a mouse: it lies over the window, and its tooltip with it, until it has gone.
        app.open_view(["apps"])
        win = app.last
        page = win.current()
        wait(lambda: page.overview.items() and page.overview.items()[-1].get_mapped(), "Program again")
        settle()
        screen = win.get_display().get_monitor(0).get_geometry()
        mouse = Mouse(screen.width, screen.height)
        items = page.overview.items()
        only_words(win, mouse, items[9], items[0], "Alla program")
        page.pick("games")
        settle()
        rows = page.visible_rows()
        only_words(win, mouse, rows[3], rows[0], "A category's list")
        mouse.at(screen.width - 2, screen.height - 2)  # And out of the way of the probes that come after.
        settle(.8)
        win.destroy()
        settle()


main()
