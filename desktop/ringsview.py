"""Årsringar in Anteckningar: the layers under the page, one behind the other (rings.py).

Alt + ↑ goes to what the page was before. The older layers look up behind the one you read, by their
names, and at the foot lies the page as it is now. What is not in it any more is lit. Enter takes the lit
paragraph back and nothing else, Ctrl + Enter the whole page as it was; both can be undone with Ctrl + Z.
"""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, add, box, confirm, label, mark, scroll
from gi.repository import Gdk, GLib, Gtk, Pango
import design
import notes
import rings

BEHIND = 3  # Layers that look up behind the one that is read.


class View(Gtk.Box):
    """Shown in place of the page. done() puts the page back; take(text, at) gives it a new text."""

    def __init__(self, owner, tags, done, take):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        mark(self, "rings")
        self.owner, self.done, self.take, self.rings, self.now, self.at, self.lit = owner, done, take, None, "", 0, 0
        self.set_border_width(design.CONTENT)
        self.old = add(self, box(True))
        card = add(self, box(True, cls="ring-card"), True)
        self.name = add(card, Gtk.Entry(has_frame=False))
        mark(self.name, "ring-name")
        self.name.get_accessible().set_name(T("Lagrets namn"))
        self.name.set_can_focus(False)
        self.name.connect("activate", lambda *_: self.named())
        self.name.connect("key-press-event", lambda _e, event: event.keyval == Gdk.KEY_Escape and self.named(False))
        self.text = Gtk.TextBuffer(tag_table=tags)
        self.view = Gtk.TextView(buffer=self.text, editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR,
                                 pixels_below_lines=3, pixels_inside_wrap=2, left_margin=28, right_margin=28,
                                 top_margin=6, bottom_margin=28)
        mark(self.view, "note")
        self.scroller = add(card, scroll(self.view, Gtk.PolicyType.NEVER), True)
        self.help = add(card, label("", "small"))
        self.help.set_margin_start(28)
        self.help.set_margin_bottom(design.VSPACE)
        self.new = add(self, box(True))
        self.view.connect("key-press-event", self.key)
        self.show_all()

    def open(self, page_rings, now):
        """The layers of a page that now reads so. False when there are none."""
        self.rings, self.now = page_rings, now
        if not page_rings.under(now):
            return False
        self.at, self.lit = len(page_rings.under(now)) - 1, 0
        self.draw()
        GLib.idle_add(self.view.grab_focus)
        return True

    @property
    def ring(self):
        return self.layers[self.at]

    def draw(self):
        self.layers = self.rings.under(self.now)
        if not self.layers:
            self.done()
            return
        self.at = max(0, min(self.at, len(self.layers) - 1))
        for place in (self.old, self.new):
            for child in place.get_children():
                child.destroy()
        behind = self.layers[max(0, self.at - BEHIND):self.at]
        for n, ring in enumerate(behind):
            self.strip(self.old, ring.name, self.at - len(behind) + n, len(behind) - n)
        for n, ring in enumerate(self.layers[self.at + 1:self.at + 2]):
            self.strip(self.new, ring.name, self.at + 1 + n, 0)
        self.strip(self.new, T("nu"), None, 0)
        self.name.set_text(self.ring.name)
        self.blocks = rings.struck(self.ring.text, self.now)
        self.lit = min(self.lit, max(0, len(self.blocks) - 1))
        self.text.set_text(self.ring.text)
        for tag, start, end in notes.spans(self.ring.text):
            self.text.apply_tag_by_name(tag, self.text.get_iter_at_offset(start), self.text.get_iter_at_offset(end))
        for n, (start, end) in enumerate(self.blocks):
            first, last = self.text.get_iter_at_line(start), self.text.get_iter_at_line(end - 1)
            last.forward_line()
            self.text.apply_tag_by_name("struck-here" if n == self.lit else "struck", first, last)
        keys = ["↑ ↓ " + T("bläddrar")]
        if self.blocks:
            keys.append("Enter " + T("tar tillbaka stycket") + (", ← → " + T("nästa") if len(self.blocks) > 1 else ""))
        keys += ["F2 " + T("byter namn"), "Delete " + T("glömmer"), "Esc " + T("tillbaka")]
        self.help.set_text("     ".join(keys))
        self.show_all()
        GLib.idle_add(self.to_lit)

    def strip(self, place, name, at, depth):
        """A layer's edge with its name. The deeper it lies, the narrower it is."""
        edge = Gtk.Button(label=name, can_focus=False)
        edge.get_child().set_xalign(0)
        edge.get_child().set_ellipsize(Pango.EllipsizeMode.END)
        mark(mark(edge, "ring-edge"), f"depth-{depth}" if at is not None else "ring-now")
        edge.set_margin_start(depth * design.CONTENT)
        edge.set_margin_end(depth * design.CONTENT)
        edge.connect("clicked", lambda *_: self.done() if at is None else self.go(at))
        add(place, edge)

    def to_lit(self):
        if self.rings and self.blocks and self.get_mapped():
            self.view.scroll_to_iter(self.text.get_iter_at_line(self.blocks[self.lit][0]), 0, True, 0, .35)
        return False

    def go(self, at):
        if at >= len(self.layers):
            self.done()  # Past the newest lies the page.
        elif at >= 0:
            self.at, self.lit = at, 0
            self.draw()

    def key(self, _view, event):
        state = event.state & Gtk.accelerator_get_default_mod_mask()
        key, ctrl = event.keyval, state == Gdk.ModifierType.CONTROL_MASK
        if key in (Gdk.KEY_Up, Gdk.KEY_Down):
            self.go(self.at + (1 if key == Gdk.KEY_Down else -1))
        elif key in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab) and self.blocks:
            self.lit = (self.lit + (-1 if key in (Gdk.KEY_Left, Gdk.KEY_ISO_Left_Tab) else 1)) % len(self.blocks)
            self.draw()
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and ctrl:
            self.take(self.ring.text, 0)
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if self.blocks:
                self.take(*rings.bring_back(self.ring.text, self.now, self.blocks[self.lit]))
        elif key == Gdk.KEY_F2:
            self.name.set_can_focus(True)
            self.name.grab_focus()
        elif key == Gdk.KEY_Delete:
            self.forget()
        elif key == Gdk.KEY_Escape:
            self.done()
        else:
            return False
        return True

    def named(self, kept=True):
        if kept:
            self.rings.name(self.ring, self.name.get_text())
        self.name.set_can_focus(False)
        self.draw()
        self.view.grab_focus()
        return True

    def forget(self):
        if confirm(self.owner, T("Glömma ”{name}”?", name=self.ring.name),
                   T("Lagret försvinner för alltid. Sidan som den är nu ändras inte."), "Glöm för alltid"):
            self.rings.forget(self.ring)
            self.at -= 1 if self.at else 0
            self.draw()
        self.view.grab_focus()
