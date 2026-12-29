"""Kortkommandon: a tab in Utforskaren with every key KLART answers to, grouped as its windows
are. Super + F1, the side panel's Kortkommandon, or the search. The list is shortcuts.py."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import Column, add, box, button, label, scroll, side_panel
from gi.repository import Gtk, GLib
import design
import shortcuts


class KeysPage(Gtk.Box):
    def __init__(self, win):
        super().__init__()
        self.win, self.headings = win, {}
        side = box(True, cls="side")
        self.sidebar = add(self, side_panel(side, win=win))
        add(side, button("Hem", win.home, side=True, icon="home"))
        add(side, Gtk.Separator())
        content = box(True, space=4)
        content.get_style_context().add_class("keys")
        content.set_border_width(design.CONTENT)
        self.scroller = scroll(Column(content), Gtk.PolicyType.NEVER)
        add(self, self.scroller, True)
        intro = add(content, label("Allt i KLART går att nå med tangentbordet. Super är tangenten med "
                                   "Windows-symbolen.", "small"))
        intro.set_line_wrap(True)
        intro.set_max_width_chars(60)
        # One key column for every section, so the descriptions start at the same place throughout.
        keys_column = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)
        for title, rows in shortcuts.sections():
            heading = add(content, label(title, "section", raw=True))
            self.headings[title] = heading
            add(side, button(title, lambda h=heading: self.show(h), side=True, raw=True))
            grid = add(content, Gtk.Grid(column_spacing=24, row_spacing=7))
            for n, (keys, what) in enumerate(rows):
                cap = label(keys, raw=True)
                cap.get_style_context().add_class("keycap")
                cap.set_halign(Gtk.Align.START)
                holder = box()
                add(holder, cap)
                keys_column.add_widget(holder)
                grid.attach(holder, 0, n, 1, 1)
                text = label(what, raw=True)
                text.set_line_wrap(True)
                text.set_max_width_chars(64)
                grid.attach(text, 1, n, 1, 1)
        # The first start's sheet again: the keys that matter most, on one page.
        self.welcome = add(side, button("Kom igång", lambda: win.get_application().welcome(), side=True))
        self.welcome.set_margin_top(design.SECTION // 2)  # A sheet of its own, not a section: a little air.

    def show(self, heading):
        """Scroll so the section's heading is at the top."""
        def go():
            alloc = heading.get_allocation()
            self.scroller.get_vadjustment().set_value(max(0, alloc.y - 12))
            return False
        GLib.idle_add(go)
