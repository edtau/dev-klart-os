"""Local file-name index for Super + Space. Names only, never file contents.

This module does not import GTK. The desktop process owns the watcher and
passes in callables for directory monitors, timers and background work.
"""
from collections import deque
import os
from pathlib import Path
import tempfile

HEADER = "klart-index 1"
LIMIT = 20000          # Indexed file names
BUDGET = 60000         # Examined directory entries per scan
DEPTH = 8              # Directory levels below each selected folder
WATCH = 4096           # Directory monitors
SKIP = frozenset({"node_modules", "__pycache__"})
DELAY = 1500           # ms of quiet before a rebuild after a name change


def index_path(home, env=os.environ):
    cache = env.get("XDG_CACHE_HOME", "")
    base = Path(cache) if cache.startswith("/") else Path(home) / ".cache"
    return base / "klart/filnamn.idx"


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


def scan(folders, limit=LIMIT, budget=BUDGET, depth=DEPTH):
    """Breadth first, so shallow names survive the limits. Returns (files, dirs).

    Hidden entries, symbolic links, special files and names that cannot be
    shown on one line are skipped. Unreadable folders are ignored.
    """
    files, dirs = [], []
    queue = deque((root, 0) for root in folders)
    examined = 0
    while queue and len(files) < limit and examined < budget:
        folder, level = queue.popleft()
        try:
            with os.scandir(folder) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError:
            continue
        dirs.append(folder)
        for entry in entries:
            examined += 1
            if examined > budget or len(files) >= limit:
                break
            name = entry.name
            if name.startswith(".") or name in SKIP or not name.isprintable():
                continue
            try:
                if entry.is_symlink():
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if level < depth:
                        queue.append((Path(entry.path), level + 1))
                elif entry.is_file(follow_symlinks=False):
                    files.append(entry.path)
            except OSError:
                continue
    return files, dirs


def write(path, files):
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(HEADER + "\n")
            for name in files:
                out.write(name + "\n")
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def read(path, limit=LIMIT):
    """Return None when no usable index exists, so callers can tell empty from missing."""
    try:
        with open(path, encoding="utf-8") as src:
            if src.readline().rstrip("\n") != HEADER:
                return None
            files = []
            for line in src:
                name = line.rstrip("\n")
                if name.startswith("/") and name.isprintable():
                    files.append(name)
                    if len(files) >= limit:
                        break
            return files
    except (OSError, UnicodeDecodeError):
        return None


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
    """

    def __init__(self, path, monitor, schedule, unschedule, submit):
        self.path = path
        self.monitor, self.schedule, self.unschedule, self.submit = monitor, schedule, unschedule, submit
        self.folders, self.enabled = [], False
        self.monitors, self.timer = [], None
        self.running = self.dirty = False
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
        self.unwatch()
        if self.timer is not None:
            self.unschedule(self.timer)
            self.timer = None

    def unwatch(self):
        for item in self.monitors:
            item.cancel()
        self.monitors = []

    def changed(self):
        if self.enabled and self.timer is None:
            self.timer = self.schedule(DELAY, self.fire)

    def fire(self):
        self.timer = None
        self.rebuild()
        return False

    def rebuild(self):
        if self.running:
            self.dirty = True
            return
        self.running, self.dirty = True, False
        generation, folders, path = self.generation, self.folders, self.path

        def work():
            files, dirs = scan(folders)
            write(path, files)
            return files, dirs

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
                self.error = result
            elif generation == self.generation:
                files, dirs = result
                self.count, self.error = len(files), None
                self.unwatch()
                self.monitors = [self.monitor(d, self.changed) for d in dirs[:WATCH]]
            if self.dirty or generation != self.generation:
                self.rebuild()

        self.submit(work, done)
