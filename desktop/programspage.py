"""Program in Utforskaren: everything on the computer at once, and a small store.

KLART LUFT: Program opens with every program on the computer in view, in columns, with the
category's name beside them (Overview). A category, a search and Hämta fler are a list with what
each program does. Programs that are not installed sit last there with an Installera button; the
store is the same list, so there is one place to look.
"""
import os
import shutil

# widgets first: it selects GTK 3 before gi loads it.
from widgets import HOME, T, Column, HeaderSearch, add, box, button, label, launch_context, loosely, mark, message, scroll, side_panel, side_width
from gi.repository import Gtk, Gio, GLib, Pango
import catalog
import design
import lang

ALL, STORE = "all", "store"
INSET = 9  # From a row's edge, with its hairline, to its words.
# What is being installed or removed now, by store key: {key: {"action", "fraction", "note"}}. For
# the whole desktop process, not one page: a second Program tab, or the list built anew while apt
# works, shows the same work and never offers Installera again until it is done.
BUSY = {}


def offer_key(entry):
    """The store key a row installs or removes: its own key, or the offer an installed program is."""
    return entry.offer if entry.installed else entry.key


def installed_apps():
    """(desktop id, name, description, categories, executable) for what the search would show."""
    apps = []
    for app in Gio.AppInfo.get_all():
        if not app.should_show():
            continue
        categories = app.get_categories() if isinstance(app, Gio.DesktopAppInfo) else ""
        apps.append((app.get_id() or "", app.get_display_name(), app.get_description() or "",
                     categories or "", app.get_executable() or ""))
    listed = {app[0] for app in apps}
    apps += [(own, own, "", "", "klart") for own in catalog.OWN if own not in listed]
    return apps


class Overview(Gtk.Grid):
    """Alla program: every program on the computer in view at once, so none has to be clicked
    forward. Name and kind, in as many columns as there is room for, one category after another.
    One click or Enter opens a program, and the arrow keys go between them."""

    def __init__(self, open_program):
        super().__init__(column_homogeneous=False)
        self.open_program, self.groups = loosely(open_program), []  # The page holds this, not the reverse.
        self.shape, self.roomy = (4, True), False  # As in a new window; fit() knows better.
        mark(self, "overview")

    def fill(self, groups, titles):
        """groups: [(category, [entry, ...]), ...]. titles: category -> its name."""
        for old in self.get_children():
            old.destroy()
        self.groups = []
        for key, entries in groups:
            head = label(titles(key), "section", raw=True)
            head.set_valign(Gtk.Align.START)
            self.groups.append((head, [self.program(entry) for entry in entries]))
        self.place()

    def program(self, entry):
        item = Gtk.Button()
        item.entry = entry
        words = box(True)
        for text, cls in ((entry.name, "program-name"), (entry.kind, "small")):
            add(words, label(text, cls, limit=1, raw=True))  # Asks for no width: as wide as its column.
        item.add(words)
        item.get_accessible().set_name(", ".join(filter(None, (entry.name, entry.kind))))
        if entry.text and entry.text != entry.name:
            item.set_tooltip_text(entry.text)
        open_program = self.open_program  # Not self: the program would hold the page it stands on.
        item.connect("clicked", lambda _b: open_program(entry))
        return item

    def place(self):
        """Every program in its row and column. Again when the number of columns changes."""
        for child in self.get_children():
            self.remove(child)
        across, beside = self.shape
        wide = round(design.GROUP * (design.ROOMY if self.roomy else 1)) if beside else -1
        row = 0
        for number, (head, items) in enumerate(self.groups):
            mark(head, "first", number == 0)
            mark(head, "beside", beside)
            head.set_size_request(wide, -1)
            self.attach(head, 0, row, 1 if beside else across, 1)
            row += not beside
            for index, item in enumerate(items):
                item.set_hexpand(True)
                mark(item, "group-first", beside and number > 0 and index < across)
                self.attach(item, index % across + beside, row + index // across, 1, 1)
            row += (len(items) + across - 1) // across
        self.show_all()

    def fit(self, width, roomy):
        """The page is this wide: True when the programs had to be placed anew."""
        shape = design.programs(width, roomy)
        if shape == self.shape:
            return False
        self.shape, self.roomy = shape, roomy
        focus = self.get_focus_child()  # Moved, it would lose the keyboard.
        self.place()
        if focus is not None:
            focus.grab_focus()
        return True

    def items(self):
        return [item for _head, items in self.groups for item in items]


class Programs(Gtk.Box):
    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win, self.category, self.rows, self.infos = win, ALL, [], {}
        self.alive = True
        self.connect("destroy", lambda *_: setattr(self, "alive", False))
        # The search and, in a narrow window, the categories sit in Utforskaren's combined header
        # (KLART LUFT 2.0): no row of their own. The search waits behind its symbol until it is used.
        self.picker = Gtk.ComboBoxText()  # The categories in a narrow window.
        self.picker.get_accessible().set_name(T("Kategori"))
        self.picker.set_no_show_all(True)
        self.finder = HeaderSearch("Sök program", "Sök program")
        self.search = self.finder.entry
        self.header = (self.picker, None, self.finder)
        body = add(self, box(), True)
        side = box(True, cls="side")
        self.sidebar = add(body, side_panel(side, win=win))
        self.links, self.numbers = {}, {}
        # Hem first, as in every side panel of Utforskaren: one click back to the files.
        self.home = add(side, button("Hem", win.home, side=True, icon="home"))
        add(side, Gtk.Separator())
        for key, title in ((ALL, "Alla program"), *((k, catalog.title(k, lang.current())) for k in catalog.KEYS),
                           (STORE, "Hämta fler")):
            if key == STORE:
                add(side, Gtk.Separator())
            title = T(title) if key in (ALL, STORE) else title
            line = box(space=8)
            add(line, label(title, limit=20, raw=True), True)
            self.numbers[key] = add(line, label("", "small", raw=True))
            link = Gtk.Button()
            link.add(line)
            link.get_accessible().set_name(title)
            link.connect("clicked", lambda _b, k=key: self.pick(k))
            self.links[key] = add(side, link)
            if key in catalog.KEYS:  # Shown by count() only while the category has something.
                line.show_all()
                link.set_no_show_all(True)
            self.picker.append(key, title)
        self.picker.connect("changed", lambda c: c.get_active_id() and self.pick(c.get_active_id()))
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.list.get_style_context().add_class("programs")
        self.list.set_margin_start(design.CONTENT - INSET)  # The names on the same line as in Alla program.
        self.list.set_margin_end(design.CONTENT - INSET)
        self.empty = label("Inga program hittades", "small")
        self.empty.set_halign(Gtk.Align.CENTER)
        self.empty.set_margin_top(24)
        self.empty.show()
        self.list.set_placeholder(self.empty)
        self.list.set_filter_func(loosely(self.visible, False))
        self.list.set_header_func(loosely(self.heading))
        self.list.connect("row-activated", lambda _l, row: self.act(row))
        # Two views in one place: Alla program at once, and the list for everything else.
        self.overview = Overview(self.start)
        self.views = add(body, Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE), True)
        everything = scroll(self.overview, Gtk.PolicyType.NEVER)
        self.overview.set_focus_vadjustment(everything.get_vadjustment())  # As the list below.
        self.views.add_named(everything, ALL)
        scroller = scroll(Column(self.list), Gtk.PolicyType.NEVER)
        self.list.set_adjustment(scroller.get_vadjustment())  # The arrow keys scroll to the row.
        self.views.add_named(scroller, "list")
        self.search.connect("search-changed", lambda *_: self.refilter())
        self.search.connect("stop-search", lambda *_: (self.search.set_text(""), self.finder.close(),
                                                       self.list.grab_focus()))
        self.search.connect("activate", self.first_match)
        self.search.connect("key-press-event", self.search_key)
        self.connect("size-allocate", self.layout_controls)
        self.fill()
        self.pick(ALL)

    # The list ---------------------------------------------------------------------------------

    def fill(self):
        self.infos = {app.get_id(): app for app in Gio.AppInfo.get_all() if app.get_id()}
        self.rows = catalog.entries(installed_apps(), lambda c: shutil.which(c) is not None, lang.current())
        for old in self.list.get_children():
            old.destroy()
        self.listed = False
        self.overview.fill(catalog.groups(self.rows), lambda key: catalog.title(key, lang.current()))
        self.count()
        if not self.at_once():
            self.build_list()

    def build_list(self):
        """The rows of a search, a category and Hämta fler. Program opens without them, a fifth
        sooner: they are built the first time one of those is wanted."""
        if self.listed:
            return
        self.listed = True
        for entry in self.rows:
            row = Gtk.ListBoxRow()
            row.entry = entry
            line = box(space=12)
            line.set_border_width(INSET)
            words = add(line, box(True, space=2), True)
            name = add(words, label(entry.name, "program-name", limit=40, raw=True))
            name.set_ellipsize(Pango.EllipsizeMode.END)
            if entry.tool:  # Debian's own tool, with its own look: said quietly before what it does.
                add(words, label(T("Systemverktyg"), "small", raw=True))
            if entry.text:
                # At most two lines, broken between words, the rest as "…": rows stay even.
                text = add(words, label(entry.text, "small", raw=True))
                text.set_line_wrap(True)
                text.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
                text.set_lines(2)
                text.set_ellipsize(Pango.EllipsizeMode.END)
                text.set_max_width_chars(72)
            # Installing and removing happen in the row: a thin progress line and what apt is doing.
            row.work = add(words, Gtk.ProgressBar())
            row.work.set_no_show_all(True)
            row.note = add(words, label("", "small", raw=True))
            row.note.set_no_show_all(True)
            if not entry.installed:
                action = add(line, button("Installera", lambda e=entry, r=row: self.install(e, r)))
                action.get_accessible().set_name(T("Installera {name}", name=entry.name))
            elif entry.offer and self.managed(entry):
                action = add(line, mark(button("Ta bort", lambda e=entry, r=row: self.remove(e, r)), "flat"))
                action.get_accessible().set_name(T("Ta bort {name}", name=entry.name))
            else:
                action = None
            if action is not None:
                action.set_valign(Gtk.Align.CENTER)
            row.action = action
            row.add(line)
            self.list.add(row)
        self.list.show_all()
        for key in BUSY:
            self.show_busy(key)

    def row_of(self, key):
        """The row on the page now for a store key (the list may have been built anew)."""
        for row in self.list.get_children():
            if getattr(row, "entry", None) is not None and offer_key(row.entry) == key:
                return row
        return None

    def show_busy(self, key):
        """A row whose program is being installed or removed: no button to press, the progress
        line and what apt is doing."""
        row, work = self.row_of(key), BUSY.get(key)
        if row is None or work is None:
            return
        if row.action is not None:
            row.action.set_sensitive(False)
        if work["fraction"] is None:
            row.work.hide()
        else:
            row.work.set_fraction(work["fraction"])
            row.work.show()
        row.note.set_text(work["note"])
        row.note.show()

    def managed(self, entry):
        # A standalone copy of Flow can have the same menu ID. Only the store's
        # own symlink is removable here. Other offers keep the normal apt path.
        offer = catalog.BY_KEY[entry.offer]
        if not offer.local:
            return True
        item = self.infos.get(entry.key)
        path = item.get_filename() if isinstance(item, Gio.DesktopAppInfo) else None
        return bool(path and os.path.islink(path) and
                    os.path.realpath(path) == f"/usr/share/klart/{offer.key}/{offer.key}.desktop")

    def visible(self, row):
        return catalog.matches(row.entry, self.search.get_text(),
                               None if self.category in (ALL, STORE) else self.category, self.category == STORE)

    def heading(self, row, before):
        """A plain category title above the first row of each category, in a search and Hämta fler."""
        if self.category not in (ALL, STORE) or (before is not None and before.entry.category == row.entry.category):
            row.set_header(None)
            return
        head = label(catalog.title(row.entry.category, lang.current()), "section", raw=True)
        head.set_margin_start(INSET)
        head.set_margin_top(6 if before is None else 16)
        row.set_header(head)

    def count(self):
        # KLART LUFT: no numbers beside the categories. Only Hämta fler says, quietly, how many
        # programs can be installed.
        _installed, present, offers = catalog.counts(self.rows, self.search.get_text())
        self.numbers[STORE].set_text(str(offers) if offers else "")
        for key in catalog.KEYS:
            # An empty category is not a place to go: it hides while the search leaves it empty.
            self.links[key].set_visible(key in present or self.category == key)

    def refilter(self):
        self.list.invalidate_filter()
        self.list.invalidate_headers()
        self.count()
        self.show_view()

    def at_once(self):
        """Alla program without a search: everything in view. A search is a list, with what can be
        installed among what is here."""
        return self.category == ALL and not self.search.get_text().strip()

    def show_view(self):
        if not self.at_once():
            self.build_list()
        self.views.set_visible_child_name(ALL if self.at_once() else "list")

    def pick(self, key):
        self.category = key
        for k, link in self.links.items():
            mark(link, "current", k == key)
        if self.picker.get_active_id() != key:
            self.picker.set_active_id(key)
        self.refilter()

    # Actions ----------------------------------------------------------------------------------

    def act(self, row):
        entry = row.entry
        if offer_key(entry) in BUSY:  # A click on the row while it installs: nothing more.
            return
        if not entry.installed:
            self.install(entry, row)
            return
        self.start(entry)

    def start(self, entry):
        """Open a program on the computer."""
        if entry.key in catalog.OWN and entry.key not in self.infos:
            kind = catalog.OWN[entry.key]
            self.win.app.asked([kind, str(HOME)] if kind == "ai" else [kind])  # AI has a folder of its own.
            return
        app = self.infos.get(entry.key)
        if app is None:
            return
        try:
            app.launch([], launch_context(app))
        except GLib.Error as err:
            message(self.win, str(err))

    def install(self, entry, row=None):
        if entry.key in BUSY:  # Already on its way: a second click, Enter or double-click does nothing.
            return
        offer = catalog.BY_KEY[entry.key]
        prompt = (T("Installera {name}? Programmet finns redan på datorn.", name=offer.name) if offer.local
                  else T("Installera {name}? Programmet hämtas från internet.", name=offer.name))
        if not message(self.win, prompt, True) or offer.key in BUSY:
            return
        self.change("install", offer, row)

    def remove(self, entry, row=None):
        if entry.offer in BUSY:
            return
        offer = catalog.BY_KEY[entry.offer]
        if not message(self.win, T("Ta bort {name}? Dina egna filer ligger kvar.", name=offer.name), True) \
                or offer.key in BUSY:
            return
        self.change("remove", offer, row)

    def change(self, action, offer, row):
        """In the window when the helper is there (pkexec asks for the password once); otherwise
        in a terminal, where apt shows what it does and asks first."""
        if shutil.which("pkexec") and os.path.exists(catalog.HELPER) and row is not None:
            argv = catalog.helper_command(action, offer.key)
        elif action == "install":
            argv = catalog.terminal_command(offer, lang.current())
            row = None
        else:
            return
        key = offer.key
        try:
            flags = Gio.SubprocessFlags.STDOUT_PIPE if row else Gio.SubprocessFlags.NONE
            proc = Gio.Subprocess.new(argv, flags)
        except GLib.Error as err:
            message(self.win, str(err))
            return
        if row is None:  # In a terminal: the row says so until apt there is done.
            BUSY[key] = {"action": action, "fraction": None, "note": T("Installeras i terminalen …")}
            self.show_busy(key)

            def closed(*_):
                BUSY.pop(key, None)
                if self.alive:
                    self.fill()
            proc.wait_async(None, closed)
            return
        BUSY[key] = {"action": action, "fraction": 0, "note": T("Väntar på lösenordet …")}
        self.show_busy(key)
        lines = Gio.DataInputStream.new(proc.get_stdout_pipe())
        state = {"failed": ""}

        def read(stream, result):
            try:
                line, _length = stream.read_line_finish_utf8(result)
            except GLib.Error:
                line = None
            if line is None:  # The helper is done (or pkexec was cancelled).
                proc.wait_async(None, finished)
                return
            step = catalog.progress_line(line)
            if step:
                if step[0] == "progress":
                    BUSY[key].update(fraction=step[1] / 100, note=catalog.helper_text(step[2]))
                    if self.alive:
                        self.show_busy(key)
                elif step[0] == "failed":
                    state["failed"] = step[1]
            stream.read_line_async(GLib.PRIORITY_DEFAULT, None, read)

        def finished(process, result):
            try:
                process.wait_finish(result)
                ok = process.get_successful()
            except GLib.Error:
                ok = False
            BUSY.pop(key, None)
            if not self.alive:
                return
            if ok:
                self.fill()
                return
            shown = self.row_of(key)
            if shown is None:
                return
            shown.work.hide()
            shown.note.set_text(catalog.helper_text(state["failed"]) if state["failed"] else T("Det gick inte. Inget ändrades."))
            shown.note.show()
            if shown.action is not None:
                shown.action.set_sensitive(True)

        lines.read_line_async(GLib.PRIORITY_DEFAULT, None, read)

    def visible_rows(self):
        self.build_list()
        return [row for row in self.list.get_children() if self.visible(row)]

    def find(self):
        """Ctrl + F: the search shows, in focus."""
        self.finder.open()

    def look_for(self, name):
        """Another part of KLART shows a program here, installed or not."""
        self.pick(ALL)
        self.finder.open()
        self.search.set_text(name)

    def ready(self):
        """Program opening, also when its tab was there already: every program in view, the first in
        focus and the search behind its symbol. Typing a letter searches straight away (Utforskaren
        hands it to finder.type), so "term" + Enter still starts Terminal."""
        self.search.set_text("")
        self.finder.close()
        self.pick(ALL)
        items = self.overview.items()
        (items[0] if items else self.list).grab_focus()

    def first_match(self, _entry):
        rows = self.visible_rows()
        if rows:
            self.act(rows[0])

    def search_key(self, _entry, event):
        from gi.repository import Gdk
        if event.keyval == Gdk.KEY_Down:
            rows = self.visible_rows()
            if rows:
                self.list.select_row(rows[0])
                rows[0].grab_focus()
                return True
        return False

    def layout_controls(self, _, area):
        roomy = self.get_toplevel().get_style_context().has_class("roomy")
        narrow = area.width < 560
        page = area.width - (0 if narrow else side_width(roomy))
        if design.programs(page, roomy) != self.overview.shape:
            # Not here, while GTK gives out sizes: the programs move to other columns.
            GLib.idle_add(lambda: self.alive and self.overview.fit(page, roomy) and False)
        if self.sidebar.get_visible() == narrow:
            self.sidebar.set_visible(not narrow)
            self.picker.set_visible(narrow)
            GLib.idle_add(self.queue_resize)
