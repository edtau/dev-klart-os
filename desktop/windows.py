"""Window order for Super + 1–9 and Alt + Tab. No GTK, so the rules can be tested anywhere.

Two orders are kept. Numbers follow the order windows opened, like a taskbar, so a window
keeps its number until it closes. Alt + Tab follows the most recently used order, so a quick
press goes back to the previous window.

A window only needs is_minimized, is_skip_tasklist, get_class_ids and set_minimized, which
libxfce4windowing provides.
"""
import re

# Small helper windows that float above the program in use. They get no number.
EXEMPT = frozenset({"se.klart.Scratch", "lxpolkit", "lxsession"})
NUMBERS = 9
# KLART's own windows that there is one of: choosing the page, the note or the setting in Sök goes to
# it already, so Sök does not list the window as well.
ONE_OF = frozenset({"se.klart.Workspace", "se.klart.Notes", "se.klart.AI"})
PARTS = re.compile(r"\s+[–—·-]\s+")


def app_id(window):
    """The program a window belongs to. Empty when the compositor does not say."""
    try:
        ids = window.get_class_ids() or ()
    except (AttributeError, TypeError):
        return ""
    return next((i for i in ids if i), "")


def normal(window):
    return not window.is_skip_tasklist() and app_id(window) not in EXEMPT


def titled(name):
    """(what the window shows, the program): "Budget.ods — LibreOffice Calc" -> its two halves. The
    program is the last part, and empty when the name has only one."""
    name = " ".join((name or "").split())
    last = None
    for last in PARTS.finditer(name):
        pass
    return (name[:last.start()], name[last.end():]) if last and last.start() else (name, "")


def attempt(call, *args):
    """The compositor may refuse a request, for example for a window that is closing."""
    try:
        call(*args)
        return True
    except Exception:  # GLib.Error from libxfce4windowing; switching must keep working.
        return False


def without(listed, selected, window):
    """Alt + Tab's row when a window in it has closed: (the rest, which of them is marked). The mark stays
    on its window, or goes to the one that takes the closed one's place."""
    if window not in listed:
        return listed, selected
    place = listed.index(window)
    rest = listed[:place] + listed[place + 1:]
    return rest, max(0, min(selected - (place < selected), len(rest) - 1))


class Order:
    """activate(window) is injected, so tests need no compositor."""

    def __init__(self, activate):
        self.activate = activate
        self.opening = []  # Opening order: the numbers.
        self.recent = []  # Most recently used first.

    def opened(self, window):
        if normal(window) and window not in self.opening:
            self.opening.append(window)

    def front(self, window):
        if not normal(window):
            return
        self.opened(window)
        if window in self.recent:
            self.recent.remove(window)
        self.recent.insert(0, window)

    def closed(self, window, windows):
        """Bring back the most recent window when every other window is minimized."""
        was_front = bool(self.recent) and self.recent[0] is window
        for order in (self.opening, self.recent):
            if window in order:
                order.remove(window)
        alive = [w for w in windows if w is not window and normal(w)]
        if not was_front or not alive or any(not w.is_minimized() for w in alive):
            return None
        return self.show(next((w for w in self.recent if w in alive), alive[0]))

    def alive(self, windows):
        for window in windows:
            self.opened(window)
        present = set(windows)
        return [w for w in self.opening if w in present and normal(w)]

    def numbered(self, windows):
        """{window: number} for the first nine windows in opening order."""
        return {w: n for n, w in enumerate(self.alive(windows)[:NUMBERS], 1)}

    def number(self, windows, n):
        listed = self.alive(windows)
        return listed[n - 1] if 1 <= n <= min(NUMBERS, len(listed)) else None

    def used(self, windows):
        """Alt + Tab order: most recently used first, then the rest in opening order."""
        listed = self.alive(windows)
        rank = {w: i for i, w in enumerate(self.recent)}
        return sorted(listed, key=lambda w: (rank.get(w, len(rank)), listed.index(w)))

    def start(self, windows, step):
        """Where Alt + Tab starts: the previous window, or the oldest with Shift."""
        listed = self.used(windows)
        if len(listed) < 2:
            return 0
        return 1 if step > 0 else len(listed) - 1

    def show(self, window):
        if window is None:
            return None
        if window.is_minimized():
            attempt(window.set_minimized, False)
        attempt(self.activate, window)
        return window
