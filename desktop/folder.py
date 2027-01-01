"""One folder tab in Utforskaren: listing, search, navigation and file operations."""
from datetime import datetime
import os
from pathlib import Path

# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, HOME, P, add, box, button, label, launch, launch_context, loosely, mark, menu, message, place_titles, places, run_async, scroll, side_panel, side_places
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib, Pango
import archives
import design
import icons
import palette
import wallpapers
from model import MOVE, TRASH, History, address_target, child, crumb_parts, natural, read_folder, transfer
from dragging import Source, Target, called
import healthsettings
from ai import DOCUMENTS as AI_DOCUMENTS
from aiactions import BOOK, BOOKS
from tabstrip import Place


# The cards in Home are named by what they hold, in the interface language, like the side panel.
ROLE_TITLES = {"documents": "Dokument", "pictures": "Bilder", "music": "Musik", "videos": "Video",
               "projects": "Projekt", "games": "Spel"}


SORT = {"name": 0, "size": 2, "modified": 3}  # The choice (model.DEFAULTS) and its place in a row of read_folder.
CTRL, SHIFT, ALT = Gdk.ModifierType.CONTROL_MASK, Gdk.ModifierType.SHIFT_MASK, Gdk.ModifierType.MOD1_MASK


class Letters(dict):
    """How wide each letter is in the grid, measured the first time it is needed: a folder with
    thousands of files is named in a few milliseconds. On a sheet the text and the cells grow by the
    same step, so what fits is the same."""

    def __init__(self, widget):
        super().__init__()
        self.layout = widget.create_pango_layout("")
        font = Pango.FontDescription()
        font.set_family(palette.SANS)
        font.set_absolute_size(design.TYPE["body"] * Pango.SCALE)
        font.set_weight(Pango.Weight.SEMIBOLD)  # As a folder's name: a file's takes a little less.
        self.layout.set_font_description(font)

    def __missing__(self, letter):
        self.layout.set_text(letter, -1)
        self[letter] = self.layout.get_size()[0] / Pango.SCALE
        return self[letter]


class Tiles(Gtk.IconView):
    """Hem's system folder cards. An IconView asks for the height of all its items stacked in one
    column, its narrowest; a window takes that as its least height, so Utforskaren grew taller
    than a 1280 × 800 screen and Lås and Stäng av fell below it. At most one row is asked for
    here; the cards get their full height whenever the window has room, which it has."""

    def one_row(self):
        return Gtk.IconView.do_get_preferred_height_for_width(self, 100000)[1]

    def do_get_preferred_height_for_width(self, width):
        least, natural = Gtk.IconView.do_get_preferred_height_for_width(self, width)
        return min(least, self.one_row()), natural

    def do_get_preferred_height(self):
        least, natural = Gtk.IconView.do_get_preferred_height(self)
        return min(least, self.one_row()), natural


class Files(Gtk.IconView):
    """The grid of files. GTK asks an IconView how much room it wants by measuring every name, over
    and over, though the grid scrolls and takes the room there is: a folder with 5 000 files stood
    still for more than a second. One cell is all it asks for here."""

    def cell(self):
        return self.get_item_width() + 2 * (self.get_item_padding() + self.get_margin())

    def do_get_preferred_width(self):
        return self.cell(), self.cell()

    def do_get_preferred_height(self):
        return self.cell(), self.cell()

    def do_get_preferred_height_for_width(self, _width):
        return self.cell(), self.cell()


def name_cell():
    """The name centred under its picture, the same in Hem's folders and in every grid."""
    return Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.MIDDLE, alignment=Pango.Alignment.CENTER,
                                xalign=.5, wrap_mode=Pango.WrapMode.WORD_CHAR, wrap_width=design.CELL)


class Folder(Gtk.Box):
    def __init__(self, win, path):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win, self.history = win, History(path)
        self.serial, self.monitor, self.timer, self.rows = 0, None, 0, []
        self.alive, self.told, self.arrived = True, None, None
        self.connect("destroy", self.dispose_page)
        self.build_header()
        body = add(self, box(), True)
        self.build_side(body)
        # Display name, weight, description, date, original filename, search key, picture, and the
        # name below the picture in the grid.
        self.listing = Gtk.ListStore(str, int, str, str, str, str, GdkPixbuf.Pixbuf, str)
        self.store = self.listing.filter_new()
        self.needle = ""
        self.store.set_visible_func(loosely(self.matches, False))
        self.pictures = icons.Pictures(icons.render_svg)
        self.previews = {}  # (name, size, mtime) -> pixbuf of the photo itself.
        self.views = add(body, Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE), True)
        # The full-width date column must not set the minimum width of every tab.
        self.views.add_named(scroll(self.build_list(), Gtk.PolicyType.AUTOMATIC), "list")
        self.views.add_named(self.build_grid(), "grid")
        for view in (self.tree, self.grid):  # Files and folders can be dropped here, from any window.
            self.into(view, lambda pos: self.store[pos][4], view.get_parent().get_vadjustment())
        self.views.show_all()
        self.views.set_visible_child_name(P["view"])
        # KLART LUFT: no status bar. This line appears only when it has something to say:
        # a message, a search result or what is selected, never a bare item count.
        self.status = add(self, box(space=12, cls="status"))
        self.count = add(self.status, label("", limit=55), True)
        self.status.set_no_show_all(True)
        self.count.show()
        self.connect("size-allocate", self.resize_controls)
        self.load(path)

    def build_header(self):
        # KLART LUFT 2.0: no toolbar of its own. Utforskaren's combined header shows these three
        # parts while this tab is in front (Explorer.header): ← → to the left, the place and the
        # program's name in the middle, and search, Mer and the window controls to the right.
        start, end = box(space=2), box(space=2)
        self.header = (start, None, end)
        self.back = add(start, button("Bakåt · Alt + ←", lambda: self.step(-1), icon="back"))
        self.forward = add(start, button("Framåt · Alt + →", lambda: self.step(1), icon="forward"))
        # On the first folder there is nothing to go back to: no arrows and no empty space where
        # they would be. They come with the first step and then stay, so nothing jumps after that.
        for arrow in (self.back, self.forward):
            arrow.set_no_show_all(True)
        # The place: Hem › Dokument · Utforskaren, each part a way back. A click beside the parts or
        # Ctrl + L turns it into the address field for typing; Esc brings the place back.
        self.place = Gtk.Stack(hhomogeneous=False, transition_type=Gtk.StackTransitionType.NONE)
        crumbs = Gtk.EventBox()
        crumbs.connect("button-press-event", lambda _c, event: event.button == 1 and self.edit_address())
        # What there is no room for gives way in order: the program's name, then the first folders (Place).
        inner = box(cls="crumbs")
        self.crumbs = add(inner, Place(app=T("Utforskaren")), True)
        crumbs.add(inner)
        self.place.add_named(crumbs, "crumbs")
        self.address = Gtk.Entry(width_chars=4, max_width_chars=36)
        self.place.add_named(self.address, "entry")
        self.address.get_accessible().set_name(T("Sökväg"))
        self.address.connect("activate", self.submit_address)
        self.address.connect("focus-out-event", lambda *_: self.show_crumbs() or False)
        self.address.connect("changed", lambda e: mark(e, "editing", e.get_text() != str(self.history.path)))
        self.header = (start, self.place, end)
        # Datorns hälsa: a small round button that lights on Hem when KLART can make something better.
        self.health_dot = add(end, healthsettings.dot(self))
        # Search hides behind its symbol until it is used: a click, Ctrl + F or typing in the folder.
        self.search_button = add(end, button("Sök här · Ctrl + F", self.find, icon="search"))
        self.search = add(end, Gtk.SearchEntry(placeholder_text=T("Sök här"), width_chars=14))
        self.search.set_no_show_all(True)
        mark(self.search, "quiet-search")  # Light until it is used (klart.css).
        self.search.get_accessible().set_name(T("Sök i mappen"))
        self.search.connect("search-changed", lambda *_: self.refilter())
        self.search.connect("stop-search", lambda *_: self.clear_search())
        self.search.connect("activate", self.open_match)
        self.search.connect("key-press-event", self.search_key)
        self.search.connect("focus-out-event", lambda *_: self.search.get_text() or self.show_search(False) or False)
        self.more = add(end, button("Mer", self.menu, icon="more"))

    def build_side(self, body):
        side = box(True, cls="side")
        self.sidebar = add(body, side_panel(side, win=self.win))
        self.links = side_places(side, self.load)
        for folder, link in self.links.items():
            self.takes(link, folder)
        # USB disks and other partitions, as udisks2 reports them through GIO.
        self.drives, self.drive_links = add(side, box(True)), {}
        self.volumes = Gio.VolumeMonitor.get()
        self.volume_signals = [self.volumes.connect(name, lambda *_: self.fill_drives())
                               for name in ("volume-added", "volume-removed", "volume-changed",
                                            "mount-added", "mount-removed")]
        self.fill_drives()
        add(side, Gtk.Separator())
        add(side, button("Program", lambda: self.win.link("apps"), side=True))
        self.takes(add(side, button("Papperskorg", lambda: self.win.link("trash"), side=True)), TRASH)
        add(side, button("Inställningar", lambda: self.win.link("settings"), side=True))

    def build_list(self):
        tree = self.tree = Gtk.TreeView(model=self.store, enable_search=False)
        name = Gtk.TreeViewColumn(T("Namn"))
        renderer = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.MIDDLE)
        name.pack_start(renderer, True)
        name.add_attribute(renderer, "text", 0)
        name.add_attribute(renderer, "weight", 1)
        name.set_expand(True)
        name.set_min_width(90)
        tree.append_column(name)
        self.sizecol = Gtk.TreeViewColumn(T("Typ / storlek"), Gtk.CellRendererText(xalign=1), text=2)
        tree.append_column(self.sizecol)
        self.datecol = Gtk.TreeViewColumn(T("Ändrad"), Gtk.CellRendererText(), text=3)
        tree.append_column(self.datecol)
        for col, field in zip(tree.get_columns(), SORT):
            col.set_clickable(True)
            col.connect("clicked", lambda _, name=field: self.sort(name))
        tree.connect("row-activated", lambda _, pos, col: self.open_path(self.store[pos][4]))
        tree.connect("button-press-event", self.mouse)
        tree.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        tree.get_selection().connect("changed", lambda *_: self.update_count())
        Source(tree, loosely(self.selection, ()))
        return tree

    def build_grid(self):
        # The grid: KLART's quiet folder and file pictures with the name below.
        grid = self.grid = Files(model=self.store, pixbuf_column=6, item_width=design.CELL,
                                        item_padding=6, row_spacing=6, column_spacing=6, margin=12,
                                        margin_start=design.CONTENT - 12, margin_end=design.CONTENT - 12)
        grid.get_style_context().add_class("files")
        grid.set_selection_mode(Gtk.SelectionMode.MULTIPLE)
        for cell in grid.get_cells():
            if isinstance(cell, Gtk.CellRendererText):
                grid.clear_attributes(cell)
        words = self.words = name_cell()
        grid.pack_end(words, False)
        grid.add_attribute(words, "weight", 1)
        grid.add_attribute(words, "text", 7)
        self.photos, self.letters = False, None
        grid.connect("style-updated", lambda *_: self.fit_cells())  # Larger text on a sheet (widgets.Sheet).
        grid.connect("item-activated", lambda _, pos: self.open_path(self.store[pos][4]))
        grid.connect("button-press-event", self.mouse)
        grid.connect("selection-changed", lambda *_: self.update_count())
        Source(grid, loosely(self.selection, ()))
        # Home in the grid: the folders everyone has under Systemmappar, the user's own below, all
        # with the same thin folder and the name centred beneath it (KLART LUFT 2.0).
        self.tiles = Gtk.ListStore(str, str, GdkPixbuf.Pixbuf)  # Title, filename, folder picture.
        # The same cells as the grid below, from the same edge, so that both make one set of columns.
        # GTK's own text cell (text_column) is half as wide again, and the folders stood askew.
        system = self.system = Tiles(model=self.tiles, pixbuf_column=2, item_width=design.CELL,
                                     item_padding=6, row_spacing=6, column_spacing=6, margin=6,
                                     margin_start=design.CONTENT - 6, margin_end=design.CONTENT - 6)
        self.system_words = name_cell()
        system.pack_end(self.system_words, False)
        system.add_attribute(self.system_words, "text", 0)
        system.get_style_context().add_class("files")
        system.get_style_context().add_class("tiles")
        system.set_selection_mode(Gtk.SelectionMode.SINGLE)
        system.connect("item-activated", lambda _, pos: self.open_path(self.tiles[pos][1]))
        self.into(system, lambda pos: self.tiles[pos][1])
        self.system_names = set()
        page = box(True, cls="grid-page")
        self.system_title = add(page, label("Systemmappar", "group"))
        add(page, system)
        self.own_line = add(page, mark(Gtk.Separator(), "groupline"))
        self.own_title = add(page, label("Mappar", "group"))
        # The grid scrolls by itself, as a Scrollable directly in its window: an IconView inside a
        # viewport took the whole Utforskaren down on the first keyboard navigation in the VM.
        add(page, scroll(grid, Gtk.PolicyType.NEVER), True)
        return page

    def in_grid(self, name, photo, wide=False):
        """The name under a picture in the grid, on two lines when it needs them. wide: a folder of
        photos has wider cells."""
        if self.letters is None:
            self.letters = Letters(self.grid)
        room = (icons.PREVIEW_W + 8 if wide else design.CELL) - 2
        return icons.two_lines(icons.caption(name, photo), self.letters, room)

    def fit_cells(self):
        """Room for the names: a cell takes the same step as the text when the window is a sheet."""
        roomy = self.get_toplevel().get_style_context().has_class("roomy")
        cell = design.CELL_ROOMY if roomy else design.CELL
        if self.words.get_property("wrap_width") != cell:
            for words in (self.words, self.system_words):
                words.set_property("wrap_width", cell)
            self.system.set_item_width(cell)
        width = icons.PREVIEW_W + 8 if self.photos else cell
        if self.grid.get_item_width() != width:
            self.grid.set_item_width(width)

    # One way to ask the list or the grid, whichever is shown.
    def view(self):
        return self.grid if P["view"] == "grid" else self.tree

    def set_view(self):
        """Show the list or the grid as the settings say, keeping the selection."""
        selected = {path.name for path in self.selection()}
        self.views.set_visible_child_name(P["view"])
        self.unselect_all()
        self.refilter_store()  # Home's tiles take the place of their folders in the grid only.
        self.show_tiles()
        for i, row in enumerate(self.store):
            if row[4] in selected:
                self.select_path(Gtk.TreePath.new_from_indices([i]))
        self.update_count()

    def chosen_paths(self):
        if not self.alive:
            return []  # The grid still reports its selection while the tab is destroyed.
        if self.views.get_visible_child_name() == "grid":
            return sorted(self.grid.get_selected_items(), key=Gtk.TreePath.get_indices)  # As they stand: GTK gives the last first.
        selection = self.tree.get_selection()
        return selection.get_selected_rows()[1] if selection else []

    def select_path(self, path):
        if P["view"] == "grid":
            self.grid.select_path(path)
        else:
            self.tree.get_selection().select_path(path)


    def select_all(self):
        self.grid.select_all() if P["view"] == "grid" else self.tree.get_selection().select_all()

    def unselect_all(self):
        self.grid.unselect_all()
        self.tree.get_selection().unselect_all()

    def focus_first(self):
        first = Gtk.TreePath.new_first()
        if P["view"] == "grid":
            self.grid.grab_focus()
            self.grid.set_cursor(first, None, False)
            self.grid.select_path(first)
        else:
            self.tree.grab_focus()
            self.tree.set_cursor(first)

    def key(self, state, k, letter):
        """The folder's keys, from the window (Explorer.key). letter is what the key types, or None.
        True when it did something here; otherwise GTK has it: an arrow, or a letter in a field."""
        app, focus = self.win.app, self.win.get_focus()
        act = {
            (CTRL, Gdk.KEY_l): self.to_address,
            (CTRL, Gdk.KEY_h): lambda: app.change(hidden=not P["hidden"]),
            (CTRL | SHIFT, Gdk.KEY_n): self.mkdir,
            (CTRL | ALT, Gdk.KEY_t): self.terminal_here,
            (ALT, Gdk.KEY_Left): lambda: self.step(-1),
            (ALT, Gdk.KEY_Right): lambda: self.step(1),
            (ALT, Gdk.KEY_Up): lambda: self.load(self.history.path.parent),
            (0, Gdk.KEY_F5): self.reload,
            (0, Gdk.KEY_Escape): self.reset_address if focus == self.address else self.clear_search,
        }.get((state, k))
        if act is None and not isinstance(focus, Gtk.Entry):
            act = {
                (CTRL, Gdk.KEY_a): self.select_all,
                (CTRL, Gdk.KEY_c): lambda: self.copy(self.selection(), move=False),
                (CTRL, Gdk.KEY_x): lambda: self.copy(self.selection(), move=True),
                (CTRL, Gdk.KEY_v): self.paste,
                (CTRL, Gdk.KEY_z): self.undo,
            }.get((state, k))
        if act is None and self.has_view_focus():
            if state in (0, SHIFT) and letter:
                self.type_to_find(letter)
                return True
            if (state, k) == (0, Gdk.KEY_space):
                return self.quick_look()
            act = {
                (0, Gdk.KEY_Delete): lambda: self.trash(self.selection()),
                (0, Gdk.KEY_F2): lambda: self.rename(self.selected()),
                (0, Gdk.KEY_Menu): lambda: self.menu(None, self.selection()),  # The right-click menu,
                (SHIFT, Gdk.KEY_F10): lambda: self.menu(None, self.selection()),  # from the keyboard.
            }.get((state, k))
        if act is None:
            return False
        act()
        return True

    def to_address(self):
        if not self.address.get_visible():
            self.clear_search()
        self.edit_address()

    def has_view_focus(self):
        return self.view().has_focus()

    def resize_controls(self, _, area):
        previous = (self.sidebar.get_visible(), self.search.get_visible(), self.address.get_visible())
        self.sidebar.set_visible(area.width >= 570)
        self.datecol.set_visible(area.width >= 630 or 510 <= area.width < 570)
        self.show_search(self.search.has_focus() or bool(self.search.get_text()))
        self.show_place(area.width >= design.NARROW or not self.search.get_visible())
        self.show_arrows(area.width)
        if previous != (self.sidebar.get_visible(), self.search.get_visible(), self.address.get_visible()):
            GLib.idle_add(self.queue_resize)

    def dispose_page(self, *_):
        self.alive = False
        self.hush()
        self.cancel_monitor()
        for handler in self.volume_signals:
            self.volumes.disconnect(handler)
        self.volume_signals = []

    def fill_drives(self):
        if not self.alive:
            return
        for old in self.drives.get_children():
            old.destroy()
        self.drive_links = {}
        for volume in self.volumes.get_volumes():
            mount = volume.get_mount()
            root = mount.get_root().get_path() if mount else None
            if root == "/":
                continue
            name = volume.get_name() or "Disk"
            # One row: the disk's name gets the room, ⏏ only as wide as itself (klart.css drive-line).
            line = mark(add(self.drives, box(space=0)), "drive-line")
            link = add(line, mark(button(name, lambda v=volume: self.open_volume(v), side=True, raw=True), "drive"), True)
            if root:
                self.drive_links[Path(root)] = link
                self.takes(link, Path(root))
            if mount and (mount.can_eject() or mount.can_unmount()):
                add(line, mark(button(T("Mata ut {name}", name=name), lambda m=mount, n=name: self.eject(m, n), glyph="⏏",
                                      raw=True), "eject"))
        self.drives.show_all()
        for target, btn in self.drive_links.items():
            mark(btn, "current", self.history.path == target)

    def open_volume(self, volume):
        mount = volume.get_mount()
        if mount:
            self.load(Path(mount.get_root().get_path()))
            return

        def mounted(source, result):
            try:
                source.mount_finish(result)
            except GLib.Error as err:
                message(self.win if self.alive else None, err.message)
                return
            mount = source.get_mount()
            if mount and self.alive:
                self.load(Path(mount.get_root().get_path()))
        volume.mount(Gio.MountMountFlags.NONE, Gtk.MountOperation(parent=self.win), None, mounted)

    def eject(self, mount, name):
        root = Path(mount.get_root().get_path())
        if self.history.path == root or self.history.path.is_relative_to(root):
            self.load(HOME)  # A folder that is open keeps the disk busy.
        self.cancel_monitor()
        eject = mount.can_eject()

        def done(source, result):
            try:
                (source.eject_with_operation_finish if eject else source.unmount_with_operation_finish)(result)
            except GLib.Error as err:
                message(self.win if self.alive else None, err.message)
                return
            if self.alive:
                self.say(T("{name} kan tas ut", name=name))
        start = mount.eject_with_operation if eject else mount.unmount_with_operation
        start(Gio.MountUnmountFlags.NONE, Gtk.MountOperation(parent=self.win), None, done)

    def cancel_monitor(self):
        if self.monitor:
            self.monitor.cancel()
            self.monitor = None
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def changed(self, *_):
        if not self.timer:
            def refresh():
                self.timer = 0
                self.reload()
                return False
            self.timer = GLib.timeout_add(200, refresh)

    def step(self, step):
        h = self.history
        if 0 <= h.index + step < len(h.paths):
            self.load(h.paths[h.index + step], step)

    def show_search(self, shown):
        """The search field or its symbol, never both: the field only while a search is in use."""
        self.search.set_visible(shown)
        self.search_button.set_visible(not shown)

    def show_place(self, shown):
        """The path (crumbs or field) shows or hides as one; compact windows trade it for search."""
        self.place.set_visible(shown)
        self.address.set_visible(shown)
        if self.get_mapped():
            self.win.strip.set_visible(shown)  # The tabs too.

    def show_arrows(self, width):
        """Both from the first step on. In a narrow window Framåt only when there is somewhere to go: the
        place needs the room."""
        stepped = len(self.history.paths) > 1
        self.back.set_visible(stepped)
        self.forward.set_visible(stepped and (width >= design.NARROW or self.forward.get_sensitive()))

    def edit_address(self):
        self.show_place(True)
        self.place.set_visible_child_name("entry")
        self.address.grab_focus()
        self.address.select_region(0, -1)

    def show_crumbs(self):
        if self.address.get_text() in ("", str(self.history.path)):
            self.place.set_visible_child_name("crumbs")

    def fill_crumbs(self, folder):
        titles, parts = place_titles(), []
        for name, target in crumb_parts(folder, HOME):
            if target is None:  # Parts left out of a long path: the field shows them.
                part = button("…", self.edit_address, raw=True)
            else:
                part = mark(button(titles.get(target, name), lambda t=target: self.load(t), raw=True), "crumb")
                self.takes(part, target)
                part.get_child().set_ellipsize(Pango.EllipsizeMode.END)
            parts.append([label("›", "crumb-sep", raw=True), part] if parts else [part])
        mark(parts[-1][-1], "current")
        away = button("…", self.edit_address, raw=True)
        away.set_tooltip_text(str(folder))
        away.get_accessible().set_name(T("Hela sökvägen"))
        self.crumbs.path(parts, away, str(folder))

    def submit_address(self, entry):
        try:
            self.load(address_target(self.history.path, entry.get_text()))
        except ValueError as err:
            self.say(str(err))

    def reset_address(self):
        self.address.set_text(str(self.history.path))
        self.address.set_position(-1)
        self.show_crumbs()
        self.view().grab_focus()
        self.update_count()

    def reload(self):
        if self.alive and not self.navigating:
            self.load(self.history.path, refresh=True)

    def light_health(self):
        healthsettings.light(self, self.health_dot)

    def load(self, path, step=0, refresh=False):
        self.navigating = not refresh
        self.serial += 1
        token = self.serial
        self.count.set_text(T("Läser …"))
        hidden = P["hidden"]

        def fetch():
            folder = path.resolve(strict=True)
            return folder, read_folder(folder, hidden)

        def loaded(result):
            if not self.alive or token != self.serial:
                return
            self.navigating = False
            folder, rows = result
            self.cancel_monitor()
            if folder != self.history.path:
                self.search.set_text("")
                self.show_search(False)
                self.show_place(True)
                self.unselect_all()
            self.history.go(folder, step)
            self.back.set_sensitive(self.history.index > 0)
            self.forward.set_sensitive(self.history.index + 1 < len(self.history.paths))
            self.show_arrows(self.get_allocated_width())
            if not refresh:
                self.address.set_text(str(folder))
                self.address.set_position(-1)
                if self.address.has_focus() or self.search.has_focus():
                    self.view().grab_focus()
                self.place.set_visible_child_name("crumbs")
            self.fill_crumbs(folder)
            self.light_health()
            self.address.set_tooltip_text(str(folder))
            self.win.caption(self, place_titles().get(folder, folder.name or "/"))
            for target, btn in (*self.links.items(), *self.drive_links.items()):
                mark(btn, "current", folder == target)
            self.rows = rows
            self.render()
            try:
                self.monitor = Gio.File.new_for_path(str(folder)).monitor_directory(Gio.FileMonitorFlags.NONE, None)
                self.monitor.connect("changed", self.changed)
            except GLib.Error:
                pass

        def failed(err):
            if self.alive and token == self.serial:
                self.navigating = False
                self.say(T("Kunde inte läsa mappen"))
                if not refresh:
                    self.address.set_text(str(self.history.path))
                message(self.win, str(err))
        run_async(fetch, loaded, failed)

    def sort(self, field):
        """By name, size or modified, in every folder from now on. Sizes and dates start with the
        largest and the latest, which is what they are sorted for; the same choice again turns it round."""
        same = P["sort"] == field
        self.win.app.change(sort=field, sort_reverse=not P["sort_reverse"] if same else field != "name")

    def sort_rows(self):
        """Sortera, a menu beside the first one. The choice in use has a tick."""
        def row(title, chosen, action):
            return T(title) + ("  ✓" if chosen else ""), action
        fields = [row(title, P["sort"] == field, lambda f=field: P["sort"] != f and self.sort(f))
                  for field, title in zip(SORT, ("Namn", "Storlek", "Ändrad"))]
        return [*fields, None, row("Omvänd ordning", P["sort_reverse"],
                                   lambda: self.win.app.change(sort_reverse=not P["sort_reverse"]))]

    def render(self):
        if not self.alive:
            return
        # What was just unpacked is marked instead, as soon as the folder has been read with it there.
        arrived = self.arrived if any(row[0] == self.arrived for row in self.rows) else None
        selected = {arrived} if arrived else {p.name for p in self.selection()}
        dark = P["dark"]
        wanted, found = [], 0
        self.fill_tiles(dark)
        self.needle = self.search.get_text().strip().casefold()
        # GTK's IconView crashed (segfault) when its filtered rows were cleared under its cursor
        # (VM, "klart logg"). It is detached while the folder is rebuilt.
        self.grid.set_model(None)
        self.listing.clear()
        rows = list(self.rows)
        field, reverse = SORT[P["sort"]], P["sort_reverse"]
        rows.sort(key=lambda r: natural(r[0]))
        if field:
            rows.sort(key=lambda r: r[field], reverse=reverse)  # The same size or time: by name.
        elif reverse:
            rows.reverse()
        rows.sort(key=lambda r: r[1] != "folder")
        for col, n in zip(self.tree.get_columns(), SORT.values()):
            col.set_sort_indicator(n == field)
            col.set_sort_order(Gtk.SortType.DESCENDING if reverse else Gtk.SortType.ASCENDING)
        titles = place_titles() if self.history.path == HOME else {}
        columns = list(range(self.listing.get_n_columns()))
        for name, kind, size, stamp in rows:
            text = os.fsencode(name).decode(errors="replace")
            if text != name:
                continue
            if kind == "folder":
                text = titles.get(HOME / name, text)  # Hämtningar shows as Hämtade filer, like the side panel.
            detail = {"folder": T("Mapp"), "link": T("Länk")}.get(kind)
            weight = 500 if kind == "folder" else 400
            modified = datetime.fromtimestamp(stamp).strftime("%Y-%m-%d  %H:%M")
            key = (name, size, stamp)
            photo = self.previews.pop(key, None)
            if photo is not None:
                self.previews[key] = photo  # Last in line: the ones in use are kept (load_previews).
                found += 1
            elif kind == "file" and icons.is_photo(name, size):
                wanted.append(key)
            # As append, at a seventh of the time: that one looks up every column's type for every row.
            self.listing.insert_with_valuesv(-1, columns, [
                text, weight, detail or GLib.format_size(size), modified, name, name.casefold(),
                photo or self.pictures.get(name, kind, dark, design.SYMBOL), self.in_grid(text, photo is not None)])
        # A folder of photos gets wide cells so the pictures are large; others stay compact.
        self.photos = (found + len(wanted)) * 2 >= max(1, len(rows))
        self.fit_cells()
        if self.photos:  # Room for more on each line.
            for row in self.listing:
                row[7] = self.in_grid(row[0], row[6].get_width() == icons.PREVIEW_W, True)
        self.grid.set_model(self.store)
        if selected:
            for i, row in enumerate(self.store):
                if row[4] in selected:
                    self.select_path(Gtk.TreePath.new_from_indices([i]))
                    if arrived:
                        self.stand_at(Gtk.TreePath.new_from_indices([i]))
        if arrived:
            self.arrived = None
        self.show_tiles()
        self.update_count()
        self.load_previews(wanted[:max(0, icons.PREVIEWS_PER_FOLDER - found)])

    def refilter_store(self):
        """Refilter with the grid detached (see render), keeping what was selected."""
        chosen = {path.name for path in self.selection()}
        self.grid.set_model(None)
        self.store.refilter()
        self.grid.set_model(self.store)
        for i, row in enumerate(self.store):
            if row[4] in chosen:
                self.select_path(Gtk.TreePath.new_from_indices([i]))

    def load_previews(self, keys):
        """Photos show themselves, small, as the design system allows for real content."""
        if not keys:
            return
        folder, serial = self.history.path, self.serial

        def work():
            made = {}
            for key in keys:
                try:
                    made[key] = portrait(str(folder / key[0]))
                except (GLib.Error, TypeError):
                    continue
            return made

        def done(made):
            if not self.alive or serial != self.serial or folder != self.history.path:
                return
            self.previews.update(made)
            for key in list(self.previews)[:-icons.PREVIEWS_PER_FOLDER]:
                del self.previews[key]  # From folders left long ago: read again if they are opened again.
            by_name = {name: picture for (name, *_rest), picture in made.items()}
            for row in self.listing:
                if row[4] in by_name:
                    row[6], row[7] = by_name[row[4]], self.in_grid(row[0], True, self.photos)
        run_async(work, done, lambda _err: None)

    def matches(self, model, idx, *_):
        if self.needle:
            return self.needle in (model.get_value(idx, 5) or "")
        # Home in the grid shows the folders everyone has as tiles above, not twice.
        return not (self.system_names and P["view"] == "grid" and model.get_value(idx, 4) in self.system_names)

    def fill_tiles(self, dark):
        """The tiles above the user's own folders, only in Home and only without a search."""
        special = {role: None for role in icons.ROLES}
        if self.history.path == HOME:
            for role, key in (("documents", "DOCUMENTS"), ("pictures", "PICTURES"), ("music", "MUSIC"),
                              ("videos", "VIDEOS")):
                found = GLib.get_user_special_dir(getattr(GLib.UserDirectory, "DIRECTORY_" + key))
                special[role] = Path(found) if found and Path(found) != HOME else None
        # Detached while it changes: the tile row must not see rows vanish under its cursor.
        self.system.set_model(None)
        self.tiles.clear()
        chosen = []
        if self.history.path == HOME:
            for name, kind, _size, _stamp in self.rows:
                if kind != "folder":
                    continue
                role = icons.role_of(HOME / name, special, HOME)
                if role:
                    chosen.append((icons.ROLES.index(role), name, role))
        chosen.sort()
        for _order, name, role in chosen:
            title = T(ROLE_TITLES[role])
            self.tiles.append([title, name, self.pictures.get(name, "folder", dark, design.SYMBOL)])
        self.system.set_model(self.tiles)
        self.system_names = {name for _o, name, _r in chosen}
        self.show_tiles()

    def show_tiles(self):
        shown = bool(self.system_names) and not self.needle
        for widget in (self.system_title, self.system, self.own_title):
            widget.set_visible(shown)
        # The side panel is the same everywhere, Home included (mockup): Hem, the system folders,
        # Hämtade filer, disks, Program, Papperskorg and Inställningar never move or vanish.
        self.own_title.set_visible(shown and len(self.store) > 0)
        self.own_line.set_visible(shown and len(self.store) > 0)

    def refilter(self):
        if not self.alive:
            return
        needle = self.search.get_text().strip().casefold()
        mark(self.search, "filled", bool(needle))  # A search in use stays visible when focus moves.
        if needle != self.needle:
            self.needle = needle
            self.refilter_store()
            self.show_tiles()
            self.update_count()

    def say(self, text):
        self.count.set_text(text)
        self.status.show()

    def hush(self):
        if self.told:
            GLib.source_remove(self.told[1])
            self.told = None

    def tell(self, text, seconds=10):
        """Said for a while, also when the folder is read again just after: what was moved, and the way back."""
        def over():
            self.told = None
            if self.alive:
                self.update_count()
            return False
        self.hush()
        self.told = text, GLib.timeout_add_seconds(seconds, over)
        self.say(text)

    def update_count(self):
        if not self.alive:
            return
        n = len(self.store) + (len(self.tiles) if self.system.get_visible() else 0)
        if self.needle:
            text = T("{n} av {total} objekt", n=n, total=len(self.listing)) if n else T("Inga träffar")
        else:
            text = T("{n} objekt", n=n) if n else T("Tom mapp")
        selected = len(self.chosen_paths())
        if selected:
            text += "  ·  " + (T("{n} markerade", n=selected) if selected > 1 else T("1 markerat"))
        if self.told and not self.needle:
            text = self.told[0]
        self.count.set_text(text)
        self.status.set_visible(bool(selected or self.needle or self.told))

    def selection(self):
        return tuple(self.history.path / self.store[idx][4] for idx in self.chosen_paths())

    def selected(self):
        items = self.selection()
        return items[0] if len(items) == 1 else None

    def open_match(self, *_):
        # Enter can arrive before GtkSearchEntry's delayed search-changed.
        self.refilter()
        if self.needle and len(self.store):
            self.open_path(self.store[0][4])

    def search_key(self, entry, event):
        if event.keyval != Gdk.KEY_Down:
            return False
        self.refilter()
        if len(self.store):
            self.focus_first()
        return True

    # ------------------------------------------------------------------ Snabbvisning and typing
    def names(self):
        """The folder's names in the order the view shows them."""
        return [row[4] for row in self.store]

    def quick_look(self):
        """Space: the selected item, or the one under the cursor, in Snabbvisning."""
        target = self.selected()
        if target is None:
            cursor = self.grid.get_cursor() if P["view"] == "grid" else self.tree.get_cursor()
            path = cursor[1] if P["view"] == "grid" else cursor[0]
            if path is not None and path.get_indices()[0] < len(self.store):
                target = self.history.path / self.store[path][4]
        if target is None:
            return False
        from quicklook import QuickLook
        self.look = QuickLook(self, target)
        self.look.show_all()
        return True

    def look_step(self, current, delta):
        """← and → in Snabbvisning: the next item, selected in the view too."""
        import preview
        name = preview.step(self.names(), Path(current).name, delta)
        if name is None:
            return None
        index = self.names().index(name)
        path = Gtk.TreePath.new_from_indices([index])
        self.unselect_all()
        self.select_path(path)
        self.stand_at(path)
        return self.history.path / name

    def stand_at(self, path):
        """The keyboard's place, scrolled into view."""
        if P["view"] == "grid":
            self.grid.set_cursor(path, None, False)
            self.grid.scroll_to_path(path, False, 0, 0)
        else:
            self.tree.set_cursor(path)

    def type_to_find(self, char):
        """Typing in a folder searches it at once: "rap" shows Rapport.odt."""
        self.find()
        self.search.set_text(char)  # A new search; the next letters go straight to the field.
        self.search.set_position(-1)

    def terminal_here(self):
        self.win.app.terminal(str(self.history.path))

    def find(self):
        if self.get_allocated_width() < 440:
            self.show_place(False)
        self.show_search(True)
        self.search.grab_focus()
        self.search.select_region(0, -1)

    def clear_search(self):
        self.search.set_text("")
        self.refilter()
        self.view().grab_focus()
        self.show_search(False)
        self.show_place(True)

    def open_path(self, name):
        path = self.history.path / name
        if path.is_dir():
            self.load(path)
        else:
            import unpack
            target = Gio.File.new_for_path(str(path))
            try:
                app = target.query_default_handler(None)
            except GLib.Error:
                app = None
            # Zip and tar whatever opens them, and the kinds that nothing else here opens: 7z, rar and the like.
            if unpack.usable(path) and unpack.ours(app and app.get_id()) or app is None and archives.ending(path):
                self.unpack(path)
                return
            # No program opens this kind: a choice, not an error. So too for a file that only is a zip
            # inside, as an .epub, for which Gio gives the program for zip files.
            if app is None or app.get_id() == unpack.DESKTOP:
                self.open_with(path)
                return
            try:
                app.launch([target], launch_context(app))
            except GLib.Error as err:
                message(self.win, str(err))
                return
            import search
            search.remember(path, P["search_memory"])  # What Sök puts first, and Fortsätt.

    def unpack(self, path):
        """An archive becomes what is in it, beside it, and is marked. Off the GTK loop."""
        app = self.win.app
        if app.transferring:
            self.tell(T("En överföring pågår redan"))
            return
        app.transferring, app.undo = True, None
        shown = {"percent": None}

        def told(share):
            percent = min(99, int(share * 100))
            if percent != shown["percent"]:  # Heard for every file: the window is told a hundred times at most.
                shown["percent"] = percent
                GLib.idle_add(say, percent)

        def say(percent):
            if app.transferring and self.alive:
                self.tell(T("Packar upp {name} …  {n} %", name=path.name, n=percent), 600)
            return False

        def finish(made=None, error=None):
            app.transferring = False
            if made is not None:
                app.undo = False, [(made, made.parent)]  # As a copy: Ctrl + Z puts it in Papperskorgen.
                if self.alive:
                    self.tell(T("Packade upp {name}   ·   Ctrl + Z ångrar", name=made.name))
                    if self.history.path == made.parent:
                        self.arrived = made.name
            elif self.alive:
                self.hush()
                self.update_count()
            self.reload()
            owner = self.win if self.alive else None
            if isinstance(error, archives.Missing):
                if message(owner, T("{name} packas upp av Xarchiver, som finns i Program. Visa det?", name=path.name), True):
                    self.win.page("apps").look_for("Xarchiver")
            elif error is not None:
                message(owner, str(error))
        say(0)
        run_async(lambda: archives.unpack(path, told), finish, lambda error: finish(error=error))

    def open_with(self, target):
        """Another program than the one the file opens in by itself, once or from now on."""
        import openwith
        openwith.show(self.win, target)

    def mouse(self, widget, event):
        if event.button != 3:
            return False
        if widget is self.grid:
            hit = self.grid.get_path_at_pos(int(event.x), int(event.y))
            if hit is not None and not self.grid.path_is_selected(hit):
                self.grid.unselect_all()
                self.grid.set_cursor(hit, None, False)
                self.grid.select_path(hit)
            elif hit is None:
                self.unselect_all()
        else:
            hit = self.tree.get_path_at_pos(int(event.x), int(event.y))
            if hit:
                if not self.tree.get_selection().path_is_selected(hit[0]):
                    self.tree.set_cursor(hit[0])
            else:
                self.unselect_all()
        self.menu(event, self.selection() if hit else [])
        return True

    def menu(self, event=None, targets=None):
        """A right-click on files or folders: only what can be done with them. On empty space, from
        Mer or with the Menu key and nothing marked: what can be done in this folder."""
        return menu(self.view(), self.item_actions(targets) if targets else self.folder_actions(), event)

    def item_actions(self, targets):
        """(title, action) for marked files and folders."""
        target = targets[0] if len(targets) == 1 else None
        out = []
        if target:
            out.append(("Öppna", lambda: self.open_path(target.name)))
            if target.is_dir():
                out.append(("Öppna i ny flik", lambda: self.win.page("files", target)))
            else:
                import unpack
                if unpack.usable(target):  # Also when another program has been chosen for them.
                    out[0:1] = [("Packa upp", lambda: self.unpack(target))]
                elif archives.ending(target):
                    out.append(("Packa upp", lambda: self.unpack(target)))
                out += [("Öppna med …", lambda: self.open_with(target)),
                        ("Snabbvisning   Mellanslag", self.quick_look)]
            out.append(("Byt namn   F2", lambda: self.rename(target)))
            if wallpapers.usable(target):
                out.append(("Använd som bakgrund", lambda: self.win.app.use_wallpaper(target, self.win)))
            if target.is_file() and target.suffix.lower() in AI_DOCUMENTS:
                # The local AI reads it: a summary saved beside it, a question of your own, or all of it corrected.
                out.append(("AI", [("Sammanfatta", lambda: launch(self.win, "klart", "ai", "sammanfatta:" + str(target))),
                                   ("Fråga om filen", lambda: launch(self.win, "klart", "ai", str(target)))]))
                if target.suffix.lower() in BOOKS:
                    out[-1][1].append(("Rätta hela dokumentet", lambda: launch(self.win, "klart", "ai", BOOK + str(target))))
        out += [("Kopiera   Ctrl + C", lambda: self.copy(targets)),
                ("Klipp ut   Ctrl + X", lambda: self.copy(targets, move=True)),
                ("Flytta till papperskorgen   Delete", lambda: self.trash(targets))]
        return out

    def folder_actions(self):
        """(title, action) for the folder that is open."""
        out = []
        if self.win.app.copied:
            out.append(("Klistra in   Ctrl + V", self.paste))
        if self.win.app.undo:
            out.append(("Ångra   Ctrl + Z", self.undo))
        out += [("Ny mapp   Ctrl + Shift + N", self.mkdir),
                ("Markera allt   Ctrl + A", self.select_all)]
        if not self.search.get_visible():
            out.append(("Sök här   Ctrl + F", self.find))
        out += [("Öppna terminal här   Ctrl + Alt + T", self.terminal_here),
                ("Ny flik   Ctrl + T", self.win.duplicate),
                ("Läs om mappen   F5", self.reload)]
        if not self.sidebar.get_visible():
            out += [(title, lambda p=folder: self.load(p)) for title, folder in places()]
            out += [("Program", lambda: self.win.page("apps")), ("Papperskorg", lambda: self.win.page("trash"))]
        out += [("Visa som lista" if P["view"] == "grid" else "Visa som rutnät",
                 lambda: self.win.app.change(view="list" if P["view"] == "grid" else "grid")),
                ("Dölj dolda filer" if P["hidden"] else "Visa dolda filer",
                 lambda: self.win.app.change(hidden=not P["hidden"])),
                ("Sortera", self.sort_rows()),
                ("Inställningar", self.win.settings)]
        return out

    def prompt(self, title, initial):
        dialog = Gtk.Dialog(title=title, transient_for=self.win, modal=True, destroy_with_parent=True)
        dialog.add_buttons(T("Avbryt"), Gtk.ResponseType.CANCEL, T("Spara"), Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)
        field = Gtk.Entry(text=initial, width_chars=32, margin=16, activates_default=True)
        dialog.get_content_area().add(field)
        dialog.show_all()
        ok = dialog.run() == Gtk.ResponseType.OK
        name = field.get_text()
        dialog.destroy()
        return name if ok else None

    def operation(self, work):
        run_async(work, lambda _: self.reload(),
                  lambda err: message(self.win if self.alive else None, str(err)))

    def mkdir(self):
        path = self.history.path
        name = self.prompt("Ny mapp", "Ny mapp")
        if name is not None:
            self.operation(lambda: child(path, name).mkdir())

    def rename(self, target):
        if not target:
            return
        name = self.prompt("Byt namn", target.name)
        if name is not None and name != target.name:
            self.operation(lambda: Gio.File.new_for_path(str(target)).set_display_name(
                child(target.parent, name).name, None))

    def trash(self, targets):
        if not targets:
            return
        items = (targets,) if isinstance(targets, Path) else tuple(targets)
        title = f"”{items[0].name}”" if len(items) == 1 else T("{n} markerade objekt", n=len(items))
        def send():
            for n, target in enumerate(items):
                try:
                    Gio.File.new_for_path(str(target)).trash(None)
                except GLib.Error as err:
                    raise OSError(T("{done} av {n} flyttade.", done=n, n=len(items)) + f" {err}") from err
        if message(self.win, T("Flytta {title} till papperskorgen?", title=title), True):
            self.operation(send)

    def copy(self, targets, move=False):
        if targets:
            items = (targets,) if isinstance(targets, Path) else tuple(targets)
            self.win.app.copied = (items, move)
            text = "Flytta {n} objekt med Ctrl + V i målmappen" if move else "Kopiera {n} objekt med Ctrl + V i målmappen"
            self.say(T(text, n=len(items)))

    def paste(self):
        app = self.win.app
        clip, folder = app.copied, self.history.path
        if not clip or app.transferring:
            return
        items, move = clip

        def done():
            if move and app.copied is clip:
                app.copied = None
        self.carry(items, folder, move, done)

    # ------------------------------------------------------------------ Dra och släpp
    def takes(self, widget, place):
        """A place outside the view, in the side panel or the path, that files can be dropped on."""
        Target(widget, lambda _x, _y: place, loosely(self.take))

    def into(self, view, name_at, adjustment=None):
        """A view files can be dropped in: on a folder in it, and, in the folder's own view, beside them."""
        grid = isinstance(view, Gtk.IconView)

        def under(x, y):
            found = view.get_dest_item_at_pos(x, y) if grid else view.get_dest_row_at_pos(x, y)
            if not found or found[0] is None or not self.alive:
                return None
            path = self.history.path / name_at(found[0])
            return (found[0], path) if path.is_dir() else None

        def where(x, y):
            at["row"] = found = under(x, y)
            return found[1] if found else None if view is self.system else self.history.path

        def show(place):
            row = at["row"][0] if place is not None and at["row"] else None
            if grid:
                mark(view, "takes", row is not None)
                view.set_drag_dest_item(row, Gtk.IconViewDropPosition.DROP_INTO)
            else:
                view.set_drag_dest_row(row, Gtk.TreeViewDropPosition.INTO_OR_AFTER)
        at = {"row": None}
        Target(view, where, loosely(self.take), show, scrolls=adjustment)

    def take(self, paths, place, action):
        """What was dropped, here or on a place in this window."""
        if action == TRASH:
            self.trash(paths)
        else:
            self.carry(paths, place, action == MOVE)

    def carry(self, items, folder, move, done=None):
        """Copy or move, off the GTK loop, and say how to take it back."""
        app = self.win.app
        if app.transferring:
            self.tell(T("En överföring pågår redan"))
            return
        app.transferring, app.undo = True, None
        self.say(T("Överför {n} objekt …", n=len(items)))

        def finish(made=(), error=None):
            app.transferring = False
            if done is not None:
                done()
            if made:
                app.undo = move, [(new, old.parent) for new, old in zip(made, items)]
                what = items[0].name if len(items) == 1 else T("{n} objekt", n=len(items))
                text = "Flyttade {what} till {place}   ·   Ctrl + Z ångrar" if move else "Kopierade {what} till {place}   ·   Ctrl + Z ångrar"
                if self.alive:
                    self.tell(T(text, what=what, place=called(folder)))
            self.reload()
            if error is not None:
                message(self.win if self.alive else None, str(error))
        run_async(lambda: transfer(items, folder, move), finish, lambda error: finish(error=error))

    def undo(self):
        """Ctrl + Z: what was moved goes back where it was, and a copy goes to Papperskorgen."""
        app = self.win.app
        if not app.undo or app.transferring:
            return
        made, app.undo, app.transferring = app.undo, None, True

        def work():
            if callable(made):  # Asked for in Sök (askview.py).
                made()
                return
            move, each = made
            for new, home in each:
                if move:
                    transfer((new,), home, True)
                else:
                    Gio.File.new_for_path(str(new)).trash(None)

        def finish(error=None):
            app.transferring = False
            if self.alive:
                self.tell(T("Ångrat"))
            self.reload()
            if error is not None:
                message(self.win if self.alive else None, str(error))
        run_async(work, lambda _: finish(), finish)


def portrait(path):
    """A photo as the mockup shows it: filling an even portrait card, cropped from the middle."""
    _format, width, height = GdkPixbuf.Pixbuf.get_file_info(path)
    w, h, x, y = icons.cover(width, height)
    scaled = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, w, h, False)
    # Not new_subpixbuf().copy(): that keeps the whole width of the photo, twice the memory.
    card = GdkPixbuf.Pixbuf.new(scaled.get_colorspace(), scaled.get_has_alpha(), 8, icons.PREVIEW_W, icons.PREVIEW_H)
    scaled.copy_area(x, y, icons.PREVIEW_W, icons.PREVIEW_H, card, 0, 0)
    return card
