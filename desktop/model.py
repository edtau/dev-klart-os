"""KLART file navigation and settings. This module does not import GTK."""
import json
import os
from pathlib import Path
import tempfile

DEFAULTS = dict(dark=False, hidden=False, compact=False, titles=True,
                right=False, wallpaper="", flat=False, motion=False)


class Preferences:
    def __init__(self, path):
        self.path = path
        self.values = DEFAULTS.copy()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(raw, dict):
            for key, default in DEFAULTS.items():
                value = raw.get(key)
                if type(value) is type(default) and (not isinstance(value, str) or "\0" not in value):
                    self.values[key] = value

    def change(self, **updates):
        for key, value in updates.items():
            if key not in DEFAULTS or type(value) is not type(DEFAULTS[key]):
                raise ValueError(key)
        new = {**self.values, **updates}
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(new, f, ensure_ascii=False)
            os.replace(tmp, self.path)
            self.values.update(updates)
        finally:
            Path(tmp).unlink(missing_ok=True)


class History:
    def __init__(self, start):
        self.paths = [start]
        self.index = 0

    @property
    def path(self):
        return self.paths[self.index]

    def go(self, path, step=0):
        """Call only after successful enumeration so a failed path never traps Back."""
        if step:
            if not 0 <= self.index + step < len(self.paths):
                raise IndexError(step)
            self.index += step
        elif path != self.path:
            self.paths[self.index + 1:] = [path]
            self.index += 1
            if len(self.paths) > 100:
                self.paths.pop(0)
                self.index -= 1


def child(folder, name):
    if not name.strip() or name in (".", "..") or "/" in name or "\x00" in name:
        raise ValueError("Ange ett namn utan snedstreck.")
    target = folder / name
    if os.path.lexists(target):
        raise FileExistsError("Namnet används redan.")
    return target


def read_folder(folder, hidden):
    """Run off the GTK loop. Identify symlinks, with no target accessed."""
    result = []
    with os.scandir(folder) as entries:
        for entry in entries:
            if not hidden and entry.name.startswith("."):
                continue
            try:
                info = entry.stat(follow_symlinks=False)
                kind = 'folder' if entry.is_dir(follow_symlinks=False) else (
                    'link' if entry.is_symlink() else 'file')
                result.append((entry.name, kind, info.st_size, info.st_mtime))
            except OSError:
                continue
    return sorted(result, key=lambda row: (row[1] != 'folder', row[0].casefold()))


def visible(rows, query):
    needle = query.casefold().strip()
    return [row for row in rows if needle in row[0].casefold()]


def focus_targets(windows):
    return [w for w in windows if not w.is_active() and not w.is_minimized()
            and not w.is_skip_tasklist()]


def shelf_title(name, index, show_titles):
    """Keep title-free buttons distinct without disclosing window names to ATK."""
    title = " ".join((name or "").split()) if show_titles else ""
    return title or f"Fönster {index + 1}"
