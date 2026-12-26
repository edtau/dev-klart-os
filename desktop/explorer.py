"""Utforskaren: one window with independent tabs for folders, programs and settings."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import HOME, P, T, add, glass, box, button, label, mark
from gi.repository import Gtk, Gdk
from folder import Folder
from programspage import Programs
from settingspage import Settings
from trashpage import TrashPage
from keyspage import KeysPage


def typed(event):
    """The letter or digit a key types, for searching a folder by typing; None for other keys."""
    char = chr(Gdk.keyval_to_unicode(event.keyval) or 0)
    return char if char.isprintable() and not char.isspace() and char != "\0" else None


def fitting_size(width=900, height=720, area=None):
    """900 wide for Hem's five cards in one row beside the side panel, 720 high so every row of the
    side panel shows (Hem, the places, Program, Papperskorg, Inställningar, Kortkommandon, Lås and
    Stäng av), and never more than the screen, with a little of the background around it."""
    if area is None:
        display = Gdk.Display.get_default()
        monitor = display and (display.get_primary_monitor() or
                               (display.get_monitor(0) if display.get_n_monitors() else None))
        area = monitor.get_workarea() if monitor else None
    if area is not None and area.width > 0 and area.height > 0:
        width, height = min(width, area.width - 40), min(height, area.height - 40)
    return max(width, 480), max(height, 400)


def header_stack():
    """One of the header's three places: it shows the part of the tab in front, at that part's
    own width, with no animation."""
    return Gtk.Stack(hhomogeneous=False, vhomogeneous=False, transition_type=Gtk.StackTransitionType.NONE)


class Explorer(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=T("Utforskaren"))
        glass(self)
        self.app = app
        self.set_default_size(*fitting_size())
        # KLART LUFT 2.0: one combined header instead of a title bar and a toolbar. To the left
        # Bakåt and Framåt, in the middle the place and the program's name, to the right search,
        # Mer, then Minimera, Maximera and Stäng (gtk-decoration-layout). Each tab brings its own
        # parts (page.header); a tab without them shows its name. The header is the window's
        # handle: drag it to move the window and double-click it to fill the screen.
        self.header = Gtk.HeaderBar(show_close_button=True)
        mark(self.header, "combined")
        self.header_parts = [header_stack(), header_stack(), header_stack()]
        self.header.pack_start(self.header_parts[0])
        self.header.set_custom_title(self.header_parts[1])
        self.header.pack_end(self.header_parts[2])
        # The header sits at the top of the window's own content rather than as GTK's title bar,
        # which GTK hides in full screen (Super + F): there Ctrl + L and the search would type into
        # nothing. An empty title bar keeps the window's own border, shadow and resize edges.
        handle = Gtk.EventBox()
        handle.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                          | Gdk.EventMask.POINTER_MOTION_MASK)
        handle.connect("button-press-event", self.header_pressed)
        handle.connect("motion-notify-event", self.header_dragged)
        handle.connect("button-release-event", lambda *_: setattr(self, "press", None))
        handle.add(self.header)
        self.press = None
        column = box(True)
        add(column, handle)
        self.tabs = Gtk.Notebook(scrollable=True, show_border=False)
        add(column, self.tabs, True)
        self.add(column)
        column.show_all()
        empty = mark(box(), "no-titlebar")
        self.set_titlebar(empty)
        empty.show()
        mark(self, "combined-header")
        plus = button("Ny flik · Ctrl + T", self.duplicate, glyph="+")
        self.tabs.set_action_widget(plus, Gtk.PackType.END)
        plus.show_all()
        self.tabs.connect("switch-page", self.switched)
        # One tab needs no tab bar (KLART LUFT): it appears with the second, Ctrl+T or "Öppna i ny flik".
        for signal in ("page-added", "page-removed"):
            self.tabs.connect(signal, lambda *_: self.tabs.set_show_tabs(self.tabs.get_n_pages() > 1))
        self.connect("key-press-event", self.key)
        self.connect("focus-in-event", lambda *_: app.remember(self))
        mark(self, "compact", P["compact"])

    def header_pressed(self, _handle, event):
        """The header is the window's handle, as a title bar is: drag it to move the window,
        double-click it to fill the screen or go back, right-click it for the window menu."""
        if event.button == 1 and event.type == Gdk.EventType._2BUTTON_PRESS:
            self.press = None
            (self.unmaximize if self.is_maximized() else self.maximize)()
        elif event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            self.press = (event.x_root, event.y_root, event.time)
        elif event.button == 3:
            self.get_window().show_window_menu(event)
        return False

    def header_dragged(self, _handle, event):
        """A move starts once the pointer has gone a little way, so a double-click still arrives."""
        if self.press is None or not event.state & Gdk.ModifierType.BUTTON1_MASK:
            return False
        x, y, time = self.press
        threshold = Gtk.Settings.get_default().get_property("gtk-dnd-drag-threshold")
        if abs(event.x_root - x) > threshold or abs(event.y_root - y) > threshold:
            self.press = None
            self.begin_move_drag(1, int(x), int(y), time)
        return False

    def switched(self, _, page, index):
        self.set_title(page.title + "  ·  " + T("Utforskaren"))
        for stack in self.header_parts:
            if stack.get_child_by_name(page.header_name) is not None:
                stack.set_visible_child_name(page.header_name)
        if getattr(page, "header_title", None) is not None:
            page.header_title.set_text(page.title)
        if isinstance(page, Settings):
            page.select(page.current)

    def add_header(self, page):
        """The tab's parts of the combined header: its own (a folder's ← →, place, search and Mer)
        or simply its name and the program's, as for Inställningar · Utforskaren."""
        start, title, end = getattr(page, "header", None) or (None, None, None)
        if title is None:
            title = box(space=6)
            page.header_title = add(title, label(page.title, "title", limit=24, raw=True))
            add(title, label("·  " + T("Utforskaren"), "app-name", limit=16, raw=True))
        page.header_name = str(id(page))
        parts = (start or box(), title, end or box())
        for stack, part in zip(self.header_parts, parts):
            stack.add_named(part, page.header_name)
            part.show_all()
        page.connect("destroy", lambda *_: [part.destroy() for part in parts])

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
            page, title = Folder(self, path), T("Hem")
        elif kind == "settings":
            page, title = Settings(self), T("Inställningar")
        elif kind == "trash":
            page, title = TrashPage(self), T("Papperskorg")
        elif kind == "keys":
            page, title = KeysPage(self), T("Kortkommandon")
        else:
            page, title = Programs(self), T("Program")
        page.kind, page.title = kind, title
        tab = box(space=7)
        tab.set_size_request(145, -1)
        page.caption = add(tab, label(title, limit=17, raw=True), True)
        page.caption.set_width_chars(10)
        add(tab, button("Stäng flik", lambda: self.close_page(page), glyph="×"))
        tab.show_all()
        page.show_all()
        self.add_header(page)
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

    def home(self):
        """Back to Hem from any tab, as the side panels offer: the folder tab goes to Hem, or a new
        one opens there."""
        for page in self.tabs.get_children():
            if isinstance(page, Folder):
                self.tabs.set_current_page(self.tabs.page_num(page))
                if page.history.path != HOME:
                    page.load(HOME)
                return page
        return self.page("files")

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
            elif isinstance(page, Settings) and k == Gdk.KEY_f:
                page.find()
            elif not isinstance(page, Folder): return False
            elif k == Gdk.KEY_l:
                if not page.address.get_visible():
                    page.clear_search()
                page.edit_address()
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
            elif state == (ctrl | alt) and k == Gdk.KEY_t: page.terminal_here()
            elif not state and k == Gdk.KEY_space and page.has_view_focus():
                return page.quick_look()
            elif state in (0, shift) and page.has_view_focus() and typed(event):
                page.type_to_find(typed(event))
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
