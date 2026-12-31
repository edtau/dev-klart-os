"""The tabs of Utforskaren and Terminal, in the window's header instead of a row of their own.

A Gtk.Notebook keeps the pages and their order, with its own row of tabs never shown. This draws them:
the tab in front is the place itself, a folder's path or a page's name, and the others are quiet names.
With one page there is only the place, in the middle of the window, as if there were no tabs.

Nothing is ever cut through a letter. The place in front goes before all else: + gives up its room first,
then the other names, whole ones, and a number says how many and opens the list of them. A place still
too long gives up the program's name, then the folders before the last one for a …, and last the end
of its own name, which then has it all as its tooltip.
"""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, add, box, button, label, mark, menu
from gi.repository import Gdk, GLib, Gtk, Pango

NAME = 17  # Letters of a name before it is cut. A shorter one always shows whole.
ENOUGH = 96  # So much of a long folder's name is worth more than the … before it.
GAP = 2
DRAG = 12  # Pixels before a press on a tab is a move and not a click.


def natural(widget):
    return widget.get_preferred_width()[1] if widget.get_visible() else 0


class Line(Gtk.Box):
    """Widgets in a row that decides itself which of them there is room for (lay, from the left)."""
    least = 24  # It never holds a window open wider than this.

    def __init__(self):
        super().__init__(spacing=GAP)

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.CONSTANT_SIZE

    def do_get_preferred_width(self):
        wide = self.whole()
        return min(self.least, wide), wide

    def do_get_preferred_width_for_height(self, _height):
        return self.do_get_preferred_width()

    def do_draw(self, context):
        """Only what is in it: a row without a surface of its own."""
        for widget in self.get_children():
            self.propagate_draw(widget, context)
        return False

    def whole(self):
        """As wide as all of it."""
        return self.long([w for w in self.get_children() if w.get_visible()])

    @staticmethod
    def long(widgets):
        return sum(natural(w) for w in widgets) + GAP * max(0, len(widgets) - 1)

    def lay(self, area, widgets, start=None):
        """These, one after the other, each as wide as it wants while there is room; the rest are away."""
        at, end = area.x if start is None else start, area.x + area.width
        for widget in self.get_children():
            if widget not in widgets:
                widget.set_child_visible(False)
        for widget in widgets:
            here = Gdk.Rectangle()
            here.x, here.y, here.width, here.height = at, area.y, max(1, min(natural(widget), end - at)), area.height
            widget.set_child_visible(True)
            widget.size_allocate(here)
            at += here.width + GAP


class Place(Line):
    """What a tab in front says: maybe the way there, the name, and maybe which program it is."""

    def __init__(self, name=None, app=None):
        super().__init__()
        self.before, self.fold, self.name, self.full = [], [], None, None
        self.app = mark(label("·  " + app, raw=True), "app-name") if app else None
        if name is not None:
            self.name = add(self, name)
        if app:
            self.pack_end(self.app, False, False, 0)

    def path(self, parts, fold, full):
        """A folder's way: parts are the rows of widgets from the first folder to the last, fold what
        stands for those there is no room for."""
        for old in [w for w in self.get_children() if w is not self.app]:
            old.destroy()
        self.fold, self.before, self.full = [fold], parts[:-1], full
        *lead, self.name = parts[-1]
        self.lead = lead
        for widget in (fold, *(w for part in parts for w in part)):
            add(self, widget)
        self.show_all()

    def whole(self):
        return self.long([w for w in self.get_children() if w.get_visible() and w not in self.fold])

    def fitting(self, room):
        """The widgets for so much room."""
        if self.name is None:
            return []  # Not read yet.
        lead = self.lead if self.before else []
        app = [self.app] if self.app is not None and self.app.get_visible() else []
        way = [w for part in self.before for w in part]
        for widgets in ([*way, *lead, self.name, *app], [*way, *lead, self.name]):
            if self.long(widgets) <= room:
                return widgets
        for away in range(1, len(self.before)):
            widgets = [*self.fold, *(w for part in self.before[away:] for w in part), *lead, self.name]
            if self.long(widgets) <= room:
                return widgets
        if self.before:
            widgets = [*self.fold, *lead, self.name]
            if self.long(widgets) - natural(self.name) + min(natural(self.name), ENOUGH) <= room:
                return widgets
        return [self.name]

    def do_size_allocate(self, area):
        self.set_allocation(area)
        widgets = self.fitting(area.width)
        self.lay(area, widgets)
        # The whole of it as a tooltip, only when something is away or cut: else it says nothing new.
        short, full = self.long(widgets) > area.width or any(w not in widgets for part in self.before for w in part), self.full
        if isinstance(self.name, Gtk.Label):
            full, letters = self.name.get_text(), self.name.get_max_width_chars()
            short = short or 0 < letters < len(full)
        if full is not None and self.name.get_tooltip_text() != (full if short else None):
            self.name.set_tooltip_text(full if short else None)


def program_names(widget):
    """The labels that say which program it is ("·  Utforskaren"): not beside tabs."""
    if isinstance(widget, Gtk.Label):
        return [widget] if widget.get_style_context().has_class("app-name") else []
    found = []
    if isinstance(widget, Gtk.Container):
        widget.forall(lambda child: found.extend(program_names(child)))
    return found


class Head(Gtk.Box):
    """One tab: its name while another is in front, else its place and ×."""

    def __init__(self, page, title, place, show, close):
        super().__init__()
        mark(self, "tab")
        self.page = page
        self.name = add(self, mark(Gtk.Button(focus_on_click=False), "flat"))
        inner = box(space=5)
        self.dot = add(inner, label("●", "done-dot", raw=True))
        self.dot.get_accessible().set_name(T("Klart"))
        self.dot.set_no_show_all(True)
        self.caption = add(inner, label("", limit=NAME, raw=True))
        self.name.add(inner)
        self.name.connect("clicked", lambda *_: show(page))
        self.name.connect("button-press-event", lambda _b, event: event.button == 2 and (close(page) or True))
        self.place = add(self, box(), True)
        if place is not None:
            add(self.place, place, True)
        self.shut = add(self, button("Stäng flik", lambda: close(page), glyph="×"))
        self.shut.set_focus_on_click(False)
        self.rename(title)
        self.show_all()
        for part in (self.name, self.place, self.shut):
            part.set_no_show_all(True)

    def rename(self, title):
        self.caption.set_text(title)
        long = len(title) > NAME
        self.caption.set_ellipsize(Pango.EllipsizeMode.END if long else Pango.EllipsizeMode.NONE)
        self.caption.set_width_chars(NAME if long else -1)
        self.name.set_tooltip_text(title)
        self.name.get_accessible().set_name(title)

    def stand(self, front, tabs):
        """In front or not, and with others beside it or alone."""
        mark(self, "front", front and tabs)
        self.name.set_visible(tabs and not front)
        self.place.set_visible(front)
        self.shut.set_visible(tabs and front)
        for name in program_names(self.place):
            name.set_no_show_all(True)
            name.set_visible(not tabs)


class TabStrip(Line):
    """The middle of a CombinedHeader. close(page) closes a tab, plus is a button after the last one."""
    least = 60

    def __init__(self, book, close, plus=None):
        super().__init__()
        self.book, self.close, self.plus, self.front = book, close, plus, None
        self.held, self.moving, self.first = None, False, 0
        mark(self, "strip")
        self.set_hexpand(True)
        book.set_show_tabs(False)
        self.rest, self.away = add(self, mark(button("", self.others, glyph="1 ▾", raw=True), "count")), 0
        self.rest.get_child().set_width_chars(3)  # As wide with any number.
        if plus is not None:
            add(self, plus)
        for part in (self.rest, plus):
            if part is not None:
                part.show_all()
                part.set_no_show_all(True)
        self.connect("destroy", lambda *_: [head.destroy() for head in self.heads().values()])  # GTK keeps the buttons.
        book.connect("switch-page", self.switched)
        for signal in ("page-added", "page-removed", "page-reordered"):
            book.connect(signal, lambda *_: self.arrange())
        self.drag = Gtk.GestureDrag(widget=self, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        self.drag.connect("drag-begin", self.press)
        self.drag.connect("drag-update", self.pull)
        self.drag.connect("drag-end", lambda *_: setattr(self, "held", None))

    def row(self):
        """The tabs in order."""
        return [child for child in self.get_children() if isinstance(child, Head)]

    def heads(self):
        return {head.page: head for head in self.row()}

    def tab(self, page, title, place):
        """The tab of a page that is about to be put in the notebook."""
        head = add(self, Head(page, title, place, self.go, self.close))
        page.connect("destroy", lambda *_: head.destroy())
        return head

    def go(self, page):
        self.book.set_current_page(self.book.page_num(page))

    def others(self):
        """The tabs there is no room for, in a list."""
        menu(self.rest, [(head.name.get_tooltip_text(), lambda page=head.page: self.go(page))
                         for head in self.row() if not head.get_child_visible()], at=self.rest)

    def switched(self, _book, page, _number):
        self.front = page
        self.arrange()

    def arrange(self):
        pages, heads = self.book.get_children(), self.heads()
        tabs = len(pages) > 1
        for place, page in enumerate(pages):
            if page in heads:
                self.reorder_child(heads[page], place)
                heads[page].stand(page is self.front, tabs)
        mark(self, "tabs", tabs)

    # ------------------------------------------------------------ what there is room for
    def whole(self):
        return self.long([w for w in self.get_children() if w.get_visible() and w is not self.rest])

    def do_size_allocate(self, area):
        self.set_allocation(area)
        row = self.row()
        front = next((head for head in row if head.page is self.front), None)
        if front is None:
            self.lay(area, [])
        elif len(row) == 1:
            self.alone(area, front)
        else:
            self.beside(area, row, row.index(front))

    def alone(self, area, head):
        """The place in the middle of the window, and + after it when both have room."""
        bar = self.get_ancestor(Gtk.HeaderBar)
        whole = bar.get_allocation() if bar is not None else area
        wide = min(natural(head), area.width)
        widgets, end = [head], wide
        if self.plus is not None and wide + GAP + natural(self.plus) <= area.width:
            widgets, end = [head, self.plus], wide + GAP + natural(self.plus)
        middle = whole.x + (whole.width - wide) // 2
        self.lay(area, widgets, max(area.x, min(middle, area.x + area.width - end)))

    def beside(self, area, row, front):
        """The one in front whole, then as many of its neighbours as there is room for, whole ones."""
        plus = [self.plus] if self.plus is not None else []
        if self.long([*row, *plus]) <= area.width:
            self.first = 0
            return self.lay(area, [*row, *plus])
        if self.long([row[front], self.rest, *plus]) > area.width:
            plus = []
        room = area.width - self.long([self.rest, *plus]) - GAP
        # As when they scrolled: the names stand still while the one in front is among them.
        first, last = min(self.first, front), front
        while first < front and self.long(row[first:front + 1]) > room:
            first += 1
        while last + 1 < len(row) and self.long(row[first:last + 2]) <= room:
            last += 1
        while first and self.long(row[first - 1:last + 1]) <= room:
            first -= 1
        self.first = first
        GLib.idle_add(self.count, len(row) - (last + 1 - first))  # Not while GTK gives out sizes.
        here = Gdk.Rectangle()
        here.x, here.y, here.width, here.height = area.x, area.y, max(1, room), area.height
        shown = row[first:last + 1]
        at = area.x + min(self.long(shown), room) + GAP
        self.lay(area, [self.rest, *plus], at)
        for head in shown:
            here.width = max(1, min(natural(head), area.x + room - here.x))
            head.set_child_visible(True)
            head.size_allocate(here)
            here.x += here.width + GAP

    def count(self, away):
        """How many tabs have no room, on the button that lists them."""
        if away != self.away:
            self.away = away
            self.rest.set_label(f"{away} ▾")
            said = T("{count} flikar till", count=away) if away > 1 else T("1 flik till")
            self.rest.set_tooltip_text(said)
            self.rest.get_accessible().set_name(said)
        return False

    # ------------------------------------------------------------ moved with the mouse
    def spans(self):
        """[(head, from, to)] as they will stand: a move is not laid out before the next one is asked for."""
        out, at = [], 0
        for head in self.row():
            if head.get_child_visible():
                wide = head.get_allocated_width()
                out.append((head, at, at + wide))
                at += wide + GAP
        return out

    def press(self, gesture, x, _y):
        self.moving = False
        self.held = next((head for head, start, end in self.spans() if start <= x < end), None)
        if self.book.get_n_pages() < 2:
            self.held = None  # Alone it is the header: it moves the window.

    def pull(self, gesture, dx, _dy):
        if self.held is None or not self.moving and abs(dx) < DRAG:
            return
        if not self.moving:
            self.moving = True
            gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        _found, x, _y = gesture.get_start_point()
        spans = self.spans()
        here = next(n for n, (head, _start, _end) in enumerate(spans) if head is self.held)
        _held, start, end = spans[here]
        # Past a neighbour only when the pointer is still on the tab after the two have changed places.
        if here + 1 < len(spans) and x + dx >= max(end, start + spans[here + 1][2] - spans[here + 1][1]):
            self.book.reorder_child(self.held.page, self.book.page_num(spans[here + 1][0].page))
        elif here and x + dx < min(start, spans[here - 1][1] + end - start):
            self.book.reorder_child(self.held.page, self.book.page_num(spans[here - 1][0].page))
