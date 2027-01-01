"""Drag and drop of files and folders: out of a folder in Utforskaren, and into folders, the side panel,
the path, the tabs, Papperskorgen and the terminal. To and from other programs too, as text/uri-list.

What a drop does is model.drop_action: the same disk moves, another disk copies, Ctrl copies, Shift moves,
and what comes from another program is copied. While something is held, a small note follows the pointer and
says what would happen, so nothing in the window moves.
"""
from pathlib import Path

# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, add, box, label, mark, place_titles
from gi.repository import Gtk, Gdk, GLib
from model import COPY, MOVE, TRASH, drop_action

TARGETS = [Gtk.TargetEntry.new("text/uri-list", 0, 0)]
ACTIONS = {COPY: Gdk.DragAction.COPY, MOVE: Gdk.DragAction.MOVE, TRASH: Gdk.DragAction.MOVE}
CTRL, SHIFT = Gdk.ModifierType.CONTROL_MASK, Gdk.ModifierType.SHIFT_MASK
LINGER = 600  # Milliseconds over a tab before it comes to the front.
EDGE, STEP = 32, 24  # So near the top or the bottom of a long folder it scrolls, so much at a time.


class Held:
    """What KLART's own window is dragging now. Another program's files are known only when they are dropped."""
    now = None

    def __init__(self, paths):
        self.paths = paths
        self.note = mark(box(True), "drag-note")
        name = place_titles().get(paths[0], paths[0].name) if len(paths) == 1 else T("{n} objekt", n=len(paths))
        add(self.note, label(name, "drag-name", limit=32, raw=True))
        self.what = add(self.note, label("", "small", limit=40, raw=True))
        self.what.set_width_chars(24)  # As wide whatever it says: the note stands still.
        self.what.set_xalign(0)
        self.note.show_all()

    def say(self, action, place):
        words = {COPY: "Kopiera till {place}", MOVE: "Flytta till {place}", TRASH: "Flytta till papperskorgen"}
        self.what.set_text(T(words[action], place=called(place)) if action else "")


def called(folder):
    """A folder by the name the person knows."""
    return "" if folder in (None, TRASH) else place_titles().get(folder, folder.name or "/")


def local_paths(data):
    """The files in what was dropped. A link or a picture from the web is not one."""
    found = []
    for uri in data.get_uris() or ():
        try:
            path, _host = GLib.filename_from_uri(uri)
        except GLib.Error:
            continue
        found.append(Path(path))
    return tuple(found)


class Source:
    """Files and folders taken out of a view (Gtk.IconView or Gtk.TreeView). GTK's own way takes one row and
    unmarks the others at the press; here everything that is marked comes along."""

    def __init__(self, view, chosen):
        self.view, self.chosen, self.pressed = view, chosen, None  # chosen(): the marked paths.
        view.connect("button-press-event", self.press)
        view.connect("motion-notify-event", self.motion)
        view.connect("button-release-event", self.release)
        view.connect("drag-data-get", lambda _v, _c, data, *_: Held.now and data.set_uris([path.as_uri() for path in Held.now.paths]))
        view.connect("drag-end", self.end)

    def hit(self, event):
        found = self.view.get_path_at_pos(int(event.x), int(event.y))
        return found[0] if isinstance(found, tuple) else found

    def marks(self):
        """(is this one marked, mark it, unmark it, unmark all) for the two kinds of view."""
        owner = self.view.get_selection() if isinstance(self.view, Gtk.TreeView) else self.view
        return owner.path_is_selected, owner.select_path, owner.unselect_path, owner.unselect_all

    def press(self, _view, event):
        self.pressed = None
        if event.button != 1 or event.type != Gdk.EventType.BUTTON_PRESS:
            return False
        hit = self.hit(event)
        if hit is None:
            return False  # Empty space: the view marks what the pointer is pulled over.
        keys = event.state & (CTRL | SHIFT)
        # One of the marked: wait with what a click does, they may all be on their way.
        waits = self.marks()[0](hit) and (keys == CTRL or not keys and len(self.chosen()) > 1)
        self.pressed = event.x, event.y, hit, keys, waits
        if waits:
            self.view.grab_focus()
        return waits

    def motion(self, view, event):
        if self.pressed is None:
            return False
        if not event.state & Gdk.ModifierType.BUTTON1_MASK:
            self.pressed = None
            return False
        x, y, hit, _keys, _waits = self.pressed
        if not view.drag_check_threshold(int(x), int(y), int(event.x), int(event.y)):
            return False
        self.pressed = None
        if not self.marks()[0](hit):  # Ctrl took the mark away at the press.
            self.marks()[1](hit)
        paths = self.chosen()
        if not paths:
            return False
        Held.now = Held(paths)
        context = view.drag_begin_with_coordinates(Gtk.TargetList.new(TARGETS), Gdk.DragAction.COPY | Gdk.DragAction.MOVE, 1, event, -1, -1)
        if context is None:
            Held.now = None
            return False
        Gtk.drag_set_icon_widget(context, Held.now.note, 0, 0)  # Wayfire knows no distance to the pointer: klart.css has it.
        return True

    def release(self, view, event):
        """A click after all, on one of several marked."""
        pressed, self.pressed = self.pressed, None
        if pressed is None or event.button != 1 or not pressed[4]:
            return False
        _marked, choose, leave, clear = self.marks()
        if pressed[3] == CTRL:
            leave(pressed[2])
        elif isinstance(view, Gtk.TreeView):
            view.set_cursor(pressed[2])
        else:
            clear()
            view.set_cursor(pressed[2], None, False)
            choose(pressed[2])
        return False

    def end(self, *_):
        Held.now = None


class Target:
    """A widget that takes files. where(x, y) is the folder there, TRASH or None; show(place or None) marks it;
    take(paths, place, action) does it. arrive() is for what comes to the front when something is held over it,
    a tab. scrolls is the adjustment of a long folder."""

    def __init__(self, widget, where, take, show=None, arrive=None, scrolls=None):
        self.widget, self.where, self.take, self.arrive, self.scrolls = widget, where, take, arrive, scrolls
        self.show = show or (lambda place: mark(widget, "drop", place is not None))
        self.waiting, self.timer, self.step = None, 0, 0  # (place, action) for a drop on its way.
        widget.drag_dest_set(0, TARGETS, Gdk.DragAction.COPY | Gdk.DragAction.MOVE)
        widget.connect("drag-motion", self.motion)
        widget.connect("drag-leave", self.leave)
        widget.connect("drag-drop", self.drop)
        widget.connect("drag-data-received", self.received)
        widget.connect("destroy", self.still)

    def asked(self, context, x, y):
        """(the place under the pointer, what a drop there does)."""
        place = self.where(x, y)
        if place is None or self.widget.drag_dest_find_target(context, None) is None:
            return None, None
        keys = Gdk.Keymap.get_for_display(self.widget.get_display()).get_modifier_state()
        held = Held.now
        action = drop_action(held and held.paths, place, bool(keys & CTRL), bool(keys & SHIFT), place_titles())
        if action and not context.get_actions() & ACTIONS[action]:
            action = COPY if action == MOVE and context.get_actions() & Gdk.DragAction.COPY else None
        return (place, action) if action else (None, None)

    def motion(self, _widget, context, x, y, time):
        place, action = self.asked(context, x, y)
        self.show(place)
        self.over(y)
        if Held.now:
            Held.now.say(action, place)
        Gdk.drag_status(context, ACTIONS[action] if action else 0, time)
        return True

    def over(self, y):
        """A tab held over long enough, or the edge of a folder that has more to show."""
        if self.scrolls is not None:
            high = self.widget.get_allocated_height()
            self.step = -STEP if y < EDGE else STEP if y > high - EDGE else 0
            if self.step and not self.timer:
                self.timer = GLib.timeout_add(60, self.scroll)
        elif self.arrive is not None and not self.timer:
            self.timer = GLib.timeout_add(LINGER, self.arrived)

    def scroll(self):
        if not self.step:
            self.timer = 0
            return False
        self.scrolls.set_value(self.scrolls.get_value() + self.step)
        return True

    def arrived(self):
        self.timer = 0
        self.arrive()
        return False

    def still(self, *_):
        self.step = 0
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def leave(self, *_):
        self.still()
        self.show(None)
        if Held.now:
            Held.now.say(None, None)

    def drop(self, widget, context, x, y, time):
        self.waiting = self.asked(context, x, y)
        self.show(None)
        if self.waiting[1] is None:
            Gtk.drag_finish(context, False, False, time)
            return True
        widget.drag_get_data(context, widget.drag_dest_find_target(context, None), time)
        return True

    def received(self, _widget, context, _x, _y, data, _info, time):
        (place, action), self.waiting = self.waiting or (None, None), None
        paths = local_paths(data) if action else ()
        # Never "delete the original": a move is done here, whole, or not at all.
        Gtk.drag_finish(context, bool(paths), False, time)
        if paths:
            self.take(paths, place, action)
