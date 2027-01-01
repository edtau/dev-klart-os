#!/usr/bin/python3
"""Native KLART workspace for Labwc. One user session, multiple independent windows."""
import ctypes
from datetime import datetime
import gc
import os  # noqa: F401  Tests reach the session environment through ui.os.
from pathlib import Path
import shutil
import subprocess
import sys
import time

import faulthandler
faulthandler.enable()  # A crash in GTK leaves its Python stack in the session log (klart logg).


def one_heap():
    """Photos are read in threads. glibc gives each thread memory of its own, which give_back cannot
    return: 180 MiB were left after 1 200 photos, and 0.3 with one heap for all. Python runs one
    thread at a time anyway, so they do not wait for each other."""
    try:
        ctypes.CDLL(None).mallopt(-8, 1)  # M_ARENA_MAX, malloc.h
    except (OSError, AttributeError):
        pass  # Not glibc: nothing to do.


one_heap()  # Before GTK, which starts threads as soon as it is loaded.
import widgets  # noqa: F401  Sets GTK_CSD and the GTK version before anything else loads Gtk.
from gi.repository import Gtk, Gdk, Gio, GLib, GdkPixbuf
import backdrop
import compositor
import findex
import wallpapers
import daylight
import restore
import palette
import wayfire
import display
import lang
import storethemes
import xdg
import switcher  # noqa: F401  Tests read switcher constants through ui.switcher.
from switcher import Switcher
from model import codium_settings, geany_settings, ini_keys, retire_desktop, seed, write_gtk_settings, write_ini
from windows import attempt, titled
from widgets import HERE, HOME, P, T, PREFS, glass_active, launch, mark, menu, message, run_async, style, wallpaper, wallpaper_tint, use_style


def give_back():
    """Memory that is free again goes back to the computer now. The C library otherwise keeps what
    a large picture took, for the next one, and on the desktop that may be hours away."""
    try:
        ctypes.CDLL(None).malloc_trim(0)
    except (OSError, AttributeError):
        pass  # Not glibc: nothing to do.
    return False


class Backdrop:
    """The background on every screen, drawn by KLART, and the menu a right-click on it opens.
    One layer-shell surface per screen, under every window. swaybg drew it before, but takes no
    clicks; it is still used where layer-shell is missing (ui.Session.set_background).

    The picture is not kept: the surface has it once it is drawn, and it is drawn again only when it
    changes or a screen does. On 4K at 150 % the picture and what reading it left were 104 MiB."""

    def __init__(self, run):
        import gi
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import GtkLayerShell as Layer
        if not Layer.is_supported():
            raise OSError("no layer-shell")
        self.layer, self.run, self.quiet = Layer, run, None
        self.screens = {}
        display_ = Gdk.Display.get_default()
        display_.connect("monitor-added", lambda *_a: self.place())
        display_.connect("monitor-removed", lambda *_a: self.place())
        self.place()

    def place(self):
        """A surface for each screen there is now, none for one that has gone."""
        display_ = Gdk.Display.get_default()
        monitors = [display_.get_monitor(n) for n in range(display_.get_n_monitors())]
        for monitor in [m for m in self.screens if m not in monitors]:
            self.screens.pop(monitor).destroy()
        Layer = self.layer
        for monitor in [m for m in monitors if m not in self.screens]:
            win = Gtk.Window()
            Layer.init_for_window(win)
            Layer.set_namespace(win, "bakgrund")  # Not klart: Wayfire blurs nothing here (GLASS_VIEWS).
            Layer.set_layer(win, Layer.Layer.BACKGROUND)
            Layer.set_monitor(win, monitor)
            for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
                Layer.set_anchor(win, edge, True)
            Layer.set_exclusive_zone(win, -1)
            Layer.set_keyboard_mode(win, Layer.KeyboardMode.NONE)
            area = Gtk.DrawingArea()
            area.connect("draw", self.draw)
            win.add(area)  # The picture and nothing else: no text, no icons.
            win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK)
            win.connect("button-press-event", self.click)
            win.connect("enter-notify-event", lambda *_: self.quiet and self.quiet(True) and False)
            win.show_all()
            self.screens[monitor] = win
        return False

    def load(self):
        """The picture again after a change in Inställningar: drawn anew at each screen's size."""
        for win in self.screens.values():
            win.queue_draw()

    def picture(self, width, height):
        """The wallpaper scaled to fill width × height pixels; None for the plain colour."""
        if P["flat"]:
            return None
        path = str(wallpaper())
        try:
            _format, w, h = GdkPixbuf.Pixbuf.get_file_info(path)
            wide, tall, x, y = backdrop.cover(w, h, width, height)
            return GdkPixbuf.Pixbuf.new_from_file_at_scale(path, wide, tall, False), x, y
        except (GLib.Error, TypeError):
            return None  # An unreadable picture: the plain colour.

    def draw(self, area, cr):
        scale = area.get_scale_factor()
        width, height = area.get_allocated_width(), area.get_allocated_height()
        found = self.picture(width * scale, height * scale)
        if found is None:
            colour = Gdk.RGBA()
            colour.parse(palette.FLAT)
            Gdk.cairo_set_source_rgba(cr, colour)
            cr.paint()
            return False
        pixbuf, x, y = found
        cr.scale(1 / scale, 1 / scale)  # Sharp on a screen with 2 × scaling.
        Gdk.cairo_set_source_pixbuf(cr, pixbuf, x, y)
        cr.paint()
        GLib.idle_add(give_back)  # Once GTK has let go of the picture too.
        return False

    def menu(self, win, event=None):
        shown = menu(win, [entry and (entry[0], lambda c=entry[1]: self.run(c)) for entry in backdrop.MENU], event)
        if self.quiet:  # A menu needs the keyboard that the empty desktop has (blank.py).
            self.quiet(False)
            shown.connect("deactivate", lambda *_: self.quiet(True))
        return shown

    def click(self, win, event):
        if event.button != Gdk.BUTTON_SECONDARY:
            return False
        self.menu(win, event)
        return True


def pages(win):
    """Utforskaren's tabs. Anteckningar and AI are windows of this process too, and their tabs are
    not pages: AI's are a dict, which stopped a change of settings, and the clock with it, halfway."""
    tabs = getattr(win, "tabs", None)
    return tabs.get_children() if isinstance(tabs, Gtk.Notebook) else []


class Session(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="se.klart.Workspace", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.last = self.copied = self.undo = self.desktop = self.bg = self.indexer = self.sunset = self.backdrop = self.agent = self.desk = self.edges = self.blank = self.table = self.keeper = self.battery = self.level = self.asked_level = None
        self.connect("window-removed", self.closed)
        self.tidying = self.transferring = self.leaving = self.reading_level = False
        self.stayed, self.stay_word = (None, 0), None  # The window that would not close (stay).
        self.sok = None  # Sök's panel (searchwindow.py), made the first time and then only hidden.
        self.health, self.health_facts, self.health_found = [], None, []  # The round button on Hem.

    def do_startup(self):
        Gtk.Application.do_startup(self)
        GLib.set_application_name("KLART")
        if P["pack"] and P["phase"] != self.phase():  # Last session's time of the day, before anything is drawn.
            try:
                PREFS.change(phase=self.phase())
            except OSError:
                pass
        use_style()
        # Reachable over D-Bus as org.gtk.Actions on /se/klart/Workspace, so Labwc's key
        # bindings, the launcher and the lock reach the switcher without starting GTK.
        for name, action in (("capture", lambda _v: self.desktop.capture()),
                             ("forget", lambda _v: self.desktop.forget()), ("leave", lambda _v: self.leave())):
            item = Gio.SimpleAction.new(name, None)
            item.connect("activate", lambda _a, value, run=action: self.desktop and run(value))
            self.add_action(item)
        # Search and the launcher choose light, dark and the reading light through these.
        item = Gio.SimpleAction.new("level", GLib.VariantType.new("s"))  # From the volume and light keys.
        item.connect("activate", lambda _a, value: self.desktop and self.show_level(value.get_string()))
        self.add_action(item)
        for name, key in (("appearance", "appearance"), ("warm", "warm")):
            item = Gio.SimpleAction.new(name, GLib.VariantType.new("s"))
            item.connect("activate", lambda _a, value, k=key: self.change(**{k: value.get_string()}))
            self.add_action(item)
        # klart files, settings, apps, trash and keys: the launcher asks the running desktop
        # directly, instead of starting a second Python with GTK only to pass the command on.
        item = Gio.SimpleAction.new("open", GLib.VariantType.new("as"))
        item.connect("activate", lambda _a, value: self.asked(value.unpack()))
        self.add_action(item)
        for name, action in (("aside", lambda v: self.edges and self.edges.key(v.get_int32())),
                             ("switch", lambda v: self.desktop.switch(1 if v.get_int32() > 0 else -1)),
                             ("window", lambda v: self.desktop.number(v.get_int32()))):
            item = Gio.SimpleAction.new(name, GLib.VariantType.new("i"))
            item.connect("activate", lambda _a, value, run=action: self.desktop and run(value))
            self.add_action(item)

    def set_background(self):
        if self.backdrop is None:
            try:
                self.backdrop = Backdrop(self.desktop_command)
                return
            except (ImportError, ValueError, OSError) as err:  # No layer-shell: swaybg, without the menu.
                print("KLART: the background is drawn by swaybg:", err, file=sys.stderr, flush=True)
                self.backdrop = False
        elif self.backdrop:
            self.backdrop.load()
            return
        args = ["-c", palette.FLAT] if P["flat"] else ["-i", str(wallpaper()), "-m", "fill"]
        previous = self.bg
        self.bg = subprocess.Popen(["swaybg", *args])
        if previous and previous.poll() is None:
            previous.terminate()
            previous.wait()

    def phase(self):
        return daylight.phase(datetime.now(), P["light_from"], P["dark_from"])

    def use_pack(self, pack):
        """A wallpaper pack: its picture for this time of the day, then the others by the clock.
        As with KLART's other pictures, the copy of an own one is not kept."""
        done = self.change(pack=pack, phase=self.phase(), wallpaper="", flat=False)
        if done:
            wallpapers.tidy(HOME)
        return done

    def use_wallpaper(self, path, owner=None, quiet=False):
        """Empty path: the original picture. Anything else is checked and copied into KLART first."""
        if not path:
            done = self.change(wallpaper="", pack="", flat=False)
            if done:
                wallpapers.tidy(HOME)
            return done
        def check(candidate):
            try:
                GdkPixbuf.Pixbuf.new_from_file_at_scale(str(candidate), 128, 72, True)
            except GLib.Error as err:
                raise ValueError(T("Bilden kunde inte läsas: {err}", err=err.message)) from None
        try:
            kept = wallpapers.adopt(path, HOME, HERE, check)
        except (OSError, ValueError) as err:
            if not quiet:
                message(owner or self.last, str(err))
            return False
        if self.change(wallpaper=str(kept), pack="", flat=False):
            wallpapers.tidy(HOME, kept)
            return True
        return False

    def start_index(self):
        names = {Gio.FileMonitorEvent.CREATED, Gio.FileMonitorEvent.DELETED, Gio.FileMonitorEvent.RENAMED,
                 Gio.FileMonitorEvent.MOVED_IN, Gio.FileMonitorEvent.MOVED_OUT}

        def seen(*files):
            """Names that begin with a full stop are never indexed: programs' locks and half-saved files."""
            return any(file is not None and not (file.get_basename() or ".").startswith(".") for file in files)

        def monitor(path, callback):
            try:
                watch = Gio.File.new_for_path(str(path)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            except GLib.Error:
                return Gio.Cancellable()
            watch.connect("changed", lambda _w, file, other, event: event in names and seen(file, other) and callback())
            return watch

        self.indexer = findex.Watcher(findex.index_path(HOME), monitor, GLib.timeout_add,
                                      GLib.source_remove, lambda work, done: run_async(work, done, done))
        self.index()

    def index(self):
        if self.indexer:
            self.indexer.configure(P["index_files"], findex.roots(P["index_folders"], HOME))
        elif not P["index_files"]:
            try:
                findex.remove(findex.index_path(HOME))
            except OSError as err:
                message(self.last, str(err))

    def watch_firefox(self):
        """Firefox and Thunderbird make their profile on first start; KLART's look goes in as soon
        as it is there, so they are in KLART's colours from their second start."""
        self.profile_watches = []
        for folder in (HOME / ".mozilla/firefox", HOME / ".thunderbird"):
            if folder.name == ".thunderbird" and not shutil.which("thunderbird"):
                continue
            try:
                folder.mkdir(parents=True, exist_ok=True)
                watch = Gio.File.new_for_path(str(folder / "profiles.ini")).monitor_file(Gio.FileMonitorFlags.NONE, None)
            except (OSError, GLib.Error):
                continue
            watch.connect("changed", lambda *_: GLib.timeout_add_seconds(2, lambda: self.theme_programs() and False))
            self.profile_watches.append(watch)

    def check_health(self):
        """Look at the computer in a worker thread; the round button on Hem lights if there is
        something to offer. Never interrupts: no window, no notification."""
        import healthsettings
        chosen = healthsettings.prefs()
        run_async(lambda: healthsettings.gather(chosen), lambda result: self.health_seen(*result),
                  lambda err: None)

    def health_seen(self, facts, found):
        import health
        self.health_facts, self.health_found = facts, found
        self.health = health.to_show(found)
        self.light_health()

    def hide_health(self):
        """Dölj: dark until something new turns up, or a hidden suggestion goes away and returns."""
        import health
        try:
            health.hide(self.health_found)
        except OSError:
            pass
        self.health = []
        self.light_health()

    def light_health(self):
        for win in self.get_windows():
            for page in pages(win):
                if hasattr(page, "light_health"):
                    page.light_health()

    def do_shutdown(self):
        if self.indexer:
            self.indexer.cancel()
        self.stop_reading_light()
        if self.bg and self.bg.poll() is None:
            self.bg.terminate()
        if self.table:
            self.table.stop()
        Gtk.Application.do_shutdown(self)

    def change(self, **updates):
        try:
            PREFS.change(**updates)
        except (OSError, ValueError) as err:
            message(self.last, str(err))
            return False
        if updates.keys() & {"appearance", "light_from", "dark_from", "theme"} and "dark" not in updates:
            style()  # The theme first: C64 and Amiga are dark whatever the clock says.
            self.follow_clock()
        if self.desktop and updates.keys() & {"warm", "warm_k", "light_from", "dark_from"}:
            self.reading_light()
        style()
        if "language" in updates or "theme" in updates:
            if "language" in updates:
                lang.use(P["language"])
                lang.follow_gettext(P["language"])
            GLib.idle_add(self.renew_windows, "language" in updates)
        if updates.keys() & {"dark", "app_theme", "tint", "wallpaper", "pack", "phase", "flat", "glass", "theme"}:
            self.theme_programs()
        if "scale" in updates:
            self.scale_screens()
        if "index_files" in updates or "index_folders" in updates:
            self.index()
        if updates.keys() & {"pad_natural", "pad_tap"}:
            import screensettings
            screensettings.write_wayfire()  # Wayfire rereads it at once.
        if "aside" in updates and self.desktop:
            import screensettings
            screensettings.write_wayfire()  # Super + ← and → mean something else.
            self.step_aside()
        if "begin" in updates and self.desktop:
            self.listen()
        if "search_memory" in updates and self.desk:
            self.desk.remember(P["search_memory"])
        if "rest" in updates and self.keeper:
            self.keeper.watch(P["rest"])
        if not P["search_memory"] or updates.get("index_files") is False:  # No names of files are left behind.
            import search
            try:
                search.Memory.forget(search.memory_path())
            except OSError as err:
                message(self.last, str(err))
        if self.desktop:
            if updates.keys() & {"flat", "wallpaper", "pack", "phase", "theme"}:
                self.set_background()
            if not P["thumbs"]:
                self.desktop.forget()
        for win in self.get_windows():
            mark(win, "compact", P["compact"])
            for page in pages(win) if updates.keys() & {"hidden", "dark", "view", "compact", "sort", "sort_reverse"} else ():
                if type(page).__name__ != "Folder":
                    continue
                if "hidden" in updates:
                    page.reload()
                elif updates.keys() & {"dark", "compact", "sort", "sort_reverse"}:
                    page.render()  # The pictures follow light and dark, and GTK's list keeps its rows' height.
                if "view" in updates:
                    page.set_view()
        return True

    def theme_programs(self):
        try:
            config = xdg.config()
            write_gtk_settings(P, config / "gtk-3.0/settings.ini")
            write_ini(config / "geany/geany.conf", lambda text: geany_settings(P, text))
            # VSCodium follows light and dark; a settings file KLART cannot read stays as it is.
            write_ini(config / "VSCodium/User/settings.json", lambda text: codium_settings(P, text) or text)
            # Title bars and menus: Labwc reads ~/.config/labwc before /etc/xdg/labwc.
            write_ini(config / "labwc/themerc-override", lambda _old: daylight.labwc_theme(P["dark"], wallpaper_tint()))
            # GTK 4 and libadwaita programs (the game library): KLART's colours, never over the
            # user's own gtk.css (only a file KLART wrote is replaced or removed).
            for name, dark in (("gtk.css", False), ("gtk-dark.css", True)):  # Only gtk.css is written.
                mine = config / "gtk-4.0" / name
                try:
                    ours = not mine.exists() or mine.read_text().startswith(palette.GTK4_MARK)
                except OSError:
                    ours = False
                if ours and P["app_theme"] and not dark:
                    write_ini(mine, lambda _old: palette.gtk4_css(P["dark"], wallpaper_tint(), glass_active()))
                elif ours:
                    mine.unlink(missing_ok=True)
            if P["app_theme"]:  # What the style sheet says nothing of is GTK's own light or dark.
                write_ini(config / "gtk-4.0/settings.ini", lambda text: ini_keys(
                    text, "Settings", {"gtk-application-prefer-dark-theme": "true" if P["dark"] else "false"}))
            # Other GTK 3 programs (Firefox, LibreOffice, Ristretto and the others) in a colour theme:
            # a GTK theme of its own, KLART-<theme>, which settings.ini and GTK_THEME name.
            self.write_gtk_themes(xdg.data() / "themes")
            # The store's programs (Program → Hämta fler), each in the way it can be themed.
            if P["app_theme"]:
                versions = storethemes.blender_versions()
                for path, make in storethemes.files(P, wallpaper_tint(), config, xdg.data(),
                                                    shutil.which, versions):
                    write_ini(path, make)
            # Wayfire rereads its file by itself when it changes.
            wayfire.write(config / "klart/wayfire.ini", P["dark"], wallpaper_tint(), P["glass"],
                          wayfire.pad(P), P["aside"])
        except OSError:
            pass  # Programs keep their previous look; the desktop itself is unaffected.
        if self.desktop and os.environ.get("LABWC_PID"):
            subprocess.run(["labwc", "--reconfigure"], capture_output=True, timeout=5)

    def write_gtk_themes(self, themes):
        """The chosen colour theme's GTK 3 theme, and none left for the others (only KLART's own)."""
        for folder in themes.glob("KLART-*") if themes.is_dir() else ():
            css = folder / "gtk-3.0/gtk.css"
            try:
                ours = css.read_text().startswith(palette.GTK3_MARK)
            except OSError:
                ours = False
            if ours and folder.name != palette.gtk_theme_name():
                shutil.rmtree(folder, ignore_errors=True)
        if palette.THEME and P["app_theme"]:
            folder = themes / palette.gtk_theme_name() / "gtk-3.0"
            folder.mkdir(parents=True, exist_ok=True)
            for name, dark in palette.GTK3_FILES:
                write_ini(folder / name, lambda _old, n=name, d=dark: palette.gtk3_css(n, d, wallpaper_tint()))

    def follow_clock(self):
        """Light or dark, and the wallpaper pack's picture, as the settings and the clock say.
        Checked every minute; both in one change, so evening turns to night all at once."""
        want = {"dark": daylight.wants_dark(P, datetime.now())}
        if P["pack"]:
            want["phase"] = self.phase()
        new = {key: value for key, value in want.items() if value != P[key]}
        if new:
            self.change(**new)
        return True

    def reading_light(self):
        """Warmer colours in the evening, or all the time. wlsunset sets the screen's gamma."""
        self.stop_reading_light()
        command = daylight.reading_light(P)
        if command and shutil.which(command[0]):
            self.sunset = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def stop_reading_light(self):
        if self.sunset and self.sunset.poll() is None:
            self.sunset.terminate()
            try:
                self.sunset.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.sunset.kill()
        self.sunset = None

    def scale_screens(self, *_):
        """Every screen as chosen in Inställningar → Bildskärm (screens.py), else at its scale; run
        again when a screen is connected. The same in Wayfire and Labwc: both answer wlr-randr."""
        def work():
            import screens
            listed = subprocess.run(["wlr-randr"], capture_output=True, text=True, timeout=5)
            outputs = display.parse_wlr_randr(listed.stdout)
            plans = screens.chosen(xdg.config(), outputs, P["scale"])
            for call in screens.commands(plans, outputs) if plans else display.commands(outputs, P["scale"]):
                subprocess.run(call, capture_output=True, timeout=5)
        run_async(work, lambda _done: None, lambda _err: None)

    def renew_windows(self, language):
        """A new language or colour theme, in the windows that are open. Never a new window in their
        place: it would open in the middle of the screen, as every new window does, and under Wayland
        no program can put it back where the old one was."""
        from explorer import Explorer
        for win in [w for w in self.get_windows() if isinstance(w, Explorer)]:
            win.translate() if language else win.recolour()
        self.tidy_soon()  # The rows and pages that were replaced.
        return False

    def remember(self, win):
        self.last = win
        return False

    def closed(self, _app, win):
        """A closed window leaves memory at once, and here: Python would otherwise get to it when it
        likes, perhaps in a thread that reads a folder, and GTK allows its widgets no other thread
        than this one."""
        if win is self.last:
            self.last = None
        self.tidy_soon()

    def tidy_soon(self):
        if not self.tidying:
            self.tidying = True
            GLib.idle_add(self.tidy, priority=GLib.PRIORITY_LOW)

    def tidy(self):
        self.tidying = False
        gc.collect()
        return give_back()

    def window(self, kind, path=HOME, before_show=None):
        from explorer import Explorer  # Loaded with the first window: the desktop alone stays small.
        win = Explorer(self)
        win.page(kind, path)
        if before_show is not None:
            before_show()
        win.show_all()
        win.present()
        self.remember(win)
        return win

    def do_command_line(self, line):
        args = line.get_arguments()[1:]
        mode = args[0] if args else "files"
        if mode == "desktop":
            if not self.desktop:
                if P["wallpaper"] and wallpapers.usable(P["wallpaper"]) and not wallpapers.kept(P["wallpaper"], HOME, HERE):
                    self.use_wallpaper(P["wallpaper"], quiet=True)  # A pick from before 0.5 Alfa 6
                self.set_background()
                self.theme_programs()
                config = xdg.config()
                for name, folder in (("foot.ini", "foot"),):
                    try:
                        seed(HERE / name, config / folder / name)
                    except OSError:
                        pass  # The program falls back to its own defaults.
                found = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP)
                if retire_desktop(HOME, Path(found) if found else None,
                                  lambda cmd: subprocess.run(cmd, check=False, timeout=10)):
                    GLib.reload_user_special_dirs_cache()
                self.scale_screens()
                Gdk.Display.get_default().connect("monitor-added", self.scale_screens)
                self.desktop = Switcher()
                import resume
                self.desk = resume.Desk(self)  # Tråden: what is open together, and where.
                self.step_aside()
                self.listen()
                self.follow_clock()
                self.theme_programs()
                self.reading_light()
                GLib.timeout_add_seconds(60, self.follow_clock)
                self.start_index()
                # Datorns hälsa: once a while after start, when the session has settled, then twice a day.
                GLib.timeout_add_seconds(90, lambda: self.check_health() and False)
                self.watch_firefox()
                GLib.timeout_add_seconds(12 * 3600, lambda: self.check_health() or True)
                if os.environ.get("KLART_ATERSTART"):  # klart-vakt after an error: what was open, again.
                    GLib.timeout_add(600, self.reopen)
                import auth
                self.agent = auth.start(self)  # The password question, in KLART's own window.
                import entries
                import rest  # Locked before the computer sleeps, dark and locked when nobody is there.
                self.keeper = rest.Keeper(self.desktop.forget, self.desktop.fills, P["rest"], entries.is_live())
                self.watch_battery()
                if (xdg.config() / "klart/bord.json").exists():  # Samma bord: another computer at home (tableside.py).
                    GLib.timeout_add_seconds(3, lambda: self.share_table() and False)
                if (xdg.state() / "klart/bok/jobb.json").exists():  # A book that was being read (bookjob.py).
                    GLib.timeout_add_seconds(60, lambda: subprocess.Popen(["klart-ai", "bok", "uppta"], start_new_session=True) and False)
                import welcome
                if welcome.due(xdg.config(), os.environ):  # Once per person: the keys and the menu.
                    GLib.timeout_add_seconds(2, lambda: welcome.show(self, xdg.config()) and False)
                self.hold()
            return 0
        if mode == "welcome":  # klart welcome: the first start's sheet again.
            self.welcome()
            return 0
        return self.open_view(args or ["files"])

    def share_table(self):
        import tableside
        tableside.side(self)

    def news_of_table(self, words):
        import notice
        notice.Notice().show(T("Samma bord"), words, 6)

    def step_aside(self):
        """Undan, as Inställningar → Fönster says: the windows arranged by themselves, or as they stood."""
        if bool(self.edges) == (P["aside"] and compositor.there()):
            return
        if self.edges:
            self.edges.stop()
            self.edges = None
            return
        try:
            import edges
            self.edges = edges.Undan(self.desktop, compositor.Wayfire())
        except (ImportError, ValueError, OSError) as err:
            print("KLART: the windows cannot step aside:", err, file=sys.stderr, flush=True)

    def listen(self):
        """Klart: the empty desktop has the keyboard, so that one can just begin to write (blank.py)."""
        if self.blank is None and P["begin"]:
            try:
                import blank
                self.blank = blank.Blank(self)
            except (ImportError, ValueError) as err:
                print("KLART: the desktop cannot be written on:", err, file=sys.stderr, flush=True)
        elif self.blank:
            self.blank.look_soon()

    def show_level(self, kind):
        """The new volume or light, for a moment. A key held down asks many times a second: while one
        answer is fetched, only the last question after it is kept."""
        import level
        self.asked_level = kind
        if self.reading_level:
            return
        self.reading_level = True

        def done(found):
            self.reading_level = False
            if found:
                if self.level is None:
                    import notice
                    self.level = notice.Level()
                self.level.show(*found)
            if self.asked_level:
                self.show_level(self.asked_level)

        self.asked_level = None
        run_async(lambda: level.read(kind), done, lambda _err: done(None))

    def watch_battery(self):
        """Only on a computer with a battery: a word when it is low (battery.py)."""
        import battery
        if battery.read() is None:
            return
        import notice
        word = notice.Notice()
        self.battery = battery.Guard(battery.read, word.show, word.hide,
                                     lambda: subprocess.Popen(["systemctl", "suspend"]),
                                     lambda wait, call: GLib.timeout_add_seconds(wait, lambda: call() and False))

    def desktop_command(self, command):
        """An entry in the desktop's menu. Utforskaren and its pages open here, in this process;
        the rest go through klart, as Labwc's menu does."""
        if command[1] in ("search", "files", "settings", "apps", "terminal", "notes", "ai", "welcome"):
            self.asked(list(command[1:]))
        elif command[1] in ("shortcuts", "power"):
            self.asked(["keys" if command[1] == "shortcuts" else "power"])
        else:
            subprocess.Popen(list(command), start_new_session=True)

    def leave(self, command=("klart", "logout")):
        """Logga ut, Starta om or Stäng av, once it is confirmed: every window is asked to close first."""
        import leave
        widgets.close_menus()
        leave.Leave(self.desktop.windows, lambda window: attempt(window.close, Gtk.get_current_event_time()),
                    lambda: self.turn(command), self.stay, GLib.timeout_add).start()

    def stay(self, window):
        """A window has something to say, most often whether to save: it comes to the front, nothing
        ends, and a word says so. Asked for once more soon after, it ends anyway (left_open)."""
        import notice
        self.stayed = window, time.monotonic()
        self.desktop.order.show(window)
        if self.stay_word is None:
            self.stay_word = notice.Notice()
        self.stay_word.show(T("{name} är kvar", name=self.left_open()),
                            T("Inget avslutades, så att du kan spara. Välj samma sak igen för att göra det ändå."), 12)

    def left_open(self):
        """What the window that just would not close is called, or nothing."""
        import power
        window, when = self.stayed
        if window is None or time.monotonic() - when > power.AGAIN or window not in self.desktop.windows():
            return ""
        title, program = titled(window.get_name())
        return (title if P["titles"] else program) or T("Ett fönster")

    def turn(self, command):
        """The programs are closed, or are to be left as they are."""
        if command[-1] == "logout":
            return self.end()

        def done(result):
            if result.returncode:  # Another program holds the computer awake, or may not be stopped.
                message(self.last, result.stderr.strip() or T("Det gick inte."))
        run_async(lambda: subprocess.run(command, capture_output=True, text=True), done, lambda err: message(self.last, str(err)))
        return None

    def end(self):
        """The desktop ends in order first, so klart-vakt does not start it again, then the session."""
        self.leaving = True
        self.quit()

    def asked(self, args):
        """A window from the menu, a shortcut or a program (klart), here in this process. Anteckningar
        and AI are programs of their own after an error with one of them open, or always, if
        Inställningar says so (restore.separate)."""
        if not args or args[0] not in restore.KINDS or not restore.separate(xdg.state(), xdg.preferences()):
            return self.open_view(args)
        own = {"notes": ["notesapp.py", *args[1:2]], "ai": ["aiwindow.py", *args[2:3]]}[args[0]]
        subprocess.Popen([sys.executable, "-B", str(HERE / own[0]), *own[1:]], start_new_session=True,
                         cwd=args[1] if args[0] == "ai" and args[1:] else None)
        return 0

    def open_view(self, args):
        """Utforskaren, or one of its pages: files [FOLDER], settings [SECTION [HEADING]], apps, trash, keys.
        And Anteckningar (notes [PAGE]) and AI (ai FOLDER [REQUEST]), opened in this process too."""
        mode = args[0] if args else "files"
        if mode == "search":  # Lies over the window in front instead of replacing it: no picture.
            return self.search()
        if mode == "terminal":
            return self.terminal(*args[1:2])
        if mode in ("power", "logout", "meny"):
            return self.choices(mode, *args[1:2])
        # The picture of the window in front, before a KLART window covers it. grim takes it while
        # the window is built, which took as long again when it came first.
        picture = self.desktop.capture_soon() if self.desktop else (lambda: None)
        if mode == "files":
            # A folder from another program, such as Firefox's "show in folder".
            target = Path(args[1]).expanduser() if len(args) > 1 else HOME
            if target.is_file():
                target = target.parent
            self.window(mode, target if target.is_dir() else HOME, before_show=picture)
        elif mode == "unpack":  # A zip file from another program, such as Firefox's list of downloads, or Sök.
            import archives
            target = Path(args[1]) if len(args) > 1 else HOME
            page = self.window("files", target.parent if target.parent.is_dir() else HOME, before_show=picture).current()
            if target.is_file() and archives.ending(target):
                page.unpack(target)
            elif target.is_file():  # Only a zip inside, as an .epub.
                page.open_with(target)
        elif mode in ("settings", "apps", "trash", "keys", "models"):
            if self.last in self.get_windows():
                page = self.last.page(mode)
                picture()
                self.last.present()
            else:
                page = self.window(mode, before_show=picture).page(mode)
            if mode == "settings" and len(args) > 1 and hasattr(page, "open_named"):
                page.open_named(*args[1:3])
            elif mode == "models" and args[1:2] and args[1] in page.links:
                page.pick(args[1])
        elif mode in ("notes", "ai"):
            self.program(mode, args[1:], picture)
        elif mode == "welcome":  # Kom igång: the first start's sheet, one at a time.
            self.welcome()
        else:
            return 2
        return 0

    def search(self):
        """Super + Mellanslag: Sök opens, or closes if it is open. If it cannot, the simpler search
        KLART has in reserve comes instead (klart, fuzzel): this key always answers."""
        try:
            if self.sok is None:
                import searchwindow
                self.sok = searchwindow.Panel(self)
            self.sok.toggle()
        except Exception as err:
            print("KLART: Sök could not open:", repr(err), file=sys.stderr, flush=True)
            self.sok = None
            subprocess.Popen(["klart", "search"], start_new_session=True, env={**os.environ, "KLART_RESERV": "1"})
        return 0

    def choices(self, mode, chosen=""):
        """Ström, the question about one of its choices, or the desktop's menu, in Sök's panel. If it
        cannot open, klart shows the same in fuzzel."""
        widgets.close_menus()  # A menu holds the keyboard.
        try:
            import power
            if self.sok is None:
                import searchwindow
                self.sok = searchwindow.Panel(self)
            if mode == "meny":
                self.sok.offer(T("Meny"), [(T(title), lambda c=command: self.desktop_command(c), False)
                                           for title, command in filter(None, backdrop.MENU)])
                return 0
            wanted = T("Logga ut") if mode == "logout" else T(chosen)
            if self.stay_word:
                self.stay_word.hide()  # The question says it.
            left = self.left_open()
            left = "  ·  " + T("{name} är kvar", name=left) if left else ""
            options = [(T(title), act, T(title) + "?" + left if ask else "")
                       for title, act, ask in power.options(self.end_with)]
            if chosen or mode == "logout":  # Chosen in Sök already: only the question is left.
                self.sok.choose(next(option for option in options if option[0] == wanted))
            else:
                import battery
                found = battery.read()
                self.sok.offer(T("Ström"), options, f"{T('Batteri')} {battery.line(found)}" if found else "")
        except Exception as err:
            print("KLART: Ström could not open:", repr(err), file=sys.stderr, flush=True)
            self.sok = None
            subprocess.Popen(["klart", mode, *([chosen] if chosen else [])], start_new_session=True,
                             env={**os.environ, "KLART_RESERV": "1"})
        return 0

    def end_with(self, command):
        """What was chosen in Ström, once it is confirmed."""
        import power
        if power.asks(command) and self.desktop and not self.left_open():
            self.leave(command)
        else:
            self.turn(command)

    def welcome(self):
        import welcome
        for win in self.get_windows():
            if getattr(win, "welcome", False):
                win.present()
                return win
        win = welcome.show(self, xdg.config())
        win.welcome = True
        return win

    def terminal(self, folder=""):
        """KLART Terminal in a folder. The one that is running opens another window itself: starting
        Python, GTK and VTE again took most of the time. It stays a program of its own, so that an
        error there never takes the desktop with it."""
        import entries
        folder = folder if os.path.isdir(folder) else str(HOME)
        picture = self.desktop.capture_soon() if self.desktop else (lambda: None)
        name = "se.klart.Terminal"

        def start():
            launch(self.last, entries.TERM, cwd=folder)
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            running = entries.TERM == "klart-terminal" and bus.call_sync(
                "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner",
                GLib.Variant("(s)", (name,)), None, Gio.DBusCallFlags.NONE, 500, None).unpack()[0]
        except GLib.Error:
            running = False
        if not running:
            start()  # Takes longer to come than the picture of the window in front does.
            picture()
            return 0
        picture()

        def answered(source, result):
            try:
                source.call_finish(result)
            except GLib.Error:  # It ended just then.
                start()
        bus.call(name, "/se/klart/Terminal", "org.gtk.Actions", "Activate",
                 GLib.Variant("(sava{sv})", ("window", [GLib.Variant("s", folder)], {})), None,
                 Gio.DBusCallFlags.NO_AUTO_START, 3000, None, answered)
        return 0

    def program(self, mode, args, picture=lambda: None):
        """Anteckningar and AI in the desktop's own process, as Utforskaren: no second Python with
        GTK to start, so the window comes in a third of the time. The window there is, if one is
        open, as their own programs do. Loaded with the first window, like Utforskaren."""
        if mode == "notes":
            import notes
            import notesapp
            open_now = next((w for w in self.get_windows() if isinstance(w, notesapp.Window)), None)
            picture()
            win = notesapp.show(self, notes.root(HOME), args[:1], open_now)
        else:
            import aiwindow
            open_now = next((w for w in self.get_windows() if isinstance(w, aiwindow.Window)), None)
            picture()
            win = aiwindow.show(self, args[1:2], args[0] if args else None, open_now)
        self.remember(win)
        if not getattr(win, "noted", False):  # Written down, so it opens again after an error.
            import restore
            win.noted = True
            restore.opened(xdg.state(), mode)
            win.connect("destroy", lambda *_: restore.closed(xdg.state(), mode))

    def reopen(self):
        """After klart-vakt started the desktop again: Anteckningar and AI as they were open, each
        on its last page (Anteckningar remembers it). The error may have been theirs, so they open
        as programs of their own from now on, until KLART is updated (restore.isolate)."""
        import restore
        kinds = restore.open_kinds(xdg.state())
        if kinds:
            restore.isolate(xdg.state())
        for kind in kinds:
            restore.closed(xdg.state(), kind)
            try:
                subprocess.Popen(["klart", kind], start_new_session=True)
            except OSError as err:
                print("KLART: could not open again:", kind, err, file=sys.stderr, flush=True)
        return False




def __getattr__(name):
    """ui.Explorer and ui.Folder for tests, without loading them when the desktop starts."""
    if name == "Explorer":
        from explorer import Explorer
        return Explorer
    if name == "Folder":
        from folder import Folder
        return Folder
    raise AttributeError(name)

if __name__ == "__main__":
    session = Session()
    code = session.run(sys.argv)
    if session.leaving:  # Logga ut: the desktop has ended in order, and now the session does.
        import leave
        leave.end()
    sys.exit(code)
