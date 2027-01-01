"""Samma bord: the pages in Anteckningar lie on the table at home, and not in one computer. No GTK, no network here.

Two computers that know each other (link.py) go through their pages together. What only one has changed is taken by
the other. What both have changed is made one (meet.py), and what gave way lies as a layer under the page on both
(rings.py). What one has thrown goes to the other's Papperskorgen. Nothing is ever written over that the writer has
not seen: each change says what it thinks was there, and is left for the next round when that is no longer so.

To know who changed what, each computer remembers how things were when the two last met: Agreed.
"""
import hashlib
import json
import lzma
import os
from pathlib import Path, PurePosixPath
import time

from lang import T
import meet
from model import write_atomic
import rings

TEXT = (".md", ".txt")
KINDS = (*TEXT, ".jpg", ".jpeg", ".png", ".webp", ".svg", ".gif", ".pdf")
MOST, LARGEST = 20000, 32 * 1024 * 1024  # Files, and how large one may be.


def digest(data):
    return hashlib.sha256(data).hexdigest()


def allowed(name):
    """Whether a name from another computer is a page or a picture in Anteckningar, and nowhere else."""
    if not isinstance(name, str) or not 0 < len(name) < 1000 or "\\" in name or "\0" in name or name.startswith("/"):
        return False
    path = PurePosixPath(name)
    return str(path) == name and 1 < len(path.parts) <= 6 and not any(part.startswith(".") or part in ("..", "") for part in path.parts) \
        and path.suffix.lower() in KINDS


class Changed(Exception):
    """Somebody wrote in it meanwhile: it is left for the next round."""


class Folder:
    """The pages on this computer. take() and the others can be stood in for by a window that has the page open."""

    def __init__(self, base, name, now=time.time):
        self.base, self.name, self.now, self.known = Path(base), name, now, {}

    def path(self, name):
        if not allowed(name):
            raise ValueError(f"not a page: {name!r}")
        path = self.base / name
        here = self.base
        for part in PurePosixPath(name).parts[:-1]:
            here = here / part
            if here.is_symlink():  # A link would lead out of the folder.
                raise ValueError(f"not a page: {name!r}")
        return path

    def listing(self):
        """{name: (digest, when it was changed)}. A file that is as it was is not read again."""
        found, fresh = {}, {}
        for folder, inside, files in os.walk(self.base):
            inside[:] = [name for name in inside if name[0] != "." and not os.path.islink(os.path.join(folder, name))]
            for file in files:
                path = Path(folder) / file
                name = path.relative_to(self.base).as_posix()
                if not allowed(name) or path.is_symlink():
                    continue
                try:
                    stat = path.stat()
                    if stat.st_size > LARGEST or len(found) >= MOST:
                        continue
                    stamp = stat.st_mtime_ns, stat.st_size
                    old = self.known.get(name)
                    fresh[name] = old if old and old[0] == stamp else (stamp, digest(path.read_bytes()))
                    found[name] = fresh[name][1], stat.st_mtime
                except OSError:
                    continue
        self.known = fresh
        return found

    def read(self, name):
        return self.path(name).read_bytes()

    def expect(self, name, was):
        """was: the digest there is to be, or "" for nothing at all."""
        path = self.path(name)
        try:
            there = digest(path.read_bytes())
        except FileNotFoundError:
            there = ""
        if there != was:
            raise Changed(name)
        return path

    def take(self, name, data, was, layer=None):
        """The page as it is to be. layer: (its name, a text that gave way), laid under it."""
        path = self.expect(name, was)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix.lower() in TEXT and was:
            self.under(path, path.read_bytes().decode("utf-8", "replace"), data.decode("utf-8", "replace"), layer)
        write_atomic(path, data)

    @staticmethod
    def under(path, old, new, layer):
        """What disappears from the page is kept under it, as when it is struck by hand."""
        pages = rings.Rings(path, old)
        if layer:
            pages.add(*layer)
        pages.saved(new)
        pages.keep()

    def remove(self, name, was):
        """To Papperskorgen, with its layers."""
        path = self.expect(name, was)
        self.trash(path)
        layers = rings.place(path)
        if layers.exists():
            self.trash(layers)

    def trash(self, path):
        from gi.repository import Gio
        Gio.File.new_for_path(str(path)).trash(None)

    def move(self, name, to, was):
        """The same page under another name: its layers go with it."""
        path, new = self.expect(name, was), self.expect(to, "")
        new.parent.mkdir(parents=True, exist_ok=True)
        path.rename(new)
        rings.moved(path, new)


class Agreed:
    """How the pages were when two computers last met: {name: digest}, and the texts, to see what has changed since."""

    def __init__(self, folder):
        self.folder = Path(folder)
        try:
            found = json.loads((self.folder / "moten.json").read_text(encoding="utf-8"))
            self.files = {str(name): str(value) for name, value in found.items()}
        except (OSError, ValueError, AttributeError):
            self.files = {}

    def text(self, value):
        try:
            return lzma.decompress((self.folder / f"{value}.xz").read_bytes()).decode("utf-8", "replace")
        except (OSError, lzma.LZMAError):
            return None

    def keep(self, files, read):
        """files: {name: digest} that both have now. read(name): what is in it."""
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        there = {path.stem for path in self.folder.glob("*.xz")}
        for name, value in files.items():
            if PurePosixPath(name).suffix.lower() in TEXT and value not in there:
                data = read(name)
                if digest(data) == value:
                    write_atomic(self.folder / f"{value}.xz", lzma.compress(data, preset=1))
                    there.add(value)
        if files != self.files:
            write_atomic(self.folder / "moten.json", json.dumps(files, ensure_ascii=False))
            self.files = dict(files)
        for value in there - set(files.values()):
            (self.folder / f"{value}.xz").unlink(missing_ok=True)


def beside(name, who):
    """A picture that both have changed: the other one's gets a name of its own."""
    path = PurePosixPath(name)
    return str(path.with_name(f"{path.stem} ({who}){path.suffix}"))


def together(here, there, agreed, whose):
    """Goes through the pages of here (this computer) and there (the other one, over the network), until both have the
    same. there has the same functions as Folder. whose: the other one's name. Returns how many pages were changed."""
    mine, (theirs, ahead) = here.listing(), there.listing_and_clock()
    base = agreed.files
    if base and (not mine or not theirs):
        base = {}  # A folder that is suddenly empty is a disk that is missing, and not a wish to throw everything.
    same, done = {}, 0
    names = sorted(set(mine) | set(theirs) | set(base))
    gone_here = {base[name]: name for name in base if name not in mine and name in theirs and theirs[name][0] == base[name]}
    gone_there = {base[name]: name for name in base if name not in theirs and name in mine and mine[name][0] == base[name]}
    handled = set()
    for name in names:  # A new name for the same page, before anything looks thrown and new.
        one, two = mine.get(name, ("", 0))[0], theirs.get(name, ("", 0))[0]
        for value, gone, other, missing in ((one, gone_here, there, not two), (two, gone_there, here, not one)):
            old = gone.get(value)
            if value and missing and old and old not in handled and name not in base and name not in handled:
                try:
                    other.move(old, name, value)
                except (Changed, OSError, ValueError):
                    continue
                handled |= {old, name}
                same[name] = value
                done += 1
    for name in names:
        if name in handled or not allowed(name):
            continue
        one, two, was = mine.get(name, ("", 0))[0], theirs.get(name, ("", 0))[0], base.get(name, "")
        try:
            if one == two:
                value = one
            elif two == was:  # Only changed here.
                if one:
                    there.take(name, read_as(here, name, one), two)
                else:
                    there.remove(name, two)
                value = one
            elif one == was:  # Only there.
                if two:
                    here.take(name, read_as(there, name, two), one)
                else:
                    here.remove(name, one)
                value = two
            else:
                value = both(here, there, agreed, name, one, two, was, mine.get(name, ("", 0))[1] >= theirs.get(name, ("", 0))[1] + ahead, whose, same)
            done += one != two
            if value:
                same[name] = value
        except (Changed, OSError, ValueError):  # Next time. What was agreed stands until then.
            if was:
                same[name] = was
    agreed.keep(same, here.read)
    there.agreed(same)
    return done


def read_as(folder, name, value):
    """What is in it, if it is still what was listed."""
    data = folder.read(name)
    if digest(data) != value:
        raise Changed(name)
    return data


def both(here, there, agreed, name, one, two, was, mine_last, whose, same):
    """Changed in both. Returns the digest both have after."""
    if not one:  # Thrown here, and written in there: what somebody has written in is not thrown.
        here.take(name, read_as(there, name, two), "")
        return two
    if not two:
        there.take(name, read_as(here, name, one), "")
        return one
    left, right = read_as(here, name, one), read_as(there, name, two)
    if PurePosixPath(name).suffix.lower() not in TEXT:
        other = beside(name, whose)
        here.take(other, right, "")
        there.take(other, right, "")
        there.take(name, left, two)
        same[other] = two
        return one
    a, b = left.decode("utf-8", "replace"), right.decode("utf-8", "replace")
    old = agreed.text(was) if was else None
    text, lost = meet.merge(meet.common(a, b) if old is None else old, a, b, mine_last)
    layer = (T("det {name} skrev", name=whose if mine_last else here.name), b if mine_last else a) if lost else None
    data = text.encode()
    there.take(name, data, two, layer)
    here.take(name, data, one, layer)
    return digest(data)
