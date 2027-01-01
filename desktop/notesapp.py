"""KLART Anteckningar: notebooks, section tabs and pages, like OneNote, saved as Markdown files.

Super + N opens it at the last page. Everything is saved while you write.
"""
from itertools import islice
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, HOME, P, CombinedHeader, HeaderSearch, Sheet, SidePanel, add, glass, box, button, confirm, follow, label, launch, mark, menu, message, Notice, run_async, scroll, use_style
import design
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib, Pango
import meet
import notes
import palette
import rings
import sums
import undo
import xdg

LAST = xdg.config() / "klart/anteckningar-senast"
PLACES = xdg.state() / "klart/anteckningar-stallen.json"  # Where in each page the cursor was.
KEPT = 200
OBJECT = "\ufffc"  # How GTK counts a picture in the text.
PICTURE_WIDTH = 520
ROWS = 30  # The side list grows by this many at a time: more than show in any window but the tallest.


class Window(Gtk.ApplicationWindow):
    def __init__(self, app, base, shown=True):
        """shown: not for a page that is only seen in Stilla (stillpage.Begun)."""
        super().__init__(application=app, title=T("Anteckningar"))
        glass(self)
        self.set_default_size(1000, 660)
        self.base, self.notebook, self.section, self.page = base, None, None, None
        self.loading, self.save_timer, self.style_timer = False, 0, 0
        self.dirty, self.state = False, "Sparad"  # Something to save, and what is said about it.
        # The search on its way, Enter pressed before its answer, and what the lists show now.
        self.looking, self.enter, self.listed, self.rest, self.shown_books = None, False, None, None, None
        page = box(True)
        Sheet(self, page, design.READ)

        # KLART LUFT 2.0: one combined header, as in Utforskaren. To the left the notebook, its
        # sections and +, in the middle the page and Anteckningar, to the right the search (behind
        # its symbol until it is used) and Minimera, Maximera and Stäng.
        self.books = Gtk.ComboBoxText()
        self.books.get_accessible().set_name(T("Anteckningsbok"))
        self.books_signal = self.books.connect("changed", self.book_chosen)
        self.books.connect("button-press-event", lambda _b, event: event.button == 3 and self.book_menu(event))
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
        self.list.connect("row-activated", lambda _, row: hasattr(row, "note") and self.open(row.note))
        self.list.connect("button-press-event", lambda _l, event: event.button == 3 and self.page_menu(
            self.list.get_row_at_y(int(event.y)), event))
        add(side, scroll(self.list, Gtk.PolicyType.NEVER), True)

        self.papers = add(body, Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE), True)
        editor = box(True, cls="reading")
        self.papers.add_named(editor, "page")
        self.rings = self.layers = None  # What the page has been (rings.py), and where it is shown (ringsview.py).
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
        self.touched, self.fenced, self.counts = None, [], []  # What restyle() has to do, and each line's words.
        self.used = time.monotonic()  # When something was last written or gone to here (Samma bord).
        self.styled = None  # Called when lines have been formatted (stillpage.py).
        self.known, self.straight, self.pad = set(), {}, None  # Lines with a sum of KLART's, figures in a column, and a drawing.
        self.written = self.text.create_mark("written", self.text.get_start_iter(), True)  # Its signs show.
        self.make_tags()
        follow(self.make_tags, self)
        self.undo = undo.Undo(self.text)
        self.text.connect("insert-text", lambda _text, place, *_: self.touch(place, place))
        self.text.connect("delete-range", lambda _text, start, end: self.touch(start, end))
        self.text.connect("changed", self.changed)
        self.text.connect("mark-set", lambda text, _where, mark: mark == text.get_insert() and self.show_syntax())
        self.view.connect("key-press-event", self.key)
        self.view.connect("button-release-event", self.click)
        self.editor_scroll = add(editor, scroll(self.view, Gtk.PolicyType.NEVER), True)

        # Only messages: where the page is shows in the lists, the shortcuts on the Välkommen page.
        self.status = Notice(page)

        self.connect("key-press-event", self.window_key)
        self.connect("delete-event", lambda *_: not self.kept())
        self.connect("destroy", self.gone)
        self.connect("focus-in-event", lambda *_: self.refresh_lists())
        self.connect("size-allocate", self.narrow)
        self.get_child().show_all()
        if shown:
            self.show_all()

    def gone(self, *_):
        self.looking = self.rest = None  # Nothing comes to a window that has closed.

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
        make("check", foreground=palette.strong(c), family=palette.MONO, weight=Pango.Weight.BOLD)
        make("done", strikethrough=True, foreground=c["dim"])
        make("quote", style=Pango.Style.ITALIC, foreground=c["muted"], left_margin=44)
        make("code", family=palette.MONO, paragraph_background=c["panel"])
        make("bold", weight=Pango.Weight.BOLD)
        make("italic", style=Pango.Style.ITALIC)
        make("link", foreground=c["accent"], underline=Pango.Underline.SINGLE)
        make("answer", background=c["sel"], weight=600)  # What KLART worked out (sums.py).
        make("struck", paragraph_background=c["panel"])  # In a layer under the page: not in the page any more.
        make("struck-here", paragraph_background=c["sel"])
        make("picture", foreground=c["dim"], scale=design.TYPE["caption"] / design.TYPE["reading"])

    def touch(self, first, last):
        """An edit from one place to another, before it is made: the first line it reaches, and how
        many lines there are after its last, which the edit does not change."""
        after = self.text.get_line_count() - 1 - last.get_line()
        here = (first.get_line(), after)
        self.touched = here if self.touched is None else tuple(map(min, self.touched, here))

    def restyle(self, whole=False):
        """The tags of the lines that were edited since the last time, or of the whole page. What an
        edit does not reach keeps its tags: GTK moves them with the text. Only a ``` changes what
        comes after it."""
        self.style_timer = 0
        lines = self.text.get_slice(*self.text.get_bounds(), True).replace(OBJECT, " ").split("\n")
        fenced = notes.fences(lines)
        first, after = self.touched or (0, 0)
        self.touched = None
        if whole or len(lines) != self.text.get_line_count():  # GTK also ends lines at rarer signs than \n.
            first = after = 0
        elif fenced[len(lines) - after:] != self.fenced[len(self.fenced) - after:]:
            after = 0
        known, old = sums.known(lines, fenced), self.known
        if known or old:  # A sum somewhere else may have become one, or stopped being one.
            grown = len(lines) - len(self.fenced)
            if known != {n if n < first else n + grown for n in old}:
                first = after = 0
        self.known = known
        last = len(lines) - after
        self.counts[first:len(self.counts) - after] = [notes.words(line) for line in lines[first:last]]
        self.fenced = fenced
        offset = sum(map(len, lines[:first])) + first
        start = self.text.get_iter_at_offset(offset)
        end = self.text.get_iter_at_offset(offset + sum(map(len, lines[first:last])) + last - first - 1)
        self.text.remove_all_tags(start, end)
        for n, (line, code) in enumerate(zip(lines[first:last], fenced[first:last]), first):
            for tag, a, b in notes.line_spans(line, code, n in known):
                self.text.apply_tag_by_name(tag, self.text.get_iter_at_offset(offset + a),
                                            self.text.get_iter_at_offset(offset + b))
            offset += len(line) + 1
        self.show_syntax(True)
        self.update_meta()
        self.count(lines, fenced)
        self.align(lines)
        if self.styled:
            self.styled()
        return False

    def count(self, lines, fenced):
        """Every sum follows its figures, but for the line that is being written (sums.py)."""
        if not self.known:
            return
        here = self.text.get_iter_at_mark(self.text.get_insert()).get_line()
        changed = [(n, line) for n, line in sums.worked(lines, fenced) if n != here]
        if changed:
            self.undo.also(lambda: [self.set_line(n, line) for n, line in changed])

    # ------------------------------------------------------------ Samma bord (tableside.py)
    def tell(self):
        """The other computers at home, and the phone, hear of it."""
        shared = getattr(self.get_application(), "table", None)
        if shared:
            shared.news()

    def cursor(self):
        """Where the cursor is, in letters of the page and not of the buffer, which counts pictures too."""
        start, here = self.text.get_start_iter(), self.text.get_iter_at_mark(self.text.get_insert())
        return len(self.text.get_slice(start, here, True).replace(OBJECT, ""))

    def go_to(self, place):
        self.text.place_cursor(self.text.get_iter_at_offset(self.in_buffer(min(place, len(self.contents())))))
        self.to_cursor(self.page)

    def take_in(self, text, layer=None):
        """The page as another computer at home has it. The cursor stays in its sentence, and what gives way is
        kept under the page."""
        now = self.contents()
        if layer:
            self.rings.add(*layer)
        self.loading = self.undo.quiet = True
        try:
            for start, end, new in meet.edits(now, text):
                first, last = self.text.get_iter_at_offset(self.in_buffer(start)), self.text.get_iter_at_offset(self.in_buffer(end))
                self.text.delete(first, last)
                self.text.insert(first, new)
            for line, picture in reversed(notes.pictures(self.page, text)):
                at = self.text.get_iter_at_line(line)
                end = at.copy()
                if not end.ends_line():
                    end.forward_to_line_end()
                if OBJECT not in self.text.get_slice(at, end, True):
                    self.show_picture(at, picture)
        finally:
            self.loading = self.undo.quiet = False
        self.undo.clear()  # What it remembers was said of another text. The layers remember further.
        notes.save(self.page, text)
        self.dirty = False
        self.rings.saved(text)
        self.rings.keep()
        self.restyle(True)
        self.update_meta("Sparad")

    def leave_page(self):
        """The page was thrown on another computer."""
        page, self.page, self.dirty, self.rings = self.page, None, False, None
        others = [other for other in notes.pages(page.parent) if other != page]
        if others:
            self.open(others[0])
        else:
            self.loading = True
            self.text.set_text("")
            self.loading = False
            self.heading.set_text("")
        self.refresh_lists()

    def follow(self, new):
        """The page has another name or another place since a moment."""
        self.page = self.rings.page = new
        self.section, self.notebook = new.parent, new.parent.parent
        self.heading.set_text(notes.title(new))
        self.set_title(f"{notes.title(new)}  ·  {T('Anteckningar')}")
        self.remember()

    def set_line(self, n, line):
        """Only the part that differs is written, so a cursor or a picture beside it stays."""
        start = self.text.get_iter_at_line(n)
        end = start.copy()
        if not end.ends_line():
            end.forward_to_line_end()
        old = self.text.get_slice(start, end, True)
        same = next((k for k, (a, b) in enumerate(zip(old, line)) if a != b), min(len(old), len(line)))
        tail = next((k for k, (a, b) in enumerate(zip(reversed(old[same:]), reversed(line[same:]))) if a != b),
                    min(len(old), len(line)) - same)
        first = self.text.get_iter_at_line_offset(n, same)
        self.text.delete(first, self.text.get_iter_at_line_offset(n, len(old) - tail))
        self.text.insert(self.text.get_iter_at_line_offset(n, same), line[same:len(line) - tail])

    def align(self, lines=None):
        """Figures under each other get a straight right edge: the space before each is made as wide as it
        takes. The text itself is not changed."""
        if lines is None:
            lines = self.text.get_slice(*self.text.get_bounds(), True).replace(OBJECT, " ").split("\n")
        gaps = sums.columns(lines)
        for n in self.straight:
            if n < self.text.get_line_count():
                start, end = self.text.get_iter_at_line(n), self.text.get_iter_at_line(n)
                end.forward_to_line_end()
                for tag in start.get_tags() + [tag for k in range(end.get_line_offset()) for tag in self.text.get_iter_at_line_offset(n, k).get_tags()]:
                    if (tag.get_property("name") or "").startswith("gap-"):
                        self.text.remove_tag(tag, start, end)
        self.straight = gaps
        if not gaps or self.view.get_allocated_width() < 2 * self.view.get_left_margin():
            return False
        runs, before = [], None
        for n in sorted(gaps):
            if before is None or any(lines[k].strip() for k in range(before + 1, n)):
                runs.append([])
            runs[-1].append(n)
            before = n
        for run in runs:
            ends = {}
            for n in run:
                answer = sums.answers(lines[n]) if n in self.known else None
                ends[n] = self.view.get_iter_location(self.text.get_iter_at_line_offset(
                    n, answer[1] if answer else len(lines[n].rstrip()))).x
            edge = max(max(ends.values()) + 2 * design.SPACE, design.SIDEBAR + design.CONTENT)
            for n in run:
                wide = edge - ends[n]
                tag = self.text.get_tag_table().lookup(f"gap-{wide}") or self.text.create_tag(f"gap-{wide}", letter_spacing=wide * Pango.SCALE)
                at = gaps[n][0]
                self.text.apply_tag(tag, self.text.get_iter_at_line_offset(n, at), self.text.get_iter_at_line_offset(n, at + 1))
        return False

    def show_syntax(self, changed=False):
        """Markdown signs show only on the line with the cursor; elsewhere the page reads as
        formatted text: headings without #, bold without **."""
        if self.style_timer or self.loading or not self.fenced:
            return  # Restyled shortly, with the lines as they are then.
        cursor = self.text.get_iter_at_mark(self.text.get_insert())
        left = self.text.get_iter_at_mark(self.written)
        if left.get_line() == cursor.get_line() and not changed:
            return
        self.dress(left.get_line(), "syntax-here", "syntax")
        self.dress(cursor.get_line(), "syntax", "syntax-here")
        if not changed and {left.get_line(), cursor.get_line()} & self.straight.keys():
            GLib.idle_add(self.align)  # An equals sign came or went.
        cursor.set_line_offset(0)
        self.text.move_mark(self.written, cursor)

    def dress(self, number, old, new):
        """One line's Markdown signs from hidden (syntax) to shown (syntax-here), or back."""
        start = self.text.get_iter_at_line(number)
        end = start.copy()
        if not end.ends_line():
            end.forward_to_line_end()
        self.text.remove_tag_by_name(old, start, end)
        line = self.text.get_slice(start, end, True).replace(OBJECT, " ")
        offset = start.get_offset()
        for tag, a, b in notes.line_spans(line, self.fenced[min(number, len(self.fenced) - 1)], number in self.known):
            if tag == "syntax":
                self.text.apply_tag_by_name(new, self.text.get_iter_at_offset(offset + a),
                                            self.text.get_iter_at_offset(offset + b))

    # ------------------------------------------------------------------ navigation
    def start(self, target=None):
        notes.first_run(self.base)
        target = target or last(self.base)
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
        if not self.kept():
            return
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
        # Where you were, also yesterday. set_text and the pictures count alike: both are in the buffer.
        where = places().get(str(page.relative_to(self.base)), 0)
        self.text.place_cursor(self.text.get_iter_at_offset(min(where, self.text.get_char_count())))
        GLib.idle_add(self.to_cursor, page)
        self.loading = self.dirty = False
        self.undo.clear()
        self.pad = None
        self.rings = rings.Rings(page, text)
        self.show_page()
        self.state = "Sparad"
        if self.style_timer:  # The page that was left.
            GLib.source_remove(self.style_timer)
        self.restyle(True)
        self.heading.set_text(notes.title(page))
        self.set_title(f"{notes.title(page)}  ·  {T('Anteckningar')}")
        self.remember()
        self.view.grab_focus()

    def to_cursor(self, page):
        if page == self.page and self.view.get_buffer() == self.text:  # A window that has closed since has let go of its text.
            self.view.scroll_to_mark(self.text.get_insert(), .1, False, 0, 0)
        return False

    def remember_place(self):
        """Where the cursor is in the page that is about to be left."""
        if not self.page:
            return
        where = self.text.get_iter_at_mark(self.text.get_insert()).get_offset()
        name = str(self.page.relative_to(self.base))
        kept = places()
        if kept.get(name, 0) != where:
            kept.pop(name, None)
            kept[name] = where  # Last in line: the oldest are forgotten first.
            try:
                PLACES.parent.mkdir(parents=True, exist_ok=True)
                notes.write_atomic(PLACES, json.dumps(dict(list(kept.items())[-KEPT:]), ensure_ascii=False))
            except OSError:
                pass

    def remember(self):
        try:
            LAST.parent.mkdir(parents=True, exist_ok=True)
            LAST.write_text(str(self.page.relative_to(self.base)), encoding="utf-8")
        except OSError:
            pass

    def refresh_lists(self, *_):
        if not self.notebook:
            return False
        books, sections = notes.notebooks(self.base), notes.sections(self.notebook)
        self.books.handler_block(self.books_signal)
        if books != self.shown_books:
            self.shown_books = books
            self.books.remove_all()
            for book in books:
                self.books.append(str(book), book.name)
            self.books.append("ny", T("Ny anteckningsbok …"))
        self.books.set_active_id(str(self.notebook))
        self.books.handler_unblock(self.books_signal)
        tabs = self.tabs.get_children()
        if [tab.section for tab in tabs] != sections:
            self.fill_sections(sections)
        for tab in tabs:
            if tab.section == self.section:  # Kept, so the keyboard stays on it.
                tab.set_active(True)
        self.fill_pages()
        return False

    def fill_sections(self, sections):
        for old in self.tabs.get_children():
            old.destroy()
        group = None
        for section in sections:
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

    def fill_pages(self, *_):
        """The pages of the section, or those that match the search. Every page is read for a search,
        in a worker, so the window never waits for the disk; the list stays until the answer comes."""
        query = self.search.get_text().strip()
        if not query:
            self.looking = None
            self.show_pages([(page, "", "") for page in notes.pages(self.section)] if self.section else [])
            return
        wanted = self.looking = [query]

        def found(hits):
            if self.looking is wanted:  # Not after another letter, or once the window has closed.
                self.looking = None
                self.show_pages([(hit.page, notes.where(self.base, hit.page), hit.line) for hit in hits], query)
                if self.enter:
                    self.open_first_hit()
        run_async(lambda: notes.search(self.base, query), found, lambda err: self.status.set_text(str(err)))

    def show_pages(self, entries, query=""):
        if self.listed == (entries, query):  # The same pages: only another one is open.
            self.list.select_row(next((row for row in self.list.get_children()
                                       if getattr(row, "note", None) == self.page), None))
            return
        self.listed = entries, query
        for old in self.list.get_children():
            old.destroy()
        if query and not entries:
            self.list.add(Gtk.Label(label=T("Inga träffar"), margin=16))
            self.list.show_all()
        self.rest = iter(entries)
        if self.add_rows(self.rest):
            GLib.idle_add(self.add_rows, self.rest)

    def add_rows(self, rest):
        """ROWS more in the side list: those that show at once, the others when nothing else waits."""
        if rest is not self.rest:
            return False  # Another list has taken its place.
        added = 0
        for page, place, line in islice(rest, ROWS):
            row = Gtk.ListBoxRow()
            row.note = page
            lines = box(True, space=1)
            lines.set_margin_top(8)
            lines.set_margin_bottom(8)
            add(lines, label(notes.title(page), limit=18))
            for extra in (place, line):
                if extra:
                    add(lines, label(extra, "small", 22))
            row.add(lines)
            self.list.add(row)
            row.show_all()
            if page == self.page:
                self.list.select_row(row)
            added += 1
        return added == ROWS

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
        """Enter in the search. The answer may still be on its way, and then it waits for it."""
        query = self.search.get_text().strip()
        self.enter = bool(query) and (self.looking is not None or self.listed[1] != query)
        if self.enter:
            self.fill_pages()
            return
        row = self.list.get_row_at_index(0)
        if hasattr(row, "note"):
            self.open(row.note)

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
        self.page = self.rings.page = new
        self.heading.set_text(new.stem)
        self.set_title(f"{new.stem}  ·  {T('Anteckningar')}")
        self.remember()
        self.fill_pages()
        return False

    def changed(self, _buffer):
        if self.loading:
            return
        self.dirty, self.used = True, time.monotonic()
        if self.state != "Ändrad":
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
        if self.page and self.dirty:
            try:
                text = self.contents()
                notes.save(self.page, text)
                self.dirty = False
                self.rings.saved(text)
                self.rings.keep()
                self.update_meta("Sparad")
                self.tell()
            except OSError as err:
                self.update_meta("Kunde inte spara")
                self.status.set_text(str(err))
        return False

    def kept(self):
        """Save, before the page leaves the window. When it cannot be saved (a full disk, a folder that
        is gone), the person decides: nothing written disappears without a question."""
        self.flush()
        self.remember_place()
        if self.rings and not self.dirty:  # The sitting with this page is over.
            try:
                self.rings.over()
                self.rings.keep()
            except OSError:
                pass  # The page itself is saved, or asked about below.
        return not (self.page and self.dirty) or confirm(
            self, T("Sidan kunde inte sparas"), T("Det du skrev försvinner om du lämnar den nu."), "Lämna ändå")

    def update_meta(self, state=None):
        """Under the page's name: whether it is saved, and its words as of the last restyle()."""
        self.state = state or self.state
        if self.page:
            self.meta.set_text(T(self.state) + "  ·  " + T("{n} ord", n=sum(self.counts)))
            if state:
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
        if path.suffix and rings.place(path).exists():  # What it has been goes with it.
            try:
                Gio.File.new_for_path(str(rings.place(path))).trash(None)
            except GLib.Error:
                rings.place(path).unlink(missing_ok=True)
        if path == self.page:
            self.page = self.rings = None
            found = notes.pages(self.section)
            self.open(found[0] if found else notes.new_page(self.section))
        elif path == self.section:
            self.page = self.section = None
            sections = notes.sections(self.notebook) or [notes.new_section(self.notebook, T("Allmänt"))]
            self.open_section(sections[0])
        elif path == self.notebook:
            self.page = self.section = self.notebook = None
            self.start()  # The first notebook left, or a new one with the welcome page.
        else:
            self.refresh_lists()

    def page_menu(self, row, event=None):
        """A page in the list: a right-click on it (event), or Shift + F10 or the Menu key."""
        path = getattr(row, "note", None)
        if path is None:
            return False
        menu(self.list, [("Öppna", lambda: self.open(path)),
                         ("Byt namn", lambda: (self.open(path), self.heading.grab_focus())),
                         ("Visa i Utforskaren", lambda: launch(self, "klart", "files", str(path.parent))),
                         ("Ta bort sida", lambda: self.remove(path, "sidan"))], event, at=row)
        return True

    def section_menu(self, tab, event=None):
        section = tab.section
        menu(self.tabs, [("Byt namn", lambda: self.rename_folder(section, "Byt namn på avsnitt")),
                         ("Ta bort avsnitt", lambda: self.remove(section, "avsnittet"))], event, at=tab)
        return True

    def book_menu(self, event=None):
        """The notebook that is open: a right-click on its name, or Shift + F10 or the Menu key there."""
        book = self.notebook
        if book is None:
            return False
        menu(self.books, [("Byt namn", lambda: self.rename_folder(book, "Byt namn på anteckningsbok")),
                          ("Ta bort anteckningsbok", lambda: self.remove(book, "anteckningsboken"))], event, at=self.books)
        return True

    def rename_folder(self, folder, question):
        """A section or a notebook. The page that is open is saved first, and follows with it."""
        name = self.ask(question, folder.name)
        if not name:
            return
        self.flush()
        try:
            moved = notes.rename(folder, name)
        except (OSError, ValueError) as err:
            message(self, str(err))
            return
        if self.page and self.page.is_relative_to(folder):
            self.page = self.rings.page = moved / self.page.relative_to(folder)
            self.section, self.notebook = self.page.parent, self.page.parent.parent
            self.remember()
        self.refresh_lists()

    # ------------------------------------------------------------------ what it has been
    def show_layers(self):
        """Alt + ↑: the layers under the page (rings.py)."""
        if not self.page:
            return
        self.flush()
        if self.layers is None:
            import ringsview
            self.layers = ringsview.View(self, self.text.get_tag_table(), self.show_page, self.take_back)
            self.papers.add_named(self.layers, "rings")
        if self.layers.open(self.rings, self.contents()):
            self.papers.set_visible_child_name("rings")
        else:
            self.status.set_text(T("Det finns inget under sidan än. Det kommer av sig självt när du har skrivit ett tag."))

    def show_page(self):
        if self.papers.get_visible_child_name() != "rings":
            return
        try:
            self.rings.keep()  # A layer may have a new name, or be forgotten.
        except OSError as err:
            self.status.set_text(str(err))
        self.papers.set_visible_child_name("page")
        self.view.grab_focus()

    def take_back(self, text, at):
        """The page gets this text, at least as Ctrl + Z sees it: only what differs is changed."""
        now = self.contents()
        self.rings.over(now)  # So that this can be taken back tomorrow too.
        start = next((n for n, (a, b) in enumerate(zip(now, text)) if a != b), min(len(now), len(text)))
        end = next((n for n, (a, b) in enumerate(zip(reversed(now[start:]), reversed(text[start:]))) if a != b),
                   min(len(now), len(text)) - start)
        self.show_page()
        first, last = (self.text.get_iter_at_offset(self.in_buffer(place)) for place in (start, len(now) - end))
        self.text.begin_user_action()
        self.text.delete(first, last)
        self.text.insert(first, text[start:len(text) - end])
        self.text.end_user_action()
        self.text.place_cursor(self.text.get_iter_at_offset(self.in_buffer(at)))
        GLib.idle_add(self.to_cursor, self.page)

    def in_buffer(self, place):
        """A place in the page's text, counted with the pictures that are shown in it."""
        for n, char in enumerate(self.text.get_slice(*self.text.get_bounds(), True)):
            if char == OBJECT:
                place += n <= place
            elif n >= place:
                break
        return place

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
        if key == Gdk.KEY_equal and not state & ctrl and not self.text.get_has_selection():
            return self.answer()
        if key in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            start, end, _ = self.line_at_cursor()
            if notes.continuation(self.text.get_slice(start, end, True)) is None:
                return False
            if state & shift or key == Gdk.KEY_ISO_Left_Tab:
                self.replace_line(lambda line: line[2:] if line.startswith("  ") else line)
            else:
                self.replace_line(lambda line: "  " + line)
            return True
        if state == ctrl | shift and key == Gdk.KEY_z:
            return self.undo.redo() or True
        if state == Gdk.ModifierType.MOD1_MASK and key == Gdk.KEY_Up:
            self.show_layers()
            return True
        if state != ctrl:
            return False
        if key == Gdk.KEY_z:
            self.undo.undo()
        elif key == Gdk.KEY_b:
            self.wrap("**")
        elif key == Gdk.KEY_i:
            self.wrap("*")
        elif key == Gdk.KEY_l:
            self.replace_line(notes.toggle_check)
        elif key in (Gdk.KEY_1, Gdk.KEY_2, Gdk.KEY_3):
            self.replace_line(lambda line, n=key - Gdk.KEY_0: notes.heading(line, n))
        elif key == Gdk.KEY_d:
            self.sketch()
        elif key == Gdk.KEY_v:
            return self.paste_picture()
        else:
            return False
        return True

    def answer(self):
        """= after something that can be worked out is answered where it stands (sums.py)."""
        start, end, cursor = self.line_at_cursor()
        number, left = cursor.get_line(), self.text.get_slice(start, cursor, True)
        if self.fenced and self.fenced[min(number, len(self.fenced) - 1)]:
            return False
        lines = self.text.get_slice(*self.text.get_bounds(), True).replace(OBJECT, " ").split("\n")
        found = sums.here(lines, number, left)
        if not found:
            return False
        self.text.begin_user_action()
        self.text.insert_at_cursor("=" + found)
        self.text.end_user_action()
        return True

    # ------------------------------------------------------------------ drawn by hand
    def sketch(self, line=None):
        """Ctrl + D: a place to draw on, or the drawing on this line again (sketchpad.py, strokes.py)."""
        import sketchpad
        import strokes
        if not self.page or self.pad:
            return False
        here = self.text.get_iter_at_line(line) if line is not None else self.line_at_cursor()[0]
        number, found = here.get_line(), dict(notes.pictures(self.page, self.contents())).get(here.get_line())
        drawn = []
        if found:
            try:
                text = found.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                text = ""
            if not strokes.ours(text):
                return False
            drawn = strokes.read(text)
        elif line is not None:
            return False
        start, end, _cursor = self.line_at_cursor()
        if not found and self.text.get_slice(start, end, True).strip():  # Under the line that is there.
            self.text.place_cursor(end)
            self.text.insert_at_cursor("\n")
            number = end.get_line() + 1
        self.pad = sketchpad.Pad(drawn, lambda made, changed: self.sketched(found, made, changed))

        def place():
            at = self.text.get_iter_at_line(number)
            if not at.ends_line():
                at.forward_to_line_end()
            if found and self.text.get_iter_at_offset(at.get_offset() - 1).get_pixbuf() is not None:
                before = self.text.get_iter_at_offset(at.get_offset() - 1)
                self.text.delete(before, at)
                at = before
            self.anchor = self.text.create_child_anchor(at)
            self.view.add_child_at_anchor(self.pad, self.anchor)
        self.undo.unseen(place)
        self.pad.grab_focus()
        return True

    def sketched(self, path, made, changed):
        """The drawing is done: a picture beside the page, and a line that shows it."""
        import strokes
        if self.pad is None:
            return
        self.pad = None
        at = self.text.get_iter_at_child_anchor(self.anchor)
        number = at.get_line()

        def away():
            start = self.text.get_iter_at_child_anchor(self.anchor)
            end = start.copy()
            end.forward_char()
            self.text.delete(start, end)
        self.undo.unseen(away)
        new = path is None
        if made and changed or made and new:
            try:
                path = path or notes.picture_path(self.page, ".svg")
                notes.write_atomic(path, strokes.write(made))
            except OSError as err:
                self.status.set_text(T("Bilden kunde inte sparas: {err}", err=err))
                new = False
            if new:
                self.text.begin_user_action()
                self.text.insert(self.text.get_iter_at_line(number), notes.picture_link(self.page, path) + "\n")
                self.text.end_user_action()
        elif path and not made:  # Everything was taken away: the line goes, the picture stays for the layers.
            start, end = self.text.get_iter_at_line(number), self.text.get_iter_at_line(number)
            end.forward_line()
            self.text.delete(start, end)
            path = None
        if path:
            self.undo.unseen(lambda: self.show_picture(self.text.get_iter_at_line(number), path))
        after = self.text.get_iter_at_line(min(number + 1, self.text.get_line_count() - 1))
        self.text.place_cursor(after)
        self.view.grab_focus()

    def click(self, view, event):
        """A click on [ ] or [x] ticks the box, and a click on a drawing opens it again."""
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
        if line.endswith(OBJECT) and notes.IMAGE.fullmatch(line.replace(OBJECT, "").strip()):
            return self.sketch(where.get_line())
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
        pixbuf = None
        if path.suffix == ".svg":
            import sketchpad
            pixbuf = sketchpad.picture(path)  # Drawn here: in the text's own colour.
        try:
            pixbuf = pixbuf or GdkPixbuf.Pixbuf.new_from_file(str(path))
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
        elif key == Gdk.KEY_F11 and self.page:
            import stillpage
            stillpage.Still(self, self.view.grab_focus)
        elif state == ctrl and key == Gdk.KEY_s:
            self.flush()
        elif key == Gdk.KEY_Escape and self.search.has_focus():
            self.search.set_text("")
            self.view.grab_focus()
        elif (state, key) in ((0, Gdk.KEY_Menu), (shift, Gdk.KEY_F10)):  # The text and the name have GTK's own.
            focus = self.get_focus()
            if focus is not None and focus.is_ancestor(self.books):
                return self.book_menu()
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


def last(base):
    """The page that was open last, or None."""
    try:
        page = base / LAST.read_text(encoding="utf-8").strip()
        return page if page.is_file() and page.is_relative_to(base) else None
    except (OSError, ValueError):
        return None


def left_at(name, place, base=None):
    """Another computer at home was last in this page, here. Anteckningar opens there next (Samma bord)."""
    base = base or notes.root(HOME)
    try:
        page = base / name
        text = notes.load(page)
        before = text[:place].split("\n")
        place += sum(line < len(before) - 1 for line, _picture in notes.pictures(page, text))  # A picture counts as a letter in the window.
        kept = places()
        kept.pop(name, None)
        kept[name] = place
        PLACES.parent.mkdir(parents=True, exist_ok=True)
        notes.write_atomic(PLACES, json.dumps(dict(list(kept.items())[-KEPT:]), ensure_ascii=False))
        LAST.parent.mkdir(parents=True, exist_ok=True)
        LAST.write_text(name, encoding="utf-8")
    except (OSError, ValueError):
        pass


def places():
    """{page: where in it the cursor was}."""
    try:
        found = json.loads(PLACES.read_text(encoding="utf-8"))
        return {str(page): max(0, int(where)) for page, where in found.items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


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
