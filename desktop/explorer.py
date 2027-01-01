"""Utforskaren: one window with independent tabs for folders, programs and settings."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import HOME, P, T, CombinedHeader, Sheet, add, glass, box, button, label, mark
from gi.repository import Gtk, Gdk, GLib
import design
from dragging import Target
from folder import CTRL, SHIFT, Folder
from programspage import Programs
from settingspage import Settings
from tabstrip import Place, TabStrip
from trashpage import TrashPage
from keyspage import KeysPage

# The pages that share one tab between them (Explorer.page): one tab for the system's places.
SHARED = ("settings", "apps", "trash", "keys", "models")
NEW_TAB = "Ny flik · Ctrl + T"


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
    """One end of the header: it shows the part of the tab in front, at that part's
    own width, with no animation."""
    return Gtk.Stack(hhomogeneous=False, vhomogeneous=False, transition_type=Gtk.StackTransitionType.NONE)


class Explorer(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=T("Utforskaren"))
        glass(self)
        self.app = app
        self.set_default_size(*fitting_size())
        # KLART LUFT 2.0: one combined header instead of a title bar, a toolbar and a row of tabs. To
        # the left Bakåt and Framåt, in the middle the place and the program's name, or the tabs when
        # there are two or more, to the right search, Mer, then Minimera, Maximera and Stäng
        # (gtk-decoration-layout). Each tab brings its own parts (page.header); a tab without them
        # shows its name. The header is the window's handle: drag it to move the window and
        # double-click it to fill the screen.
        self.tabs = Gtk.Notebook(show_border=False)
        self.plus = button(NEW_TAB, self.duplicate, glyph="+")
        self.strip = TabStrip(self.tabs, self.close_page, self.plus)
        self.header_parts = [header_stack(), self.strip, header_stack()]
        handle = CombinedHeader(self, start=[self.header_parts[0]], end=[self.header_parts[2]],
                                title=self.header_parts[1])
        self.header = handle.bar
        column = box(True)
        add(column, handle)
        add(column, self.tabs, True)
        Sheet(self, column, design.WIDE).show_all()
        self.tabs.connect("switch-page", self.switched)
        for signal in ("page-added", "page-removed"):
            self.tabs.connect(signal, lambda *_: self.keep_room())
        self.tabs.connect("size-allocate", lambda _t, area: self.keep_room(area.width))
        self.connect("key-press-event", self.key)
        self.connect("focus-in-event", lambda *_: app.remember(self))
        mark(self, "compact", P["compact"])

    def switched(self, _, page, index):
        self.set_title(page.title + "  ·  " + T("Utforskaren"))
        self.strip.show()  # A search in a narrow window may have taken its room (Folder.show_place).
        for stack in self.header_parts[::2]:
            if stack.get_child_by_name(page.header_name) is not None:
                stack.set_visible_child_name(page.header_name)
        if getattr(page, "header_title", None) is not None:
            page.header_title.set_text(page.title)
        if isinstance(page, Settings):
            page.shown()

    def keep_room(self, width=None):
        """With tabs ← → keep their room, so that no name moves by itself. Not in a narrow window: there the
        room goes to the place in front."""
        keep = self.tabs.get_n_pages() > 1 and (width or self.tabs.get_allocated_width()) >= design.NARROW
        if keep != self.header_parts[0].get_hhomogeneous():
            GLib.idle_add(self.header_parts[0].set_hhomogeneous, keep)

    def add_header(self, page):
        """The tab's parts of the combined header: its own (a folder's ← →, place, search and Mer)
        or simply its name and the program's, as for Inställningar · Utforskaren."""
        start, title, end = getattr(page, "header", None) or (None, None, None)
        if title is None:
            page.header_title = mark(label(page.title, "title", limit=24, raw=True), "page-name")
            title = Place(page.header_title, T("Utforskaren"))
        page.header_name = str(id(page))
        # Each part in a holder that is always shown: a stack does not switch to a child that is
        # hidden, and a part may be (Program's category list waits for a narrow window), which
        # left the tab before's ← → standing in the header.
        holders = []
        for stack, part in zip(self.header_parts[::2], (start, end)):
            holder = box()
            if part is not None:
                add(holder, part)
            stack.add_named(holder, page.header_name)
            holder.show_all()
            holders.append(holder)
        page.connect("destroy", lambda *_: [holder.destroy() for holder in holders])
        page.head = self.strip.tab(page, page.title, title)
        if isinstance(page, Folder):  # Files can be dropped on a tab, or held over it until it comes to the front.
            Target(page.head.name, lambda _x, _y: page.history.path, page.take, arrive=lambda: page.alive and self.strip.go(page))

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
        return self.put(kind, path, replaced)

    def put(self, kind, path=HOME, replaced=None):
        """A new tab with the place, last or where the tab it replaces stood."""
        if kind == "files":
            page, title = Folder(self, path), T("Hem")
        elif kind == "settings":
            page, title = Settings(self), T("Inställningar")
        elif kind == "trash":
            page, title = TrashPage(self), T("Papperskorg")
        elif kind == "keys":
            page, title = KeysPage(self), T("Kortkommandon")
        elif kind == "models":
            from modelspage import ModelsPage  # Only when it is wanted: it reads the AI's own files.
            page, title = ModelsPage(self), T("AI-modeller")
        else:
            page, title = Programs(self), T("Program")
        page.kind, page.title = kind, title
        page.show_all()
        self.add_header(page)
        if replaced is not None:
            self.tabs.insert_page(page, None, self.tabs.page_num(replaced))
            replaced.destroy()
        else:
            self.tabs.append_page(page, None)
        self.tabs.set_current_page(self.tabs.page_num(page))
        if isinstance(page, Folder):
            page.view().grab_focus()
        elif isinstance(page, TrashPage):
            page.tree.grab_focus()
        elif kind == "apps":
            page.ready()
        return page

    def recolour(self):
        """A new colour theme. The CSS and the glyphs follow by themselves (widgets.style). What is
        left are the pictures in the folders, and Inställningar, which marks the theme in use; a tab
        that is not in front is built again when it is (Settings.shown)."""
        for page in self.tabs.get_children():
            if isinstance(page, Folder):
                page.render()
        if isinstance(self.current(), Settings):
            self.current().again()

    def translate(self):
        """A new language: every tab is built again in it, where it stands and showing the same."""
        front = self.current()
        for old in sorted(self.tabs.get_children(), key=lambda page: page is front):  # The one in front last.
            if isinstance(old, Folder):
                self.put(old.kind, old.history.path, old).history = old.history  # Bakåt and Framåt too.
            elif isinstance(old, Settings):
                section, place = old.chosen, old.sw.get_vadjustment().get_value()
                new = self.put(old.kind, replaced=old)
                new.select(section)
                new.again(place)
            elif isinstance(old, Programs):
                category = old.category
                self.put(old.kind, replaced=old).pick(category)
            else:
                self.put(old.kind, replaced=old)
        self.plus.set_tooltip_text(T(NEW_TAB))
        self.plus.get_accessible().set_name(T(NEW_TAB))
        self.klart_header.translate()

    def link(self, kind):
        """A place in a side panel or a link row: page(), and with Ctrl held a tab of its own."""
        event = Gtk.get_current_event()
        held = event is not None and bool(event.get_state()[1] & Gdk.ModifierType.CONTROL_MASK)
        return self.page(kind, new_tab=held)

    def caption(self, page, title):
        page.title = title
        page.head.rename(title)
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

    def turn(self, step):
        self.tabs.set_current_page((self.tabs.get_current_page() + step) % self.tabs.get_n_pages())

    def key(self, _, event):
        """The window's own keys: its tabs, a new window and Inställningar. The page in front has the
        rest: a search that opens by typing, or its own key()."""
        page, k = self.current(), Gdk.keyval_to_lower(event.keyval)
        state = event.state & Gtk.accelerator_get_default_mod_mask()
        act = {
            (CTRL, Gdk.KEY_t): self.duplicate,
            (CTRL, Gdk.KEY_n): lambda: self.app.window("files"),
            (CTRL, Gdk.KEY_w): lambda: self.close_page(page),
            (CTRL, Gdk.KEY_comma): self.settings,
            (CTRL, Gdk.KEY_Tab): lambda: self.turn(1),
            (CTRL | SHIFT, Gdk.KEY_Tab): lambda: self.turn(-1),
            (CTRL | SHIFT, Gdk.KEY_ISO_Left_Tab): lambda: self.turn(-1),
            (CTRL, Gdk.KEY_f): getattr(page, "find", None),
        }.get((state, k))
        if act is not None:
            act()
        elif (getattr(page, "finder", None) is not None and state in (0, SHIFT) and typed(event)
              and not isinstance(self.get_focus(), (Gtk.Entry, Gtk.TextView))
              and not hasattr(self.get_focus(), "word")):  # A word of Klarspråk is typed over (plainpage.py).
            page.finder.type(typed(event))  # Program and Inställningar: type to search.
        elif isinstance(page, Folder):
            return page.key(state, k, typed(event))
        elif isinstance(page, TrashPage) and not state:
            return page.key(page, event)
        else:
            return False
        return True
