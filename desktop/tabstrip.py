"""The tabs of Utforskaren and Terminal, in the window's header instead of a row of their own.

A Gtk.Notebook keeps the pages and their order, with its own row of tabs never shown. This draws them:
the tab in front is the place itself, a folder's path or a page's name, and the others are quiet names.
With one page there is only the place, in the middle of the header, as if there were no tabs. When they
do not all fit the names scroll, and the one in front stays in view.
"""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, add, box, button, label, mark
from gi.repository import GLib, Gtk, Pango

NAME = 17  # Letters of a name before it is cut. A shorter one always shows whole: the names scroll instead.
PLACE = 90  # And this much of the place in front, from its end.
DRAG = 12  # Pixels before a press on a tab is a move and not a click.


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
        self.place.set_size_request(PLACE if tabs else -1, -1)
        self.shut.set_visible(tabs and front)
        for name in program_names(self.place):
            name.set_no_show_all(True)
            name.set_visible(not tabs)


class TabStrip(Gtk.Box):
    """The middle of a CombinedHeader. close(page) closes a tab, plus is a button after the last one."""

    def __init__(self, book, close, plus=None):
        super().__init__()
        self.book, self.close, self.plus, self.front = book, close, plus, None
        self.held, self.moving = None, False
        book.set_show_tabs(False)
        self.scroller = add(self, Gtk.ScrolledWindow(propagate_natural_width=True, min_content_width=60), True)
        self.row = box(space=2)
        self.scroller.add(self.row)
        if plus is not None:
            add(self, plus)
            plus.show_all()
            plus.set_no_show_all(True)
        self.connect("destroy", lambda *_: self.row.destroy())  # As in notesapp: GTK keeps the buttons.
        book.connect("switch-page", self.switched)
        for signal in ("page-added", "page-removed", "page-reordered"):
            book.connect(signal, lambda *_: self.arrange())
        for widget in (self.row, self.scroller):
            widget.connect("size-allocate", lambda *_: GLib.idle_add(self.reveal))
        self.drag = Gtk.GestureDrag(widget=self.row, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        self.drag.connect("drag-begin", self.press)
        self.drag.connect("drag-update", self.pull)
        self.drag.connect("drag-end", lambda *_: setattr(self, "held", None))

    def heads(self):
        return {head.page: head for head in self.row.get_children()}

    def tab(self, page, title, place):
        """The tab of a page that is about to be put in the notebook."""
        head = add(self.row, Head(page, title, place, self.go, self.close))
        page.connect("destroy", lambda *_: head.destroy())
        return head

    def go(self, page):
        self.book.set_current_page(self.book.page_num(page))

    def switched(self, _book, page, _number):
        self.front = page
        self.arrange()

    def arrange(self):
        pages, heads = self.book.get_children(), self.heads()
        tabs = len(pages) > 1
        for place, page in enumerate(pages):
            if page in heads:
                self.row.reorder_child(heads[page], place)
                heads[page].stand(page is self.front, tabs)
        mark(self, "tabs", tabs)
        # Alone the place stands in the middle and gives way in a narrow window. Tabs begin at the left.
        self.scroller.set_policy(Gtk.PolicyType.EXTERNAL if tabs else Gtk.PolicyType.NEVER, Gtk.PolicyType.NEVER)
        self.set_hexpand(tabs)
        self.set_halign(Gtk.Align.START if tabs else Gtk.Align.CENTER)
        if self.plus is not None:
            self.plus.set_visible(tabs)

    def reveal(self):
        """The tab in front in view; of one wider than there is room for, its end: the folder itself."""
        head = self.heads().get(self.front)
        if head is None or not head.get_mapped():
            return False
        area, view = head.get_allocation(), self.scroller.get_hadjustment()
        start, room = view.get_value(), view.get_page_size()
        view.set_value(max(min(start, area.x), area.x + area.width - room))
        return False

    # ------------------------------------------------------------ moved with the mouse
    def spans(self):
        """[(head, from, to)] as they will stand: a move is not laid out before the next one is asked for."""
        out, at = [], 0
        for head in self.row.get_children():
            wide = head.get_allocated_width()
            out.append((head, at, at + wide))
            at += wide + self.row.get_spacing()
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
            self.book.reorder_child(self.held.page, here + 1)
        elif here and x + dx < min(start, spans[here - 1][1] + end - start):
            self.book.reorder_child(self.held.page, here - 1)
