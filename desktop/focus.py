"""Focus mode, KLART's only window mode. No GTK, so the rules can be tested anywhere.

One program is in front at a time. When a window comes to the front, windows of other
programs go to the shelf. Windows of the same program stay, because dialogs and file
pickers are separate windows of the program that opened them. A program's first window
is maximized, so it fills the screen beside the shelf.

A window only needs is_active, is_minimized, is_skip_tasklist, get_class_ids,
set_minimized and set_maximized, which libxfce4windowing provides.
"""

# Small helper windows that float above the program in front instead of replacing it.
EXEMPT = frozenset({"se.klart.Scratch", "lxpolkit", "lxsession"})


def app_id(window):
    """The program a window belongs to. Empty when the compositor does not say."""
    try:
        ids = window.get_class_ids() or ()
    except (AttributeError, TypeError):
        return ""
    return next((i for i in ids if i), "")


def normal(window):
    return not window.is_skip_tasklist() and app_id(window) not in EXEMPT


def attempt(call, *args):
    """The compositor may refuse a request, for example for a window that is closing."""
    try:
        call(*args)
        return True
    except Exception:  # GLib.Error from libxfce4windowing; the shelf must keep working.
        return False


def same_program(a, b):
    if a is b:
        return True
    first = app_id(a)
    return bool(first) and first == app_id(b)


class Focus:
    """Decides which windows to minimize, maximize and restore. activate(window) is injected."""

    def __init__(self, activate):
        self.activate = activate
        self.recent = []  # Windows that have been in front, most recent first.
        self.fresh = set()  # Opened but not yet in front once.

    def opened(self, window):
        if normal(window):
            self.fresh.add(window)

    def front(self, window, windows):
        """window became active. Returns the windows that were sent to the shelf."""
        if not normal(window) or window.is_minimized():
            return []
        if window in self.recent:
            self.recent.remove(window)
        self.recent.insert(0, window)
        visible = [w for w in windows if w is not window and normal(w) and not w.is_minimized()]
        if window in self.fresh:
            self.fresh.discard(window)
            if not any(same_program(window, w) for w in visible):
                attempt(window.set_maximized, True)
        return [w for w in visible if not same_program(window, w) and attempt(w.set_minimized, True)]

    def closed(self, window, windows):
        """Bring back the most recent window when the last one in front closes."""
        was_front = bool(self.recent) and self.recent[0] is window
        self.forget(window)
        alive = [w for w in windows if w is not window]
        if not was_front or any(normal(w) and not w.is_minimized() for w in alive):
            return None
        return self.restore(next((w for w in self.recent if w in alive), None))

    def forget(self, window):
        self.fresh.discard(window)
        if window in self.recent:
            self.recent.remove(window)

    def restore(self, window):
        if window is None:
            return None
        attempt(window.set_minimized, False)
        attempt(self.activate, window)
        return window

    def waiting(self, windows):
        """Shelf order: most recently used first, then windows never in front."""
        shelf = [w for w in windows if normal(w) and w.is_minimized()]
        rank = {w: n for n, w in enumerate(self.recent)}
        return sorted(shelf, key=lambda w: rank.get(w, len(rank)))

    def cycle(self, windows, step=1):
        """Alt+Tab: the most recent window on the shelf. Shift goes to the oldest instead."""
        shelf = self.waiting(windows)
        if not shelf:
            return None
        return self.restore(shelf[0] if step > 0 else shelf[-1])
