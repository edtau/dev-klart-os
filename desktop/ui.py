#!/usr/bin/python3
"""Native KLART workspace for Labwc. One user session, multiple independent windows."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys

os.environ["GTK_CSD"] = "0"
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, Gio, GLib, GdkPixbuf, Pango
from model import Preferences, History, child, read_folder, visible, focus_targets

HERE = Path(__file__).resolve().parent
HOME = Path.home()
POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="klart")
PREFS = Preferences(Path(GLib.get_user_config_dir()) / "klart/preferences.json")
P = PREFS.values
CSS = Gtk.CssProvider()
LIGHT = "#fcfdfd #172933 #c6d1d6 #475f6e #ecf1f3 #e1e9ed #cde6ef #00618a #79919c #0079a7"
DARK = "#182735 #edf5f9 #3a4d5c #abc0d0 #213442 #2b4051 #254e65 #8bd2ef #8298ab #6bc7ed"


def style():
    colors = zip("paper ink line muted panel tabs sel accent dim mark".split(),
                 (DARK if P["dark"] else LIGHT).split())
    data = "".join(f"@define-color {key} {value};\n" for key, value in colors)
    CSS.load_from_data((data + "@define-color nav #114867;\n" + (HERE / "klart.css").read_text()).encode())
    Gtk.Settings.get_default().set_property("gtk-enable-animations", P["motion"])


def mark(widget, cls, enabled=True):
    context = widget.get_style_context()
    (context.add_class if enabled else context.remove_class)(cls)
    return widget


def box(vertical=False, space=0, cls=None):
    item = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                   spacing=space)
    return mark(item, cls) if cls else item


def add(parent, widget, grow=False):
    parent.pack_start(widget, grow, grow, 0)
    return widget


def label(text, cls=None, limit=None):
    item = Gtk.Label(label=text, xalign=0)
    if limit:
        item.set_ellipsize(Pango.EllipsizeMode.END)
        item.set_max_width_chars(limit)
    return mark(item, cls) if cls else item


def image(icon):
    return Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.MENU)


def button(icon, title, action, text=False):
    b = Gtk.Button()
    if icon:
        row = box(space=9)
        add(row, image(icon))
        if text:
            add(row, label(title), True)
        b.add(row)
        mark(b, "flat")
    else:
        b.set_label(title)
    b.get_accessible().set_name(title)
    b.set_tooltip_text(title)
    b.connect("clicked", lambda *_: action())
    return b


def scroll(widget, horizontal=Gtk.PolicyType.NEVER):
    sw = Gtk.ScrolledWindow()
    sw.set_policy(horizontal, Gtk.PolicyType.AUTOMATIC)
    sw.add(widget)
    return sw


def run_async(work, done, failed):
    def finish(future):
        try:
            result = future.result()
        except Exception as error:
            failed(error)
        else:
            done(result)
        return False
    POOL.submit(work).add_done_callback(lambda future: GLib.idle_add(finish, future))


def message(owner, text, ask=False):
    dialog = Gtk.MessageDialog(transient_for=owner, modal=True, destroy_with_parent=True,
        message_type=Gtk.MessageType.QUESTION if ask else Gtk.MessageType.ERROR,
        buttons=Gtk.ButtonsType.OK_CANCEL if ask else Gtk.ButtonsType.CLOSE, text=text)
    ok = dialog.run() == Gtk.ResponseType.OK
    dialog.destroy()
    return ok


def launch(owner, *args):
    try:
        subprocess.Popen(args, start_new_session=True)
    except OSError as err:
        message(owner, str(err))


def wallpaper():
    path = Path(P["wallpaper"])
    return path if path.is_file() else HERE / "gryning.png"


def places():
    yield ("Hem", "user-home-symbolic", HOME)
    for name, icon, key in (("Dokument", "text-x-generic", "DOCUMENTS"),
                            ("Bilder", "folder-pictures-symbolic", "PICTURES"),
                            ("Hämtade filer", "folder-download-symbolic", "DOWNLOAD"),
                            ("Musik", "folder-music-symbolic", "MUSIC"),
                            ("Video", "folder-videos-symbolic", "VIDEOS")):
        path = GLib.get_user_special_dir(getattr(GLib.UserDirectory, "DIRECTORY_" + key))
        if path and Path(path) != HOME and Path(path).is_dir():
            yield (name, icon, Path(path))


class Folder(Gtk.Box):
    def __init__(self, win, path):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win, self.history = win, History(path)
        self.serial, self.monitor, self.timer, self.rows = 0, None, 0, []
        self.alive = True
        self.connect("destroy", self.dispose_page)
        bar = add(self, box(space=3, cls="bar"))
        self.back = add(bar, button("go-previous-symbolic", "Bakåt · Alt+←", lambda: self.step(-1)))
        self.forward = add(bar, button("go-next-symbolic", "Framåt · Alt+→", lambda: self.step(1)))
        add(bar, button("go-up-symbolic", "Upp · Alt+↑", lambda: self.load(self.history.path.parent)))
        self.address = add(bar, Gtk.Entry(width_chars=6), True)
        self.address.connect("activate", lambda e: self.load(self.history.path / Path(e.get_text()).expanduser()))
        add(bar, button("view-refresh-symbolic", "Uppdatera · F5", self.reload))
        self.search = add(bar, Gtk.SearchEntry(placeholder_text="Sök här", width_chars=9))
        self.search.connect("search-changed", lambda *_: self.render())
        self.search.connect("stop-search", lambda *_: self.clear_search())
        add(bar, button("folder-new-symbolic", "Ny mapp · Ctrl+Skift+N", self.mkdir))
        add(bar, button("open-menu-symbolic", "Fler åtgärder", self.menu))
        body = add(self, box(), True)
        side = box(True, cls="side")
        self.sidebar = add(body, scroll(side))
        self.sidebar.set_min_content_width(152)
        self.links = {}
        for title, icon, folder in places():
            self.links[folder] = add(side, button(icon, title, lambda p=folder: self.load(p), True))
        add(side, Gtk.Separator())
        add(side, button("view-app-grid-symbolic", "Program", lambda: win.page("apps"), True))
        add(side, button("user-trash-symbolic", "Papperskorg", lambda: launch(win, "thunar", "trash:///"), True))
        add(side, button("preferences-system-symbolic", "Inställningar", win.settings, True))
        self.store = Gtk.ListStore(str, str, str, str, str, str)
        tree = self.tree = Gtk.TreeView(model=self.store, enable_search=False)
        name = Gtk.TreeViewColumn("Namn")
        icon = Gtk.CellRendererPixbuf()
        name.pack_start(icon, False)
        name.add_attribute(icon, "icon-name", 0)
        renderer = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.MIDDLE)
        name.pack_start(renderer, True)
        name.add_attribute(renderer, "text", 1)
        name.set_expand(True)
        name.set_min_width(90)
        tree.append_column(name)
        self.sizecol = Gtk.TreeViewColumn("Storlek", Gtk.CellRendererText(xalign=1), text=2)
        tree.append_column(self.sizecol)
        self.datecol = Gtk.TreeViewColumn("Ändrad", Gtk.CellRendererText(), text=3)
        tree.append_column(self.datecol)
        self.order = (0, False)
        for col, field in zip(tree.get_columns(), (0, 2, 3)):
            col.set_clickable(True)
            col.connect("clicked", lambda _, n=field: self.sort(n))
        tree.connect("row-activated", lambda _, pos, col: self.open_path(self.store[pos][4]))
        tree.connect("button-press-event", self.mouse)
        add(body, scroll(tree), True)
        self.status = add(self, box(space=12, cls="status"))
        self.count = add(self.status, label("", limit=55), True)
        add(self.status, label("Ctrl+T  Ny flik", "small"))
        self.connect("size-allocate", self.resize_controls)
        self.load(path)

    def resize_controls(self, _, area):
        self.sidebar.set_visible(area.width >= 570)
        self.datecol.set_visible(area.width >= 430)
        self.sizecol.set_visible(area.width >= 360)
        self.search.set_visible(area.width >= 410 or self.search.has_focus())

    def dispose_page(self, *_):
        self.alive = False
        self.cancel_monitor()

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

    def reload(self):
        if self.alive:
            self.load(self.history.path)

    def load(self, path, step=0):
        self.serial += 1
        token = self.serial
        self.count.set_text("Läser …")
        hidden = P["hidden"]

        def fetch():
            folder = path.resolve(strict=True)
            return folder, read_folder(folder, hidden)

        def loaded(result):
            if not self.alive or token != self.serial:
                return
            folder, rows = result
            self.cancel_monitor()
            if folder != self.history.path:
                self.search.set_text("")
                self.tree.get_selection().unselect_all()
            self.history.go(folder, step)
            self.back.set_sensitive(self.history.index > 0)
            self.forward.set_sensitive(self.history.index + 1 < len(self.history.paths))
            self.address.set_text(str(folder))
            self.address.set_position(-1)
            self.address.set_tooltip_text(str(folder))
            self.win.caption(self, "Hem" if folder == HOME else folder.name or "/")
            for target, btn in self.links.items():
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
                self.count.set_text("Kunde inte läsa mappen")
                self.address.set_text(str(self.history.path))
                message(self.win, str(err))
        run_async(fetch, loaded, failed)

    def sort(self, field):
        self.order = (field, self.order[0] == field and not self.order[1])
        self.render()

    def render(self):
        if not self.alive:
            return
        selected = self.selected()
        self.store.clear()
        rows = visible(self.rows, self.search.get_text())
        field, reverse = self.order
        rows.sort(key=lambda r: r[field] if field else r[0].casefold(), reverse=reverse)
        rows.sort(key=lambda r: r[1] != "folder")
        for col, n in zip(self.tree.get_columns(), (0, 2, 3)):
            col.set_sort_indicator(n == field)
            col.set_sort_order(Gtk.SortType.DESCENDING if reverse else Gtk.SortType.ASCENDING)
        for name, kind, size, stamp in rows:
            text = os.fsencode(name).decode(errors="replace")
            if text != name:
                continue
            icon = {"folder":"folder", "link":"emblem-symbolic-link"}.get(kind, "text-x-generic")
            modified = datetime.fromtimestamp(stamp).strftime("%Y-%m-%d  %H:%M")
            idx = self.store.append([icon, text, GLib.format_size(size) if kind == "file" else "–",
                                     modified, name, kind])
            if selected and selected.name == name:
                self.tree.get_selection().select_iter(idx)
        n = len(self.store)
        self.count.set_text(f"{n} objekt" if n else ("Inga träffar" if self.rows else "Tom mapp"))

    def selected(self):
        model, idx = self.tree.get_selection().get_selected()
        return self.history.path / model[idx][4] if idx else None

    def clear_search(self):
        self.search.set_text("")
        self.tree.grab_focus()

    def open_path(self, name):
        path = self.history.path / name
        if path.is_dir():
            self.load(path)
        else:
            try:
                Gio.AppInfo.launch_default_for_uri(path.as_uri(), None)
            except GLib.Error as err:
                message(self.win, str(err))

    def mouse(self, _, event):
        if event.button != 3:
            return False
        hit = self.tree.get_path_at_pos(int(event.x), int(event.y))
        if hit:
            self.tree.set_cursor(hit[0])
        else:
            self.tree.get_selection().unselect_all()
        self.menu(event)
        return True

    def menu(self, event=None):
        target = self.selected()
        menu = Gtk.Menu()
        menu.attach_to_widget(self.tree, None)
        def item(title, action):
            entry = Gtk.MenuItem(label=title)
            entry.connect("activate", lambda *_: action())
            menu.append(entry)
        if target:
            item("Öppna", lambda: self.open_path(target.name))
            if target.is_dir():
                item("Öppna i ny flik", lambda: self.win.page("files", target))
            item("Byt namn   F2", lambda: self.rename(target))
            item("Kopiera   Ctrl+C", lambda: self.copy(target))
            item("Flytta till papperskorgen", lambda: self.trash(target))
        if self.win.app.copied:
            item("Klistra in   Ctrl+V", self.paste)
        item("Ny mapp", self.mkdir)
        item("Dölj dolda filer" if P["hidden"] else "Visa dolda filer", lambda: self.win.app.change(hidden=not P["hidden"]))
        item("Öppna terminal här", lambda: launch(self.win, "foot", "--working-directory=" + str(self.history.path)))
        item("Fler filåtgärder i Thunar", lambda: launch(self.win, "thunar", str(self.history.path)))
        item("Inställningar", self.win.settings)
        menu.show_all()
        if event:
            menu.popup_at_pointer(event)
        else:
            menu.popup_at_widget(self.tree, Gdk.Gravity.NORTH_EAST, Gdk.Gravity.NORTH_EAST, None)

    def prompt(self, title, initial):
        dialog = Gtk.Dialog(title=title, transient_for=self.win, modal=True, destroy_with_parent=True)
        dialog.add_buttons("Avbryt", Gtk.ResponseType.CANCEL, "Spara", Gtk.ResponseType.OK)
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

    def trash(self, target):
        if target and message(self.win, f"Flytta ”{target.name}” till papperskorgen?", True):
            self.operation(lambda: Gio.File.new_for_path(str(target)).trash(None))

    def copy(self, target):
        if target:
            if target.is_dir():
                message(self.win, "Använd Fler filåtgärder i Thunar för kopiering av hela mappar.")
                return
            self.win.app.copied = target
            self.count.set_text("Kopiera med Ctrl+V i målmappen")

    def paste(self):
        src, folder = self.win.app.copied, self.history.path
        if src:
            def work():
                dest = Gio.File.new_for_path(str(child(folder, src.name)))
                Gio.File.new_for_path(str(src)).copy(dest, Gio.FileCopyFlags.NOFOLLOW_SYMLINKS, None, None)
            self.operation(work)


class Settings(Gtk.Box):
    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win = win
        bar = add(self, box(space=8, cls="bar"))
        add(bar, button("go-previous-symbolic", "Till filer", win.files, True))
        add(bar, label("Inställningar", "accent"))
        body = add(self, box(), True)
        side = add(body, box(True, cls="side"))
        self.links = {}
        for title, icon in (("Skrivbord", "preferences-desktop-wallpaper-symbolic"),
                            ("Fönster", "view-restore-symbolic"), ("Filer", "folder-symbolic"),
                            ("Bildskärm", "video-display-symbolic"), ("Ljud", "audio-volume-high-symbolic"),
                            ("Nätverk", "network-wireless-symbolic"), ("System", "computer-symbolic")):
            self.links[title] = add(side, button(icon, title, lambda name=title: self.select(name), True))
        self.content = box(True, space=7)
        self.content.set_border_width(18)
        self.sw = add(body, scroll(self.content, Gtk.PolicyType.AUTOMATIC), True)
        self.select("Skrivbord")

    def row(self, title, widget):
        row = add(self.content, box(space=10, cls="setting"))
        text = add(row, label(title), True)
        text.set_line_wrap(True)
        text.set_max_width_chars(34)
        widget.set_valign(Gtk.Align.CENTER)
        add(row, widget)

    def toggle(self, text, key):
        widget = Gtk.Switch(active=P[key])
        widget.get_accessible().set_name(text)
        widget.connect("state-set", lambda s, value: not self.win.app.change(**{key:value}))
        self.row(text, widget)

    def select(self, title):
        self.current = title
        for key, btn in self.links.items():
            mark(btn, "current", key == title)
        for w in self.content.get_children():
            w.destroy()
        add(self.content, label(title, "title"))
        def section(name):
            add(self.content, label(name, "section"))
        def app(name, command, *args):
            self.row(name, button(None, "Öppna", lambda: launch(self.win, command, *args)))
        if title == "Skrivbord":
            preview = add(self.content, box(space=8, cls="preview"))
            if not P["flat"]:
                try:
                    pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(wallpaper()), 112, 64, True)
                    add(preview, Gtk.Image.new_from_pixbuf(pixbuf))
                except GLib.Error:
                    pass
            choose = add(preview, button(None, "Välj bild …", self.choose))
            choose.set_valign(Gtk.Align.CENTER)
            self.row("Ursprunglig bakgrund", button(None, "Återställ", lambda: self.background("")))
            self.toggle("Enfärgad bakgrund", "flat")
            section("Utseende")
            self.toggle("Mörkt läge i KLART", "dark")
            self.toggle("Animationer i KLART", "motion")
            section("Minimerade fönster")
            self.toggle("Visa titel bredvid ikonen", "titles")
            self.toggle("Placera till höger", "right")
        elif title == "Fönster":
            section("Ordna arbetsytan")
            self.row("Två mappar och en terminal", button(None, "Ordna", self.win.app.layout))
            for name, keys in (("Arbetslayout", "Super + 4"), ("Fokusera / återställ", "Super + Skift + F"),
                               ("Halv skärm", "Super + ← / →"), ("70 procent", "Super + 3"),
                               ("30 procent", "Super + Skift + 3"), ("Minimera", "Super + M"),
                               ("Byt fönster", "Alt + Tab"), ("Helskärm", "Super + F")):
                self.row(name, label(keys, "accent"))
        elif title == "Filer":
            self.toggle("Visa dolda filer", "hidden")
            self.toggle("Kompakta rader", "compact")
            self.row("Hemkatalog", label(str(HOME), "small", 22))
            app("Papperskorg", "thunar", "trash:///")
        elif title == "Bildskärm":
            display = self.get_display()
            for n in range(display.get_n_monitors()):
                mon = display.get_monitor(n)
                geo = mon.get_geometry()
                self.row(mon.get_model() or "Skärm", label(f"{geo.width} × {geo.height}"))
            app("Placering och upplösning", "wdisplays")
        elif title == "Ljud":
            app("Volym, in- och utgångar", "pavucontrol")
        elif title == "Nätverk":
            app("Wi-Fi och anslutningar", "foot", "nmtui")
            app("Sparade nätverk", "nm-connection-editor")
        else:
            self.row("KLART OS", label("0.2 · Alfa"))
            self.row("Grundsystem", label(GLib.get_os_info("PRETTY_NAME") or "Linux"))
            self.row("Ledigt i hemkatalogen", label(GLib.format_size(shutil.disk_usage(HOME).free)))
            app("Diagnostik på begäran", "foot", "top")
            app("Lås sessionen", "klart", "lock")
            app("Ström", "klart", "power")
        self.content.show_all()
        self.sw.get_vadjustment().set_value(0)

    def background(self, path):
        if self.win.app.change(wallpaper=path, flat=False):
            self.select("Skrivbord")

    def choose(self):
        picker = Gtk.FileChooserDialog(title="Välj bakgrund", transient_for=self.win,
                                       action=Gtk.FileChooserAction.OPEN, modal=True)
        picker.add_buttons("Avbryt", Gtk.ResponseType.CANCEL, "Välj", Gtk.ResponseType.OK)
        images = Gtk.FileFilter()
        images.set_name("Bilder")
        for mime in ("image/png", "image/jpeg"):
            images.add_mime_type(mime)
        picker.add_filter(images)
        filename = picker.get_filename() if picker.run() == Gtk.ResponseType.OK else None
        picker.destroy()
        if filename:
            try:
                GdkPixbuf.Pixbuf.new_from_file_at_scale(filename, 128, 72, True)
                self.background(filename)
            except GLib.Error as err:
                message(self.win, str(err))


def programs(win):
    page = box(True)
    bar = add(page, box(cls="bar"))
    search = add(bar, Gtk.SearchEntry(placeholder_text="Sök program"), True)
    items = Gtk.ListBox()
    add(page, scroll(items), True)
    apps = sorted((a for a in Gio.AppInfo.get_all() if a.should_show()),
                  key=lambda a: a.get_display_name().casefold())
    for app in apps:
        row = Gtk.ListBoxRow()
        row.app = app
        line = box(space=12)
        line.set_border_width(8)
        if app.get_icon():
            add(line, Gtk.Image.new_from_gicon(app.get_icon(), Gtk.IconSize.LARGE_TOOLBAR))
        add(line, label(app.get_display_name(), limit=42))
        row.add(line)
        items.add(row)
    items.set_filter_func(lambda row: search.get_text().casefold() in row.app.get_display_name().casefold())
    search.connect("search-changed", lambda *_: items.invalidate_filter())
    def start(_, row):
        try:
            row.app.launch([], None)
        except GLib.Error as err:
            message(win, str(err))
    items.connect("row-activated", start)
    return page


class Explorer(Gtk.ApplicationWindow):
    def __init__(self, app, role=""):
        super().__init__(application=app, title="Utforskaren" + role)
        self.app, self.role = app, role
        self.set_default_size(876, 573)
        self.set_icon_name("system-file-manager")
        self.tabs = Gtk.Notebook(scrollable=True, show_border=False)
        self.add(self.tabs)
        plus = button("list-add-symbolic", "Ny flik · Ctrl+T", self.duplicate)
        self.tabs.set_action_widget(plus, Gtk.PackType.END)
        plus.show_all()
        self.tabs.connect("switch-page", self.switched)
        self.connect("key-press-event", self.key)
        self.connect("focus-in-event", lambda *_: app.remember(self))
        mark(self, "compact", P["compact"])

    def switched(self, _, page, index):
        self.set_title(("Utforskaren" if self.role else page.title + "  ·  Utforskaren") + self.role)
        if isinstance(page, Settings):
            page.select(page.current)

    def current(self):
        return self.tabs.get_nth_page(self.tabs.get_current_page())

    def page(self, kind, path=HOME):
        if kind != "files":
            for page in self.tabs.get_children():
                if page.kind == kind:
                    self.tabs.set_current_page(self.tabs.page_num(page))
                    return page
        if kind == "files":
            page, title, icon = Folder(self, path), "Hem", "folder-symbolic"
        elif kind == "settings":
            page, title, icon = Settings(self), "Inställningar", "preferences-system-symbolic"
        else:
            page, title, icon = programs(self), "Program", "view-app-grid-symbolic"
        page.kind, page.title = kind, title
        tab = box(space=7)
        tab.set_size_request(145, -1)
        add(tab, image(icon))
        page.caption = add(tab, label(title, limit=17), True)
        page.caption.set_width_chars(10)
        add(tab, button("window-close-symbolic", "Stäng flik", lambda: self.close_page(page)))
        tab.show_all()
        page.show_all()
        self.tabs.append_page(page, tab)
        self.tabs.set_tab_reorderable(page, True)
        self.tabs.set_current_page(self.tabs.page_num(page))
        if isinstance(page, Folder):
            page.tree.grab_focus()
        return page

    def caption(self, page, title):
        page.title = title
        page.caption.set_text(title)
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
        if state == ctrl:
            if k == Gdk.KEY_t: self.duplicate()
            elif k == Gdk.KEY_n: self.app.window("files")
            elif k == Gdk.KEY_w: self.close_page(page)
            elif k == Gdk.KEY_comma: self.settings()
            elif k == Gdk.KEY_Tab: self.tabs.set_current_page((self.tabs.get_current_page()+1) % self.tabs.get_n_pages())
            elif not isinstance(page, Folder): return False
            elif k == Gdk.KEY_l:
                page.address.grab_focus()
                page.address.select_region(0, -1)
            elif k == Gdk.KEY_f:
                page.search.show()
                page.search.grab_focus()
            elif k == Gdk.KEY_h: self.app.change(hidden=not P["hidden"])
            elif isinstance(self.get_focus(), Gtk.Entry): return False
            elif k == Gdk.KEY_c: page.copy(page.selected())
            elif k == Gdk.KEY_v: page.paste()
            else: return False
        elif isinstance(page, Folder):
            if state == alt and k in (Gdk.KEY_Left, Gdk.KEY_Right):
                page.step(1 if k == Gdk.KEY_Right else -1)
            elif state == alt and k == Gdk.KEY_Up: page.load(page.history.path.parent)
            elif state == (ctrl | shift) and k == Gdk.KEY_n: page.mkdir()
            elif state: return False
            elif k == Gdk.KEY_Escape: page.clear_search()
            elif k == Gdk.KEY_F5: page.reload()
            elif isinstance(self.get_focus(), Gtk.Entry): return False
            elif k == Gdk.KEY_Delete: page.trash(page.selected())
            elif k == Gdk.KEY_F2: page.rename(page.selected())
            else: return False
        else: return False
        return True


class Desktop:
    """The shelf owns only its small layer surface. Labwc handles desktop clicks."""
    def __init__(self):
        gi.require_version("Libxfce4windowing", "0.0")
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import Libxfce4windowing as Xfw, GtkLayerShell as Layer
        self.layer = Layer
        self.screen = Xfw.Screen.get_default()
        self.hidden = []
        self.pending = False
        self.shelf = Gtk.Window()
        mark(self.shelf, "shelf")
        self.shelf.set_visual(self.shelf.get_screen().get_rgba_visual())
        Layer.init_for_window(self.shelf)
        Layer.set_namespace(self.shelf, "klart")
        Layer.set_layer(self.shelf, Layer.Layer.BOTTOM)
        Layer.set_anchor(self.shelf, Layer.Edge.TOP, True)
        Layer.set_margin(self.shelf, Layer.Edge.TOP, 18)
        for edge in (Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_margin(self.shelf, edge, 18)
        self.items = box(space=9)
        self.shelf.add(self.items)
        self.screen.connect("window-opened", self.track)
        self.screen.connect("window-closed", self.queue)
        for w in self.screen.get_windows():
            self.track(self.screen, w)
        self.redraw()

    def track(self, screen, window):
        window.connect("state-changed", self.queue)
        window.connect("name-changed", self.queue)
        self.queue()

    def queue(self, *_):
        if not self.pending:
            self.pending = True
            GLib.idle_add(self.redraw)

    def restore(self, w):
        if w in self.screen.get_windows():
            w.set_minimized(False)
            seats = self.screen.get_seats()
            if seats:
                w.activate(seats[0], Gtk.get_current_event_time())

    def redraw(self):
        self.pending = False
        L = self.layer
        L.set_anchor(self.shelf, L.Edge.LEFT, not P["right"])
        L.set_anchor(self.shelf, L.Edge.RIGHT, P["right"])
        for column in self.items.get_children():
            column.destroy()
        windows = [w for w in self.screen.get_windows() if w.is_minimized() and not w.is_skip_tasklist()]
        if not windows:
            self.shelf.hide()
            return False
        monitor = self.shelf.get_display().get_monitor(0)
        limit = max(1, (monitor.get_geometry().height - 48) // 58) if monitor else 8
        for index, w in enumerate(windows):
            if index % limit == 0:
                column = add(self.items, box(True, 9))
            title = w.get_name() or "Fönster"
            b = add(column, Gtk.Button())
            line = box(space=9)
            icon = (Gio.ThemedIcon.new("folder") if "Utforskaren" in title else w.get_gicon())
            add(line, Gtk.Image.new_from_gicon(icon, Gtk.IconSize.LARGE_TOOLBAR) if icon else image("window-restore-symbolic"))
            if P["titles"]:
                text = add(line, label(title, limit=28), True)
                text.set_width_chars(22)
                # A layer-shell tooltip can outlive its parent when restoring
                # with the pointer on the shelf. Keep the name in ATK only.
                b.get_accessible().set_name(title)
            else:
                b.get_accessible().set_name("Återställ fönster")
            b.add(line)
            b.connect("clicked", lambda _, window=w: self.restore(window))
        self.shelf.show_all()
        self.shelf.resize(1, 1)
        return False

    def toggle_focus(self):
        windows = self.screen.get_windows()
        if self.hidden:
            active = next((w for w in windows if w.is_active()), None)
            for w in self.hidden:
                if w in windows and w.is_minimized():
                    w.set_minimized(False)
            self.hidden = []
            seats = self.screen.get_seats()
            if active and seats:
                active.activate(seats[0], Gtk.get_current_event_time())
        elif any(w.is_active() for w in windows):
            self.hidden = focus_targets(windows)
            for w in self.hidden:
                w.set_minimized(True)


class Session(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="se.klart.Workspace", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.last = self.copied = self.desktop = self.bg = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        GLib.set_application_name("KLART")
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), CSS, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        style()

    def set_background(self):
        args = ["-c", "#29485b"] if P["flat"] else ["-i", str(wallpaper()), "-m", "fill"]
        previous = self.bg
        self.bg = subprocess.Popen(["swaybg", *args])
        if previous and previous.poll() is None:
            previous.terminate()
            previous.wait()

    def do_shutdown(self):
        if self.bg and self.bg.poll() is None:
            self.bg.terminate()
        Gtk.Application.do_shutdown(self)

    def change(self, **updates):
        try:
            PREFS.change(**updates)
        except OSError as err:
            message(self.last, str(err))
            return False
        style()
        if self.desktop:
            if "flat" in updates or "wallpaper" in updates:
                self.set_background()
            self.desktop.queue()
        for win in self.get_windows():
            mark(win, "compact", P["compact"])
            if "hidden" in updates:
                for page in win.tabs.get_children():
                    if isinstance(page, Folder):
                        page.reload()
        return True

    def remember(self, win):
        self.last = win
        return False

    def window(self, kind, role=""):
        win = Explorer(self, role)
        win.page(kind)
        win.show_all()
        win.present()
        self.remember(win)
        return win

    def layout(self):
        for role in (" · Vänster", " · Höger"):
            existing = next((w for w in self.get_windows() if w.role == role), None)
            if existing:
                existing.present()
            else:
                self.window("files", role)
        if not getattr(self, "terminal", None) or self.terminal.poll() is not None:
            self.terminal = subprocess.Popen(["foot", "--app-id=klart-layout"])

    def do_command_line(self, line):
        args = line.get_arguments()[1:]
        mode = args[0] if args else "files"
        if mode == "desktop":
            if not self.desktop:
                self.set_background()
                self.desktop = Desktop()
                self.hold()
        elif mode == "layout":
            self.layout()
        elif mode == "focus" and self.desktop:
            self.desktop.toggle_focus()
        elif mode == "files":
            self.window(mode)
        elif mode in ("settings", "apps"):
            if self.last in self.get_windows():
                self.last.page(mode)
                self.last.present()
            else:
                self.window(mode)
        else:
            return 2
        return 0


if __name__ == "__main__":
    sys.exit(Session().run(sys.argv))
