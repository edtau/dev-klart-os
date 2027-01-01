"""Öppna med …: another program for a file, once or from now on. A small dialog in KLART's look: the
programs that say they open this kind of file first, then the others that open files at all, by name.
The arrows choose, Enter opens. Also what a file without a program of its own opens with."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, add, box, label, launch_context, mark, message, quiet_titlebar, scroll
from gi.repository import Gio, GLib, Gtk
import catalog
import design
import lang
import unpack
from model import natural


def kind(path):
    """What the file is, as Gio sees it: text/plain."""
    info = Gio.File.new_for_path(str(path)).query_info("standard::content-type", Gio.FileQueryInfoFlags.NONE, None)
    return info.get_content_type()


def programs(content):
    """(fitting, others) as (name, program), and the program the kind opens in now, or None."""
    usual = Gio.AppInfo.get_default_for_type(content, False)
    # Gio's own list for a kind comes from a cache that a computer may lack: the programs are asked too.
    listed = {app.get_id() for app in (*Gio.AppInfo.get_all_for_type(content), *([usual] if usual else []))}
    fitting, others = [], []
    for app in Gio.AppInfo.get_all():
        if app.get_id() in listed or any(Gio.content_type_is_a(content, own) for own in app.get_supported_types() or ()):
            fitting.append(app)
        elif app.supports_files() or app.supports_uris():
            others.append(app)

    def rows(apps):
        found = {}
        for app in apps:
            # Packa upp is in no menu, but is the way back after another program was chosen for archives.
            if app in fitting and app.get_id() == unpack.DESKTOP or app.should_show() and not catalog.hidden(app.get_id() or ""):
                found.setdefault(catalog.search_title(app.get_id() or "", app.get_display_name(), lang.current()), app)
        return sorted(found.items(), key=lambda row: (not (usual and row[1].equal(usual)), natural(row[0])))
    return rows(fitting), rows(others), usual


class OpenWith(Gtk.Dialog):
    def __init__(self, win, path, content):
        super().__init__(transient_for=win, modal=True, destroy_with_parent=True, title=T("Öppna med"))
        mark(self, "confirm")
        quiet_titlebar(self, close=False)
        self.win, self.path, self.content = win, path, content
        self.set_default_size(420, -1)
        page = box(True, space=12, cls="paper")
        page.set_border_width(design.CONTENT)
        heading = add(page, label(T("Öppna {name} med", name=path.name), "message-title", raw=True))
        heading.set_line_wrap(True)
        heading.set_max_width_chars(40)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        self.list.connect("row-activated", lambda *_: self.response(Gtk.ResponseType.OK))
        fitting, others, usual = programs(content)
        for title, rows in ((None, fitting), ("Andra program", others)):
            if title and rows:
                line = Gtk.ListBoxRow(selectable=False, activatable=False, can_focus=False)
                line.add(self.padded(label(title, "small")))
                self.list.add(line)
            for name, app in rows:
                row = Gtk.ListBoxRow()
                row.app = app
                inner = self.padded(box(space=10))
                add(inner, label(name, raw=True, limit=44), True)
                if usual is not None and app.equal(usual):
                    add(inner, label("Används nu", "small"))
                row.add(inner)
                self.list.add(row)
        window = scroll(self.list, Gtk.PolicyType.NEVER)
        window.set_min_content_height(design.TARGET * 8)
        add(page, window, True)
        self.always = add(page, Gtk.CheckButton(label=T("Öppna alltid den sortens filer så")))
        buttons = add(page, box(space=design.DERIVED["risk_gap"]))
        cancel = add(buttons, mark(Gtk.Button(label=T("Avbryt")), "secondary"))
        add(buttons, box(), True)
        self.open = add(buttons, mark(Gtk.Button(label=T("Öppna")), "primary"))
        cancel.connect("clicked", lambda *_: self.response(Gtk.ResponseType.CANCEL))
        self.open.connect("clicked", lambda *_: self.response(Gtk.ResponseType.OK))
        area = self.get_content_area()
        area.set_border_width(0)
        area.add(page)
        self.connect("response", self.answered)
        page.show_all()
        first = next((row for row in self.list.get_children() if hasattr(row, "app")), None)
        self.open.set_sensitive(first is not None)
        if first is not None:
            self.list.select_row(first)
            first.grab_focus()

    @staticmethod
    def padded(inner):
        """As tall as a row in KLART's other lists, with air at both ends."""
        inner.set_size_request(-1, design.TARGET)
        inner.set_margin_start(design.SPACE)
        inner.set_margin_end(design.SPACE)
        return inner

    def answered(self, _dialog, answer):
        row = self.list.get_selected_row()
        always = self.always.get_active()
        self.destroy()
        if answer != Gtk.ResponseType.OK or not hasattr(row, "app"):
            return
        try:
            if always:
                row.app.set_as_default_for_type(self.content)
            row.app.launch([Gio.File.new_for_path(str(self.path))], launch_context(row.app))
        except GLib.Error as err:
            message(self.win, err.message)


def show(win, path):
    try:
        dialog = OpenWith(win, path, kind(path))
    except GLib.Error as err:
        message(win, err.message)
        return None
    dialog.show()
    return dialog
