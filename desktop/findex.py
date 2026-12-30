"""Local file-name index for Super + Space. Names only, never file contents.

This module does not import GTK. The desktop process owns the watcher and
passes in callables for directory monitors, timers and background work.

One line per file or folder, here and in the file: when it was last changed (seconds, ten digits), a
space and its path; a folder's path ends with /. The whole home folder is read when the desktop starts. After that only the
folders where a name changed are read again (update), and the rest of the index stays as it is.
"""
from collections import deque
import os
from pathlib import Path
import tempfile

import xdg

HEADER = "klart-index 2"
LIMIT = 20000          # Indexed file names
BUDGET = 60000         # Examined directory entries per scan
DEPTH = 8              # Directory levels below each selected folder
WATCH = 4096           # Directory monitors
SKIP = frozenset({"node_modules", "__pycache__"})
DELAY = 1500           # ms of quiet before a rebuild after a name change
MANY = 64              # With more changed folders than this, the whole of it is read again
# What a build leaves behind, beside the file that says so: thousands of names nobody looks for.
BUILT = {"build": frozenset({"pubspec.yaml", "CMakeLists.txt", "build.gradle", "build.gradle.kts", "meson.build",
                             "setup.py", "pyproject.toml", "package.json"}),
         "target": frozenset({"Cargo.toml", "pom.xml"}), "dist": frozenset({"package.json", "pyproject.toml"})}


def index_path(home, env=os.environ):
    return xdg.cache(env, home) / "klart/filnamn.idx"


def roots(folders, home):
    """Existing, absolute, non-overlapping folders. An empty selection means home."""
    chosen = []
    for raw in folders or [str(home)]:
        if not isinstance(raw, str) or not raw.startswith("/") or "\0" in raw:
            continue
        path = Path(os.path.normpath(raw))
        if path.is_dir() and not path.is_symlink() and path not in chosen:
            chosen.append(path)
    chosen.sort(key=lambda p: len(p.parts))
    kept = []
    for path in chosen:
        if not any(path.is_relative_to(parent) for parent in kept):
            kept.append(path)
    return kept


PATH = 11  # Where the path starts in a line.


def line(path, when=0):
    """An index line. Folders have no time: theirs says nothing about what is in them."""
    return f"{min(max(0, int(when)), 9999999999):010d} {path}"


def listed(folder, most=LIMIT):
    """(files, folders) in one folder: the files as index lines, the folders as paths. Hidden entries, symbolic links,
    special files, names that cannot be shown on one line and what a build leaves are skipped.
    Raises OSError when the folder cannot be read."""
    files, dirs = [], []
    with os.scandir(folder) as it:
        entries = sorted(it, key=lambda e: e.name)
    names = {entry.name for entry in entries}
    if "pyvenv.cfg" in names:
        return files, dirs  # Python's own copy of itself for a project.
    for entry in entries:
        name = entry.name
        if name.startswith(".") or name in SKIP or not name.isprintable():
            continue
        try:
            if entry.is_symlink():
                continue
            if entry.is_dir(follow_symlinks=False):
                if not (name in BUILT and names & BUILT[name]):
                    dirs.append(entry.path)
            elif len(files) < most and entry.is_file(follow_symlinks=False):
                files.append(line(entry.path, entry.stat(follow_symlinks=False).st_mtime))
        except OSError:
            continue
    return files, dirs


def scan(folders, limit=LIMIT, budget=BUDGET, depth=DEPTH):
    """Breadth first, so shallow names survive the limits. Returns (lines, dirs): a line
    for every file and every folder, and the folders that were read."""
    found, dirs = [], []
    queue = deque((folder, 0) for folder in folders)
    room = min(limit, budget)
    while queue and room > 0 and budget > 0:
        folder, level = queue.popleft()
        try:
            files, below = listed(folder, room)
        except OSError:
            continue
        dirs.append(Path(folder))
        found += files
        budget -= len(files) + len(below)
        room = min(room - len(files), budget)
        if level < depth:
            found += [line(path + "/") for path in below]
            queue.extend((path, level + 1) for path in below)
    return found, dirs


def count(lines):
    """How many of them are files."""
    return sum(1 for text in lines if text[-1] != "/")


def update(lines, changed, roots, depth=DEPTH):
    """The lines after names changed in some folders, which are the only ones read. New folders are
    read all the way down, and what was in one that has gone is dropped.
    Returns (lines, new folders read, folders gone)."""
    roots = {str(root).rstrip("/") + "/" for root in roots}
    known = roots.union(text[PATH:] for text in lines if text[-1] == "/")
    fresh, new, gone = [], [], []
    for folder in sorted({str(folder).rstrip("/") + "/" for folder in changed} & known):
        if folder.startswith(tuple(gone)):
            continue
        size = len(folder)
        try:
            files, below = listed(folder.rstrip("/") or "/")
        except OSError:
            gone.append(folder)
            continue
        here = {path + "/" for path in below}
        gone += [path for path in known if path.startswith(folder) and path not in here
                 and path != folder and "/" not in path[size:-1]]
        # What was in the folder itself, and not further down: read just now.
        lines = [text for text in lines if not (text.startswith(folder, PATH) and len(text) > PATH + size
                                                and "/" not in text[PATH + size:-1])]
        fresh += files
        level = folder.count("/") - next(root for root in roots if folder.startswith(root)).count("/")
        if level >= depth:
            continue
        fresh += map(line, sorted(here))
        for path in sorted(here - known):
            more, dirs = scan([path[:-1]], depth=depth - level - 1)
            fresh += more
            new += dirs
    lost = tuple(gone)
    if lost:  # A folder that has gone takes everything below it along.
        lines = [text for text in lines if not text.startswith(lost, PATH)]
        fresh = [text for text in fresh if not text.startswith(lost, PATH)]
        gone = [path for path in known if path.startswith(lost)]
    return lines + fresh, new, {path[:-1] for path in gone}


def write(path, lines):
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(HEADER + "\n")
            out.write("".join(text + "\n" for text in lines))
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def lines_of(path):
    """The index's lines, or None when no usable one exists, so callers can tell empty from missing."""
    try:
        header, _, text = Path(path).read_text(encoding="utf-8").partition("\n")
    except (OSError, UnicodeDecodeError):
        return None
    if header != HEADER:
        return None
    return [one for one in text.split("\n") if one[PATH - 1:PATH + 1] == " /" and one.isprintable()
            and one[:PATH - 1].isdecimal()]


def load(path):
    """(paths, times) for Sök, a folder's path with / at its end, or None."""
    lines = lines_of(path)
    return None if lines is None else ([one[PATH:] for one in lines], [int(one[:PATH - 1]) for one in lines])


def read(path, limit=LIMIT):
    """The files' paths alone, or None: for the simpler search (fuzzel) KLART has in reserve."""
    lines = lines_of(path)
    return None if lines is None else [one[PATH:] for one in lines if one[-1] != "/"][:limit]


SEP = "  ·  "  # Name first, then where it lives: the eye finds the name, the match starts there.


def where(folder, inside):
    return folder or ("hem" if inside else "/")


def labels(files, home):
    """Map each search label to its path. String slicing keeps 10 000 names cheap."""
    prefix = str(home).rstrip("/") + "/"
    size = len(prefix)
    found = {}
    for name in files:
        inside = name.startswith(prefix)
        folder, _, base = (name[size:] if inside else name).rpartition("/")
        found[base + SEP + where(folder, inside)] = name
    return found


def label(path, home):
    return next(iter(labels([path], home)))


def remove(path):
    path.unlink(missing_ok=True)


class Watcher:
    """Keep the index current. All callables are supplied by the caller.

    monitor(path, callback) -> object with cancel(); callback() on a name change.
    schedule(ms, fn) -> handle; unschedule(handle).
    submit(work, done) runs work() away from the UI thread and done(result) on it.

    The whole index is made when it is turned on. A changed name then costs one folder: that folder
    is read again, and only new folders get a monitor and folders that have gone lose theirs.
    """

    def __init__(self, path, monitor, schedule, unschedule, submit):
        self.path = path
        self.monitor, self.schedule, self.unschedule, self.submit = monitor, schedule, unschedule, submit
        self.folders, self.enabled = [], False
        self.monitors, self.timer = {}, None  # {folder: its monitor}
        self.running = self.dirty = False
        self.touched = set()  # Folders with a changed name since the index was last written.
        self.whole = True  # The next time reads everything.
        self.count = None
        self.error = None
        self.generation = 0

    def configure(self, enabled, folders):
        self.enabled, self.folders = enabled, list(folders)
        self.generation += 1
        if not enabled:
            self.cancel()
            self.count = None
            try:
                remove(self.path)
            except OSError as err:
                self.error = err
            return
        self.rebuild()

    def cancel(self):
        self.unwatch(list(self.monitors))
        if self.timer is not None:
            self.unschedule(self.timer)
            self.timer = None

    def unwatch(self, folders):
        for folder in folders:
            item = self.monitors.pop(folder, None)
            if item is not None:
                item.cancel()

    def watch(self, folders):
        for folder in folders:
            if len(self.monitors) >= WATCH:
                return
            if folder not in self.monitors:
                self.monitors[folder] = self.monitor(folder, lambda f=folder: self.changed(f))

    def changed(self, folder=None):
        if not self.enabled:
            return
        if folder is not None:
            self.touched.add(folder)
        if self.timer is None:
            self.timer = self.schedule(DELAY, self.fire)

    def fire(self):
        self.timer = None
        self.run()
        return False

    def rebuild(self):
        """The whole index again."""
        self.whole = True
        self.run()

    def run(self):
        if self.running:
            self.dirty = True
            return
        self.running, self.dirty = True, False
        generation, folders, path = self.generation, self.folders, self.path
        touched, self.touched = self.touched, set()
        whole, self.whole = self.whole or not touched or len(touched) > MANY, False

        def work():
            old = None if whole else lines_of(path)
            # At a limit, which names fit is decided by all of them together.
            if old is not None and count(old) < LIMIT:
                lines, new, gone = update(old, touched, folders)
                if count(lines) < LIMIT:
                    write(path, lines)
                    return count(lines), new, gone
            lines, dirs = scan(folders)
            write(path, lines)
            return count(lines), dirs, None

        def done(result):
            self.running = False
            if not self.enabled:
                # Turned off while scanning. The finished scan must not leave names behind.
                try:
                    remove(self.path)
                except OSError as err:
                    self.error = err
                return
            if isinstance(result, Exception):
                self.error, self.whole = result, True  # The next one starts over.
            elif generation == self.generation:
                (self.count, dirs, gone), self.error = result, None
                if gone is None:  # Everything was read: exactly these folders are watched.
                    kept = set(dirs[:WATCH])
                    self.unwatch([folder for folder in self.monitors if folder not in kept])
                else:
                    self.unwatch([Path(folder) for folder in gone])
                self.watch(dirs)
            if generation != self.generation:
                self.rebuild()
            elif self.dirty:
                self.run()

        self.submit(work, done)
