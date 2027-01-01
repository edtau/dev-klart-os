"""Sök: what Super + Mellanslag finds, and in which order. No GTK here (searchwindow.py draws it).

Two kinds of things are searched. Programs, settings and pages in Anteckningar are a short list with
other words they are known by (Writer is found on Word). Files and folders come from the name index
(findex.py), twenty thousand of them at the most. Every letter typed goes through all of it again, so
the work per name is a few searches for a piece of text, which Python does in C.

What comes first, most important first:
  the name is what was typed, starts with it, or has a word that starts with it;
  a program or a setting before a file that fits equally well;
  what you usually open (the memory below), and what was changed lately;
  a document before a picture before source code, near home before deep down, a short name before a long.
å, ä and ö are found with and without their dots, the words may come in any order, and one slip in a
word of four letters or more is forgiven when nothing fits as typed.
"""
from math import log2
import json
import re
import time
import unicodedata

import entries
import findex
import projects

LIMIT = 50  # Rows in an answer. Nobody scrolls further; one more letter is quicker.
ROUGH = 1500  # With more hits than this the best are chosen by a coarser look first.
ALIKE = 3  # Names that are the same (README.md, test): this many, then the others that fit first.
MARKS = re.compile("[\u0300-\u036f]")
SPACES = re.compile(" {2,}")
LETTERS = str.maketrans({"ø": "o", "æ": "ae", "ß": "ss", "ł": "l", "đ": "d"})
GAPS = str.maketrans({sign: " " for sign in "_-.,:;()[]{}+&'’\"!@#=~/·–—"})

DOCUMENTS = frozenset("odt ods odp odg doc docx xls xlsx ppt pptx pdf txt md rtf epub csv tex".split())
MEDIA = frozenset("jpg jpeg png gif webp svg tif tiff heic kra ora xcf blend mp3 flac ogg opus wav m4a mp4 mkv webm mov avi".split())
CODE = frozenset("c h cc cpp hpp rs go java kt dart py pyi js mjs cjs ts tsx jsx css scss html xml json yaml yml toml lock "
                 "ini cfg cmake gradle sh gd tscn tres import qvs qvw rb lua sql map o so a class jar".split())


def fold(text):
    """Text to compare by: small letters without accents, å as a and ö as o, signs as spaces."""
    text = text.casefold()
    if not text.isascii():
        text = MARKS.sub("", unicodedata.normalize("NFD", text)).translate(LETTERS)
    return text.translate(GAPS)


def padded(text):
    """Folded, with a space at both ends: " kapitel 1 odt ". A word's start is then a space and the
    word, and a whole word has a space after it too."""
    return " " + " ".join(fold(text).split()) + " "


class Item:
    """One row: its title, what it is or where it lives, and what opens it."""
    __slots__ = ("title", "note", "command", "kind", "path", "name", "also", "called", "key", "project")

    def __init__(self, title, note, command, kind, also="", path=None, called=()):
        self.title, self.note, self.command, self.kind, self.path = title, note, command, kind, path
        self.key = path or " ".join(command)
        self.name = padded(title)
        extra = padded(also) + padded(note)
        if " " in self.name.strip():  # Wi-Fi is found on wifi, and DOSBox-X on dosboxx.
            extra += self.name.replace(" ", "") + " "
        self.also = extra
        self.called = [padded(name) for name in called]  # Other names for just this one (entries.CALLED).


ENDING = frozenset(" ".join(command) for command in entries.ENDING)  # Item.key of what ends the session.
# How much a kind weighs when its name fits, and when only another word for it does.
# What is open and called what was typed comes first of all: going there costs nothing.
WEIGHT = {"window": (7.5, 1), "program": (6, 4), "own": (6.5, 4.5), "setting": (4.5, 3.5), "tool": (3, 2)}


class Files:
    """The name index, folded and ready to search. Names and folders are kept apart: a hit in the
    name says more. Lists beside each other, since an object per file costs more than the search."""

    def __init__(self, listed, home, now=None):
        """listed: (paths, times) as findex.load gives them; a folder's path ends with /."""
        self.paths, self.times = listed
        self.home = str(home).rstrip("/") + "/"
        self.notes = self.home + entries.NOTES
        self.now = now or time.time()
        size = len(self.home)
        folders, names, self.places = {}, [], []
        for path in self.paths:
            parent, _, name = path.rstrip("/").rpartition("/")
            names.append(name)
            place = folders.get(parent)
            if place is None:
                inside = (parent + "/").startswith(self.home)
                place = folders[parent] = padded(parent[size:] if inside else parent)
            self.places.append(place)
        # All names in one go: folding twenty thousand one by one takes five times as long.
        folded = SPACES.sub(" ", fold("\n".join(names))).replace("\n ", "\n")
        self.names = [" " + name + " " for name in folded.lstrip(" ").split("\n")] if names else []

    def __len__(self):
        return len(self.paths)

    def shown_in(self, title):
        """The file a window's title says it shows, or None. The same name in several folders is only
        sure when the title names the folder too, as an editor does: main.dart - nara."""
        if "." not in title:
            return None
        title = padded(title)
        hits = [n for n, name in enumerate(self.names) if name in title]
        hits = [n for n in hits if "." in self.paths[n].rpartition("/")[2]]  # Not a folder: its path ends with /.
        longest = max((len(self.names[n]) for n in hits), default=0)
        hits = [n for n in hits if len(self.names[n]) == longest]
        if len(hits) > 1:
            hits = [n for n in hits if padded(self.paths[n].rsplit("/", 2)[-2]) in title]
        return self.paths[hits[0]] if len(hits) == 1 else None

    def weight(self, n):
        """What speaks for a file before a word has been compared: what it is, where, how new."""
        path = self.paths[n]
        depth = path.count("/", len(self.home))
        if path[-1] == "/":
            value = 1.6 - 0.25 * (depth - 1)
        else:
            ending = path[path.rfind(".") + 1:].lower() if "." in path[-12:] else ""
            value = (1.5 if ending in DOCUMENTS else 0.7 if ending in MEDIA else -4 if ending in CODE else 0.2)
            value += 1.5 if path.startswith(self.notes) else -0.25 * depth
            days = (self.now - self.times[n]) / 86400
            value += 1.8 if days < 2 else 1.4 if days < 8 else 0.9 if days < 32 else 0.4 if days < 190 else 0
        return value


def near(word, token):
    """word is token's beginning but for one slip: two letters swapped, one wrong, one too many or
    one missing."""
    size = len(word)
    n = 0
    for a, b in zip(word, token):
        if a != b:
            break
        n += 1
    if n >= size:
        return True
    rest = word[n + 1:]
    return (rest == token[n + 1:size]  # One wrong.
            or rest == token[n:size - 1]  # One too many.
            or word[n:] == token[n + 1:size + 1]  # One missing.
            or (word[n:n + 2] == token[n:n + 2][::-1] and len(token) > n + 1 and word[n + 2:] == token[n + 2:size]))


def slipped(word, name):
    return len(word) >= 4 and word.isalpha() and any(near(word, token) for token in name.split())


def worth(words, name, also, slips=False):
    """How well the words fit a name (and what else it is known by): 0 to 10 for each word, and
    whether every one was in the name itself. None when a word is nowhere."""
    total, inside = 0, True
    for word in words:
        start = " " + word
        if start in name:
            total += 10 if start + " " in name else 7 if word.isdigit() else 8.5
        elif word.isdigit() and " 0" + word + " " in name:  # Scen 2 is Scen 02.
            total += 9.5
        elif start in also:
            total += 5 if start + " " in also else 4
            inside = False
        elif word in name:
            total += 4 if len(word) > 1 else 0.5
        elif slips and slipped(word, name):
            total += 6
        elif slips and slipped(word, also):
            total += 2.5
            inside = False
        elif word in also:
            total += 1.5 if len(word) > 1 else 0.2
            inside = False
        else:
            return None
    return total / len(words), inside


def fits(whole, name, inside):
    """More for a name that is or begins with exactly what was typed, and for a short one."""
    value = 3 * min(1, len(whole) / max(1, len(name) - 2))
    if inside and name.startswith(" " + whole):
        value += 4
        rest = name[len(whole) + 1:]
        if rest[0] == " " and " " not in rest.strip() and len(rest) <= 7:  # Nothing more, or an ending.
            value += 6
    return value


def dotted(text):
    """What was typed with å, ä or ö, as words to look for as they are; none for plain letters."""
    return [] if text.isascii() else [word for word in unicodedata.normalize("NFC", text.casefold()).split()
                                      if not word.isascii()]


def missing(words, title):
    """Less for a name without the dots that were typed: Manus is not what mån means."""
    title = unicodedata.normalize("NFC", title.casefold())
    return -6 * sum(word not in title for word in words)


def question(text):
    """'? hur byter jag skrivare' -> 'hur byter jag skrivare'; anything else -> None."""
    text = text.strip()
    return text[1:].strip() or None if text.startswith("?") else None


class Search:
    """The list to search in. items: programs, settings and notes in the order an empty search has."""

    def __init__(self, items, files=None, memory=None, windows=(), home=None, together=None):
        """windows: a row for each open window (window_item). together: adds what was open together, and
        where, to the projects (resume.Desk.together)."""
        self.together = together
        self.items, self.files, self.memory, self.home = [*windows, *items], files, memory, home
        self.open = {}  # {path: the window that shows it}
        for window in windows if files else ():
            path = files.shown_in(window.title)
            if path:
                self.open.setdefault(path, window)
        self.shows = {window.key: path for path, window in self.open.items()}
        self.projects = None  # Found the first time they are asked for.
        self.dots = []
        self.last = None  # (words, the files they fit): the next letter looks among those only.

    def find(self, text, limit=LIMIT):
        """The rows for what has been typed, best first."""
        words = fold(text).split()
        if not words:
            return self.start(limit)
        whole, self.dots = " ".join(words), dotted(text)
        found = self.among_items(words, whole) + self.among_files(words, whole)
        if not found or max(found)[0] < 8 and any(len(word) >= 4 for word in words):
            found += self.among_items(words, whole, slips=True) + self.among_files(words, whole, slips=True)
        if not found:
            found = self.loosely(whole.replace(" ", ""))
        rows, later, same = self.again(words), [], {}
        seen = {row.key for row in rows}
        for _score, _order, item in sorted(found, key=lambda hit: (-hit[0], hit[1])):
            item = self.as_open(item if isinstance(item, Item) else self.row(self.files, item))
            if item.key in seen:
                continue
            seen.add(item.key)
            same[item.name] = same.get(item.name, 0) + 1
            (rows if same[item.name] <= ALIKE else later).append(item)
            if len(rows) >= limit:
                break
        return (rows + later)[:limit]

    def again(self, words):
        """The projects to go on with, when "fortsätt" is typed, and only then."""
        rest = projects.asked(words)
        if rest is None or not self.memory or self.home is None:
            return []
        if self.projects is None:
            found = projects.latest(self.memory.opened, self.home)
            self.projects = [project_item(one) for one in (self.together(found) if self.together else found)]
        return [item for item in self.projects if all(" " + word in item.name + item.also for word in rest)]

    def as_open(self, item):
        """A file that is open is one row, not two: its name, and where to go instead of opening it
        again. Whichever of the window and the file was found."""
        path = self.shows.get(item.key) if item.kind == "window" else item.path
        window = self.open.get(path)
        if window is None:
            return item
        return Item(path.rpartition("/")[2], window.note, window.command, "file", path=path)

    def start(self, limit):
        """Nothing typed: what was opened last, then KLART's own in their order."""
        recent = self.memory.recent() if self.memory else []
        byname = {item.key: item for item in self.items}
        rows = [self.as_open(found) for key in recent if key not in ENDING and (found := byname.get(key) or self.known(key))][:3]
        keys = {row.key for row in rows}
        return (rows + [item for item in self.items if item.kind != "window" and item.key not in keys])[:limit]

    def known(self, key):
        """The file or folder that was opened, if the index still has it."""
        if self.files is None or not key.startswith("/"):
            return None
        try:
            return self.row(self.files, self.files.paths.index(key))
        except ValueError:
            return None

    def usual(self, key):
        return self.memory.weight(key) if self.memory and key not in ENDING else 0

    def among_items(self, words, whole, slips=False):
        found = []
        for order, item in enumerate(self.items):
            by = next((name for name in item.called if name.startswith(" " + whole)), None) if len(whole) > 2 else None
            if by and not item.name.startswith(" " + whole):  # As good as its name, but for the name itself.
                found.append((worth(words, by, "")[0] + fits(whole, by, True) + WEIGHT[item.kind][0] - .5
                              + self.usual(item.key), order, item))
                continue
            fit = worth(words, item.name, item.also, slips)
            if fit is None:
                continue
            score, inside = fit
            if len(whole) < 3 and score < 5:
                continue  # One or two letters somewhere in a word say nothing.
            if len(words) > 1 and not inside and " " + whole in item.also:
                score += 3  # "skriv ut", and not two words that happen to be there.
            score += fits(whole, item.name, inside) + WEIGHT[item.kind][not inside] + self.usual(item.key)
            if self.dots:
                score += missing(self.dots, item.title + " " + item.note)
            found.append((score, order, item))
        return found

    def among_files(self, words, whole, slips=False):
        files = self.files
        if not files:
            return []
        names, places = files.names, files.places
        if slips:
            pool = self.slip_pool(words)
        else:
            pool = range(len(names))
            if self.last and len(self.last[0]) == len(words) and all(map(str.startswith, words, self.last[0])):
                pool = self.last[1]
            for word in sorted(words, key=len, reverse=True):
                if len(word) == 1 and len(words) == 1:
                    word = " " + word
                    pool = [n for n in pool if word in names[n]]
                else:
                    pool = [n for n in pool if word in names[n] or word in places[n]]
            if len(whole) > 1:
                self.last = (words, pool)
            pool = self.rough(pool, words, whole)
        found, base = [], len(self.items)
        for n in pool:
            name = names[n]
            fit = worth(words, name, places[n], slips)
            if fit is None or (fit[0] < 2 and not slips):
                continue
            score = fit[0] + fits(whole, name, fit[1]) + files.weight(n)
            if files.paths[n] in self.open:
                score += 3
            if self.dots:
                score += missing(self.dots, files.paths[n])
            found.append((score + self.usual(files.paths[n]), base + n, n))
        return found

    def rough(self, pool, words, whole):
        """Very many hits (one or two letters): names that begin with it, then a word that does."""
        if len(pool) <= ROUGH:
            return pool
        names, first = self.files.names, " " + whole
        best = [n for n in pool if names[n].startswith(first)]
        if len(best) < ROUGH:
            start = " " + words[0]
            taken = set(best)
            best += [n for n in pool if n not in taken and start in names[n]]
        if len(best) < LIMIT:
            taken = set(best)
            best += [n for n in pool if n not in taken]
        return best[:ROUGH]

    def slip_pool(self, words):
        """Files where every word is there as typed, or could be but for a slip: one slip leaves
        the word's beginning or its end as it is."""
        names, places = self.files.names, self.files.places
        pool = range(len(names))
        for word in words:
            if len(word) < 4 or not word.isalpha():  # A year or a number is what it is.
                pool = [n for n in pool if word in names[n] or word in places[n]]
                continue
            half = len(word) // 2
            head, tail = " " + word[:max(1, half - 1)], word[half + 1:]
            if len(tail) < 2:
                tail = head
            pool = [n for n in pool if head in names[n] or tail in names[n] or word in places[n]]
        return pool

    def loosely(self, letters):
        """Nothing fits: names without their spaces, then programs with the letters in order."""
        found = []
        if self.files:
            found = [(1, n, n) for n, name in enumerate(self.files.names) if letters in name.replace(" ", "")][:LIMIT]
        if not found and 2 < len(letters) <= 12:
            pattern = re.compile(" " + ".*".join(map(re.escape, letters)))
            found = [(1, n, item) for n, item in enumerate(self.items)
                     if item.kind in ("own", "program", "setting") and pattern.match(item.name)]
        return found

    @staticmethod
    def row(files, n):
        return file_item(files.paths[n], files.home)


def window_item(place, title, program, number):
    """The row for an open window: what it shows, and its Super + number. place: which one, for run()."""
    from lang import T
    note = T("öppen") + (f"  ·  Super + {number}" if number else "")
    return Item(title, note, ("window", str(place)), "window", program)


def project_item(project):
    """The row for a project: its folder's name, and what Enter brings back."""
    item = Item(project.name, contents(project), ("project", *(["--folder"] if project.code else []), *project.files),
                "project", path=project.folder + "/")
    item.project = project
    return item


def contents(project):
    """Kapitel 3.odt, fyren.jpg och sidan Personer."""
    from lang import T
    import works
    if not project.things:
        return ", ".join(path.rpartition("/")[2] for path in project.files)
    said = []
    for thing in sorted(project.things, key=lambda one: (works.FILE, works.NOTE, works.TERMINAL).index(one.kind)):
        name = thing.path.rstrip("/").rpartition("/")[2]
        said.append(T("sidan {name}", name=name.rpartition(".")[0]) if thing.kind == works.NOTE
                    else T("terminalen") if thing.kind == works.TERMINAL else name)
    said = list(dict.fromkeys(said))
    return said[0] if len(said) == 1 else T("{some} och {last}", some=", ".join(said[:-1]), last=said[-1])


def file_item(path, home):
    """The row for a file or folder: its name, and the folder it is in ("hem" in home itself)."""
    import retro
    from lang import T
    folder = path[-1] == "/"
    parent, _, name = path.rstrip("/").rpartition("/")
    parent += "/"
    place = (parent[len(home):] if parent.startswith(home) else parent).rstrip("/")
    place = place or (T("hem") if parent == home else "/")
    if folder:
        return Item(name, T("mapp") + "  ·  " + place, ("klart", "files", path.rstrip("/")), "folder", path=path)
    page = entries.page(path, home)
    if page:
        return Item(page[0], T("anteckning i {book}", book=page[1]), ("klart", "notes", path), "note", path=path)
    system = retro.game(path)
    if system:
        return Item(name, system.name, ("klart-spela", path), "game", path=path)
    return Item(name, place, ("xdg-open", path), "file", path=path)


def spans(title, text):
    """[(from, to)] in the title for the letters that were typed, for the row to mark."""
    letters, back = "", []
    for n, sign in enumerate(title):
        for one in fold(sign):
            letters += one
            back.append(n)
    marked = set()
    for word in fold(text).split():
        at = (" " + letters).find(" " + word)
        if at < 0:
            at = letters.find(word)
        if at >= 0:
            marked.update(back[at:at + len(word)])
    out = []
    for n in sorted(marked):
        if out and out[-1][1] == n:
            out[-1][1] = n + 1
        else:
            out.append([n, n + 1])
    return [tuple(pair) for pair in out]


def memory_path():
    import xdg
    return xdg.state() / "klart/sok.json"


def remember(path, enabled):
    """A file opened in Utforskaren: known in Sök as if it had been opened there."""
    Memory(memory_path(), enabled).note(str(path))


class Memory:
    """What has been opened from Sök, how often and when last, so the usual comes first. Only the
    name of what was opened, never what was typed, in ~/.local/state/klart/sok.json, for its owner
    only. Inställningar → Filer turns it off, which also removes the file."""

    KEEP = 200  # The least used beyond this are forgotten.
    HALF = 21  # Days until an opening counts half as much.

    def __init__(self, path, enabled=True, now=time.time):
        self.path, self.enabled, self.now = path, enabled, now
        self.opened = {}
        if not enabled:
            return
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.opened = {key: (float(count), float(when)) for key, (count, when) in data.items()}
        except (OSError, ValueError, TypeError, AttributeError):
            self.opened = {}

    def count(self, key):
        count, when = self.opened.get(key, (0, 0))
        return count * 0.5 ** (max(0, self.now() - when) / 86400 / self.HALF)

    def weight(self, key):
        """Up to 7 more for what is opened often; a single time gives 2."""
        return min(7, 2 * log2(1 + self.count(key))) if key in self.opened else 0

    def recent(self):
        return sorted(self.opened, key=lambda key: -self.opened[key][1])

    def note(self, key):
        if not self.enabled:
            return
        self.opened[key] = (round(self.count(key) + 1, 3), round(self.now(), 3))  # Two may open within a second.
        if len(self.opened) > self.KEEP:
            for old in sorted(self.opened, key=self.count)[:len(self.opened) - self.KEEP]:
                del self.opened[old]
        from model import write_atomic
        try:
            self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            write_atomic(self.path, json.dumps(self.opened, ensure_ascii=False))
        except OSError:
            pass  # The next search is a little less sure of itself, nothing more.

    @staticmethod
    def forget(path):
        path.unlink(missing_ok=True)


def load_files(index, home):
    """The name index read and folded, or None when there is none yet."""
    listed = findex.load(index)
    return Files(listed, home) if listed is not None else None
