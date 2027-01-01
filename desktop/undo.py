"""Ctrl + Z in a text: GTK 3's text has none. What is typed in one go is taken back in one go, a word at a
time; pictures come back too. Attached to a buffer, it listens and remembers until clear().
"""
import time

OBJECT = "\ufffc"  # How GTK counts a picture in the text.
MOST = 400  # Steps back.
PAUSE = 1.5  # Seconds: after that a letter begins something new.


class Undo:
    def __init__(self, buffer, now=time.monotonic):
        self.buffer, self.now = buffer, now
        self.back, self.forth, self.open, self.deep = [], [], None, 0
        self.quiet, self.when = False, 0
        buffer.connect("insert-text", lambda _b, at, text, _n: self.note(True, at.get_offset(), [text]))
        buffer.connect("insert-pixbuf", lambda _b, at, picture: self.note(True, at.get_offset(), [picture]))
        buffer.connect("delete-range", lambda _b, start, end: self.note(False, start.get_offset(), self.pieces(start, end)))
        buffer.connect("begin-user-action", self.begin)
        buffer.connect("end-user-action", self.end)

    def clear(self):
        self.back, self.forth, self.open = [], [], None

    def pieces(self, start, end):
        """What lies between two places: texts and pictures, in order."""
        out, at = [], start.get_offset()
        for n, text in enumerate(self.buffer.get_slice(start, end, True).split(OBJECT)):
            if n:
                picture = self.buffer.get_iter_at_offset(at).get_pixbuf()
                out.append(picture if picture is not None else OBJECT)
                at += 1
            if text:
                out.append(text)
            at += len(text)
        return out

    def begin(self, *_):
        self.deep += 1
        if self.deep == 1:
            self.open = []

    def end(self, *_):
        self.deep = max(0, self.deep - 1)
        if not self.deep:
            steps, self.open = self.open, None
            if steps:
                self.keep(steps)

    def note(self, added, at, pieces):
        if self.quiet or not pieces:
            return
        step = added, at, pieces
        if self.open is not None:
            self.open.append(step)
        else:
            self.keep([step])

    def keep(self, steps):
        self.forth, now = [], self.now()
        if self.back and len(steps) == 1 and now - self.when < PAUSE and self.goes_on(self.back[-1][-1], steps[0]):
            self.back[-1].append(steps[0])
        else:
            self.back.append(steps)
            del self.back[:-MOST]
        self.when = now

    @staticmethod
    def goes_on(last, step):
        """One letter after another in a word, typed or taken away."""
        if last[0] != step[0] or len(step[2]) != 1 or not isinstance(step[2][0], str) or not isinstance(last[2][-1], str):
            return False
        text, before = step[2][0], last[2][-1]
        if len(text) != 1 or len(before) != 1 or before.isspace() and not text.isspace():
            return False
        return step[1] == last[1] + 1 if step[0] else step[1] in (last[1] - 1, last[1])

    def put(self, at, pieces):
        where = self.buffer.get_iter_at_offset(at)
        for piece in pieces:
            (self.buffer.insert if isinstance(piece, str) else self.buffer.insert_pixbuf)(where, piece)
        return where.get_offset()

    def take(self, at, pieces):
        size = sum(len(piece) if isinstance(piece, str) else 1 for piece in pieces)
        self.buffer.delete(self.buffer.get_iter_at_offset(at), self.buffer.get_iter_at_offset(at + size))
        return at

    def also(self, change):
        """A change that follows from the last one, as a sum from its figures: both are taken back at once."""
        steps, self.quiet = len(self.back), False
        when, self.when = self.when, 0
        change()
        made, self.back[steps:] = [step for one in self.back[steps:] for step in one], []
        if made and self.back:
            self.back[-1].extend(made)
        self.when = when

    def unseen(self, change):
        """What is not part of the text, such as the place to draw on while it is open."""
        was, self.quiet = self.quiet, True
        try:
            change()
        finally:
            self.quiet = was

    def turn(self, source, target, back):
        if not source:
            return False
        steps, self.quiet = source.pop(), True
        try:
            for added, at, pieces in reversed(steps) if back else steps:
                where = (self.put if added != back else self.take)(at, pieces)
        finally:
            self.quiet = False
        self.buffer.place_cursor(self.buffer.get_iter_at_offset(where))
        target.append(steps)
        self.when = 0
        return True

    def undo(self):
        return self.turn(self.back, self.forth, True)

    def redo(self):
        return self.turn(self.forth, self.back, False)
