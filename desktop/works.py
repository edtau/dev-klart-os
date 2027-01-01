"""Tråden: a work is what was open together, and where. No GTK here (resume.py watches and opens).

You open a work, not a program. A novel is a chapter, a picture of the lighthouse and the page about the
people in it. Nothing is saved by hand: while a file of a project is in front, what else is open beside
it is noted, with its place on the screen. "fortsätt" in Sök brings all of it back (projects.py).

Only names and places are kept, never a picture or a word of what was written, in
~/.local/state/klart/arbeten.json for its owner alone. Inställningar → Filer turns it off together with
Sök's memory, and removes the file.

What was closed while the work went on is forgotten after REST seconds of it, and not before: everything
is closed in the evening, one window at a time, and that is not to take the work apart.
"""
import json
import os
from pathlib import Path

import projects

FILE, NOTE, TERMINAL = "file", "note", "terminal"
REST = 15 * 60  # Seconds of work without it.
STEP = 90  # One look counts for this long at the most: the computer may have slept.
THINGS, WORKS = 6, 24
MARGIN = 5 * 60  # Seconds between two writes when nothing has changed but the time.


class Thing:
    """One window of a work: what it shows, and where it stood."""
    __slots__ = ("kind", "path", "box", "missed")

    def __init__(self, kind, path, box=None, missed=0):
        self.kind, self.path, self.box, self.missed = kind, str(path), box, missed

    def __eq__(self, other):
        return isinstance(other, Thing) and (self.kind, self.path, self.box) == (other.kind, other.path, other.box)

    def __repr__(self):
        return f"Thing({self.kind!r}, {self.path!r}, {self.box})"


class Work:
    def __init__(self, folder, when=0, things=()):
        self.folder, self.when, self.things = folder, when, list(things)  # The one used last is first.


def shown_by(title, known):
    """The file a window shows, by its title: the longest name of a known file that stands in it. The same
    name in two folders is only sure when the title says which, as an editor's does. known: {name: [path]}."""
    hits = [name for name in known if name in title]
    if not hits:
        return None
    paths = known[max(hits, key=len)]
    if len(paths) > 1:
        named = [path for path in paths if path.rsplit("/", 2)[-2] in title]
        paths = named if len(named) == 1 else []
    return paths[0] if paths else None


def names(paths):
    """{file name: [its paths]} for shown_by. A name without an ending is a word like any other."""
    out = {}
    for path in paths:
        name = path.rpartition("/")[2]
        if "." in name.strip("."):
            out.setdefault(name, []).append(path)
    return {name: list(dict.fromkeys(found)) for name, found in out.items()}


class Works:
    def __init__(self, path, home, enabled=True, exists=os.path.exists):
        self.path, self.home, self.exists = Path(path), str(home).rstrip("/"), exists
        self.enabled, self.all, self.written, self.looked = enabled, {}, 0, None
        if enabled:
            self.read()

    def read(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.all = {folder: Work(folder, float(one["when"]), [
                Thing(str(kind), str(path), [float(part) for part in box] if box else None, float(missed))
                for kind, path, box, missed in one["things"]]) for folder, one in data.items()}
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            self.all = {}

    def project(self, thing):
        """The project's folder a thing belongs to by itself, or None."""
        if thing.kind == NOTE:
            return None
        place = projects.place(thing.path if thing.kind == FILE else thing.path + "/x", self.home, self.exists)
        return place[0] if place and (place[1] or thing.kind == FILE) else None

    def note(self, things, now):
        """What is on the screen now, the window in front first. Returns the work, or None."""
        spent, self.looked = min(STEP, max(0, now - self.looked)) if self.looked else 0, now
        if not self.enabled or not things:
            return None
        folder = self.project(things[0])
        if folder is None:
            # A note, or a picture from Bilder, in front: it belongs to the work that is open behind it.
            folder = next(filter(None, map(self.project, things)), None)
        if folder is None:
            return None
        here = [thing for thing in things if self.project(thing) in (None, folder)]
        work = self.all.get(folder) or Work(folder)
        before = list(work.things)
        open_now = {(thing.kind, thing.path) for thing in here}
        gone = [thing for thing in work.things if (thing.kind, thing.path) not in open_now]
        for thing in gone:
            thing.missed += spent
        old = {(thing.kind, thing.path): thing.box for thing in work.things}
        for thing in here:
            thing.box = thing.box or old.get((thing.kind, thing.path))
        work.things = (here + [thing for thing in gone if thing.missed <= REST])[:THINGS]
        work.when, self.all[folder] = now, work
        if work.things != before or now - self.written > MARGIN:
            self.write(now)
        return work

    def write(self, now):
        for folder in sorted(self.all, key=lambda one: -self.all[one].when)[WORKS:]:
            del self.all[folder]
        from model import write_atomic
        try:
            self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            write_atomic(self.path, json.dumps({
                folder: {"when": round(work.when), "things": [
                    [thing.kind, thing.path, thing.box, round(thing.missed)] for thing in work.things]}
                for folder, work in self.all.items()}, ensure_ascii=False))
            self.written = now
        except OSError:
            pass  # The work is there when it is asked for, only not where it stood.

    def forget(self):
        self.all = {}
        self.path.unlink(missing_ok=True)


def merged(latest, works, home, exists=os.path.exists):
    """Fortsätt's list: what Sök remembers was opened (projects.latest), and for the works that have been
    watched, what was open in them and where."""
    found = {project.folder: project for project in latest}
    for folder, work in works.items():
        things = [thing for thing in work.things if exists(thing.path)]
        if not things or not exists(folder):
            continue
        project = found.get(folder)
        if project is None:
            project = found[folder] = projects.Project(
                folder, any(exists(f"{folder}/{sign}") for sign in projects.SIGNS))
        elif work.when + REST < project.when:
            continue  # Opened again since, and closed before it was seen: what Sök says is newer.
        project.things, project.when = things, max(project.when, work.when)
        project.files = [thing.path for thing in things if thing.kind == FILE]
    return sorted(found.values(), key=lambda project: -project.when)[:projects.SHOWN]
