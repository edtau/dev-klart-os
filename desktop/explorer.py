"""Utforskaren: one window with independent tabs for folders, programs and settings."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import HOME, P, T, CombinedHeader, Sheet, add, glass, box, button, label, mark
from gi.repository import Gtk, Gdk
import design
from folder import Folder
from programspage import Programs
from settingspage import Settings
from trashpage import TrashPage
from keyspage import KeysPage

# The pages that share one tab between them (Explorer.page): one tab for the system's places.
SHARED = ("settings", "apps", "trash", "keys")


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
        self.header_parts = [header_stack(), header_stack(), header_stack()]
        handle = CombinedHeader(self, start=[self.header_parts[0]], end=[self.header_parts[2]],
                                title=self.header_parts[1])
        self.header = handle.bar
        column = box(True)
        add(column, handle)
        self.tabs = Gtk.Notebook(scrollable=True, show_border=False)
        add(column, self.tabs, True)
        Sheet(self, column, design.WIDE).show_all()
        plus = button("Ny flik · Ctrl + T", self.duplicate, glyph="+")
        self.tabs.set_action_widget(plus, Gtk.PackType.END)
        self.connect("destroy", lambda *_: plus.destroy())  # GTK's Notebook does not, and it held the window.
        plus.show_all()
        self.tabs.connect("switch-page", self.switched)
        # One tab needs no tab bar (KLART LUFT): it appears with the second, Ctrl+T or "Öppna i ny flik".
        for signal in ("page-added", "page-removed"):
            self.tabs.connect(signal, lambda *_: self.tabbed())
        self.connect("key-press-event", self.key)
        self.connect("focus-in-event", lambda *_: app.remember(self))
        mark(self, "compact", P["compact"])

    def tabbed(self):
        """With two tabs or more the tab row names each place, so the header says the program's
        name no more (KLART LUFT: each thing once, fewer words in two rows that sit together)."""
        tabs = self.tabs.get_n_pages() > 1
        self.tabs.set_show_tabs(tabs)
        mark(self, "tabbed", tabs)
        found = []

        def collect(widget):
            if isinstance(widget, Gtk.Label) and widget.get_style_context().has_class("app-name"):
                found.append(widget)
            elif isinstance(widget, Gtk.Container):
                widget.forall(collect)
        for stack in self.header_parts:
            collect(stack)
        for name in found:
            name.set_no_show_all(True)
            name.set_visible(not tabs)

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
        # Each part in a holder that is always shown: a stack does not switch to a child that is
        # hidden, and a part may be (Program's category list waits for a narrow window), which
        # left the tab before's ← → standing in the header.
        holders = []
        for stack, part in zip(self.header_parts, (start, title, end)):
            holder = box()
            if part is not None:
                add(holder, part, stack is self.header_parts[1])
            stack.add_named(holder, page.header_name)
            holder.show_all()
            holders.append(holder)
        page.connect("destroy", lambda *_: [holder.destroy() for holder in holders])

    def current(self):
        return self.tabs.get_nth_page(self.tabs.get_current_page())

    def page(self, kind, path=HOME, new_tab=False):
        """A tab with the place. Folders get a tab each. Inställningar, Program, Papperskorg and
        Kortkommandon share one: the one already open, else the tab another of them stands in,
        so the tab row does not grow by itself; new_tab (Ctrl + click) gives one beside it."""
        replaced = None
        if kind != "files":
            for page in self.tabs.get_children():
                if page.kind == kind:
                    self.tabs.set_current_page(self.tabs.page_num(page))
                    if kind == "apps":
                        page.ready()
                    return page
            if not new_tab:
                replaced = next((p for p in self.tabs.get_children() if p.kind in SHARED), None)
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
        if replaced is not None:
            self.tabs.insert_page(page, tab, self.tabs.page_num(replaced))
            replaced.destroy()
        else:
            self.tabs.append_page(page, tab)
        self.tabs.set_tab_reorderable(page, True)
        self.tabs.set_current_page(self.tabs.page_num(page))
        if isinstance(page, Folder):
            page.view().grab_focus()
        elif isinstance(page, TrashPage):
            page.tree.grab_focus()
        elif kind == "apps":
            page.ready()
        return page

    def link(self, kind):
        """A place in a side panel or a link row: page(), and with Ctrl held a tab of its own."""
        event = Gtk.get_current_event()
        held = event is not None and bool(event.get_state()[1] & Gdk.ModifierType.CONTROL_MASK)
        return self.page(kind, new_tab=held)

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
        """Back to Hem from any tab, as the side panels offer."""
        return self.folder(HOME)

    def folder(self, path):
        """A folder from a tab that is not one, as the side panels offer: the folder tab goes
        there, or a new one opens there."""
        for page in self.tabs.get_children():
            if isinstance(page, Folder):
                self.tabs.set_current_page(self.tabs.page_num(page))
                if page.history.path != path:
                    page.load(path)
                return page
        return self.page("files", path)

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
                page.find()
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
        elif (getattr(page, "finder", None) is not None and state in (0, shift) and typed(event)
              and not isinstance(self.get_focus(), (Gtk.Entry, Gtk.TextView))):
            page.finder.type(typed(event))  # Program and Inställningar: type to search.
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
            elif ((state == shift and k == Gdk.KEY_F10) or (not state and k == Gdk.KEY_Menu)) and page.has_view_focus():
                page.menu(None, page.selection())  # The right-click menu, from the keyboard.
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
