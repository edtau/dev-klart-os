#!/usr/bin/python3
"""Native KLART workspace for Labwc. One user session, multiple independent windows."""
import os  # noqa: F401  Tests reach the session environment through ui.os.
from pathlib import Path
import subprocess
import sys

import widgets  # noqa: F401  Sets GTK_CSD and the GTK version before anything else loads Gtk.
from gi.repository import Gtk, Gdk, Gio, GLib, GdkPixbuf
import findex
import wallpapers
from explorer import Explorer
from folder import Folder
import shelf  # noqa: F401  Tests read shelf constants through ui.shelf.
from shelf import Shelf
from model import write_gtk_settings
from widgets import CSS, HERE, HOME, P, PREFS, mark, message, run_async, style, wallpaper


class Session(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="se.klart.Workspace", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.last = self.copied = self.desktop = self.bg = self.indexer = None
        self.transferring = False

    def do_startup(self):
        Gtk.Application.do_startup(self)
        GLib.set_application_name("KLART")
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), CSS, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        style()
        # Reachable over D-Bus as org.gtk.Actions on /se/klart/Workspace, so the launcher,
        # Alt+Tab and the lock can reach the shelf without starting GTK themselves.
        for name, action in (("capture", lambda: self.desktop.capture()),
                             ("next", lambda: self.desktop.cycle(1)),
                             ("previous", lambda: self.desktop.cycle(-1)),
                             ("forget", lambda: self.desktop.forget())):
            item = Gio.SimpleAction.new(name, None)
            item.connect("activate", lambda _a, _p, run=action: self.desktop and run())
            self.add_action(item)

    def set_background(self):
        args = ["-c", "#29485b"] if P["flat"] else ["-i", str(wallpaper()), "-m", "fill"]
        previous = self.bg
        self.bg = subprocess.Popen(["swaybg", *args])
        if previous and previous.poll() is None:
            previous.terminate()
            previous.wait()

    def use_wallpaper(self, path, owner=None, quiet=False):
        """Empty path: the original picture. Anything else is checked and copied into KLART first."""
        if not path:
            done = self.change(wallpaper="", flat=False)
            if done:
                wallpapers.tidy(HOME)
            return done
        def check(candidate):
            try:
                GdkPixbuf.Pixbuf.new_from_file_at_scale(str(candidate), 128, 72, True)
            except GLib.Error as err:
                raise ValueError("Bilden kunde inte läsas: " + err.message) from None
        try:
            kept = wallpapers.adopt(path, HOME, HERE, check)
        except (OSError, ValueError) as err:
            if not quiet:
                message(owner or self.last, str(err))
            return False
        if self.change(wallpaper=str(kept), flat=False):
            wallpapers.tidy(HOME, kept)
            return True
        return False

    def start_index(self):
        names = {Gio.FileMonitorEvent.CREATED, Gio.FileMonitorEvent.DELETED, Gio.FileMonitorEvent.RENAMED,
                 Gio.FileMonitorEvent.MOVED_IN, Gio.FileMonitorEvent.MOVED_OUT}

        def monitor(path, callback):
            try:
                watch = Gio.File.new_for_path(str(path)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            except GLib.Error:
                return Gio.Cancellable()
            watch.connect("changed", lambda _w, _f, _o, event: event in names and callback())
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

    def do_shutdown(self):
        if self.indexer:
            self.indexer.cancel()
        if self.bg and self.bg.poll() is None:
            self.bg.terminate()
        Gtk.Application.do_shutdown(self)

    def change(self, **updates):
        try:
            PREFS.change(**updates)
        except OSError as err:
            message(self.last, str(err))
            return False
        style()
        if "dark" in updates or "app_theme" in updates:
            self.theme_programs()
        if "index_files" in updates or "index_folders" in updates:
            self.index()
        if self.desktop:
            if "flat" in updates or "wallpaper" in updates:
                self.set_background()
            if not P["thumbs"]:
                self.desktop.forget()
            self.desktop.queue()
        for win in self.get_windows():
            mark(win, "compact", P["compact"])
            if "hidden" in updates:
                for page in win.tabs.get_children():
                    if isinstance(page, Folder):
                        page.reload()
        return True

    def theme_programs(self):
        try:
            write_gtk_settings(P, Path(GLib.get_user_config_dir()) / "gtk-3.0/settings.ini")
        except OSError:
            pass  # Programs keep their previous look; the desktop itself is unaffected.

    def remember(self, win):
        self.last = win
        return False

    def window(self, kind):
        win = Explorer(self)
        win.page(kind)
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
                self.desktop = Shelf(self.change)
                self.start_index()
                self.hold()
            return 0
        if self.desktop:
            self.desktop.capture()  # The window in front, before a KLART window covers it.
        if mode == "files":
            self.window(mode)
        elif mode in ("settings", "apps"):
            if self.last in self.get_windows():
                self.last.page(mode)
                self.last.present()
            else:
                self.window(mode)
        else:
            return 2
        return 0


if __name__ == "__main__":
    sys.exit(Session().run(sys.argv))
