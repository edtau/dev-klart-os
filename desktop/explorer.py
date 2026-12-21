"""Utforskaren: one window with independent tabs for folders, programs and settings."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import HOME, P, add, glass, box, button, label, launch_context, mark, message, scroll
from gi.repository import Gtk, Gdk, Gio, GLib
from folder import Folder
from settingspage import Settings
from trashpage import TrashPage


def programs(win):
    page = box(True)
    bar = add(page, box(cls="bar"))
    search = add(bar, Gtk.SearchEntry(placeholder_text="Sök program"), True)
    items = Gtk.ListBox()
    search.get_accessible().set_name("Sök program")
    page.empty = label("Inga program hittades", "small")
    page.empty.set_halign(Gtk.Align.CENTER)
    page.empty.set_margin_top(24)
    page.empty.show()
    items.set_placeholder(page.empty)
    add(page, scroll(items, Gtk.PolicyType.AUTOMATIC), True)
    page.items = items
    apps = sorted((a for a in Gio.AppInfo.get_all() if a.should_show()),
                  key=lambda a: a.get_display_name().casefold())
    for app in apps:
        row = Gtk.ListBoxRow()
        row.app = app
        line = box(space=12)
        line.set_border_width(8)
        add(line, label(app.get_display_name(), limit=42))
        row.add(line)
        items.add(row)
    def matches(row):
        return search.get_text().strip().casefold() in row.app.get_display_name().casefold()
    items.set_filter_func(matches)
    search.connect("search-changed", lambda *_: items.invalidate_filter())
    search.connect("stop-search", lambda *_: search.set_text(""))
    def start(_, row):
        try:
            row.app.launch([], launch_context(row.app))
        except GLib.Error as err:
            message(win, str(err))
    items.connect("row-activated", start)
    def first_match(_):
        row = next((r for r in items.get_children() if matches(r)), None)
        if row:
            start(items, row)
    search.connect("activate", first_match)
    page.search = search
    return page


class Explorer(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Utforskaren")
        glass(self)
        self.app = app
        self.set_default_size(876, 573)
        self.tabs = Gtk.Notebook(scrollable=True, show_border=False)
        self.add(self.tabs)
        plus = button("Ny flik · Ctrl+T", self.duplicate, glyph="+")
        self.tabs.set_action_widget(plus, Gtk.PackType.END)
        plus.show_all()
        self.tabs.connect("switch-page", self.switched)
        self.connect("key-press-event", self.key)
        self.connect("focus-in-event", lambda *_: app.remember(self))
        mark(self, "compact", P["compact"])

    def switched(self, _, page, index):
        self.set_title(page.title + "  ·  Utforskaren")
        if isinstance(page, Settings):
            page.select(page.current)

    def current(self):
        return self.tabs.get_nth_page(self.tabs.get_current_page())

    def page(self, kind, path=HOME):
        if kind != "files":
            for page in self.tabs.get_children():
                if page.kind == kind:
                    self.tabs.set_current_page(self.tabs.page_num(page))
                    if kind == "apps":
                        page.search.grab_focus()
                    return page
        if kind == "files":
            page, title = Folder(self, path), "Hem"
        elif kind == "settings":
            page, title = Settings(self), "Inställningar"
        elif kind == "trash":
            page, title = TrashPage(self), "Papperskorg"
        else:
            page, title = programs(self), "Program"
        page.kind, page.title = kind, title
        tab = box(space=7)
        tab.set_size_request(145, -1)
        page.caption = add(tab, label(title, limit=17), True)
        page.caption.set_width_chars(10)
        add(tab, button("Stäng flik", lambda: self.close_page(page), glyph="×"))
        tab.show_all()
        page.show_all()
        self.tabs.append_page(page, tab)
        self.tabs.set_tab_reorderable(page, True)
        self.tabs.set_current_page(self.tabs.page_num(page))
        if isinstance(page, Folder):
            page.view().grab_focus()
        elif isinstance(page, TrashPage):
            page.tree.grab_focus()
        elif kind == "apps":
            page.search.grab_focus()
        return page

    def caption(self, page, title):
        page.title = title
        page.caption.set_text(title)
        page.caption.set_tooltip_text(title)
        if page == self.current():
            self.switched(None, page, 0)

    def duplicate(self):
        page = self.current()
        self.page("files", page.history.path if isinstance(page, Folder) else HOME)

    def close_page(self, page):
        if self.tabs.get_n_pages() == 1:
            self.close()
        else:
            page.destroy()

    def settings(self):
        self.page("settings")

    def files(self):
        for page in self.tabs.get_children():
            if isinstance(page, Folder):
                self.tabs.set_current_page(self.tabs.page_num(page))
                return
        self.page("files")

    def key(self, _, event):
        page = self.current()
        state = event.state & Gtk.accelerator_get_default_mod_mask()
        ctrl, alt, shift = Gdk.ModifierType.CONTROL_MASK, Gdk.ModifierType.MOD1_MASK, Gdk.ModifierType.SHIFT_MASK
        k = Gdk.keyval_to_lower(event.keyval)
        if state == (ctrl | shift) and k in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            self.tabs.set_current_page((self.tabs.get_current_page()-1) % self.tabs.get_n_pages())
        elif state == ctrl:
            if k == Gdk.KEY_t: self.duplicate()
            elif k == Gdk.KEY_n: self.app.window("files")
            elif k == Gdk.KEY_w: self.close_page(page)
            elif k == Gdk.KEY_comma: self.settings()
            elif k == Gdk.KEY_Tab: self.tabs.set_current_page((self.tabs.get_current_page()+1) % self.tabs.get_n_pages())
            elif page.kind == "apps" and k == Gdk.KEY_f:
                page.search.grab_focus()
                page.search.select_region(0, -1)
            elif not isinstance(page, Folder): return False
            elif k == Gdk.KEY_l:
                if not page.address.get_visible():
                    page.clear_search()
                page.address.grab_focus()
                page.address.select_region(0, -1)
            elif k == Gdk.KEY_f:
                page.find()
            elif k == Gdk.KEY_h: self.app.change(hidden=not P["hidden"])
            elif isinstance(self.get_focus(), Gtk.Entry): return False
            elif k == Gdk.KEY_a: page.select_all()
            elif k in (Gdk.KEY_c, Gdk.KEY_x): page.copy(page.selection(), move=k == Gdk.KEY_x)
            elif k == Gdk.KEY_v: page.paste()
            else: return False
        elif isinstance(page, TrashPage) and not state:
            return page.key(page, event)
        elif isinstance(page, Folder):
            if state == alt and k in (Gdk.KEY_Left, Gdk.KEY_Right):
                page.step(1 if k == Gdk.KEY_Right else -1)
            elif state == alt and k == Gdk.KEY_Up: page.load(page.history.path.parent)
            elif state == (ctrl | shift) and k == Gdk.KEY_n: page.mkdir()
            elif state: return False
            elif k == Gdk.KEY_Escape:
                if self.get_focus() == page.address:
                    page.reset_address()
                else:
                    page.clear_search()
            elif k == Gdk.KEY_F5: page.reload()
            elif isinstance(self.get_focus(), Gtk.Entry): return False
            elif k == Gdk.KEY_Delete and page.has_view_focus(): page.trash(page.selection())
            elif k == Gdk.KEY_F2 and page.has_view_focus(): page.rename(page.selected())
            else: return False
        else: return False
        return True
