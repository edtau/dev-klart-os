"""Papperskorg: a tab in Utforskaren. Restore, delete for good or empty, with nothing hidden."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, HOME, add, box, button, confirm, label, mark, message, places, run_async, scroll, side_panel
from gi.repository import Gtk, Gio, GLib, Pango
import trash


def mounts():
    """Tops of mounted disks other than the home disk, for their own .Trash folders."""
    tops = []
    for mount in Gio.VolumeMonitor.get().get_mounts():
        root = mount.get_root().get_path()
        if root and root != "/":
            tops.append(root)
    return tops


class TrashPage(Gtk.Box):
    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win, self.items, self.alive, self.monitor, self.timer = win, [], True, None, 0
        self.connect("destroy", self.dispose_page)
        self.connect("map", lambda *_: GLib.idle_add(self.focus))
        # In Utforskaren's combined header (KLART LUFT 2.0), no toolbar of its own: Hem to the left,
        # to the right Återställ as a thin symbol while something is marked (Enter, as the foot
        # says). What cannot be undone stands apart, after a clear gap: Radera för alltid as the
        # crossed-out trash can (Delete) and Töm papperskorgen as one quiet word, both in the
        # warning colour under the pointer and both asking first in words.
        start, end = box(), box(space=2)
        self.header = (start, None, end)
        # Hem in the header only when the window is too narrow for the side panel, as in Inställningar.
        self.home_button = add(start, button("Hem", win.home, icon="home"))
        self.home_button.set_no_show_all(True)
        self.restore_button = add(end, button("Återställ · Enter", self.restore, icon="restore"))
        forever = add(end, mark(box(space=2), "erase-group"))
        self.delete_button = add(forever, mark(button("Radera för alltid · Delete", self.delete, icon="erase"), "erase"))
        self.empty_button = add(forever, mark(button("Töm papperskorgen", self.empty), "erase-word"))
        for action in (self.restore_button, self.delete_button, self.empty_button):
            action.set_no_show_all(True)
        self.listing = Gtk.ListStore(str, str, str, int)
        tree = self.tree = Gtk.TreeView(model=self.listing, enable_search=True, search_column=0)
        for n, (title, expand) in enumerate((("Namn", True), ("Låg i", True), ("Borttagen", False))):
            cell = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.MIDDLE if expand else Pango.EllipsizeMode.NONE)
            col = Gtk.TreeViewColumn(T(title), cell, text=n)
            col.set_expand(expand)
            col.set_resizable(True)
            tree.append_column(col)
        tree.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        tree.get_selection().connect("changed", lambda *_: self.update())
        tree.connect("row-activated", lambda *_: self.restore())
        # The same side panel as in a folder, with Papperskorg marked: the trash is one of the places.
        body = add(self, box(), True)
        side = box(True, cls="side")
        self.sidebar = add(body, side_panel(side, win=win))
        download = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
        for title, folder in places():
            icon = "home" if folder == HOME else "download" if download and str(folder) == download else "folder"
            add(side, button(title, lambda p=folder: win.folder(p), side=True, icon=icon))
        add(side, Gtk.Separator())
        add(side, button("Program", lambda: win.link("apps"), side=True, icon="programs"))
        add(side, mark(button("Papperskorg", self.focus, side=True, icon="trash"), "current"))
        add(side, button("Inställningar", lambda: win.link("settings"), side=True, icon="settings"))
        content = add(body, box(True), True)
        self.connect("size-allocate", self.layout_controls)

        self.empty_label = label("Papperskorgen är tom", "small")
        stack = self.stack = Gtk.Stack()
        stack.add_named(scroll(tree, Gtk.PolicyType.AUTOMATIC), "list")
        holder = box(True)
        self.empty_label.set_vexpand(True)
        self.empty_label.set_xalign(.5)  # In the middle of the empty page, not in a corner.
        self.empty_label.set_hexpand(True)
        add(holder, self.empty_label, True)
        stack.add_named(holder, "empty")
        add(content, stack, True)
        status = self.status = add(content, box(space=12, cls="status"))
        status.set_no_show_all(True)  # Only with something to say: an empty trash has no foot.
        self.count = add(status, label("", limit=60), True)
        # The keys only while something is marked for them: an empty trash has nothing to restore.
        self.keys = add(status, label("Enter  Återställ   ·   Delete  Radera för alltid", "small"))
        self.count.show()
        home = trash.home_trash()
        try:
            (home / "info").mkdir(parents=True, exist_ok=True)
            (home / "files").mkdir(exist_ok=True)
            self.monitor = Gio.File.new_for_path(str(home / "info")).monitor_directory(Gio.FileMonitorFlags.NONE, None)
            self.monitor.connect("changed", self.changed)
        except (OSError, GLib.Error):
            pass
        self.load()

    def layout_controls(self, _, area):
        narrow = area.width < 540
        if self.sidebar.get_visible() == narrow or self.home_button.get_visible() != narrow:
            self.sidebar.set_visible(not narrow)
            self.home_button.set_visible(narrow)
            GLib.idle_add(self.queue_resize)

    def dispose_page(self, *_):
        self.alive = False
        if self.monitor:
            self.monitor.cancel()
        if self.timer:
            GLib.source_remove(self.timer)

    def changed(self, *_):
        if not self.timer:
            def refresh():
                self.timer = 0
                self.load()
                return False
            self.timer = GLib.timeout_add(250, refresh)

    def load(self):
        tops = mounts()
        run_async(lambda: trash.read(trash.places(trash.home_trash(), tops)), self.loaded,
                  lambda err: self.say(T("Kunde inte läsa papperskorgen: {err}", err=err)))

    def loaded(self, items):
        if not self.alive:
            return
        self.items = items
        self.listing.clear()
        for n, item in enumerate(items):
            self.listing.append([*trash.describe(item, HOME), n])
        self.stack.set_visible_child_name("list" if items else "empty")
        if items and not self.tree.get_selection().count_selected_rows():
            # The newest item is ready for Enter, and the keys work without a click first.
            self.tree.set_cursor(Gtk.TreePath.new_first())
        self.focus()
        self.update()

    def focus(self):
        if self.alive and self.items and self.get_mapped():
            self.tree.grab_focus()
        return False

    def update(self):
        chosen = self.tree.get_selection().count_selected_rows()
        total = len(self.items)
        for action, usable in ((self.restore_button, chosen > 0), (self.delete_button, chosen > 0),
                               (self.empty_button, total > 0)):
            action.set_sensitive(usable)
            action.set_visible(usable)
        self.keys.set_visible(chosen > 0)
        text = T("{n} objekt", n=total) if total else ""
        if chosen:
            text += "  ·  " + (T("{n} markerade", n=chosen) if chosen > 1 else T("1 markerat"))
        self.say(text)

    def say(self, text):
        self.count.set_text(text)
        self.status.set_visible(bool(text))

    def chosen(self):
        model, rows = self.tree.get_selection().get_selected_rows()
        return [self.items[model[row][3]] for row in rows]

    def work(self, job, items):
        def run():
            done, errors = 0, []
            for item in items:
                try:
                    job(item)
                    done += 1
                except (OSError, ValueError) as err:
                    errors.append(str(err))
            return done, errors

        def finished(result):
            done, errors = result
            self.load()
            if errors and self.alive:
                message(self.win, T("{done} av {total} klara.", done=done, total=len(items)) + "\n\n" + "\n".join(errors[:5]))
        run_async(run, finished, lambda err: message(self.win, str(err)))

    def restore(self):
        items = self.chosen()
        if items:
            self.work(trash.restore, items)

    def delete(self):
        items = self.chosen()
        if not items:
            return
        title = f"”{items[0].origin.name}”" if len(items) == 1 else T("{n} objekt", n=len(items))
        if confirm(self.win, T("Radera {title} för alltid?", title=title), T("Det går inte att ångra."),
                   "Radera för alltid"):
            self.work(lambda item: trash.purge([item]), items)

    def empty(self):
        if self.items and confirm(self.win, T("Töm papperskorgen?"),
                                  T("{n} objekt raderas för alltid. Det går inte att ångra.", n=len(self.items)),
                                  "Töm papperskorgen"):
            self.work(lambda item: trash.purge([item]), list(self.items))

    def key(self, _, event):
        """Enter restores and Delete deletes, wherever the focus is in the tab."""
        from gi.repository import Gdk
        if isinstance(self.win.get_focus(), Gtk.Button):
            return False  # Enter on a button presses that button.
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.restore()
        elif event.keyval == Gdk.KEY_Delete:
            self.delete()
        else:
            return False
        return True
