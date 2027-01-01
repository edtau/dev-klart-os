"""Årsringar: everything a page has been lies under what it is now. No GTK here (ringsview.py shows it).

A tree does not throw away its old years. Under today's page lies yesterday's, and under that the first
draft. A layer is made by itself, when something is about to be lost or a sitting is over, and it is named
after what happened: "innan du strök slutet", never after a date. What was struck can be taken back, a
paragraph at a time. So nothing has to be saved, no copies are needed, and striking out is without danger.

The layers of a page are one file beside it, .arsringar/<sida>.xz: lines of JSON, packed by xz, which
almost only takes room for what differs. Any computer can open it, and it follows the folder.

What should be forgotten is forgotten: a layer can be removed for good, and a page that goes to
Papperskorgen takes its layers with it.
"""
from difflib import SequenceMatcher
import json
import lzma
import time

from lang import T

FOLDER = ".arsringar"
MOST = 60  # Layers of a page. Then those closest in time are made one, never one with a name of its own.
STRUCK = 60  # Letters gone at once: worth a layer. A word is not.
NEAR = 45  # Seconds: striking out paragraph after paragraph is one thing that happened.
REST = 20 * 60  # Seconds without a word: the sitting is over.
WORDS = 4  # Of a paragraph, to call it by.
PACK = [{"id": lzma.FILTER_LZMA2, "preset": 1, "dict_size": 8 << 20}]  # Sees the layers before this one.


class Ring:
    __slots__ = ("name", "text", "when", "own")

    def __init__(self, name, text, when=0.0, own=False):
        self.name, self.text, self.when, self.own = name, text, when, own  # own: named by the person.


def place(page):
    return page.parent / FOLDER / (page.name + ".xz")


def read(page):
    """The layers, the oldest first. A file that cannot be read is no reason not to open the page."""
    try:
        text = lzma.decompress(place(page).read_bytes()).decode("utf-8")
        return [Ring(one["name"], one["text"], float(one["when"]), bool(one.get("own"))) for one in map(json.loads, text.splitlines())]
    except (OSError, lzma.LZMAError, ValueError, KeyError, TypeError):
        return []


def write(page, rings):
    from model import write_atomic
    path = place(page)
    if not rings:
        path.unlink(missing_ok=True)
        return
    lines = "".join(json.dumps({"name": ring.name, "when": round(ring.when), "text": ring.text,
                                **({"own": True} if ring.own else {})}, ensure_ascii=False) + "\n" for ring in rings)
    path.parent.mkdir(exist_ok=True)
    write_atomic(path, lzma.compress(lines.encode("utf-8"), filters=PACK))


def moved(old, new):
    """The page has another name or another folder, and its layers go with it."""
    if place(old).exists():
        place(new).parent.mkdir(exist_ok=True)
        place(old).replace(place(new))


# ---------------------------------------------------------------------- what differs
def steps(old, new):
    """What turned the lines of old into those of new, as SequenceMatcher says it."""
    return [step for step in SequenceMatcher(None, old, new, False).get_opcodes() if step[0] != "equal"]


def struck(ring, now):
    """[(first line, the line after the last)] of the layer that are not in the page any more."""
    old, new = ring.split("\n"), now.split("\n")
    found = []
    for _what, start, end, _a, _b in steps(old, new):
        while start < end and not old[start].strip():
            start += 1
        while end > start and not old[end - 1].strip():
            end -= 1
        if start < end:
            found.append((start, end))
    return found


def bring_back(ring, now, lines):
    """The page with these lines of the layer where they stood: after what was before them then. What has
    been written since stays. Returns (the page, where the lines begin in it)."""
    old, new = ring.split("\n"), now.split("\n")
    start, end = lines
    at = len(new)
    for what, a, b, c, d in SequenceMatcher(None, old, new, False).get_opcodes():
        if a <= start < b or (a == b == start):
            at = c + (start - a) if what == "equal" else c
            break
    piece = old[start:end]
    before = [""] if at and new[at - 1].strip() and start and not old[start - 1].strip() else []
    after = [""] if at < len(new) and new[at].strip() and end < len(old) and not old[end].strip() else []
    first = new[:at] + before
    return "\n".join(first + piece + after + new[at:]), sum(len(line) + 1 for line in first)


def called(line):
    """A paragraph by its first words: ”Hon vände båten och …”."""
    words = line.lstrip("#>*-[]x 0123456789.").split()
    return " ".join(words[:WORDS]).rstrip(",.;:") + (" …" if len(words) > WORDS else "")


def largest(lines, blocks):
    return max(blocks, key=lambda block: sum(map(len, lines[block[0]:block[1]])), default=None)


def lost(old, new):
    """(how many letters went away at once, what that is called) from one saving to the next."""
    before, after = old.split("\n"), new.split("\n")
    gone = []
    for _what, a, b, c, d in steps(before, after):
        left = " ".join(after[c:d])
        if sum(map(len, before[a:b])) - len(left) > 0:
            gone.append((a, b, sum(map(len, before[a:b])) - len(left)))
    size = sum(one[2] for one in gone)
    if not gone:
        return 0, ""
    a, b, _size = max(gone, key=lambda one: one[2])
    while a < b and not before[a].strip():
        a += 1
    if not "".join(after).strip():
        return size, T("innan du strök allt")
    if not any(line.strip() for line in before[b:]):
        return size, T("innan du strök slutet")
    if not any(line.strip() for line in before[:a]):
        return size, T("innan du strök början")
    return size, T("innan du strök ”{words}”", words=called(before[min(a, b - 1)]))


def written(old, new):
    """What a sitting is called, by the largest thing that was written in it."""
    after = new.split("\n")
    added = largest(after, [(c, d) for _what, _a, _b, c, d in steps(old.split("\n"), after) if d > c])
    first = next((line for line in after[added[0]:added[1]] if called(line)), "") if added else ""
    return T("när du hade skrivit ”{words}”", words=called(first)) if first else T("när du hade kortat den")


def same(one, other):
    return one.split() == other.split()


class Rings:
    """The layers of the page that is open. Told of every saving; it decides when there is a new one."""

    def __init__(self, page, text, now=time.time):
        self.page, self.now = page, now
        self.all, self.last, self.touched = read(page), text, None
        self.changed = False  # A layer that is not in the file yet.

    def add(self, name, text, own=False):
        if not text.strip() or self.all and same(self.all[-1].text, text):
            if own and self.all:
                self.all[-1].name, self.all[-1].own, self.changed = name, True, True
            return False
        self.all.append(Ring(name, text, self.now(), own))
        while len(self.all) > MOST:
            self.thin()
        self.changed = True
        return True

    def thin(self):
        """One fewer: of two that lie close, the older. The first and those with a name are kept."""
        pairs = [(self.all[n + 1].when - ring.when, n) for n, ring in enumerate(self.all[:-1]) if n and not ring.own]
        del self.all[min(pairs)[1] if pairs else 0]

    def saved(self, text):
        """The page was saved with this text. Before much of it disappears, what it was is kept."""
        before, self.last = self.last, text
        if before == text:
            return False
        sitting, self.touched = self.touched, self.now()
        if sitting and self.touched - sitting > REST:
            self.over(before)
        size, name = lost(before, text) if len(before) - len(text) >= STRUCK or len(text) < len(before) / 2 else (0, "")
        if size < STRUCK:
            return False
        latest = self.all[-1] if self.all else None
        if latest and not latest.own and latest.name.startswith(T("innan du strök")) and self.now() - latest.when < NEAR:
            return False  # The same striking out goes on: what it was is already kept.
        return self.add(name, before)

    def over(self, text=None):
        """The sitting is over: the page is left, or has been still for a while."""
        text, self.touched = self.last if text is None else text, None
        if not self.all:
            return self.add(T("första utkastet"), text)
        if same(self.all[-1].text, text):
            return False
        return self.add(written(self.all[-1].text, text), text)

    def under(self, text):
        """The layers under the page as it is now, the oldest first."""
        return [ring for n, ring in enumerate(self.all) if not (n == len(self.all) - 1 and same(ring.text, text))]

    def name(self, ring, name):
        name = " ".join(name.split())[:80]
        if name:
            ring.name, ring.own, self.changed = name, True, True

    def forget(self, ring):
        self.all.remove(ring)
        self.changed = True

    def keep(self):
        """Writes what is new, if anything is. Raises OSError."""
        if self.changed:
            write(self.page, self.all)
            self.changed = False
