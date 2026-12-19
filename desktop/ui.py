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
import findex
import wallpapers
from model import FOLDERS, Preferences, History, child, read_folder, focus_targets, shelf_title, app_environment, memory_snapshot, address_target, transfer

HERE = Path(__file__).resolve().parent
HOME = Path.home()
POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="klart")
PREFS = Preferences(Path(GLib.get_user_config_dir()) / "klart/preferences.json")
P = PREFS.values
CSS = Gtk.CssProvider()
LIGHT = "#ffffff #202a30 #dce1e3 #52616b #f6f8f8 #edf0f1 #dfeaed #274e5b #627179 #376472"
DARK = "#1c2226 #ecf0f1 #384349 #b3c0c6 #222b30 #182025 #344a52 #b9dbe4 #a6b3b8 #97c5d1"


def style():
    colors = zip("paper ink line muted panel tabs sel accent dim mark".split(),
                 (DARK if P["dark"] else LIGHT).split())
    data = "".join(f"@define-color {key} {value};\n" for key, value in colors)
    CSS.load_from_data((data + "@define-color nav #304e58;\n" + (HERE / "klart.css").read_text()).encode())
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


def button(title, action, *, glyph=None, side=False):
    b = Gtk.Button()
    if side:
        b.add(label(title))
    else:
        b.set_label(glyph or title)
    b.get_accessible().set_name(title)
    if glyph:
        mark(b, "flat")
        mark(b, "glyph")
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
        subprocess.Popen(args, start_new_session=True, env={**os.environ, **app_environment(args[0], P)})
    except OSError as err:
        message(owner, str(err))


def launch_context(app):
    overrides = app_environment(app.get_executable(), P)
    if not overrides:
        return None
    ctx = Gdk.Display.get_default().get_app_launch_context()
    for key, value in overrides.items():
        ctx.setenv(key, value)
    return ctx


def wallpaper():
    path = Path(P["wallpaper"])
    return path if path.is_file() else HERE / "gryning.png"


def places():
    yield "Hem", HOME
    for name, key in (("Dokument", "DOCUMENTS"), ("Bilder", "PICTURES"),
                      ("Hämtade filer", "DOWNLOAD"), ("Musik", "MUSIC"), ("Video", "VIDEOS")):
        path = GLib.get_user_special_dir(getattr(GLib.UserDirectory, "DIRECTORY_" + key))
        if path and Path(path) != HOME and Path(path).is_dir():
            yield name, Path(path)


class Folder(Gtk.Box):
    def __init__(self, win, path):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win, self.history = win, History(path)
        self.serial, self.monitor, self.timer, self.rows = 0, None, 0, []
        self.alive = True
        self.connect("destroy", self.dispose_page)
        bar = add(self, box(space=3, cls="bar"))
        self.back = add(bar, button("Bakåt · Alt+←", lambda: self.step(-1), glyph="←"))
        self.forward = add(bar, button("Framåt · Alt+→", lambda: self.step(1), glyph="→"))
        add(bar, button("Upp · Alt+↑", lambda: self.load(self.history.path.parent), glyph="↑"))
        self.address = add(bar, Gtk.Entry(width_chars=6), True)
        self.address.get_accessible().set_name("Sökväg")
        self.address.connect("activate", self.submit_address)
        self.address.connect("changed", lambda e: mark(e, "editing", e.get_text() != str(self.history.path)))
        self.search = add(bar, Gtk.SearchEntry(placeholder_text="Sök här", width_chars=11))
        self.search.get_accessible().set_name("Sök i mappen")
        self.search.connect("search-changed", lambda *_: self.refilter())
        self.search.connect("stop-search", lambda *_: self.clear_search())
        self.search.connect("activate", self.open_match)
        self.search.connect("key-press-event", self.search_key)
        self.more = add(bar, button("Mer", self.menu))
        body = add(self, box(), True)
        side = box(True, cls="side")
        self.sidebar = add(body, scroll(side))
        self.sidebar.set_min_content_width(152)
        self.links = {}
        for title, folder in places():
            self.links[folder] = add(side, button(title, lambda p=folder: self.load(p), side=True))
        add(side, Gtk.Separator())
        add(side, button("Program", lambda: win.page("apps"), side=True))
        add(side, button("Papperskorg", lambda: launch(win, "thunar", "trash:///"), side=True))
        add(side, button("Inställningar", win.settings, side=True))
        # Display name, weight, description, date, original filename.
        self.listing = Gtk.ListStore(str, int, str, str, str, str)
        self.store = self.listing.filter_new()
        self.needle = ""
        self.store.set_visible_func(self.matches)
        tree = self.tree = Gtk.TreeView(model=self.store, enable_search=False)
        name = Gtk.TreeViewColumn("Namn")
        renderer = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.MIDDLE)
        name.pack_start(renderer, True)
        name.add_attribute(renderer, "text", 0)
        name.add_attribute(renderer, "weight", 1)
        name.set_expand(True)
        name.set_min_width(90)
        tree.append_column(name)
        self.sizecol = Gtk.TreeViewColumn("Typ / storlek", Gtk.CellRendererText(xalign=1), text=2)
        tree.append_column(self.sizecol)
        self.datecol = Gtk.TreeViewColumn("Ändrad", Gtk.CellRendererText(), text=3)
        tree.append_column(self.datecol)
        self.order = (0, False)
        for col, field in zip(tree.get_columns(), (0, 2, 3)):
            col.set_clickable(True)
            col.connect("clicked", lambda _, n=field: self.sort(n))
        tree.connect("row-activated", lambda _, pos, col: self.open_path(self.store[pos][4]))
        tree.connect("button-press-event", self.mouse)
        # The full-width date column must not set the minimum width of every tab.
        add(body, scroll(tree, Gtk.PolicyType.AUTOMATIC), True)
        self.status = add(self, box(space=12, cls="status"))
        self.count = add(self.status, label("", limit=55), True)
        add(self.status, label("Ctrl+T  Ny flik", "small"))
        tree.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        tree.get_selection().connect("changed", lambda *_: self.update_count())
        self.connect("size-allocate", self.resize_controls)
        self.load(path)

    def resize_controls(self, _, area):
        previous = (self.sidebar.get_visible(), self.search.get_visible(), self.address.get_visible())
        self.sidebar.set_visible(area.width >= 570)
        self.datecol.set_visible(area.width >= 630 or 510 <= area.width < 570)
        self.search.set_visible(area.width >= 440 or self.search.has_focus() or bool(self.search.get_text()))
        self.address.set_visible(area.width >= 440 or not self.search.get_visible())
        if previous != (self.sidebar.get_visible(), self.search.get_visible(), self.address.get_visible()):
            GLib.idle_add(self.queue_resize)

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

    def submit_address(self, entry):
        try:
            self.load(address_target(self.history.path, entry.get_text()))
        except ValueError as err:
            self.count.set_text(str(err))

    def reset_address(self):
        self.address.set_text(str(self.history.path))
        self.address.set_position(-1)
        self.tree.grab_focus()
        self.update_count()

    def reload(self):
        if self.alive and not self.navigating:
            self.load(self.history.path, refresh=True)

    def load(self, path, step=0, refresh=False):
        self.navigating = not refresh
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
            self.navigating = False
            folder, rows = result
            self.cancel_monitor()
            if folder != self.history.path:
                self.search.set_text("")
                if self.get_allocated_width() < 440:
                    self.search.hide()
                    self.address.show()
                self.tree.get_selection().unselect_all()
            self.history.go(folder, step)
            self.back.set_sensitive(self.history.index > 0)
            self.forward.set_sensitive(self.history.index + 1 < len(self.history.paths))
            if not refresh:
                self.address.set_text(str(folder))
                self.address.set_position(-1)
                if self.address.has_focus() or self.search.has_focus():
                    self.tree.grab_focus()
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
                self.navigating = False
                self.count.set_text("Kunde inte läsa mappen")
                if not refresh:
                    self.address.set_text(str(self.history.path))
                message(self.win, str(err))
        run_async(fetch, loaded, failed)

    def sort(self, field):
        self.order = (field, self.order[0] == field and not self.order[1])
        self.render()

    def render(self):
        if not self.alive:
            return
        selected = {p.name for p in self.selection()}
        self.needle = self.search.get_text().strip().casefold()
        self.listing.clear()
        rows = list(self.rows)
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
            detail = {"folder": "Mapp", "link": "Länk"}.get(kind)
            weight = 600 if kind == "folder" else 400
            modified = datetime.fromtimestamp(stamp).strftime("%Y-%m-%d  %H:%M")
            idx = self.listing.append([text, weight, detail or GLib.format_size(size),
                                       modified, name, name.casefold()])
            if name in selected:
                valid, filtered = self.store.convert_child_iter_to_iter(idx)
                if valid:
                    self.tree.get_selection().select_iter(filtered)
        self.update_count()

    def matches(self, model, idx, *_):
        return not self.needle or self.needle in (model.get_value(idx, 5) or "")

    def refilter(self):
        if not self.alive:
            return
        needle = self.search.get_text().strip().casefold()
        if needle != self.needle:
            self.needle = needle
            self.store.refilter()
            self.update_count()

    def update_count(self):
        n = len(self.store)
        if self.needle:
            text = f"{n} av {len(self.listing)} objekt" if n else "Inga träffar"
        else:
            text = f"{n} objekt" if n else "Tom mapp"
        selected = self.tree.get_selection().count_selected_rows()
        if selected:
            text += f"  ·  {selected} markerade" if selected > 1 else "  ·  1 markerat"
        self.count.set_text(text)

    def selection(self):
        model, rows = self.tree.get_selection().get_selected_rows()
        return tuple(self.history.path / model[idx][4] for idx in rows)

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
            self.tree.grab_focus()
            self.tree.set_cursor(Gtk.TreePath.new_first())
        return True

    def find(self):
        if self.get_allocated_width() < 440:
            self.address.hide()
        self.search.show()
        self.search.grab_focus()
        self.search.select_region(0, -1)

    def clear_search(self):
        self.search.set_text("")
        self.refilter()
        self.tree.grab_focus()
        if self.get_allocated_width() < 440:
            self.search.hide()
            self.address.show()

    def open_path(self, name):
        path = self.history.path / name
        if path.is_dir():
            self.load(path)
        else:
            try:
                target = Gio.File.new_for_path(str(path))
                app = target.query_default_handler(None)
                app.launch([target], launch_context(app))
            except GLib.Error as err:
                message(self.win, str(err))

    def mouse(self, _, event):
        if event.button != 3:
            return False
        hit = self.tree.get_path_at_pos(int(event.x), int(event.y))
        if hit:
            if not self.tree.get_selection().path_is_selected(hit[0]):
                self.tree.set_cursor(hit[0])
        else:
            self.tree.get_selection().unselect_all()
        self.menu(event)
        return True

    def menu(self, event=None):
        targets = self.selection()
        target = targets[0] if len(targets) == 1 else None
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
            if wallpapers.usable(target):
                item("Använd som bakgrund", lambda: self.win.app.use_wallpaper(target, self.win))
        if targets:
            item("Kopiera   Ctrl+C", lambda: self.copy(targets))
            item("Klipp ut   Ctrl+X", lambda: self.copy(targets, move=True))
            item("Flytta till papperskorgen", lambda: self.trash(targets))
        item("Markera alla   Ctrl+A", self.tree.get_selection().select_all)
        if self.win.app.copied:
            item("Klistra in   Ctrl+V", self.paste)
        item("Ny mapp   Ctrl+Skift+N", self.mkdir)
        item("Uppdatera   F5", self.reload)
        if not self.search.get_visible():
            item("Sök här   Ctrl+F", self.find)
        if not self.sidebar.get_visible():
            for title, folder in places():
                item(title, lambda p=folder: self.load(p))
            item("Program", lambda: self.win.page("apps"))
            item("Papperskorg", lambda: launch(self.win, "thunar", "trash:///"))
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

    def trash(self, targets):
        if not targets:
            return
        items = (targets,) if isinstance(targets, Path) else tuple(targets)
        title = f"”{items[0].name}”" if len(items) == 1 else f"{len(items)} markerade objekt"
        def send():
            for n, target in enumerate(items):
                try:
                    Gio.File.new_for_path(str(target)).trash(None)
                except GLib.Error as err:
                    raise OSError(f"{n} av {len(items)} flyttade. {err}") from err
        if message(self.win, f"Flytta {title} till papperskorgen?", True):
            self.operation(send)

    def copy(self, targets, move=False):
        if targets:
            items = (targets,) if isinstance(targets, Path) else tuple(targets)
            self.win.app.copied = (items, move)
            action = "Flytta" if move else "Kopiera"
            self.count.set_text(f"{action} {len(items)} objekt med Ctrl+V i målmappen")

    def paste(self):
        app = self.win.app
        clip, folder = app.copied, self.history.path
        if not clip or app.transferring:
            return
        items, move = clip
        app.transferring = True
        self.count.set_text(f"Överför {len(items)} objekt …")
        def finish(error=None):
            app.transferring = False
            if move and app.copied is clip:
                app.copied = None
            self.reload()
            if error is not None:
                message(self.win if self.alive else None, str(error))
        run_async(lambda: transfer(items, folder, move), lambda _: finish(), finish)


class Settings(Gtk.Box):
    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win = win
        self.quick = add(self, box(space=6, cls="bar"))
        add(self.quick, button("Till filer", win.files))
        self.sections = add(self.quick, Gtk.ComboBoxText(), True)
        self.sections.get_accessible().set_name("Inställningskategori")
        body = add(self, box(), True)
        side = box(True, cls="side")
        sidebar = self.sidebar = add(body, scroll(side))
        sidebar.set_min_content_width(152)
        add(side, button("Till filer", win.files, side=True))
        add(side, Gtk.Separator())
        self.links = {}
        for title in ("Skrivbord", "Fönster", "Filer", "Program", "Bildskärm", "Ljud", "Nätverk", "System"):
            self.sections.append(title, title)
            self.links[title] = add(side, button(title, lambda name=title: self.select(name), side=True))
        self.sections.connect("changed", self.pick)
        self.connect("size-allocate", self.layout_controls)
        self.content = box(True, space=7)
        self.content.set_border_width(18)
        self.sw = add(body, scroll(self.content, Gtk.PolicyType.AUTOMATIC), True)
        self.select("Skrivbord")

    def layout_controls(self, _, area):
        narrow = area.width < 540
        if self.sidebar.get_visible() == narrow or self.quick.get_visible() != narrow:
            self.sidebar.set_visible(not narrow)
            self.quick.set_visible(narrow)
            GLib.idle_add(self.queue_resize)

    def pick(self, combo):
        name = combo.get_active_id()
        if name and name != self.current:
            self.select(name)

    def row(self, title, widget):
        row = add(self.content, box(space=10, cls="setting"))
        text = add(row, label(title), True)
        text.set_line_wrap(True)
        text.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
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
        self.sections.set_active_id(title)
        for key, btn in self.links.items():
            mark(btn, "current", key == title)
        for w in self.content.get_children():
            w.destroy()
        add(self.content, label(title, "title"))
        def section(name):
            add(self.content, label(name, "section"))
        def app(name, command, *args):
            action = button("Öppna", lambda: launch(self.win, command, *args))
            action.get_accessible().set_name("Öppna " + name)
            self.row(name, action)
        if title == "Skrivbord":
            preview = add(self.content, box(space=8, cls="preview"))
            if not P["flat"]:
                try:
                    pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(wallpaper()), 112, 64, True)
                    add(preview, Gtk.Image.new_from_pixbuf(pixbuf))
                except GLib.Error:
                    pass
            choose = add(preview, button("Välj bild …", self.choose))
            choose.set_valign(Gtk.Align.CENTER)
            gallery = add(self.content, Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                                                     max_children_per_line=4, column_spacing=8, row_spacing=8))
            current = None if P["flat"] else wallpaper().resolve()
            for title, path in wallpapers.builtin(HERE):
                pick = Gtk.Button()
                pick.get_accessible().set_name("Bakgrund " + title)
                pick.set_tooltip_text(title)
                inner = box(True, 4)
                try:
                    inner.add(Gtk.Image.new_from_pixbuf(
                        GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 96, 54, True)))
                except GLib.Error:
                    pass
                inner.add(label(title + ("  ✓" if path.resolve() == current else ""), "small"))
                pick.add(inner)
                if path.resolve() == current:
                    mark(pick, "current")
                pick.connect("clicked", lambda _b, p=path: self.background(str(p)))
                gallery.add(pick)
            self.row("Ursprunglig bakgrund", button("Återställ", lambda: self.background("")))
            self.toggle("Enfärgad bakgrund", "flat")
            section("Utseende")
            self.toggle("Mörkt läge i KLART", "dark")
            self.toggle("Animationer i KLART", "motion")
            section("Minimerade fönster")
            self.toggle("Visa fönstertitlar", "titles")
            self.toggle("Placera till höger", "right")
        elif title == "Fönster":
            section("Ordna arbetsytan")
            self.row("Två mappar och en terminal", button("Ordna", self.win.app.layout))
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
            section("Sök med Super + Mellanslag")
            self.toggle("Sök efter filnamn", "index_files")
            folders = P["index_folders"]
            for folder in folders:
                drop = button("Ta bort", lambda f=folder: self.drop_folder(f))
                drop.get_accessible().set_name("Ta bort " + folder)
                self.row(folder, drop)
            if not folders:
                self.row("Hela hemkatalogen", label("Standard", "small"))
            self.row("Fler mappar" if folders else "Bara vissa mappar",
                     button("Lägg till …" if folders else "Välj …", self.add_folder))
            self.index_label = label("", "small")
            self.row("Filindex", button("Uppdatera nu", self.reindex))
            add(self.content, self.index_label)
            note = add(self.content, label("Bara filnamn sparas, aldrig innehåll. Dolda mappar, länkar, "
                                          "node_modules och __pycache__ hoppas över.", "small"))
            note.set_line_wrap(True)
            note.set_max_width_chars(46)
            self.index_status()
        elif title == "Program":
            self.toggle("Använd KLART-temat i program", "app_theme")
            note = add(self.content, label("Starta om programmet efter ett temabyte. "
                                          "Välj ljust eller mörkt läge under Skrivbord.", "small"))
            note.set_line_wrap(True)
            note.set_max_width_chars(46)
            section("Skriva och räkna")
            app("LibreOffice Writer", "libreoffice", "--writer")
            app("LibreOffice Calc", "libreoffice", "--calc")
            app("Anteckningar", "mousepad")
            app("Snabbanteckning", "klart", "scratch")
            section("Webb och filer")
            app("Firefox ESR", "firefox-esr")
            app("Thunar", "thunar", str(HOME))
            section("Bilder och video")
            app("Bilder · Ristretto", "ristretto")
            app("Video · mpv", "mpv", "--player-operation-mode=pseudo-gui", "--idle=yes")
        elif title == "Bildskärm":
            display = self.get_display()
            for n in range(display.get_n_monitors()):
                mon = display.get_monitor(n)
                geo = mon.get_geometry()
                self.row(mon.get_model() or "Skärm", label(f"{geo.width} × {geo.height}"))
            app("Placering och upplösning", "wdisplays")
        elif title == "Ljud":
            app("Volym, in- och utgångar", "pavucontrol")
            app("Bluetooth-enheter", "blueman-manager")
        elif title == "Nätverk":
            app("Wi-Fi och anslutningar", "foot", "nmtui")
            app("Sparade nätverk", "nm-connection-editor")
            app("Bluetooth-enheter", "blueman-manager")
            app("Skrivare", "system-config-printer")
        else:
            self.row("KLART OS", label("0.5 · Alfa 6"))
            self.row("Grundsystem", label(GLib.get_os_info("PRETTY_NAME") or "Linux"))
            self.row("Ledigt i hemkatalogen", label(GLib.format_size(shutil.disk_usage(HOME).free)))
            self.row("KLART-processens minne", button("Mät", self.measure))
            self.measurement = add(self.content, label("", "small"))
            self.measurement.set_line_wrap(True)
            self.measurement.set_max_width_chars(44)
            app("Diagnostik på begäran", "foot", "top")
            app("Hårdvarukontroll", "foot", "--hold", "klart-hardware")
            app("Uppdateringsstatus", "foot", "--hold", "/usr/sbin/klart-update", "status")
            app("Lås sessionen", "klart", "lock")
            app("Ström", "klart", "power")
        self.content.show_all()
        self.sw.get_vadjustment().set_value(0)

    def index_status(self):
        if self.current != "Filer" or self.index_label.get_parent() is None:
            return False
        watcher = self.win.app.indexer
        if not P["index_files"]:
            text = "Filsökning är avstängd. Inget index sparas."
        elif watcher is None:
            text = "Indexet uppdateras medan skrivbordet körs."
        elif watcher.error is not None:
            text = "Indexet kunde inte uppdateras: " + str(watcher.error)
        elif watcher.count is None:
            text = "Indexet byggs …"
        else:
            text = f"{watcher.count:,} filnamn i indexet".replace(",", " ")
            if watcher.count >= findex.LIMIT:
                text += ". Gränsen är nådd. Välj färre mappar."
        self.index_label.set_text(text)
        return bool(watcher and watcher.running)

    def reindex(self):
        if self.win.app.indexer and P["index_files"]:
            self.win.app.indexer.rebuild()
            self.index_status()
            GLib.timeout_add(400, self.index_status)

    def add_folder(self):
        if len(P["index_folders"]) >= FOLDERS:
            message(self.win, f"Högst {FOLDERS} mappar kan väljas.")
            return
        picker = Gtk.FileChooserDialog(title="Välj mapp för filsökning", transient_for=self.win,
                                       action=Gtk.FileChooserAction.SELECT_FOLDER, modal=True)
        picker.add_buttons("Avbryt", Gtk.ResponseType.CANCEL, "Välj", Gtk.ResponseType.OK)
        picker.set_current_folder(str(HOME))
        folder = picker.get_filename() if picker.run() == Gtk.ResponseType.OK else None
        picker.destroy()
        if folder and folder.isprintable() and folder not in P["index_folders"]:
            if self.win.app.change(index_folders=[*P["index_folders"], folder]):
                self.select("Filer")

    def drop_folder(self, folder):
        if self.win.app.change(index_folders=[f for f in P["index_folders"] if f != folder]):
            self.select("Filer")

    def measure(self):
        sample = memory_snapshot()
        if "VmRSS" in sample and "VmHWM" in sample:
            current, peak = (sample[k] / 1048576 for k in ("VmRSS", "VmHWM"))
            self.measurement.set_text(f"Nu {current:.1f} MiB   ·   Som mest {peak:.1f} MiB")
        else:
            self.measurement.set_text("Mätvärden saknas.")

    def background(self, path):
        if self.win.app.use_wallpaper(path, self.win):
            self.select("Skrivbord")

    def choose(self):
        picker = Gtk.FileChooserDialog(title="Välj bakgrund", transient_for=self.win,
                                       action=Gtk.FileChooserAction.OPEN, modal=True)
        picker.add_buttons("Avbryt", Gtk.ResponseType.CANCEL, "Välj", Gtk.ResponseType.OK)
        images = Gtk.FileFilter()
        images.set_name("Bilder")
        for mime in ("image/png", "image/jpeg", "image/webp"):
            images.add_mime_type(mime)
        picker.add_filter(images)
        filename = picker.get_filename() if picker.run() == Gtk.ResponseType.OK else None
        picker.destroy()
        if filename:
            self.background(filename)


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
    def __init__(self, app, role=""):
        super().__init__(application=app, title="Utforskaren" + role)
        self.app, self.role = app, role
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
                    if kind == "apps":
                        page.search.grab_focus()
                    return page
        if kind == "files":
            page, title = Folder(self, path), "Hem"
        elif kind == "settings":
            page, title = Settings(self), "Inställningar"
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
            elif k == Gdk.KEY_a: page.tree.get_selection().select_all()
            elif k in (Gdk.KEY_c, Gdk.KEY_x): page.copy(page.selection(), move=k == Gdk.KEY_x)
            elif k == Gdk.KEY_v: page.paste()
            else: return False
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
            elif k == Gdk.KEY_Delete and self.get_focus() == page.tree: page.trash(page.selection())
            elif k == Gdk.KEY_F2 and self.get_focus() == page.tree: page.rename(page.selected())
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
            title = shelf_title(w.get_name(), index, P["titles"])
            b = add(column, Gtk.Button())
            text = label(title, limit=28)
            text.set_width_chars(22 if P["titles"] else 12)
            b.add(text)
            # Avoid layer-shell tooltips surviving their surface on restore.
            b.get_accessible().set_name(title)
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
        self.last = self.copied = self.desktop = self.bg = self.indexer = None
        self.transferring = False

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

    def use_wallpaper(self, path, owner=None, quiet=False):
        """Empty path: the original picture. Anything else is checked and copied into KLART first."""
        if not path:
            done = self.change(wallpaper="", flat=False)
            if done:
                wallpapers.tidy(HOME)
            return done
        def check(candidate):
            try:
                GdkPixbuf.Pixbuf.new_from_file_at_scale(str(candidate), 128, 72, True)
            except GLib.Error as err:
                raise ValueError("Bilden kunde inte läsas: " + err.message) from None
        try:
            kept = wallpapers.adopt(path, HOME, HERE, check)
        except (OSError, ValueError) as err:
            if not quiet:
                message(owner or self.last, str(err))
            return False
        if self.change(wallpaper=str(kept), flat=False):
            wallpapers.tidy(HOME, kept)
            return True
        return False

    def start_index(self):
        names = {Gio.FileMonitorEvent.CREATED, Gio.FileMonitorEvent.DELETED, Gio.FileMonitorEvent.RENAMED,
                 Gio.FileMonitorEvent.MOVED_IN, Gio.FileMonitorEvent.MOVED_OUT}

        def monitor(path, callback):
            try:
                watch = Gio.File.new_for_path(str(path)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            except GLib.Error:
                return Gio.Cancellable()
            watch.connect("changed", lambda _w, _f, _o, event: event in names and callback())
            return watch

        self.indexer = findex.Watcher(findex.index_path(HOME), monitor, GLib.timeout_add,
                                      GLib.source_remove, lambda work, done: run_async(work, done, done))
        self.index()

    def index(self):
        if self.indexer:
            self.indexer.configure(P["index_files"], findex.roots(P["index_folders"], HOME))
        elif not P["index_files"]:
            try:
                findex.remove(findex.index_path(HOME))
            except OSError as err:
                message(self.last, str(err))

    def do_shutdown(self):
        if self.indexer:
            self.indexer.cancel()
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
        if "index_files" in updates or "index_folders" in updates:
            self.index()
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
                if P["wallpaper"] and wallpapers.usable(P["wallpaper"]) and not wallpapers.kept(P["wallpaper"], HOME, HERE):
                    self.use_wallpaper(P["wallpaper"], quiet=True)  # A pick from before 0.5 Alfa 6
                self.set_background()
                self.desktop = Desktop()
                self.start_index()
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
