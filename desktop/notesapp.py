"""KLART Anteckningar: notebooks, section tabs and pages, like OneNote, saved as Markdown files.

Super + N opens it at the last page. Everything is saved while you write.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, HOME, P, CombinedHeader, HeaderSearch, Sheet, SidePanel, add, glass, box, button, follow, label, launch, mark, menu, message, Notice, scroll, use_style
import design
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib, Pango
import notes
import palette
import xdg

LAST = xdg.config() / "klart/anteckningar-senast"
OBJECT = "\ufffc"  # How GTK counts a picture in the text.
PICTURE_WIDTH = 520


class Window(Gtk.ApplicationWindow):
    def __init__(self, app, base):
        super().__init__(application=app, title=T("Anteckningar"))
        glass(self)
        self.set_default_size(1000, 660)
        self.base, self.notebook, self.section, self.page = base, None, None, None
        self.loading, self.save_timer, self.style_timer = False, 0, 0
        page = box(True)
        Sheet(self, page, design.READ)

        # KLART LUFT 2.0: one combined header, as in Utforskaren. To the left the notebook, its
        # sections and +, in the middle the page and Anteckningar, to the right the search (behind
        # its symbol until it is used) and Minimera, Maximera and Stäng.
        self.books = Gtk.ComboBoxText()
        self.books.get_accessible().set_name(T("Anteckningsbok"))
        self.books_signal = self.books.connect("changed", self.book_chosen)
        tabs_scroll = Gtk.ScrolledWindow(propagate_natural_width=True)
        tabs_scroll.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.NEVER)
        tabs_scroll.set_min_content_width(60)
        self.tabs = box(space=2)
        tabs_scroll.add(self.tabs)
        # GTK leaves these buttons when the window closes, and they held it in memory.
        self.connect("destroy", lambda *_: self.tabs.destroy())
        plus = button("Nytt avsnitt · Ctrl + Shift + N", self.add_section, glyph="+")
        self.finder = HeaderSearch("Sök i alla", "Sök i alla anteckningar")
        self.search = self.finder.entry
        self.search.connect("search-changed", lambda *_: self.fill_pages())
        self.search.connect("activate", self.open_first_hit)
        self.search.connect("stop-search", lambda *_: (self.search.set_text(""), self.finder.close(),
                                                       self.view.grab_focus()))
        # The page's name is the large heading and the row in the side panel: not a third time above.
        add(page, CombinedHeader(self, start=[self.books, tabs_scroll, plus], end=[self.finder], place=False))

        body = add(page, box(), True)
        side = self.side = add(body, SidePanel("side"))
        add(side, button("Ny sida · Ctrl + N", self.add_page, side=True))
        add(side, Gtk.Separator())
        self.list = Gtk.ListBox()
        self.list.connect("row-activated", lambda _, row: self.open(row.path))
        self.list.connect("button-press-event", lambda _l, event: event.button == 3 and self.page_menu(
            self.list.get_row_at_y(int(event.y)), event))
        add(side, scroll(self.list, Gtk.PolicyType.NEVER), True)

        editor = add(body, box(True, cls="reading"), True)
        self.heading = add(editor, Gtk.Entry(has_frame=False))
        mark(self.heading, "pagetitle")
        self.heading.get_accessible().set_name(T("Sidans namn"))
        # Enter is handled here, not through "activate": key bindings are skipped by some
        # input methods and virtual keyboards, the key event always arrives.
        self.heading.connect("key-press-event", self.heading_key)
        self.heading.connect("focus-out-event", lambda *_: self.rename_page())
        self.meta = add(editor, label("", "small"))
        self.meta.set_margin_start(28)
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, pixels_below_lines=3, pixels_inside_wrap=2)
        for side_name in ("left", "right"):
            getattr(self.view, f"set_{side_name}_margin")(28)
        self.view.set_top_margin(12)
        self.view.set_bottom_margin(40)
        self.view.get_accessible().set_name(T("Anteckning"))
        mark(self.view, "note")
        self.text = self.view.get_buffer()
        self.make_tags()
        follow(self.make_tags, self)
        self.text.connect("changed", self.changed)
        self.text.connect("mark-set", lambda text, _where, mark: mark == text.get_insert() and self.show_syntax())
        self.view.connect("key-press-event", self.key)
        self.view.connect("button-release-event", self.click)
        self.editor_scroll = add(editor, scroll(self.view, Gtk.PolicyType.NEVER), True)

        # Only messages: where the page is shows in the lists, the shortcuts on the Välkommen page.
        self.status = Notice(page)

        self.connect("key-press-event", self.window_key)
        self.connect("delete-event", lambda *_: (self.flush(), False)[1])
        self.connect("focus-in-event", lambda *_: self.refresh_lists())
        self.connect("size-allocate", self.narrow)
        self.show_all()

    def narrow(self, _window, area):
        wide = area.width >= 640  # A narrow window keeps the page; Ctrl+F finds the others.
        if self.side.get_visible() != wide:
            self.side.set_visible(wide)
            GLib.idle_add(self.queue_resize)

    # ------------------------------------------------------------------ look
    def make_tags(self):
        c = palette.colors(P["dark"])
        table = self.text.get_tag_table()

        def make(name, **props):  # Called again on light/dark: the tags keep their place.
            tag = table.lookup(name) or self.text.create_tag(name)
            for key, value in props.items():
                tag.set_property(key.replace("_", "-"), value)
        # Headings in KLART's text sizes (design.TYPE), on the note's reading size: # as large as a
        # page title, ## as a heading, ### reading size in bold, so three levels need two sizes.
        size = design.TYPE
        make("h1", scale=size["title"] / size["reading"], weight=Pango.Weight.BOLD,
             pixels_above_lines=10, pixels_below_lines=4)
        make("h2", scale=size["heading"] / size["reading"], weight=Pango.Weight.BOLD,
             pixels_above_lines=8, pixels_below_lines=2)
        make("h3", scale=1.0, weight=Pango.Weight.BOLD, pixels_above_lines=6)
        make("marker", foreground=c["dim"])
        make("syntax", invisible=True)  # Shown again on the line being written.
        make("syntax-here", foreground=c["dim"])
        make("check", foreground=c["mark"], family=palette.MONO, weight=Pango.Weight.BOLD)
        make("done", strikethrough=True, foreground=c["dim"])
        make("quote", style=Pango.Style.ITALIC, foreground=c["muted"], left_margin=44)
        make("code", family=palette.MONO, paragraph_background=c["panel"])
        make("bold", weight=Pango.Weight.BOLD)
        make("italic", style=Pango.Style.ITALIC)
        make("link", foreground=c["accent"], underline=Pango.Underline.SINGLE)
        make("picture", foreground=c["dim"], scale=design.TYPE["caption"] / design.TYPE["reading"])

    def restyle(self):
        self.style_timer = 0
        start, end = self.text.get_bounds()
        self.text.remove_all_tags(start, end)
        source = self.text.get_slice(start, end, True).replace(OBJECT, " ")
        self.found, self.source = notes.spans(source), source
        for tag, a, b in self.found:
            self.text.apply_tag_by_name(tag, self.text.get_iter_at_offset(a), self.text.get_iter_at_offset(b))
        self.here = None
        self.show_syntax()
        return False

    def show_syntax(self, *_):
        """Markdown signs show only on the line with the cursor; elsewhere the page reads as
        formatted text: headings without #, bold without **."""
        found = getattr(self, "found", None)
        if found is None or self.style_timer:
            return  # Restyled shortly, with offsets that match the text.
        cursor = self.text.get_iter_at_mark(self.text.get_insert())
        line = cursor.get_line()
        if line == getattr(self, "here", None):
            return
        self.here = line
        start, end = self.text.get_bounds()
        self.text.remove_tag_by_name("syntax-here", start, end)
        for tag, a, b in found:
            if tag == "syntax":
                self.text.apply_tag_by_name("syntax", self.text.get_iter_at_offset(a), self.text.get_iter_at_offset(b))
        for a, b in notes.visible_syntax(found, self.source, cursor.get_offset()):
            first, last = self.text.get_iter_at_offset(a), self.text.get_iter_at_offset(b)
            self.text.remove_tag_by_name("syntax", first, last)
            self.text.apply_tag_by_name("syntax-here", first, last)

    # ------------------------------------------------------------------ navigation
    def start(self, target=None):
        notes.first_run(self.base)
        if target is None:
            try:
                remembered = self.base / LAST.read_text(encoding="utf-8").strip()
                target = remembered if remembered.is_file() and remembered.is_relative_to(self.base) else None
            except (OSError, ValueError):
                target = None
        if target is None:
            book = notes.notebooks(self.base)[0]
            section = notes.sections(book)[0] if notes.sections(book) else notes.new_section(book, T("Allmänt"))
            found = notes.pages(section)
            target = found[0] if found else notes.new_page(section)
        self.open(Path(target))

    def open(self, page):
        if page == self.page:
            self.view.grab_focus()
            return
        self.flush()
        try:
            parts = page.relative_to(self.base).parts
        except ValueError:
            return
        if len(parts) != 3:
            return
        self.notebook, self.section, self.page = self.base / parts[0], self.base / parts[0] / parts[1], page
        self.refresh_lists()
        self.loading = True
        try:
            text = notes.load(page)
        except OSError as err:
            text = ""
            message(self, str(err))
        self.text.set_text(text)
        for line, picture in reversed(notes.pictures(page, text)):
            self.show_picture(self.text.get_iter_at_line(line), picture)
        self.text.place_cursor(self.text.get_start_iter())
        self.loading = False
        self.restyle()
        self.heading.set_text(notes.title(page))
        self.set_title(f"{notes.title(page)}  ·  {T('Anteckningar')}")
        self.update_meta("Sparad")
        self.remember()
        self.view.grab_focus()

    def remember(self):
        try:
            LAST.parent.mkdir(parents=True, exist_ok=True)
            LAST.write_text(str(self.page.relative_to(self.base)), encoding="utf-8")
        except OSError:
            pass

    def refresh_lists(self, *_):
        if not self.notebook:
            return False
        self.books.handler_block(self.books_signal)
        self.books.remove_all()
        for book in notes.notebooks(self.base):
            self.books.append(str(book), book.name)
        self.books.append("ny", T("Ny anteckningsbok …"))
        self.books.set_active_id(str(self.notebook))
        self.books.handler_unblock(self.books_signal)
        for old in self.tabs.get_children():
            old.destroy()
        group = None
        for section in notes.sections(self.notebook):
            tab = Gtk.RadioButton.new_with_label_from_widget(group, section.name)
            tab.set_mode(False)
            mark(tab, "flat")
            group = group or tab
            tab.set_active(section == self.section)
            tab.connect("toggled", lambda t, s=section: t.get_active() and self.open_section(s))
            tab.section = section
            tab.connect("button-press-event", lambda w, e: e.button == 3 and self.section_menu(w, e))
            self.tabs.pack_start(tab, False, False, 0)
        self.tabs.show_all()
        self.fill_pages()
        return False

    def fill_pages(self):
        for old in self.list.get_children():
            old.destroy()
        query = self.search.get_text().strip()
        if query:
            entries = [(hit.page, notes.where(self.base, hit.page), hit.line) for hit in notes.search(self.base, query)]
            if not entries:
                self.list.add(Gtk.Label(label=T("Inga träffar"), margin=16))
        else:
            entries = [(page, "", "") for page in notes.pages(self.section)] if self.section else []
        for page, place, line in entries:
            row = Gtk.ListBoxRow()
            row.path = page
            lines = box(True, space=1)
            lines.set_margin_top(8)
            lines.set_margin_bottom(8)
            add(lines, label(notes.title(page), limit=18))
            for extra in (place, line):
                if extra:
                    add(lines, label(extra, "small", 22))
            row.add(lines)
            self.list.add(row)
            if page == self.page:
                self.list.select_row(row)
        self.list.show_all()

    def open_section(self, section):
        if section == self.section:
            return
        found = notes.pages(section)
        self.open(found[0] if found else notes.new_page(section))

    def book_chosen(self, combo):
        chosen = combo.get_active_id()
        if chosen == "ny":
            name = self.ask("Ny anteckningsbok", "Anteckningsbok")
            if name:
                try:
                    book = notes.new_notebook(self.base, name)
                    self.open(notes.new_page(book / T("Allmänt")))
                    return
                except (OSError, ValueError) as err:
                    message(self, str(err))
            self.refresh_lists()
        elif chosen and Path(chosen) != self.notebook:
            book = Path(chosen)
            sections = notes.sections(book) or [notes.new_section(book, "Allmänt")]
            self.open_section(sections[0])

    def open_first_hit(self, *_):
        row = self.list.get_row_at_index(0)
        if row is not None and hasattr(row, "path"):
            self.open(row.path)

    # ------------------------------------------------------------------ changes
    def ask(self, title, initial):
        dialog = Gtk.Dialog(title=title, transient_for=self, modal=True, destroy_with_parent=True)
        dialog.add_buttons(T("Avbryt"), Gtk.ResponseType.CANCEL, T("Spara"), Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)
        field = Gtk.Entry(text=initial, width_chars=32, margin=16, activates_default=True)
        dialog.get_content_area().add(field)
        dialog.show_all()
        ok = dialog.run() == Gtk.ResponseType.OK
        name = field.get_text()
        dialog.destroy()
        return name if ok else None

    def add_page(self):
        if self.section:
            self.search.set_text("")
            self.open(notes.new_page(self.section))
            self.heading.grab_focus()
            self.heading.select_region(0, -1)

    def add_section(self):
        name = self.ask(T("Nytt avsnitt"), T("Nytt avsnitt"))
        if name and self.notebook:
            try:
                self.open(notes.new_page(notes.new_section(self.notebook, name)))
            except (OSError, ValueError) as err:
                message(self, str(err))

    def heading_key(self, _entry, event):
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Down):
            self.rename_page()
            self.view.grab_focus()
            return True
        if event.keyval == Gdk.KEY_Escape and self.page:
            self.heading.set_text(self.page.stem)
            self.view.grab_focus()
            return True
        return False

    def rename_page(self):
        if not self.page or self.heading.get_text() == self.page.stem:
            return False
        self.flush()
        try:
            new = notes.rename(self.page, self.heading.get_text())
        except (OSError, ValueError) as err:
            self.heading.set_text(self.page.stem)
            self.status.set_text(str(err))
            return False
        self.page = new
        self.heading.set_text(new.stem)
        self.set_title(f"{new.stem}  ·  {T('Anteckningar')}")
        self.remember()
        self.fill_pages()
        return False

    def changed(self, _buffer):
        if self.loading:
            return
        self.update_meta("Ändrad")
        if self.save_timer:
            GLib.source_remove(self.save_timer)
        self.save_timer = GLib.timeout_add(600, self.flush)
        if not self.style_timer:
            self.style_timer = GLib.timeout_add(120, self.restyle)

    def contents(self):
        start, end = self.text.get_bounds()
        return self.text.get_slice(start, end, True).replace(OBJECT, "")

    def flush(self):
        if self.save_timer:
            GLib.source_remove(self.save_timer)
            self.save_timer = 0
        if self.page and self.meta.get_text().startswith("Ändrad"):
            try:
                notes.save(self.page, self.contents())
                self.update_meta("Sparad")
            except OSError as err:
                self.update_meta("Kunde inte spara")
                self.status.set_text(str(err))
        return False

    def update_meta(self, state):
        if not self.page:
            return
        count = notes.words(self.contents())
        self.meta.set_text(T(state) + "  ·  " + T("{n} ord", n=count))
        self.status.set_text("")

    def remove(self, path, what):
        name = path.stem if path.is_file() else path.name
        if not message(self, T("Flytta {what} ”{name}” till papperskorgen?", what=T(what), name=name), True):
            return
        self.flush()
        try:
            Gio.File.new_for_path(str(path)).trash(None)
        except GLib.Error as err:
            message(self, err.message)
            return
        if path == self.page:
            self.page = None
            found = notes.pages(self.section)
            self.open(found[0] if found else notes.new_page(self.section))
        elif path == self.section:
            self.page = self.section = None
            sections = notes.sections(self.notebook) or [notes.new_section(self.notebook, T("Allmänt"))]
            self.open_section(sections[0])
        else:
            self.refresh_lists()

    def page_menu(self, row, event=None):
        """A page in the list: a right-click on it (event), or Shift + F10 or the Menu key."""
        path = getattr(row, "path", None)
        if path is None:
            return False
        menu(self.list, [("Öppna", lambda: self.open(path)),
                         ("Byt namn", lambda: (self.open(path), self.heading.grab_focus())),
                         ("Visa i Utforskaren", lambda: launch(self, "klart", "files", str(path.parent))),
                         ("Ta bort sida", lambda: self.remove(path, "sidan"))], event, at=row)
        return True

    def section_menu(self, tab, event=None):
        section = tab.section

        def rename():
            name = self.ask("Byt namn på avsnitt", section.name)
            if name:
                try:
                    moved = notes.rename(section, name)
                except (OSError, ValueError) as err:
                    message(self, str(err))
                    return
                if self.section == section:
                    self.flush()
                    self.section, self.page = moved, moved / self.page.name if self.page else None
                self.refresh_lists()
        menu(self.tabs, [("Byt namn", rename), ("Ta bort avsnitt", lambda: self.remove(section, "avsnittet"))],
             event, at=tab)
        return True

    # ------------------------------------------------------------------ editing
    def line_at_cursor(self):
        cursor = self.text.get_iter_at_mark(self.text.get_insert())
        start = cursor.copy()
        start.set_line_offset(0)
        end = start.copy()
        if not end.ends_line():
            end.forward_to_line_end()
        return start, end, cursor

    def replace_line(self, change):
        start, end, cursor = self.line_at_cursor()
        old = self.text.get_slice(start, end, True)
        new = change(old)
        column = cursor.get_line_offset() + len(new) - len(old)
        self.text.begin_user_action()
        self.text.delete(start, end)
        self.text.insert(start, new)
        self.text.end_user_action()
        _, end, _ = self.line_at_cursor()
        place = end.copy()
        place.set_line_offset(max(0, min(column, end.get_line_offset())))
        self.text.place_cursor(place)

    def wrap(self, marker):
        bounds = self.text.get_selection_bounds()
        self.text.begin_user_action()
        if bounds:
            start, end = bounds
            inner = self.text.get_slice(start, end, True)
            self.text.delete(start, end)
            self.text.insert(start, marker + inner + marker)
        else:
            self.text.insert_at_cursor(marker * 2)
            cursor = self.text.get_iter_at_mark(self.text.get_insert())
            cursor.backward_chars(len(marker))
            self.text.place_cursor(cursor)
        self.text.end_user_action()

    def key(self, _view, event):
        state = event.state & Gtk.accelerator_get_default_mod_mask()
        ctrl, shift = Gdk.ModifierType.CONTROL_MASK, Gdk.ModifierType.SHIFT_MASK
        key = Gdk.keyval_to_lower(event.keyval)
        if key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not state and not self.text.get_has_selection():
            start, end, cursor = self.line_at_cursor()
            if cursor.ends_line():
                follow = notes.continuation(self.text.get_slice(start, end, True))
                if follow == "":
                    self.text.delete(start, end)  # An empty item ends the list.
                    return True
                if follow:
                    self.text.insert_at_cursor("\n" + follow)
                    return True
            return False
        if key in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            start, end, _ = self.line_at_cursor()
            if notes.continuation(self.text.get_slice(start, end, True)) is None:
                return False
            if state & shift or key == Gdk.KEY_ISO_Left_Tab:
                self.replace_line(lambda line: line[2:] if line.startswith("  ") else line)
            else:
                self.replace_line(lambda line: "  " + line)
            return True
        if state != ctrl:
            return False
        if key == Gdk.KEY_b:
            self.wrap("**")
        elif key == Gdk.KEY_i:
            self.wrap("*")
        elif key == Gdk.KEY_l:
            self.replace_line(notes.toggle_check)
        elif key in (Gdk.KEY_1, Gdk.KEY_2, Gdk.KEY_3):
            self.replace_line(lambda line, n=key - Gdk.KEY_0: notes.heading(line, n))
        elif key == Gdk.KEY_v:
            return self.paste_picture()
        else:
            return False
        return True

    def click(self, view, event):
        """A click on [ ] or [x] ticks the box."""
        if event.button != 1 or self.text.get_has_selection():
            return False
        x, y = view.window_to_buffer_coords(Gtk.TextWindowType.TEXT, int(event.x), int(event.y))
        found, where = view.get_iter_at_location(x, y)
        if not found:
            return False
        start = where.copy()
        start.set_line_offset(0)
        end = start.copy()
        if not end.ends_line():
            end.forward_to_line_end()
        line = self.text.get_slice(start, end, True)
        box_match = notes.CHECK.match(line)
        if box_match and box_match.start(2) - 1 <= where.get_line_offset() <= box_match.start(2) + 1:
            self.text.begin_user_action()
            self.text.delete(start, end)
            self.text.insert(start, notes.toggle_check(line))
            self.text.end_user_action()
            return True
        return False

    def show_picture(self, line_start, path):
        end = line_start.copy()
        if not end.ends_line():
            end.forward_to_line_end()
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(path))
        except GLib.Error:
            return
        if pixbuf.get_width() > PICTURE_WIDTH:
            height = pixbuf.get_height() * PICTURE_WIDTH // pixbuf.get_width()
            pixbuf = pixbuf.scale_simple(PICTURE_WIDTH, max(1, height), GdkPixbuf.InterpType.BILINEAR)
        self.text.insert_pixbuf(end, pixbuf)  # Not saved: contents() drops it.

    def paste_picture(self):
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        if not self.page or not clipboard.wait_is_image_available():
            return False
        image = clipboard.wait_for_image()
        if image is None:
            return False
        try:
            target = notes.picture_path(self.page)
            image.savev(str(target), "png", [], [])
        except (OSError, GLib.Error) as err:
            self.status.set_text(T("Bilden kunde inte sparas: {err}", err=err))
            return True
        start, end, cursor = self.line_at_cursor()
        prefix = "" if cursor.starts_line() else "\n"
        self.text.insert_at_cursor(prefix + notes.picture_link(self.page, target))
        _, end, _ = self.line_at_cursor()
        line = end.copy()
        line.set_line_offset(0)
        self.show_picture(line, target)
        return True

    def window_key(self, _window, event):
        state = event.state & Gtk.accelerator_get_default_mod_mask()
        ctrl, shift = Gdk.ModifierType.CONTROL_MASK, Gdk.ModifierType.SHIFT_MASK
        key = Gdk.keyval_to_lower(event.keyval)
        if state == ctrl and key == Gdk.KEY_n:
            self.add_page()
        elif state == ctrl | shift and key == Gdk.KEY_n:
            self.add_section()
        elif state == ctrl and key == Gdk.KEY_f:
            self.finder.open()
        elif state == ctrl and key == Gdk.KEY_s:
            self.flush()
        elif key == Gdk.KEY_Escape and self.search.has_focus():
            self.search.set_text("")
            self.view.grab_focus()
        elif (state, key) in ((0, Gdk.KEY_Menu), (shift, Gdk.KEY_F10)):  # The text and the name have GTK's own.
            focus = self.get_focus()
            return self.section_menu(focus) if hasattr(focus, "section") else self.page_menu(focus)
        elif key == Gdk.KEY_Escape and self.view.has_focus():  # Tab writes in the text, so Esc leaves it.
            (self.list.get_selected_row() or self.list).grab_focus()
        elif key == Gdk.KEY_Escape and self.list.get_focus_child():
            self.view.grab_focus()
        else:
            return False
        return True


class App(Gtk.Application):
    def __init__(self, base):
        super().__init__(application_id="se.klart.Notes", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.base = base

    def do_startup(self):
        Gtk.Application.do_startup(self)
        use_style()

    def do_command_line(self, line):
        show(self, self.base, line.get_arguments()[1:2], self.get_active_window())
        return 0


def show(app, base, args, win=None):
    """Anteckningar: the window there is, or a new one, with a page of base opened when args name
    one. Used by App on its own and by the running desktop (ui.Session), which opens it in its own
    process in a third of the time."""
    target = Path(args[0]).expanduser().resolve() if args and args[0] else None
    if target is not None and not (target.is_file() and target.is_relative_to(base.resolve())):
        target = None
    if win is None:
        base.mkdir(exist_ok=True)
        win = Window(app, base.resolve())
        win.start(target)
    elif target is not None:
        win.open(target)
    win.present()
    return win


if __name__ == "__main__":
    GLib.set_prgname("se.klart.Notes")  # Only for Anteckningar on its own: never inside the desktop.
    sys.exit(App(notes.root(HOME)).run(sys.argv))
