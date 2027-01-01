"""Undan: what you do lies in front of you, and the rest steps aside by itself. Wayfire only.

The window in use stands in the middle. The one before it and the one after it look in from the left and
right edges, blurred, near enough to reach: Super + ← and Super + → bring them in, and the one that was in
the middle glides as far the other way. The others wait outside the screen. The order never changes by
itself, so the hand learns where things lie; a new window comes right after the one it was opened from.

Two things at once, to compare: Super + Shift + → puts the next one beside the one in the middle, until
you go on.

It is chosen in Inställningar → Fönster. Turned off, every window goes back to where it stood.
layout() and Line have the rules and need no screen. Aside asks Wayfire (compositor.py).
"""
import compositor

MIDDLE, EDGE, TOP = .64, .11, .045  # Parts of the screen: the window in use, each edge, the air above it.
LEAST = 760  # Points: a middle narrower than this is no longer a page.


def middle(screen):
    """(x, y, width, height) of the window in use."""
    left, top, wide, high = screen
    width = min(wide, max(LEAST, round(wide * MIDDLE)))
    height = round(high * (1 - 2 * TOP))
    return left + (wide - width) // 2, top + round(high * TOP), width, height


def edge(screen):
    """How much of a neighbour shows. Nothing where the middle takes the whole screen."""
    x, _y, _width, _height = middle(screen)
    return min(round(screen[2] * EDGE), max(0, (x - screen[0]) * 3 // 5))


def layout(screen, order, front, beside=None):
    """{window: (x, y, width, height)}. All are as large as the middle, so a step only moves them."""
    left, _top, wide, _high = screen
    x, y, width, height = middle(screen)
    show, at = edge(screen), order.index(front)
    out = {}
    for n, window in enumerate(order):
        if n == at:
            place = x
        elif n == at - 1:
            place = left + show - width
        elif n == at + 1:
            place = left + wide - show
        else:  # Outside, but on the right side of it: it comes from where it belongs.
            place = left - width - 40 if n < at else left + wide + 40
        out[window] = (place, y, width, height)
    if beside in out and beside != front:
        gap = 16
        half = min((wide - 2 * 28 - gap) // 2, width)
        start = left + (wide - 2 * half - gap) // 2
        first, second = (front, beside) if order.index(beside) > at else (beside, front)
        for window in out:
            if window not in (front, beside):
                out[window] = (left - width - 40 if order.index(window) < at else left + wide + 40, y, width, height)
        out[first], out[second] = (start, y, half, height), (start + half + gap, y, half, height)
    return out


class Line:
    """The windows side by side, in an order that only the person changes."""

    def __init__(self):
        self.order, self.front, self.beside = [], None, None

    def see(self, windows, front):
        """What is open now, and which one is in use. True when something has to be moved."""
        before = list(self.order), self.front, self.beside
        self.order = [window for window in self.order if window in windows]
        at = self.order.index(self.front) + 1 if self.front in self.order else len(self.order)
        for window in windows:
            if window not in self.order:
                self.order.insert(at, window)
                at += 1
        if front in self.order:
            if front not in (self.front, self.beside):
                self.beside = None
            self.front = front if front != self.beside else self.front
        elif self.front not in self.order:
            self.front = self.order[min(at, len(self.order)) - 1] if self.order else None
        if self.beside not in self.order:
            self.beside = None
        return (self.order, self.front, self.beside) != before

    def step(self, by):
        """The window that comes in, or None at the end of the line."""
        if self.front not in self.order:
            return None
        to = self.order.index(self.front) + by
        if not 0 <= to < len(self.order):
            return None
        self.front, self.beside = self.order[to], None
        return self.front

    def compare(self, by):
        """The neighbour beside the one in use, and away again the next time."""
        if self.front not in self.order:
            return None
        to = self.order.index(self.front) + by
        wanted = self.order[to] if 0 <= to < len(self.order) else None
        self.beside = None if wanted == self.beside else wanted
        return self.beside

    def neighbours(self):
        """(the one to the left, the one to the right), as they look in."""
        if self.front not in self.order or self.beside:
            return None, None
        at = self.order.index(self.front)
        return (self.order[at - 1] if at else None), (self.order[at + 1] if at + 1 < len(self.order) else None)


def stands_aside(view):
    """Whether a window takes part: a program's own window, not a question it asks, nor a small tool or a
    game that has chosen its size, nor a film that fills the screen."""
    most = view.get("max-size") or {}
    fixed = most.get("width") and most == view.get("min-size")
    return (view.get("parent", -1) in (-1, None) and not view.get("minimized") and not view.get("fullscreen")
            and not fixed and view.get("app-id") != "se.klart.Scratch")


class Aside:
    """One screen's windows, moved. draw(left, right, screen) shows the names at the edges; wait(ms, call)
    calls later. glide: whether windows slide or are just there."""

    STEPS, STEP_MS = 8, 16

    def __init__(self, wayfire, draw, wait, glide=lambda: False):
        self.wayfire, self.draw, self.wait, self.glide = wayfire, draw, wait, glide
        self.line, self.stood, self.now, self.run, self.titles = Line(), {}, {}, 0, {}

    def look(self):
        """After a window opened, closed or came to the front. Returns whether anything moved."""
        views = [view for view in self.wayfire.views() if stands_aside(view)]
        screens = self.wayfire.screens()
        if not views or not screens:
            self.line.see([], None)
            self.draw(None, None, None)
            return False
        screen = screens.get(views[0].get("output-id")) or next(iter(screens.values()))
        here = [view for view in views if screens.get(view.get("output-id"), screen) == screen]
        for view in here:
            self.stood.setdefault(view["id"], compositor.box(view["geometry"]))
            self.now[view["id"]] = compositor.box(view["geometry"])
            self.titles[view["id"]] = view.get("title") or ""
        self.line.see(sorted(view["id"] for view in here), here[0]["id"])  # The first time: as they were opened.
        return self.arrange(screen)

    def arrange(self, screen):
        wanted = layout(screen, self.line.order, self.line.front, self.line.beside)
        moved = {window: place for window, place in wanted.items() if self.now.get(window) != place}
        left, right = self.line.neighbours()
        self.draw(left and self.titles.get(left, ""), right and self.titles.get(right, ""), screen)
        self.run += 1
        if moved:
            slide = self.glide() and all(self.now.get(window, place)[2:] == place[2:] for window, place in moved.items())
            self.move(self.run, {window: (self.now.get(window, place), place) for window, place in moved.items()},
                      self.STEPS if slide else 1, 1)
        return bool(moved)

    def move(self, run, moves, steps, step):
        if run != self.run:
            return  # Something newer moves them now, from where they are.
        part = 1 - (1 - step / steps) ** 3  # Quick at first and soft at the end.
        for window, (start, end) in moves.items():
            place = end if step == steps else tuple(round(a + (b - a) * part) for a, b in zip(start, end))
            if place != self.now.get(window):
                try:
                    self.wayfire.place(window, place)
                except OSError:
                    continue  # It closed on the way.
                self.now[window] = place
        if step < steps:
            self.wait(self.STEP_MS, lambda: self.move(run, moves, steps, step + 1))

    def go(self, by):
        """Super + ← or →."""
        self.look()
        window = self.line.step(by)
        if window is not None:
            self.show(window)

    def compare(self, by):
        """Super + Shift + ← or →."""
        self.look()
        self.line.compare(by)
        self.show(self.line.front)

    def show(self, window):
        if window is None:
            return
        screens = self.wayfire.screens()
        self.arrange(next(iter(screens.values())))
        self.wayfire.focus(window)

    def back(self):
        """Turned off: each window where it stood before."""
        self.run += 1
        self.draw(None, None, None)
        for window in self.line.order:
            if window in self.stood:
                try:
                    self.wayfire.place(window, self.stood[window])
                except OSError:
                    pass
        self.line, self.stood, self.now = Line(), {}, {}
