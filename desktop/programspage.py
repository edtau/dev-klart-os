"""Program in Utforskaren: everything on the computer in categories, and a small store.

KLART LUFT: a quiet side panel with the categories, one search field, and a list where each
category has a plain heading. Programs that are not installed sit last in their category with
an Installera button; the store is the same list, so there is one place to look.
"""
import os
import shutil

# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, Column, HeaderSearch, add, box, button, label, launch_context, loosely, mark, message, scroll, side_panel
from gi.repository import Gtk, Gio, GLib, Pango
import catalog
import lang

ALL, STORE = "all", "store"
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
    return apps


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
        self.empty = label("Inga program hittades", "small")
        self.empty.set_halign(Gtk.Align.CENTER)
        self.empty.set_margin_top(24)
        self.empty.show()
        self.list.set_placeholder(self.empty)
        self.list.set_filter_func(loosely(self.visible, False))
        self.list.set_header_func(loosely(self.heading))
        self.list.connect("row-activated", lambda _l, row: self.act(row))
        scroller = add(body, scroll(Column(self.list), Gtk.PolicyType.NEVER), True)
        self.list.set_adjustment(scroller.get_vadjustment())  # The arrow keys scroll to the row.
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
        for entry in self.rows:
            row = Gtk.ListBoxRow()
            row.entry = entry
            line = box(space=12)
            line.set_border_width(9)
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
        self.count()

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
        """A plain category title above the first row of each category, in Alla and Hämta fler."""
        if self.category not in (ALL, STORE) or (before is not None and before.entry.category == row.entry.category):
            row.set_header(None)
            return
        head = label(catalog.title(row.entry.category, lang.current()), "section", raw=True)
        head.set_margin_start(12)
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
                  else T("Installera {name}? Programmet hämtas från Debian.", name=offer.name))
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
        return [row for row in self.list.get_children() if self.visible(row)]

    def find(self):
        """Ctrl + F: the search shows, in focus."""
        self.finder.open()

    def ready(self):
        """Program opening: the list in focus and the search behind its symbol. Typing a letter
        searches straight away (Utforskaren hands it to finder.type), so "term" + Enter still
        starts Terminal."""
        rows = self.visible_rows()
        (rows[0] if rows else self.list).grab_focus()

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
        narrow = area.width < 560
        if self.sidebar.get_visible() == narrow:
            self.sidebar.set_visible(not narrow)
            self.picker.set_visible(narrow)
            GLib.idle_add(self.queue_resize)
