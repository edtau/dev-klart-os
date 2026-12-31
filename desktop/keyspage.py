"""Kortkommandon: a tab in Utforskaren with every key KLART answers to, one section at a time as in
Inställningar. Super + F1, the side panel's Kortkommandon, or the search. The list is shortcuts.py."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import Column, HeaderSearch, T, add, box, button, label, mark, scroll, side_panel
from gi.repository import Gtk
import design
import shortcuts


class KeysPage(Gtk.Box):
    def __init__(self, win):
        super().__init__()
        self.win, self.links, self.current = win, {}, ""
        self.every = shortcuts.sections()
        # Ctrl + F, or simply typing: "flik" shows the keys for tabs in every program.
        self.finder = HeaderSearch("Sök kortkommando", "Sök kortkommando")
        self.search = self.finder.entry
        self.search.connect("search-changed", lambda *_: self.fill())
        self.search.connect("stop-search", lambda entry: (entry.set_text(""), self.finder.close(),
                                                          self.links[self.current].grab_focus()))
        title = box(space=6)
        add(title, mark(label("Kortkommandon", "title", limit=24), "page-name"))
        add(title, label("·  " + T("Utforskaren"), "app-name", limit=16, raw=True))
        self.header = (None, title, self.finder)
        side = box(True, cls="side")
        self.sidebar = add(self, side_panel(side, win=win))
        add(side, button("Hem", win.home, side=True, icon="home"))
        add(side, Gtk.Separator())
        self.content = mark(box(True, space=4), "keys")
        self.content.set_border_width(design.CONTENT)
        self.scroller = add(self, scroll(Column(self.content), Gtk.PolicyType.NEVER), True)
        for name, _rows in self.every:
            self.links[name] = add(side, button(name, lambda section=name: self.select(section), side=True, raw=True))
        # The first start's sheet again: the keys that matter most, on one page.
        self.welcome = add(side, button("Kom igång", lambda: win.get_application().welcome(), side=True))
        self.welcome.set_margin_top(design.SECTION // 2)  # A sheet of its own, not a section: a little air.
        self.select(self.every[0][0])

    def find(self):
        self.finder.open()

    def select(self, section):
        self.current = section
        if self.search.get_text():
            self.search.set_text("")  # Runs fill() a moment later, and it is right already.
            self.finder.close()
        self.fill()

    def fill(self):
        """The section chosen, or with something typed what matches in all of them."""
        query = self.search.get_text().strip()
        words = query.casefold().split()
        for name, link in self.links.items():
            mark(link, "current", not words and name == self.current)
        for child in self.content.get_children():
            child.destroy()
        found = [(name, [row for row in rows if all(word in " ".join(row).casefold() for word in words)] if words else rows)
                 for name, rows in self.every if words or name == self.current]
        found = [(name, rows) for name, rows in found if rows]
        add(self.content, label(T("Sökning: {query}", query=query) if words else self.current, "title", raw=True))
        # One key column for every section, so the descriptions start at the same place throughout.
        self.column = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)
        for name, rows in found:
            if words:
                add(self.content, label(name, "section", raw=True))
            self.table(rows).set_margin_top(0 if words else design.VSPACE)
        if words and not found:
            add(self.content, label("Inget kortkommando heter så.", "small"))
        if not words and self.current == self.every[0][0]:
            about = add(self.content, label("Allt i KLART går att nå med tangentbordet. Super är tangenten med "
                                            "Windows-symbolen.", "small"))
            about.set_line_wrap(True)
            about.set_max_width_chars(60)
            about.set_margin_top(design.SECTION)
        self.content.show_all()
        self.scroller.get_vadjustment().set_value(0)

    def table(self, rows):
        grid = add(self.content, Gtk.Grid(column_spacing=24, row_spacing=7))
        for n, (keys, what) in enumerate(rows):
            cap = mark(label(keys, raw=True), "keycap")
            cap.set_halign(Gtk.Align.START)
            holder = box()
            add(holder, cap)
            self.column.add_widget(holder)
            grid.attach(holder, 0, n, 1, 1)
            text = label(what, raw=True)
            text.set_line_wrap(True)
            text.set_max_width_chars(64)
            grid.attach(text, 1, n, 1, 1)
        return grid
