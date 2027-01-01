"""Sök, Super + Mellanslag: a field and the answer under it, over whatever is in front.

search.py decides what is found and in which order, entries.py what there is besides files. This
draws it. The panel lives in the desktop's process, hidden until it is wanted, so it comes at once;
the names of the files are read while it opens and let go of a minute after it closes.

KLART LUFT: no title, no symbols, no hints. The panel is as high as its answer and the field never
moves. A row is the name, and to the right in a quieter tone what it is or where it lives.

The same panel shows KLART's own short lists: Ström, the question before something ends, and the menu
on Super + Escape (offer). One place on the screen, one look and one set of keys for all of them.
"""
import shutil
import sys

# widgets first: it selects GTK 3 before gi loads it.
from widgets import HOME, P, T, add, box, colors, glass, label, launch, launch_context, mark, message, run_async, spawn
from gi.repository import Gdk, Gio, GLib, Gtk, Pango
import design
import entries
import findex
import lang
import search
from windows import ONE_OF, app_id, titled

RELEASE_S = 60  # The file names stay this long after the panel closed, for the next search.
PICTURE_MS = 150  # The picture of the window in front is ready by then (Switcher.capture_soon).
HERE_ONLY = ("files", "settings", "apps", "notes", "ai", "welcome", "trash", "keys", "models", "power", "logout")  # Opened in this process.


class Row(Gtk.Button):
    """One answer. The same few rows are used for every search, so a letter costs no new widgets."""

    def __init__(self):
        super().__init__(can_focus=False)
        mark(self, "hit")
        inner = box(space=design.SPACE)
        self.name = add(inner, label("", "hit-name", raw=True))
        self.name.set_ellipsize(Pango.EllipsizeMode.MIDDLE)  # The ending of a file name says what it is.
        self.note = Gtk.Label(xalign=1)
        self.note.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        mark(self.note, "hit-note")
        inner.pack_end(self.note, True, True, 0)
        self.add(inner)
        self.set_no_show_all(True)
        inner.show_all()

    def fill(self, item, text, colour):
        pieces, at = [], 0
        for start, end in search.spans(item.title, text) if text else ():
            pieces += [GLib.markup_escape_text(item.title[at:start]),
                       f'<span foreground="{colour}">{GLib.markup_escape_text(item.title[start:end])}</span>']
            at = end
        self.name.set_markup("".join(pieces) + GLib.markup_escape_text(item.title[at:]))
        self.note.set_text(item.note)
        self.get_accessible().set_name(", ".join(filter(None, (item.title, item.note))))
        self.show()


class Panel:
    def __init__(self, app):
        import gi
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import GtkLayerShell as Layer
        if not Layer.is_supported():
            raise OSError("no layer-shell")
        self.app, self.layer = app, Layer
        self.items, self.files, self.memory, self.engine = None, None, None, None
        self.found, self.top, self.selected = [], 0, 0
        self.windows = []  # The open windows a row can go to, as they were when the panel opened.
        self.loading = self.pending = self.active = False
        self.choice, self.title = None, ""  # A short list instead of a search: its rows, from offer().
        self.release = 0
        self.window = Gtk.Window(title=T("Sök"))
        mark(self.window, "sok")
        self.window.set_visual(self.window.get_screen().get_rgba_visual())
        glass(self.window)
        Layer.init_for_window(self.window)
        Layer.set_namespace(self.window, "klart-sok")  # Wayfire blurs behind klart's (GLASS_VIEWS).
        Layer.set_layer(self.window, Layer.Layer.OVERLAY)
        Layer.set_anchor(self.window, Layer.Edge.TOP, True)
        Layer.set_exclusive_zone(self.window, -1)
        frame = mark(box(True), "frame")
        self.frame = frame
        # GTK 3 hides a placeholder as soon as the field has the keyboard, which this one always has.
        field = add(frame, Gtk.Overlay())
        self.entry = mark(Gtk.Entry(), "sok-field")
        field.add(self.entry)
        self.hint = label("", "sok-hint", raw=True)
        self.hint.set_margin_start(design.CONTENT + 3)  # Beside the caret.
        field.add_overlay(self.hint)
        field.set_overlay_pass_through(self.hint, True)
        self.entry.connect("changed", lambda *_: self.search())
        self.list = add(frame, mark(box(True), "hits"))
        self.rows, self.room = [], 0
        self.make_room(design.HITS)
        self.plan, self.finder, self.wished = None, None, ""  # Be (ask.py): what a sentence will come to.
        self.view, self.by_model = None, False
        self.silence = add(self.list, label("", "small", raw=True))  # When nothing is called that.
        self.silence.set_no_show_all(True)
        self.window.add(frame)
        frame.show_all()
        self.window.connect("key-press-event", self.key)
        self.window.connect("focus-in-event", lambda *_: setattr(self, "active", True) or False)
        self.window.connect("focus-out-event", lambda *_: GLib.timeout_add(30, self.left) and False)

    def make_room(self, rows):
        """How many rows show at once. Those that are missing are made, and then used again."""
        for n in range(len(self.rows), rows):
            row = Row()
            self.list.pack_start(row, False, False, 0)
            self.list.reorder_child(row, n)  # Above the line that says nothing was found.
            row.connect("clicked", lambda _r, place=n: self.pick(self.top + place))
            row.add_events(Gdk.EventMask.POINTER_MOTION_MASK)
            row.connect("motion-notify-event", lambda _r, _e, place=n: self.move_to(self.top + place))
            self.rows.append(row)
        self.room = rows

    # ------------------------------------------------------------ open and close
    def is_open(self):
        return self.window.get_visible()

    def toggle(self):
        self.close() if self.is_open() and not self.choice else self.open()

    def offer(self, title, options, said=""):
        """A short list in Sök's place. options: (what is chosen, what it does, the question it asks first).
        Letters narrow it down, as in Sök, and asked for once more it closes, as Sök does."""
        if self.is_open() and self.choice and self.title == title:
            return self.close()
        self.choice, self.title = options, title
        return self.show(title + ("  ·  " + said if said else ""))

    def show(self, name):
        """The panel with an empty field, over whatever is in front, or anew where it is already."""
        if self.release:
            GLib.source_remove(self.release)
            self.release = 0
        self.active = self.pending = False
        self.hint.set_text(name)
        self.entry.get_accessible().set_name(name)
        self.accent = colors()["accent"]
        self.place()
        self.entry.set_text("")
        self.search()
        if self.is_open():
            self.active = True
            return
        self.layer.set_keyboard_mode(self.window, self.layer.KeyboardMode.EXCLUSIVE)
        self.window.show()
        self.entry.grab_focus()

    def open(self):
        self.choice = self.finder = None
        self.memory = search.Memory(search.memory_path(), P["search_memory"])
        if self.items is None:  # The first time: KLART's own at once, the programs in a moment.
            self.items = entries.items((), lang.current(), entries.is_live())
        self.engine = search.Search(self.items + entries.battery(), self.files, self.memory, self.open_windows(), HOME,
                                        self.app.desk and self.app.desk.together)
        self.show(T("Sök program, filer och inställningar"))
        self.load()

    def open_windows(self):
        """A row for each open window, the latest used first. None when Inställningar → Fönster keeps
        window titles to themselves."""
        desk = self.app.desktop
        every = desk.windows() if desk and P["titles"] else []
        self.windows = [window for window in desk.order.used(every) if app_id(window) not in ONE_OF] if every else []
        numbers = desk.order.numbered(every) if every else {}
        rows = []
        for place, window in enumerate(self.windows):
            title, program = titled(window.get_name())
            if title:
                rows.append(search.window_item(place, title, program, numbers.get(window)))
        return rows

    def place(self):
        """In the middle of the screen with every row in use. Fewer rows leave the field where it is. So
        does a short list, which is shown whole as far as the screen reaches: its last row is Ström."""
        display = self.window.get_display()
        screens = [display.get_monitor(n).get_geometry() for n in range(display.get_n_monitors())]
        height = min(screen.height for screen in screens)
        # A big screen stands further away: the text takes the same step as on a sheet (design.ROOMY).
        large = min(screen.width for screen in screens) >= design.BIG
        mark(self.window, "roomy", large)
        size = design.SEARCH * (design.ROOMY if large else 1) * (design.ASK if self.plan else 1)
        self.frame.set_size_request(min(round(size), min(screen.width for screen in screens) - 2 * design.CONTENT), -1)
        full = design.SEARCH_FIELD + design.HITS * design.ROW + 2 * design.VSPACE
        top = max(0, (height - full) // 2)
        self.layer.set_margin(self.window, self.layer.Edge.TOP, top)
        size = design.ROOMY if large else 1
        fits = int((height - top - size * (design.SEARCH_FIELD + design.VSPACE + 4)) // (size * design.ROW))
        if not self.plan:
            self.make_room(min(len(self.choice), fits) if self.choice else design.HITS)

    def close(self):
        if not self.is_open():
            return
        self.active = self.pending = False
        self.choice = self.plan = None
        self.planned(None)
        self.layer.set_keyboard_mode(self.window, self.layer.KeyboardMode.NONE)
        self.window.hide()
        self.window.get_display().flush()  # Off the screen before a picture of it is taken.
        if self.app.blank:
            self.app.blank.again()  # Labwc gives the keyboard to no surface but a new one.
        if not self.release:
            self.release = GLib.timeout_add_seconds(RELEASE_S, self.let_go)

    def left(self):
        """Another window took the keyboard. Asked a moment later: closed and shown again at once, the
        panel hears of its first closing only when it is back, and then it is still in use."""
        if self.active and not self.window.has_toplevel_focus():
            self.close()
        return False

    def let_go(self):
        self.release = 0
        self.files = self.engine = self.memory = None
        self.found, self.windows = [], []
        self.plan = self.finder = None
        self.app.tidy_soon()
        return False

    def load(self):
        """The programs and the file names, read again while the panel is already there."""
        if self.loading:
            return
        self.loading = True
        index = findex.index_path(HOME) if P["index_files"] else None
        language = lang.current()

        def done(result):
            self.loading = False
            self.items, files = result
            if not self.is_open():
                return  # Only the programs are kept: they are few.
            self.files = files
            self.engine = search.Search(self.items + entries.battery(), files, self.memory, self.open_windows(), HOME,
                                            self.app.desk and self.app.desk.together)
            self.finder = None
            place = self.selected
            self.search()
            self.move_to(place)
            if self.pending is not False:
                show, self.pending = self.pending, False
                self.pick(self.selected, show)

        def failed(err):
            self.loading = False
            print("KLART: Sök could not read its lists:", err, file=sys.stderr, flush=True)
        run_async(lambda: entries.gather(index, HOME, language), done, failed)

    # ------------------------------------------------------------ the answer
    def search(self):
        text = self.entry.get_text()
        self.hint.set_visible(not text)
        doubt = self.request(text)
        if self.plan:
            self.found = []
            self.draw("")
            self.say("")
            self.planned(self.plan)
            return
        self.planned(None)
        asked = None if self.choice else search.question(text)
        if self.choice:
            self.found = [search.Item(title, "", ("choice", str(n)), "own") for n, (title, _act, _ask)
                          in enumerate(self.choice) if not text.strip() or search.spans(title, text)]
            typed = text.strip().casefold()  # stä finds Starta om too, but Stäng av first.
            self.found.sort(key=lambda item: typed not in item.title.casefold())
        elif asked:
            self.found = [search.Item(T("Fråga AI"), "", ("klart", "ai", "?" + asked), "own")]
        elif text.strip().startswith("?"):
            self.found = []
        else:
            self.found = self.engine.find(text)
            if self.app.undo and not self.app.transferring and search.fold(text).strip() in ("angra", "undo"):
                self.found.insert(0, search.Item(T("Ångra"), T("Det som gjordes senast"), ("undo",), "own"))
            if not self.found and not doubt and len(text.split()) > 2 and self.interpreter():
                self.found = [search.Item(T("Låt AI:n här på datorn tolka det"), "", ("tolka", text), "own")]
        self.top = self.selected = 0
        self.draw("" if asked else text)
        if doubt and not self.found:
            self.say(doubt)

    # ------------------------------------------------------------ Be
    def request(self, text):
        """Finds out whether this is something to be done: then self.plan is what it comes to. Returns what is
        not clear in it, for the one who wrote it."""
        import ask
        self.plan, wish = None, None if self.choice else ask.read(text)
        if wish is None or self.loading:
            return ""
        words = search.fold(text).split()
        if any(item.kind in ("own", "setting", "program") and search.worth(words, item.name, item.also) for item in self.items or ()):
            return ""  # Its name is a sentence of this kind: it is meant.
        return self.understood(wish)

    def understood(self, wish, by_model=False):
        import ask
        if self.finder is None:
            import askview
            make = askview.finder(self.app, self.files, self.memory)
            if self.files is None:  # No index: the folders are looked through, off the loop.
                def ready(found):
                    self.finder = found
                    if self.is_open():
                        self.search()
                run_async(make, ready, lambda err: print("KLART:", err, file=sys.stderr, flush=True))
                return ""
            self.finder = make()
        try:
            self.plan = ask.plan(wish, self.finder)
            self.by_model = by_model
        except (ask.Doubt, OSError) as err:
            return str(err)
        return ""

    def planned(self, plan):
        """What will happen, under the field and as wide as it takes."""
        if plan is None:
            if self.view and self.view.get_visible():
                self.view.clear()
                self.place()
                self.window.resize(1, 1)
            return
        if self.view is None:
            import askview
            self.view = askview.View()
            self.frame.pack_start(self.view, False, False, 0)
        self.view.show_plan(plan, self.by_model)
        self.place()
        self.window.resize(1, 1)

    def interpreter(self):
        """The local model that reads a request put in another way, or nothing. Not the very smallest: it took
        every fourth sentence for something else (tests/ask_trial.py)."""
        if not shutil.which("ollama"):
            return None
        import ai
        model = ai.model_for("skriva", P, ai.recommend(ai.read_hardware()))
        return None if model == ai.TIERS[0][2] else model

    def interpret(self, text):
        """The local model puts the sentence as a verb and its files. It is shown like any other, and not done."""
        import ai
        import ask
        self.entry.set_sensitive(False)
        for row in self.rows:
            row.hide()
        self.found = []
        self.say(T("Tolkar …"))
        self.window.resize(1, 1)

        def done(wish):
            self.entry.set_sensitive(True)
            if not self.is_open() or self.entry.get_text() != text:
                return
            self.entry.grab_focus_without_selecting()
            doubt = self.understood(wish, True)
            if self.plan:
                self.say("")
                self.planned(self.plan)
            else:
                self.say(doubt)

        def failed(err):
            self.entry.set_sensitive(True)
            self.entry.grab_focus_without_selecting()
            self.say(str(err))
        client, model = ai.Ollama(), self.interpreter() or ai.TIERS[0][2]
        run_async(lambda: (ai.start(client), ask.by_model(client, model, text, lambda: not self.is_open()))[1], done, failed)

    def draw(self, text=None):
        text = self.entry.get_text() if text is None else text
        for n, row in enumerate(self.rows):
            if n < self.room and self.top + n < len(self.found):
                row.fill(self.found[self.top + n], text, self.accent)
                mark(row, "current", self.top + n == self.selected)
            else:
                row.hide()
        self.say("" if self.found or self.loading and not self.choice else
                 T("Inget heter så.") if self.choice else
                 T("Skriv din fråga till AI") if text.strip() == "?" else
                 T("Inget heter så. Börja med ? för att fråga AI."))
        self.window.resize(1, 1)  # As high as the answer.

    def say(self, words):
        self.silence.set_text(words)
        self.silence.set_visible(bool(words))

    def move_to(self, n):
        if not self.found or n == self.selected:
            return False
        self.selected = max(0, min(len(self.found) - 1, n))
        top = min(max(self.top, self.selected - self.room + 1), self.selected)
        if top != self.top:
            self.top = top
            self.draw()
        for place, row in enumerate(self.rows):
            mark(row, "current", self.top + place == self.selected)
        return False

    def step(self, by):
        """One row, around at the ends; a page stops at them."""
        n = self.selected + by
        self.move_to(n % len(self.found) if self.found and abs(by) == 1 else n)

    def key(self, _window, event):
        key, control = event.keyval, event.state & Gdk.ModifierType.CONTROL_MASK
        if key == Gdk.KEY_Escape:
            self.close()
        elif key in (Gdk.KEY_Down, Gdk.KEY_Tab, Gdk.KEY_KP_Down):
            self.step(1)
        elif key in (Gdk.KEY_Up, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_KP_Up):
            self.step(-1)
        elif key in (Gdk.KEY_Page_Down, Gdk.KEY_Page_Up):
            self.step(self.room if key == Gdk.KEY_Page_Down else -self.room)
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if self.loading and not self.choice and self.entry.get_text().strip():
                self.pending = bool(control)  # Enter right after the last letter: when the names are read.
            else:
                self.pick(self.selected, bool(control))
        else:
            return False  # A letter, or a key that moves in the field.
        return True

    # ------------------------------------------------------------ what is picked
    def pick(self, n, show=False):
        """Open the row; with show (Ctrl + Enter), the folder it is in."""
        if self.plan:
            import askview
            plan = self.plan
            self.close()
            askview.carry_out(self.app, plan, self.open_file)
            return
        if not 0 <= n < len(self.found):
            return
        if self.found[n].command[0] == "tolka":
            self.interpret(self.found[n].command[1])
            return
        if self.found[n].command[0] == "undo":
            import askview
            self.close()
            askview.take_back(self.app)
            return
        item = self.found[n]
        if self.choice:
            self.choose(self.choice[int(item.command[1])])
            return
        path = item.path and item.path.rstrip("/")
        window, project = (item.command[0] == kind for kind in ("window", "project"))
        if path and not window and not GLib.file_test(path, GLib.FileTest.EXISTS):
            for row in self.rows:
                row.hide()
            self.found = []
            self.say(T("Den finns inte längre."))
            self.window.resize(1, 1)
            return
        self.close()
        # Never a question's words, and never the title of a window: only a file it shows.
        # A project's files are noted as they are opened, so it stays the latest.
        if not (item.command[:2] == ("klart", "ai") and item.command[2:]) and (path or not window) and not project \
                and item.command not in entries.ENDING:
            self.memory.note(item.key)
        if show and project:
            self.app.asked(["files", path])
        elif show and path:
            self.app.asked(["files", path.rpartition("/")[0] or "/"])
        else:
            self.run(item)

    def choose(self, option):
        """One of a short list's rows: done at once, or after its question with Avbryt first."""
        title, act, question = option
        if question:
            self.offer(question, ((T("Avbryt"), None, ""), (title, act, "")))
        else:
            self.close()  # Off the screen first: Vänteläge may be what is chosen.
            if act:
                act()

    def run(self, item):
        command = item.command
        if command[0] == "window":
            self.app.desktop.go(self.windows[int(command[1])])
            return
        if command[0] == "klart" and command[1] in HERE_ONLY:
            place = [str(HOME)] if command[1] == "ai" and command[2:] else []
            self.app.asked([command[1], *place, *command[2:]])  # Takes its own picture for Alt + Tab.
            return
        if self.app.desktop:
            finish = self.app.desktop.capture_soon()
            GLib.timeout_add(PICTURE_MS, lambda: finish() and False)
        if command[0] == "program":
            self.start(command[1])
        elif command[0] == "project":
            self.app.desk.open(item.project)
        elif command[0] == "xdg-open":
            self.open_file(command[1])
        elif command[0] in ("klart", "klart-spela"):
            spawn(list(command))
        else:
            launch(None, *command)

    def start(self, app_id):
        try:
            app = Gio.DesktopAppInfo.new(app_id)
            app.launch([], launch_context(app))
        except (TypeError, GLib.Error) as err:  # Removed since the list was made.
            message(None, str(err))

    def open_file(self, path):
        """As Utforskaren opens it: its usual program, or a choice of programs when it has none."""
        from pathlib import Path
        import archives
        import unpack
        target = Gio.File.new_for_path(path)
        try:
            app = target.query_default_handler(None)
        except GLib.Error:
            app = None
        if unpack.usable(Path(path)) and unpack.ours(app and app.get_id()) or app is None and archives.ending(path):
            self.app.asked(["unpack", path])
            return
        if app is None or app.get_id() == unpack.DESKTOP:
            import openwith
            openwith.show(None, Path(path))
            return
        try:
            app.launch([target], launch_context(app))
        except GLib.Error as err:
            message(None, str(err))
