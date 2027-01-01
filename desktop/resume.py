"""Tråden on the desktop: sees what is open together, and opens a work again where it stood.

works.py decides what belongs to a work and keeps it. This looks at the windows when one opens, closes
or comes to the front, and once a minute besides; a look takes about a millisecond. It also opens what is
missing of a work and puts each window back in its place as it comes, slow programs too.
"""
import os
from pathlib import Path
import time

# widgets first: it selects GTK 3 before gi loads it.
from widgets import HOME, P, launch_context, message
from gi.repository import Gio, GLib, Gtk
import compositor
import works
import xdg

SOON_MS = 1500  # After the last change on the screen.
MINUTE = 60
COMING_MS, COMING_S = 250, 120  # How often a window is waited for, and how long: Writer's first start.
NOTES, TERMINAL = "se.klart.Notes", "se.klart.Terminal"
OWN = ("se.klart.Workspace", NOTES)  # Anteckningar opens in the desktop's process, or kept apart in its own.
EDITORS = ("com.visualstudio.CodeOSS.desktop", "codium.desktop")  # Take a folder as a project.


def path():
    return xdg.state() / "klart/arbeten.json"


def shell_folder(pid, proc="/proc"):
    """The folder a terminal's first shell is in."""
    try:
        for child in Path(f"{proc}/{pid}/task/{pid}/children").read_text().split():
            return os.readlink(f"{proc}/{child}/cwd")
    except (OSError, IndexError):
        pass
    return None


class Desk:
    def __init__(self, app):
        self.app, self.wayfire = app, compositor.Wayfire()
        self.works = works.Works(path(), HOME, P["search_memory"])
        self.soon, self.coming, self.until = 0, [], 0
        self.known, self.known_when = {}, None
        for signal in ("window-opened", "window-closed", "active-window-changed"):
            app.desktop.screen.connect(signal, self.look_soon)
        GLib.timeout_add_seconds(MINUTE, lambda: self.look() or True)

    def remember(self, wanted):
        """Inställningar → Filer: on, or off and forgotten."""
        if not wanted:
            self.works.forget()
        self.works.enabled = wanted

    def together(self, found):
        """Sök's list of projects, with what was open in each and where (works.merged)."""
        return works.merged(found, self.works.all, HOME)

    # ------------------------------------------------------------ see
    def look_soon(self, *_):
        if self.soon:
            GLib.source_remove(self.soon)

        def now():
            self.soon = 0
            self.look()
            return False
        self.soon = GLib.timeout_add(SOON_MS, now)

    def look(self):
        if not self.works.enabled or self.coming:  # Half of a work is not what it is.
            return
        things = [thing for _view, thing in self.open_things()]
        if things or self.works.looked:
            self.works.note(things, time.time())

    def views(self):
        """The windows as Wayfire describes them, the one used last first. On Labwc without places."""
        try:
            views = self.wayfire.views()
            return views, self.wayfire.screens()
        except OSError:
            from windows import app_id
            desk = self.app.desktop
            if desk is None:  # It is ending.
                return [], {}
            return [{"id": None, "app-id": app_id(window), "title": window.get_name() or "", "pid": None,
                     "minimized": window.is_minimized()} for window in desk.order.used(desk.windows())], {}

    def open_things(self):
        """[(view, Thing)] for the windows that show something to go back to."""
        views, screens = self.views()
        self.read_known()
        out = []
        for view in views:
            thing = None if view.get("minimized") else self.shows(view)
            if thing is None:
                continue
            screen = screens.get(view.get("output-id"))
            # Undan puts every window in the same place: where they stood before is what is worth keeping.
            if screen and not P["aside"] and not view.get("fullscreen") and not view.get("tiled-edges"):
                thing.box = compositor.share(compositor.box(view["geometry"]), screen)
            out.append((view, thing))
        return out

    def shows(self, view):
        app, title = view.get("app-id") or "", view.get("title") or ""
        if app in OWN or view.get("pid") == os.getpid():
            page = self.page(title, app == NOTES)
            return works.Thing(works.NOTE, page) if page else None
        if app == TERMINAL:
            folder = shell_folder(view["pid"]) if view.get("pid") else None
            return works.Thing(works.TERMINAL, folder) if folder else None
        if app.startswith("se.klart."):
            return None
        found = works.shown_by(title, self.known)
        return works.Thing(works.FILE, found) if found else None

    def page(self, title, apart):
        """The page Anteckningar shows, in this process or, kept apart, in its own."""
        for window in self.app.get_windows():
            if isinstance(getattr(window, "page", None), Path) and window.get_title() == title:
                return window.page
        if not apart:
            return None  # Utforskaren and the others are ways to a work, not part of one.
        import notesapp
        return notesapp.last(notesapp.notes.root(HOME))

    def read_known(self):
        """The files a window's title may name: those opened from KLART, and the programs' own recent ones."""
        import search
        memory = search.memory_path()
        try:
            when = memory.stat().st_mtime_ns
        except OSError:
            when = 0
        recent = Gtk.RecentManager.get_default().get_items()
        if (when, len(recent)) == self.known_when:
            return
        self.known_when = when, len(recent)
        opened = [key for key in search.Memory(memory, P["search_memory"]).recent() if key.startswith("/")]
        others = sorted((one for one in recent if one.is_local()), key=lambda one: -one.get_modified())[:200]
        self.known = works.names(opened + [one.get_uri_display() for one in others])

    # ------------------------------------------------------------ open again
    def open(self, project):
        """What is missing of a work, the latest last so that it ends up in front, each where it stood.
        Files of the same program are opened with one start of it, and an editor gets the folder too."""
        things = project.things or [works.Thing(works.FILE, file) for file in project.files]
        here = {(thing.kind, thing.path): view for view, thing in self.open_things()}
        import search
        memory = search.Memory(search.memory_path(), P["search_memory"])
        starts, self.coming = {}, []
        for thing in reversed(things):
            if thing.kind == works.FILE:
                memory.note(thing.path)
            if (thing.kind, thing.path) in here or not os.path.exists(thing.path):
                continue
            self.coming.append(thing)
            if thing.kind == works.NOTE:
                self.app.asked(["notes", thing.path])
            elif thing.kind == works.TERMINAL:
                self.app.asked(["terminal", thing.path])
            else:
                target = Gio.File.new_for_path(thing.path)
                try:
                    app = target.query_default_handler(None)
                except GLib.Error:
                    self.coming.remove(thing)  # No program opens it: nothing to go on with there.
                    continue
                starts.setdefault(app.get_id(), (app, []))[1].append(target)
        for name, (app, targets) in starts.items():
            if project.code and name in EDITORS:
                targets.insert(0, Gio.File.new_for_path(project.folder))
            try:
                app.launch(targets, launch_context(app))
            except GLib.Error as err:
                message(None, str(err))
        self.front = (things[0].kind, things[0].path) if things else None
        self.until = time.monotonic() + COMING_S
        if self.coming:
            GLib.timeout_add(COMING_MS, self.arrive)
        else:
            self.bring(here)

    def arrive(self):
        """Each window that has come is put in its place, once, and then it is the person's again."""
        wanted = {(thing.kind, thing.path): thing for thing in self.coming}
        here, screens = {}, {}
        try:
            screens = self.wayfire.screens()
        except OSError:
            pass
        for view, thing in self.open_things():
            key = thing.kind, thing.path
            here[key] = view
            if key not in wanted:
                continue
            was, screen = wanted[key], screens.get(view.get("output-id"))
            if was.box and screen and not P["aside"]:
                try:
                    self.wayfire.place(view["id"], compositor.real(was.box, screen))
                    if thing.kind == works.NOTE:  # The line you were on shows in the smaller window too.
                        GLib.timeout_add(COMING_MS, self.to_cursor)
                except OSError:
                    pass
            self.coming.remove(was)
            del wanted[key]
        if self.coming and time.monotonic() < self.until:
            return True
        self.coming = []
        self.bring(here)
        self.look_soon()
        return False

    def to_cursor(self):
        for window in self.app.get_windows():
            if hasattr(window, "to_cursor"):
                window.to_cursor(window.page)
        return False

    def bring(self, here):
        """What was in front is in front again, whichever program was the slowest."""
        view = here.get(self.front)
        if view and view["id"] is not None:
            try:
                self.wayfire.focus(view["id"])
            except OSError:
                pass
