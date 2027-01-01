"""Prova datorn: KLART tries itself on this computer, in real windows, and takes pictures of it.

First alone: windows open and close on a stage that covers the whole screen, so nothing of the person's own can
come with in a picture. Then together: the person presses the real keys and KLART sees what they do, and answers
what only a person can tell. At the end one PDF with the list and the pictures, and KLART-testlista.md filled in.

The windows are KLART's own, in a process of their own with a home made for the trial (selftest.make_home), so the
person's files, settings and open windows are left alone. What is changed on the way, the volume and the light, is
put back. selftest.py says what is tried and what counts as well.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import selftest  # noqa: E402
from selftest import ABSENT, NO, SKIPPED, YES, Result, ms  # noqa: E402
import xdg  # noqa: E402

KNOWN = "KLART_PROV"  # What the trial knows of the person's own session: where their documents are, and its environment.


def begin(argv):
    """The same program once more, in the trial's own home."""
    from gi.repository import GLib
    from model import Preferences
    home = xdg.cache() / "klart/prov"
    documents = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or str(Path.home() / "Dokument")
    selftest.make_home(home, Preferences(xdg.preferences()).values, [HERE / name for name in ("gryning.png", "kvall.jpg", "natt.jpg", "fjall.jpg")])
    known = {"documents": documents, "state": str(xdg.state()), "home": str(home),
             "own": {name: os.environ.get(name) for name in xdg.another_home(home, {})}}
    env = {**xdg.another_home(home), KNOWN: json.dumps(known)}
    os.execve(sys.executable, [sys.executable, "-B", str(HERE / "selftestapp.py"), *argv], env)


if __name__ == "__main__" and KNOWN not in os.environ:
    begin(sys.argv[1:])

# widgets first: it selects GTK 3 before gi loads it.
import widgets  # noqa: E402
from widgets import (POOL, T, P, CombinedHeader, Notice, Sheet, add, box, button, follow, glass, label, mark, run_async,  # noqa: E402
                     scroll, style)
import gi  # noqa: E402
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango, PangoCairo  # noqa: E402
import ai  # noqa: E402
import design  # noqa: E402
import health  # noqa: E402
import level  # noqa: E402
import pointer  # noqa: E402
import rest  # noqa: E402
import sound  # noqa: E402

GLib.set_prgname("se.klart.Prov")  # Its windows are its own, and frosted like KLART's other ones (wayfire.GLASS_VIEWS).
STRIPE = 60
WIDE, AROUND = 1600, 70  # A picture in the report is no wider than this, and shows so much of the stage around a window.


class Late(Exception):
    """What was waited for did not come."""


class Stage(Gtk.Window):
    """Covers the screen behind the trial's windows: KLART's own picture, or the stripes the glass is tried with."""

    def __init__(self, app, key):
        super().__init__(application=app, title=T("Prova datorn"))
        self.stripes, self.words, self.picture = False, "", None
        area = Gtk.DrawingArea()
        area.connect("draw", self.draw)
        self.add(area)
        self.connect("event", key)
        self.fullscreen()
        self.show_all()

    def say(self, words):
        self.words = words
        self.queue_draw()

    def draw(self, area, cr):
        width, height = area.get_allocated_width(), area.get_allocated_height()
        if self.stripes:
            for n in range(width // STRIPE + 1):
                cr.set_source_rgb(*((1, 1, 1) if n % 2 else (0, 0, 0)))
                cr.rectangle(n * STRIPE, 0, STRIPE, height)
                cr.fill()
            return False
        if self.picture is None or (self.picture.get_width(), self.picture.get_height()) != (width, height):
            import backdrop
            path = str(HERE / "gryning.png")
            try:
                _format, w, h = GdkPixbuf.Pixbuf.get_file_info(path)
                wide, tall, self.x, self.y = backdrop.cover(w, h, width, height)
                self.picture = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, wide, tall, False).new_subpixbuf(
                    max(0, int(-self.x)), max(0, int(-self.y)), width, height)
            except (GLib.Error, TypeError):
                self.picture = None
        if self.picture is not None:
            Gdk.cairo_set_source_pixbuf(cr, self.picture, 0, 0)
        cr.paint()
        if not self.words:  # The person's turn.
            return False
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription("Inter 11"))
        layout.set_text(self.words, -1)
        _ink, size = layout.get_pixel_extents()
        cr.set_source_rgba(0, 0, 0, .55)
        cr.rectangle(0, height - size.height - 20, width, size.height + 20)
        cr.fill()
        cr.move_to(design.CONTENT, height - size.height - 10)
        cr.set_source_rgb(1, 1, 1)
        PangoCairo.show_layout(cr, layout)
        return False


class Play:
    """A step as a generator: it yields seconds to wait, or (what to wait for, at most so many seconds)."""

    def __init__(self, work, done):
        self.work, self.done, self.check, self.until, self.over = work, done, None, 0, False
        self.source = GLib.timeout_add(10, self.tick)

    def stop(self):
        if not self.over:
            self.over = True
            GLib.source_remove(self.source)
            self.work.close()

    def tick(self):
        wrong = None
        try:
            if self.check is not None:
                if not self.check():
                    if time.monotonic() < self.until:
                        return True
                    wrong = Late()
            elif time.monotonic() < self.until:
                return True
            wanted = self.work.throw(wrong) if wrong else next(self.work)
        except StopIteration as end:
            return self.end(end.value, None)
        except Exception as err:
            return self.end(None, err)
        self.check, wait = wanted if isinstance(wanted, tuple) else (wanted, 10) if callable(wanted) else (None, wanted)
        self.until = time.monotonic() + wait
        return True

    def end(self, value, err):
        self.over = True
        self.done(value, err)
        return False


def soft(work):
    """Something slow, without standing still: value = yield from soft(lambda: …)"""
    answer = {}
    run_async(work, lambda value: answer.update(value=value), lambda err: answer.update(err=err))
    yield (lambda: bool(answer)), 600
    if "err" in answer:
        raise answer["err"] if isinstance(answer["err"], Exception) else OSError(str(answer["err"]))
    return answer["value"]


def inside(widget, name):
    """The first widget with a CSS class, below widget."""
    if widget.get_style_context().has_class(name) and widget.get_mapped():
        return widget
    for child in widget.get_children() if isinstance(widget, Gtk.Container) else ():
        found = inside(child, name)
        if found is not None:
            return found
    return None


class Trial:
    """What the steps in selftest.STEPS do. Each returns (state, what to say)."""

    def __init__(self, app, window, known):
        self.app, self.window, self.known = app, window, known
        self.home, self.results, self.facts = Path(known["home"]), {}, {}
        self.pictures, self.win, self.stage, self.news = self.home / ".prov", None, None, []
        self.pictures.mkdir(exist_ok=True)
        self.screen, self.photos = None, 0
        try:
            gi.require_version("Libxfce4windowing", "0.0")
            from gi.repository import Libxfce4windowing as Xfw
            self.screen = Xfw.Screen.get_default()
            self.screen.connect("window-opened", lambda _s, win: self.news.append((time.perf_counter(), win)))
        except (ImportError, ValueError, TypeError) as err:
            print("prov: no list of windows:", err, file=sys.stderr)

    # ------------------------------------------------------------ helpers
    def own(self):
        """The person's own environment, for the programs that belong to their session."""
        env = dict(os.environ)
        for name, value in self.known["own"].items():
            env.pop(name, None) if value is None else env.update({name: value})
        env.pop(KNOWN, None)
        return env

    def monitor(self):
        surface = self.stage.get_window() if self.stage else self.window.get_window()
        display = Gdk.Display.get_default()
        return (display.get_monitor_at_window(surface) if surface else None) or display.get_monitor(0)

    def photo(self, key, caption, win=None, size=None):
        """What is on the screen: win and a little of the stage around it, or the whole stage. A window always opens
        in the middle of the screen, and a program is not told where its windows are. size: what it opened with."""
        yield .5
        area = self.monitor().get_geometry()
        if win is not None:
            wide, high = (min(size + 2 * AROUND, most) for size, most in zip(size or win.get_size(), (area.width, area.height)))
            area.x, area.y = area.x + (area.width - wide) // 2, area.y + (area.height - high) // 2
            area.width, area.height = wide, high
        self.photos += 1
        path, whole = self.pictures / f"{self.photos:02d}-{key}.jpg", self.pictures / "bild.png"
        scale = min(self.monitor().get_scale_factor(), WIDE / max(1, area.width))

        def work():  # Not every grim can write JPEG.
            subprocess.run(["grim", "-l", "1", "-s", f"{scale:.4f}", "-g", f"{area.x},{area.y} {area.width}x{area.height}", str(whole)],
                           check=True, capture_output=True, timeout=20)
            GdkPixbuf.Pixbuf.new_from_file(str(whole)).savev(str(path), "jpeg", ["quality"], ["82"])
        try:
            yield from soft(work)
        except (OSError, subprocess.SubprocessError, GLib.Error) as err:
            print("prov: no picture:", err, file=sys.stderr)
            return
        self.taken.append((str(path), T(caption)))

    def shown(self, make):
        """A window and the time until it is first drawn."""
        drawn, begun = [], time.perf_counter()
        win = make()
        win.connect_after("draw", lambda *_: drawn.append(time.perf_counter()) if not drawn else None)
        yield (lambda: bool(drawn)), 20
        return win, drawn[0] - begun

    def explorer(self):
        """Utforskaren, the same window for the steps that need it, on Hem."""
        if self.win is None:
            self.win, self.took = yield from self.shown(lambda: self.app.window("files"))
        page = self.win.current()
        yield (lambda: page.monitor is not None), 15
        return page

    def close(self, win):
        if win is not None:
            win.destroy()
        yield .1

    def news_of(self, run, wanted, seconds):
        """(window, seconds) of another program's window that run() opened."""
        del self.news[:]
        begun = time.perf_counter()
        run()
        yield (lambda: any(wanted(win) for _at, win in self.news)), seconds
        at, win = next((at, win) for at, win in self.news if wanted(win))
        return win, at - begun

    @staticmethod
    def theirs(win):
        from windows import app_id
        return "se.klart.prov" not in app_id(win).lower()

    def shut(self, win):
        try:
            win.close(Gtk.get_current_event_time())
        except (AttributeError, GLib.Error, TypeError):
            pass

    # ------------------------------------------------------------ the computer
    def do_grafik(self):
        log = Path(self.known["state"]) / "klart/wayfire.log"
        try:
            text = log.read_text(errors="replace")
        except OSError:
            text = ""
        yield 0
        return selftest.graphics(os.environ.get("XDG_CURRENT_DESKTOP", "").lower(), text)

    def do_start(self):
        import matning
        return selftest.startup((yield from soft(matning.startup)))

    def do_minne(self):
        return (yield from soft(selftest.at_rest))

    def do_tjanster(self):
        self.facts = yield from soft(lambda: health.collect(prefs=dict(P)))
        return selftest.services(self.facts)

    def do_omstarter(self):
        import restore
        yield 0
        return selftest.crashes(restore.restarts(self.known["state"]))

    def do_disk(self):
        yield 0
        return selftest.room(self.facts)

    def do_skarm(self):
        import screensettings
        outputs = yield from soft(screensettings.read)
        return selftest.screen(outputs)

    def do_nat(self):
        self.net = yield from soft(selftest.network)
        return self.net[0]

    def do_wifi(self):
        yield 0
        return self.net[1]

    def do_batteri(self):
        import battery
        yield 0
        return selftest.battery_now(battery.read())

    def do_halsa(self):
        yield 0
        found = health.findings(self.facts)
        return YES, T("{n} förslag", n=len(found)) if found else T("inget att åtgärda")

    def do_uppdatering(self):
        return (yield from soft(selftest.updating))

    # ------------------------------------------------------------ the windows
    def do_glas(self):
        """An empty KLART window in front of black and white stripes: what comes through, and how sharp."""
        desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
        said = selftest.glass_says([], P["glass"], desktop) if desktop != "wayfire" or not P["glass"] else None
        if said:
            yield 0
            return said
        self.stage.stripes = True
        self.stage.queue_draw()
        pane = Gtk.Window(application=self.app, title=T("Prova datorn"))
        glass(pane)
        pane.add(box(True))
        pane.set_default_size(900, 420)
        pane.show_all()
        pane.present()
        try:
            yield 1
            area, path = self.monitor().get_geometry(), self.pictures / "glas.png"
            where = f"{area.x + area.width // 2 - 300},{area.y + area.height // 2 + 100} 600x1"
            yield from soft(lambda: subprocess.run(["grim", "-g", where, str(path)], check=True, capture_output=True, timeout=20))
            picture = GdkPixbuf.Pixbuf.new_from_file(str(path))
            data, step = picture.get_pixels(), picture.get_n_channels()
            row = [sum(data[n * step:n * step + 3]) / 3 for n in range(picture.get_width())]
            yield from self.photo("glas", "Ett tomt fönster framför skarpa ränder")
        finally:
            self.stage.stripes = False
            self.stage.queue_draw()
            pane.destroy()
        return selftest.glass_says(row, True, desktop)

    def do_oppna(self):
        """The person's own desktop opens a folder of the trial's: as Super + E does, from the command to the window."""
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        running = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner",
                                GLib.Variant("(s)", ("se.klart.Workspace",)), None, Gio.DBusCallFlags.NONE, 1000, None).unpack()[0]
        if not running or self.screen is None:
            yield 0
            return ABSENT, T("KLART:s skrivbord är inte igång.")
        times = []
        for _ in range(3):
            win, took = yield from self.news_of(
                lambda: subprocess.Popen(["klart", "files", str(self.home / "Projekt")], env=self.own(), start_new_session=True), self.theirs, 20)
            times.append(took)
            yield .6
            self.shut(win)
            yield .6
        self.stage.present()
        took = sorted(times)[1]
        return YES if took < 1.5 else NO, T("{time} från tangenten till fönstret", time=ms(took))

    def do_hem(self):
        yield from self.explorer()
        yield from self.photo("hem", "Utforskaren visar Hem", self.win)
        return YES, ms(self.took)

    def do_bilder(self):
        import icons
        page = yield from self.explorer()
        page.load(self.home / "Bilder")
        yield (lambda: page.monitor is not None and len(page.store) >= 4), 15
        yield (lambda: all(row[6].get_width() == icons.PREVIEW_W for row in page.listing if row[4].endswith(("png", "jpg")))), 30
        yield from self.photo("bilder", "En mapp med bilder", self.win)
        return YES, ""

    def do_titta(self):
        page = yield from self.explorer()
        page.load(self.home / "Bilder")
        yield (lambda: page.monitor is not None and len(page.store) >= 4), 15
        page.select_path(Gtk.TreePath.new_from_indices([0]))
        page.quick_look()
        yield .6
        first = page.look.path
        yield from self.photo("snabbvisning", "Snabbvisning")
        page.look.key(None, type("Key", (), {"keyval": Gdk.KEY_Right})())
        yield .4
        second = page.look.path
        page.look.destroy()
        return (YES, "") if first != second else (NO, T("Nästa bild kom inte."))

    def do_sokmapp(self):
        page = yield from self.explorer()
        page.load(self.home / "Dokument/Ekonomi")
        yield (lambda: page.monitor is not None and len(page.store) == 2), 15
        page.type_to_find("b")
        page.search.set_text("budget")
        yield (lambda: len(page.store) == 1), 5
        page.clear_search()
        yield (lambda: len(page.store) == 2), 5
        return YES, ""

    def do_flikar(self):
        page = yield from self.explorer()
        page.load(self.home)
        self.win.page("files", self.home / "Projekt", True)
        yield (lambda: self.win.tabs.get_n_pages() == 2), 5
        size = self.win.get_size()
        self.win.resize(440, 560)
        yield (lambda: self.win.tabs.get_allocated_width() <= 500), 5
        yield from self.photo("smalt", "Två flikar i ett smalt fönster", self.win, size)
        self.win.resize(*size)
        yield (lambda: self.win.tabs.get_allocated_width() > 600), 5
        self.win.close_page(self.win.current())
        yield (lambda: self.win.tabs.get_n_pages() == 1), 5
        return YES, ""

    def do_paneler(self):
        yield from self.explorer()
        widths = {}
        for kind in ("files", "apps", "settings"):
            if kind != "files":
                self.win.settings() if kind == "settings" else self.win.page(kind)
            yield .5
            page = self.win.current()
            side = inside(page, "side")
            widths[kind] = side.get_allocated_width() if side is not None else 0
            if kind != "files":
                self.win.close_page(page)
                yield .2
        same = len(set(widths.values())) == 1 and min(widths.values()) > 0
        return (YES, f"{widths['files']} px") if same else (NO, " · ".join(f"{width} px" for width in widths.values()))

    def do_papperskorg(self):
        import trash
        path = self.home / "Dokument/Slängd å ä ö.txt"
        path.write_text("Kom tillbaka.\n", encoding="utf-8")
        Gio.File.new_for_path(str(path)).trash(None)
        yield .2
        found = [item for item in trash.read(trash.places(trash.home_trash(), [])) if item.origin == path]
        if path.exists() or not found:
            return NO, T("Filen kom inte till papperskorgen.")
        trash.restore(found[0])
        return (YES, "") if path.read_text(encoding="utf-8") == "Kom tillbaka.\n" else (NO, T("Filen kom inte tillbaka."))

    def do_installningar(self):
        yield from self.explorer()
        self.win.settings()
        page, empty = self.win.current(), []
        for name in page.links:
            page.select(name)
            yield .4
            if not page.content.get_children():
                empty.append(T(name))
            if name in ("Skrivbord", "Bildskärm", "System"):  # Never Nätverk: it shows the names of networks.
                yield from self.photo("installningar", f"{T('Inställningar')} · {T(name)}", self.win)
        self.win.close_page(page)
        return (NO, ", ".join(empty)) if empty else (YES, T("{n} sidor", n=len(page.links)))

    def engine(self):
        import entries
        import findex
        from search import Search
        index = findex.index_path(self.home)
        findex.write(index, findex.scan([self.home])[0])
        return Search(*entries.gather(index, self.home, P["language"]))

    def do_sok(self):
        engine = yield from soft(self.engine)
        return selftest.searching(engine)

    def do_sokpanel(self):
        self.app.search()
        panel = self.app.sok
        if panel is None:
            return NO, T("Panelen kunde inte öppnas.")
        yield (lambda: panel.is_open() and not panel.loading), 10
        panel.entry.set_text("skärm")
        yield (lambda: bool(panel.found)), 5
        yield from self.photo("sok", "Sök", self.win)
        panel.close()
        yield .2
        return YES, ""

    def do_strom(self):
        self.app.choices("power")
        panel = self.app.sok
        if panel is None:
            return NO, T("Panelen kunde inte öppnas.")
        yield (lambda: panel.is_open()), 5
        yield from self.photo("strom", "Ström", self.win)
        names = [option[0] for option in panel.choice or ()]
        panel.close()  # Nothing is chosen.
        yield .2
        return (YES, "") if T("Stäng av") in names else (NO, ", ".join(names))

    def do_morkt(self):
        page = yield from self.explorer()
        before = P["dark"]
        try:
            P["dark"] = not before
            style()
            page.load(self.home)
            self.app.renew_windows(False)
            yield from self.photo("morkt", "Ljust läge" if before else "Mörkt läge", self.win)
        finally:
            P["dark"] = before
            style()
            self.app.renew_windows(False)
        return YES, ""

    def do_ark(self):
        yield from self.explorer()
        width = self.monitor().get_geometry().width
        if width < design.BIG:
            return ABSENT, T("Skärmen är {w} punkter bred. Arket kommer från {big}.", w=width, big=design.BIG)
        self.win.maximize()
        try:
            yield (lambda: self.win.klart_sheet.shown), 5
            yield from self.photo("ark", "Maximerat till ett ark")
        finally:
            self.win.unmaximize()
        yield .4
        return YES, ""

    # ------------------------------------------------------------ with a real mouse
    def mouse(self):
        """A mouse of the trial's own, for the whole desk of screens."""
        display = Gdk.Display.get_default()
        areas = [display.get_monitor(n).get_geometry() for n in range(display.get_n_monitors())]
        try:
            return pointer.Mouse(max(area.x + area.width for area in areas), max(area.y + area.height for area in areas))
        except (OSError, KeyError, AssertionError) as err:
            print("prov: no mouse:", err, file=sys.stderr)
            return None

    def corner(self, mouse):
        """Where the window's corner is on the screen: Wayland says only where the pointer is in the window."""
        area = self.monitor().get_geometry()
        middle = area.x + area.width // 2, area.y + area.height // 2
        for off in (4, 0):  # Moved, or nothing is said.
            mouse.at(middle[0] + off, middle[1])
            yield .15
        surface = self.win.get_window()
        _win, x, y, _keys = surface.get_device_position(surface.get_display().get_default_seat().get_pointer())
        return middle[0] - x, middle[1] - y

    def pulled(self, mouse, start, end, held=None):
        """Press, move, let go, as a hand does."""
        mouse.at(*start)
        yield .15
        mouse.button(True)
        yield .1
        for n in range(1, 21):
            mouse.at(*(a + (b - a) * n / 20 for a, b in zip(start, end)))
            yield .02
        yield .3
        if held is not None:
            yield from held()
        mouse.button(False)
        yield .3

    def do_dra(self):
        page = yield from self.explorer()
        folder = self.home / "Projekt"
        page.load(folder)
        yield (lambda: page.monitor is not None and {row[4] for row in page.store} >= {"Läs mig.txt", "Källkod"}), 15
        yield .4
        mouse = self.mouse()
        if mouse is None:
            return ABSENT, T("Det finns ingen mus att dra med.")
        corner = yield from self.corner(mouse)

        def at(name):
            place = next(row.path for row in page.store if row[4] == name)
            if page.view() is page.grid:
                _found, area = page.grid.get_cell_rect(place, None)
                x, y = area.x + area.width // 2, area.y + area.height // 2
            else:
                area = page.tree.get_cell_area(place, page.tree.get_column(0))
                x, y = page.tree.convert_bin_window_to_widget_coords(area.x + 30, area.y + area.height // 2)
            x, y = page.view().translate_coordinates(self.win, x, y)
            return corner[0] + x, corner[1] + y
        yield from self.pulled(mouse, at("Läs mig.txt"), at("Källkod"), lambda: self.photo("dra", "En fil dras till en mapp", self.win))
        try:
            yield (folder / "Källkod/Läs mig.txt").is_file, 5
        except Late:
            return NO, T("Filen kom inte till mappen.")
        page.undo()
        yield (folder / "Läs mig.txt").is_file, 5
        return YES, ""

    def do_rubrik(self):
        """The last with Utforskaren's own window: after this it no longer stands in the middle."""
        yield from self.explorer()
        mouse = self.mouse()
        if mouse is None:
            return ABSENT, T("Det finns ingen mus att dra med.")
        before = yield from self.corner(mouse)
        # To the left in the header, where nothing stands. The corner is the shadow's, outside what is seen.
        spot = self.win.klart_header.translate_coordinates(self.win, 130, self.win.klart_header.get_allocated_height() // 2)
        grip = before[0] + spot[0], before[1] + spot[1]
        yield from self.pulled(mouse, grip, (grip[0] + 90, grip[1] + 50))
        after = yield from self.corner(mouse)
        said = []
        if abs(after[0] - before[0] - 90) > 30 or abs(after[1] - before[1] - 50) > 30:
            said.append(T("Fönstret följde inte med när rubriken drogs."))
        grip = after[0] + spot[0], after[1] + spot[1]
        mouse.at(*grip)
        yield .15
        mouse.button(True, pointer.RIGHT)
        yield .05
        mouse.button(False, pointer.RIGHT)
        yield .5
        if os.environ.get("XDG_CURRENT_DESKTOP", "").lower() != "labwc":  # Labwc's own menu is not seen from here.
            menus = [found for found in Gtk.Menu.get_for_attach_widget(self.win.klart_header) if found.get_visible()]
            if not menus:
                said.append(T("Högerklick gav ingen meny."))
            for found in menus:
                found.popdown()
        else:
            mouse.click((after[0] + 400, after[1] + 400), lambda _seconds: None)
        yield .6
        mouse.at(*grip)
        yield .1
        for down in (True, False, True, False):
            mouse.button(down)
            yield .05
        try:
            yield self.win.is_maximized, 4
        except Late:
            said.append(T("Dubbelklick fyllde inte skärmen."))
        self.win.unmaximize()
        yield .5
        self.win.destroy()
        self.win = None
        return (NO, " ".join(said)) if said else (YES, "")

    # ------------------------------------------------------------ the programs
    def do_anteckningar(self):
        win, took = yield from self.shown(lambda: self.app.program("notes", []) or self.app.last)
        yield .4
        words = "å ä ö Å Ä Ö é ü"
        win.text.set_text(f"# Provet\n\n{words}\n\n- [ ] Köp kaffe\n- [x] Ring morbror Nils\n")
        yield .6
        yield from self.photo("anteckningar", "Anteckningar", win)
        win.flush()
        path = win.page
        yield from self.close(win)
        kept = words in Path(path).read_text(encoding="utf-8")
        return (YES, ms(took)) if kept else (NO, T("Texten sparades inte som den skrevs."))

    def do_terminal(self):
        if "terminal" not in sys.modules:
            import terminal  # noqa: F401
            GLib.set_prgname("se.klart.Prov")  # It calls itself Terminal when it is loaded.
        terminal = sys.modules["terminal"]

        def make():
            win = terminal.Window(self.app)
            win.tab(str(self.home))
            win.show_all()
            win.present()
            return win
        win, took = yield from self.shown(make)
        term = win.current().term
        yield (lambda: win.current().pid), 10
        yield .5
        term.feed_child(b"echo \xc3\xa5\xc3\xa4\xc3\xb6-$((6*7))\n")
        text = (lambda: term.get_text_format(terminal.Vte.Format.TEXT)) if hasattr(term, "get_text_format") else (lambda: term.get_text(None, None)[0])
        yield (lambda: "åäö-42" in (text() or "")), 10
        yield from self.photo("terminal", "Terminal", win)
        win.current().closing = True
        yield from self.close(win)
        return YES, ms(took)

    def do_aifonster(self):
        win, took = yield from self.shown(lambda: self.app.program("ai", [str(self.home)]) or self.app.last)
        yield from self.photo("ai", "AI", win)
        yield from self.close(win)
        return YES, ms(took)

    def do_program(self):
        yield from self.explorer()
        page = self.win.page("apps")
        yield .8
        page = self.win.current()
        hidden, count = not page.finder.entry.get_mapped(), len(page.overview.items())
        page.finder.type("w")
        yield (lambda: page.finder.entry.get_mapped() and len(page.visible_rows()) > 0), 5
        self.win.close_page(page)
        if not hidden or not count:
            return NO, T("{n} program", n=count)
        return YES, T("{n} program", n=count)

    def do_aisvar(self):
        client = ai.Ollama()

        def work():
            try:
                ai.start(client)
            except ai.Unavailable:
                return None
            advice = ai.recommend(ai.read_hardware())
            name = next((name for name in (P["ai_text"], advice.text) if name and client.has(name)), None)
            if not name:
                return None
            begun = time.monotonic()
            said = client.chat(name, [{"role": "user", "content": T("Vad heter Sveriges huvudstad? Svara med ett ord.")}], temperature=0, limit=400)
            return name, said, time.monotonic() - begun, client.speed
        found = yield from soft(work)
        POOL.submit(client.rest)  # It would lie in memory for five minutes more.
        if not found:
            return ABSENT, T("Ingen AI-modell är hämtad.")
        name, said, took, speed = found
        import models
        text = f"{T(models.title(name))} · {ms(took)}" + (f" · {selftest.number(speed)} token/s" if speed else "")
        return (YES, text) if "stockholm" in said.lower() else (NO, text + " · " + T("fel svar"))

    def outside(self, names, arguments, caption, look=3):
        """Another program in the trial's home: its window comes, and is closed again. Twice: the first time it makes
        its own settings, which nobody waits for on other days."""
        program = next(filter(None, map(shutil.which, names)), None)
        if program is None or self.screen is None:
            yield 0
            return ABSENT, T("Programmet är inte installerat.")
        run, times = {}, []

        def start():
            run["it"] = subprocess.Popen([program, *arguments], start_new_session=True, cwd=str(self.home), stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={k: v for k, v in os.environ.items() if k != KNOWN})
        for turn in range(2):
            try:
                win, took = yield from self.news_of(start, self.theirs, 90)
                times.append(took)
                yield look
                if not turn:
                    yield from self.photo(names[0], caption)
                self.shut(win)
                yield 1.5
            except Late:
                if not times:
                    raise
            finally:
                if run:
                    try:
                        os.killpg(run["it"].pid, 15)
                    except ProcessLookupError:
                        pass
                    GLib.timeout_add(500, lambda it=run["it"]: it.poll() is None)
            yield 1.5
        self.stage.present()
        return YES, T("{time}, och {first} allra första gången", time=ms(times[-1]), first=ms(times[0])) if len(times) > 1 else ms(times[0])

    def do_writer(self):
        return (yield from self.outside(("libreoffice", "soffice"), ("--norestore", "--nologo", "--writer", f"-env:UserInstallation=file://{self.home}/lo"), "Writer"))

    def do_firefox(self):
        folder = self.home / "firefox"
        folder.mkdir(exist_ok=True)
        return (yield from self.outside(("firefox-esr", "firefox"), ("--offline", "--no-remote", "--profile", str(folder), "about:blank"), "Firefox"))

    def do_vscodium(self):
        folder = self.home / "codium"
        return (yield from self.outside(("codium",), ("--new-window", "--disable-telemetry", "--disable-updates", "--user-data-dir", str(folder),
                                                      "--extensions-dir", str(folder / "ext"), str(self.home / "Projekt")), "VSCodium", 4))

    # ------------------------------------------------------------ together
    def do_bokstaver(self):
        entry = self.window.field()
        yield (lambda: "åäö" in "".join(entry.get_text().lower().split())), 120
        return YES, ""

    def do_super_e(self):
        if self.screen is None:
            yield 0
            return ABSENT, ""
        win, _took = yield from self.news_of(lambda: None, self.theirs, 120)
        yield .8
        self.shut(win)
        yield .4
        self.window.present()
        return YES, ""

    def do_super_sok(self):
        window = self.window
        yield window.has_toplevel_focus, 30
        yield (lambda: not window.has_toplevel_focus()), 120
        window.ask(T("Tryck Esc så stängs Sök"))
        yield window.has_toplevel_focus, 120
        return YES, ""

    def share(self):
        """How much of the screen the window takes, across and down, without its shadow."""
        screen = self.monitor().get_geometry()
        width, height = self.window.get_size()
        return width / max(1, screen.width), height / max(1, screen.height)

    def do_halva(self):
        yield (lambda: .42 < self.share()[0] < .58 and self.share()[1] > .8), 120
        self.window.ask(T("Tryck Super + ↓ för att gå tillbaka"))
        high = self.share()[1]
        yield (lambda: self.share()[1] < .95 * high), 120
        return YES, ""

    def do_hela(self):
        full = lambda: bool(self.window.get_window().get_state() & Gdk.WindowState.FULLSCREEN)
        yield full, 120
        self.window.ask(T("Tryck Super + F igen"))
        yield (lambda: not full()), 120
        return YES, ""

    def itself(self):
        from windows import app_id
        for win in self.screen.get_windows() if self.screen else ():
            if app_id(win).lower() == "se.klart.prov" and win.get_name() == self.window.get_title():
                return win
        return None

    def do_gomma(self):
        win = self.itself()
        if win is None:
            yield 0
            return ABSENT, ""
        yield win.is_minimized, 120
        yield .5
        self.window.present()
        seats = self.screen.get_seats()
        if win.is_minimized() and seats:
            win.activate(seats[0], Gtk.get_current_event_time())
        return YES, ""

    def do_alttab(self):
        other = Gtk.Window(application=self.app, title=T("Ett annat fönster"))
        glass(other)
        middle = label("Ett annat fönster", "ai-question")
        middle.set_halign(Gtk.Align.CENTER)
        other.add(middle)
        other.set_default_size(420, 240)
        other.show_all()
        try:
            yield .6
            self.window.present()
            yield self.window.has_toplevel_focus, 10
            yield (lambda: other.has_toplevel_focus()), 120
        finally:
            other.destroy()
        yield .3
        self.window.present()
        return YES, ""

    def do_volym(self):
        before = yield from soft(lambda: sound.read(sound.SINK))
        if before is None:
            return ABSENT, T("Datorn har inget ljudkort som svarar.")
        seen = {}

        def look():
            seen["now"] = sound.read(sound.SINK)
            return seen["now"] != before
        yield look, 120
        now = seen["now"]
        sound.set_volume(sound.SINK, before[0])
        sound.set_mute(sound.SINK, before[1])
        return YES, f"{before[0]} → {now[0]} %" if before[0] != now[0] else ""

    def do_ljus(self):
        before = level.light()
        if before is None:
            yield 0
            return ABSENT, T("Skärmen har sina egna knappar.")
        yield (lambda: level.light() != before), 120
        now = level.light()
        subprocess.run(["brightnessctl", "-q", "set", f"{before}%"], check=False, timeout=5)
        return YES, f"{before} → {now} %"

    def do_usb(self):
        monitor, seen = Gio.VolumeMonitor.get(), []
        links = [monitor.connect(signal, lambda *_: seen.append(1)) for signal in ("drive-connected", "volume-added", "mount-added")]
        try:
            yield (lambda: bool(seen)), 300
        finally:
            for link in links:
                monitor.disconnect(link)
        return YES, ""

    def do_ljud(self):
        """Two tones, and at the same time what goes to the sound card is listened to. The person says the rest."""
        before = yield from soft(lambda: sound.read(sound.SINK))
        if before is None:
            return ABSENT, T("Datorn har inget ljudkort som svarar.")
        path, heard = selftest.tones(self.home / "toner.wav"), self.home / "hort.wav"
        if before[1] or before[0] < 25:  # Too low to be heard: for the tones only.
            sound.set_mute(sound.SINK, False)
            sound.set_volume(sound.SINK, 40)
        try:
            listener = subprocess.Popen(["pw-record", "-P", "{ stream.capture.sink = true }", "--format", "s16", str(heard)],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            yield .6
            done = subprocess.Popen(["pw-play", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            yield (lambda: done.poll() is not None), 15
            yield .3
            listener.send_signal(2)
            yield (lambda: listener.poll() is not None), 5
        except (OSError, Late):
            return NO, T("Tonerna kunde inte spelas.")
        finally:
            if before[1] or before[0] < 25:
                sound.set_volume(sound.SINK, before[0])
                sound.set_mute(sound.SINK, before[1])
        if selftest.loudest(heard) < .01:
            return NO, T("Inget ljud kom fram till ljudkortet.")
        return YES, ""

    def do_las(self):
        yield rest.locked, 120
        yield (lambda: not rest.locked()), 600
        yield 1
        self.window.present()
        return YES, ""

    def do_vila(self):
        """Asleep for twenty seconds. The clock that runs while the computer sleeps says if it did."""
        gone = lambda: time.clock_gettime(time.CLOCK_BOOTTIME) - time.clock_gettime(time.CLOCK_MONOTONIC)
        before = gone()
        subprocess.run(["systemd-run", "--user", "--collect", "--quiet", "--on-active=20", "--timer-property=AccuracySec=1s",
                        "--timer-property=WakeSystem=yes", "true"], check=False, capture_output=True, timeout=10)
        asked = subprocess.run(["systemctl", "suspend"], check=False, capture_output=True, text=True, timeout=30)
        if asked.returncode:
            return NO, T("Datorn ville inte somna.")
        try:
            yield (lambda: gone() - before > 2), 60
        except Late:
            return NO, T("Datorn somnade inte.")
        slept, locked = gone() - before, rest.locked()
        yield (lambda: not rest.locked()), 600
        yield 1
        self.window.present()
        if not locked:
            return NO, T("Skärmen var inte låst när datorn vaknade.")
        return YES, T("sov i {n} s och var låst när den vaknade", n=f"{slept:.0f}")


class Window(Gtk.ApplicationWindow):
    """Before, what to press or answer, and what came of it. One thing at a time."""

    def __init__(self, app, known, alone=False):
        super().__init__(application=app, title=T("Prova datorn"))
        glass(self)
        self.set_default_size(720, 460)
        self.app_, self.known, self.alone, self.steps = app, known, alone, selftest.ALONE
        self.trial, self.play, self.queue, self.step = None, None, [], None
        page = box(True)
        Sheet(self, page, design.READ)
        self.count = label("", "small", raw=True)
        add(page, CombinedHeader(self, end=[self.count]))
        middle = add(page, box(True, cls="reading"), True)
        column = box(True, space=design.VSPACE)
        column.set_halign(Gtk.Align.CENTER)
        column.set_valign(Gtk.Align.CENTER)
        for side in ("start", "end", "top", "bottom"):
            getattr(column, f"set_margin_{side}")(design.CONTENT)
        add(middle, scroll(column), True)
        self.heading, self.text, self.more = (self.words(column, cls) for cls in ("ai-question", None, "ai-subline"))
        self.entry = add(column, Gtk.Entry(halign=Gtk.Align.CENTER, width_chars=34))
        self.entry.connect("activate", lambda *_: self.entered())
        row = add(column, box(space=8))
        row.set_halign(Gtk.Align.CENTER)
        row.set_margin_top(design.VSPACE)
        self.first = add(row, mark(button("", lambda: self.press(0), raw=True), "suggested-action"))
        self.second = add(row, button("", lambda: self.press(1), raw=True))
        self.third = add(row, button("", lambda: self.press(2), raw=True))
        for hidden in (self.text, self.more, self.entry, self.first, self.second, self.third):
            hidden.set_no_show_all(True)
        self.status = Notice(page, "", limit=70)
        self.connect("key-press-event", self.key)
        self.connect("destroy", lambda *_: self.stop())
        follow(lambda: None, self)
        self.show_all()
        self.welcome()

    def words(self, parent, cls):
        text = add(parent, label("", cls, raw=True))
        text.set_line_wrap(True)
        text.set_justify(Gtk.Justification.CENTER)
        text.set_xalign(.5)
        text.set_max_width_chars(60)
        return text

    def page(self, heading, text="", more="", buttons=(), entry=False, focus=True):
        """buttons: (words, what they do), the first the one that is meant."""
        self.heading.set_text(heading)
        for widget, words in ((self.text, text), (self.more, more)):
            widget.set_text(words)
            widget.set_visible(bool(words))
        self.entry.set_visible(entry)
        self.entry.set_text("")
        self.acts = [act for _words, act in buttons]
        for widget, pair in zip((self.first, self.second, self.third), [*buttons, None, None, None]):
            widget.set_visible(pair is not None)
            if pair is not None:
                widget.set_label(pair[0])
        mark(self.first, "suggested-action", focus)  # Not when the keys are what is meant.
        if entry:
            self.entry.grab_focus()
        elif focus and buttons:
            self.first.grab_focus()
        else:
            self.set_focus(None)

    def press(self, n):
        self.acts[n]()

    def ask(self, words):
        """The next thing to press, in the same step."""
        self.heading.set_text(words)

    def field(self):
        self.entry.show()
        self.entry.grab_focus()
        return self.entry

    # ------------------------------------------------------------ before
    def welcome(self):
        self.count.set_text("")
        self.page(T("Låt datorn prova sig själv"),
                  T("Den öppnar fönster, mäter och tar bilder i ett par minuter. Rör inget så länge.\n"
                    "Sedan provar ni resten tillsammans: tangenterna, ljudet och det bara du kan se."),
                  T("På bilderna syns bara provets egna mappar. Inget skickas någonstans."),
                  [(T("Börja"), self.begin), (T("Inte nu"), self.destroy)])

    def begin(self):
        self.trial = Trial(self.app_, self, self.known)
        self.hide()
        self.trial.stage = Stage(self.app_, self.escape)
        self.queue = list(self.steps)
        self.total = len(self.queue)
        GLib.timeout_add(900, self.next)

    def escape(self, _window, event):
        """Esc from a real keyboard ends the part the computer does alone."""
        if self.trial.stage.words and event.type == Gdk.EventType.KEY_PRESS and event.get_keyval()[1] == Gdk.KEY_Escape:
            self.queue = []
            if self.play:
                self.play.stop()
            GLib.idle_add(self.alone_over)
            return True
        return False

    def next(self):
        if not self.queue:
            self.alone_over()
            return False
        self.step = self.queue.pop(0)
        trial = self.trial
        trial.taken = []
        trial.stage.say(f"{T('KLART provar datorn')}   ·   {T('{n} av {total}', n=self.total - len(self.queue), total=self.total)}   ·   {T(self.step.title)}"
                        f"          {T('Rör inget. Esc avbryter.')}")
        self.play = Play(getattr(trial, "do_" + self.step.key)(), self.done)
        return False

    def note(self, value, err):
        """What came of a step: its own answer, or the error it stopped by."""
        if err is not None and not isinstance(err, Late):
            print(f"prov: {self.step.key}: {err!r}", file=sys.stderr, flush=True)
        state, said = value if value else (NO, T("Det kom inte i tid.") if isinstance(err, Late) else str(err) or type(err).__name__)
        result = self.trial.results[self.step.key] = Result(state, said, list(self.trial.taken))
        return result

    def done(self, value, err):
        result = self.note(value, err)
        if self.alone:
            print(f"{selftest.MARKS[result.state]} {self.step.key}: {result.said}", flush=True)
        GLib.timeout_add(60, self.next)

    def alone_over(self):
        trial = self.trial
        if trial.win is not None:
            trial.win.destroy()
            trial.win = None
        if self.alone:
            return self.finish()
        trial.stage.say("")
        self.show()
        self.present()
        self.page(T("Det gick bra, nu är det din tur") if selftest.counted(trial.results)[NO] == 0 else T("Klart, nu är det din tur"),
                  T("Tryck på riktiga tangenter när KLART ber om det. Det märks av sig självt när det fungerar."),
                  selftest.summary(trial.results), [(T("Fortsätt"), self.together), (T("Hoppa till rapporten"), self.finish)])
        return False

    # ------------------------------------------------------------ together
    def together(self):
        self.queue = [step for step in selftest.STEPS if step.group in (selftest.TOGETHER, selftest.REST)]
        self.total = len(self.queue)
        self.ask_next()

    def ask_next(self):
        if not self.queue:
            return self.finish()
        self.step = step = self.queue.pop(0)
        self.trial.taken = []
        self.count.set_text(T("{n} av {total}", n=self.total - len(self.queue), total=self.total))
        skip = (T("Hoppa över"), lambda: self.answer(SKIPPED))
        if step.key == "vila":
            self.page(T("Ska datorn få somna?"), T(step.does), "", [(T("Somna"), self.watch), skip])
        elif step.does:
            self.page(T(step.does), "", "", [(T("Det händer inget"), lambda: self.answer(NO)), skip], focus=False)
            self.watch()
        elif step.key == "ljud":
            self.page(T("Lyssna"), "", "", [skip])
            self.watch()
        else:
            self.question()
        return False

    def watch(self):
        if self.play:
            self.play.stop()
        self.play = Play(getattr(self.trial, "do_" + self.step.key)(), self.seen)

    def question(self):
        self.page(T(self.step.asks), "", "", [(T("Ja"), lambda: self.answer(YES)), (T("Nej"), self.why), (T("Hoppa över"), lambda: self.answer(SKIPPED))])

    def seen(self, value, err):
        """The computer saw what it waited for. Sound goes on to the question: only the person hears."""
        if value and value[0] == YES and self.step.asks:
            return self.question()
        self.note(value, err)
        GLib.timeout_add(350, lambda step=self.step: self.ask_next() if self.step is step else False)  # Not if the person was quicker.

    def why(self):
        self.page(T("Vad var fel?"), "", T("Går att lämna tomt. Enter går vidare."), [(T("Vidare"), self.entered)], entry=True)

    def entered(self):
        if self.acts and self.acts[0] == self.entered:
            self.answer(NO, self.entry.get_text().strip())

    def answer(self, state, said=""):
        if self.play:
            self.play.stop()
        self.trial.results[self.step.key] = Result(state, said)
        self.ask_next()

    # ------------------------------------------------------------ after
    def finish(self):
        """The report: the list, the pictures and what is left."""
        trial, self.step = self.trial, None
        if trial.stage is not None:
            trial.stage.destroy()
            trial.stage = None
        self.count.set_text("")
        if not self.alone:
            self.page(T("Skriver rapporten …"))

        def work():  # A program of its own: cairo does not draw a PDF in a thread beside GTK.
            job = trial.home / "rapport.json"
            job.write_text(json.dumps({"results": {key: vars(result) for key, result in trial.results.items()}, "language": P["language"],
                                       "facts": trial.facts or health.collect(prefs=dict(P)), "folder": str(Path(self.known["documents"]) / "KLART prov")}))
            done = subprocess.run([sys.executable, "-B", str(HERE / "selftestpdf.py"), str(job)], capture_output=True, text=True, timeout=300)
            if done.returncode:
                raise OSError(done.stderr.strip().splitlines()[-1] if done.stderr.strip() else T("Rapporten kunde inte skrivas."))
            return [Path(line) for line in done.stdout.splitlines()[-2:]]

        def over(paths):
            self.report = paths[0]
            if self.alone:
                print(f"{selftest.summary(trial.results)}\n{paths[0]}\n{paths[1]}", flush=True)
                return self.destroy()
            bad = [T(step.title) + (f": {trial.results[step.key].said}" if trial.results[step.key].said else "") for step in selftest.STEPS
                   if step.key in trial.results and trial.results[step.key].state == NO]
            self.page(selftest.summary(trial.results), "\n".join(bad[:6]),
                      T("Rapporten ligger i Dokument, i mappen KLART prov. Den har listan och alla bilder i en fil."),
                      [(T("Visa rapporten"), lambda: self.open(paths[0])), (T("Visa i mappen"), lambda: self.open(paths[0].parent))])
            return None

        def failed(err):
            print("prov:", repr(err), file=sys.stderr, flush=True)
            self.status.set_text(str(err))
            if self.alone:
                self.destroy()
        run_async(work, over, failed)
        return False

    def open(self, path):
        command = ["klart", "files", str(path)] if path.is_dir() else ["xdg-open", str(path)]
        subprocess.Popen(command, env=self.trial.own(), start_new_session=True)

    def key(self, _window, event):
        """Delete says no to a question, as in Boken. Enter is the button in focus."""
        if self.step and self.step.asks and event.keyval == Gdk.KEY_Delete and self.second.get_visible() and not self.entry.get_visible():
            self.press(1)
            return True
        return False

    def stop(self):
        if self.play:
            self.play.stop()
        if self.trial and self.trial.stage is not None:
            self.trial.stage.destroy()
        self.app_.quit()


def session():
    """KLART's own windows in this process, without what is plugged in: its names are not for the pictures."""
    import folder
    import ui
    folder.Folder.fill_drives = lambda self: None
    GLib.set_prgname("se.klart.Prov")
    app = ui.Session()
    app.set_application_id("se.klart.Prov")
    app.set_flags(Gio.ApplicationFlags.FLAGS_NONE)
    app.register()
    return app


def main(argv):
    known, app = json.loads(os.environ[KNOWN]), session()
    if app.get_is_remote():
        app.activate()  # It is open already, and comes to the front.
        return 0
    window = Window(app, known, "--sjalv" in argv)
    only = [word for word in argv if word in selftest.BY_KEY]  # klart prov --sjalv dra: just that, after a repair.
    if only:
        window.steps = [selftest.BY_KEY[key] for key in only]
    if window.alone:
        GLib.timeout_add(600, lambda: window.begin() and False)
    app.connect("activate", lambda *_: window.present() if window.get_visible() else None)
    app.hold()
    code = app.run([])
    shutil.rmtree(known["home"], ignore_errors=True)
    return code


assert widgets  # Loaded first, and used by everything above.
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
