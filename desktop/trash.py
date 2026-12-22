"""The trash, as the freedesktop.org Trash specification describes it.

GIO puts files there (Utforskaren uses Gio.File.trash). This module lists, restores and
deletes them without GTK, so every step is tested. Files on the home disk go to
~/.local/share/Trash. Files on a USB disk go to .Trash-UID at the top of that disk.
"""
from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
import shutil
import stat
from urllib.parse import quote, unquote

from model import move_across, rename_new
from lang import T


@dataclass(frozen=True)
class Item:
    name: str        # Name in the trash's files folder.
    origin: Path     # Where it was.
    deleted: datetime | None
    folder: bool
    size: int
    file: Path
    info: Path


def home_trash(env=os.environ, home=Path.home()):
    data = env.get("XDG_DATA_HOME") or str(home / ".local/share")
    return Path(data) / "Trash"


def places(home, mounts, uid=None):
    """(trash folder, disk top or None). None means paths in the info files are absolute."""
    uid = os.getuid() if uid is None else uid
    found = [(home, None)]
    for top in mounts:
        top = Path(top)
        shared = top / ".Trash"
        try:
            meta = shared.lstat()
            # The spec allows a shared .Trash only if it is a real, sticky folder.
            if stat.S_ISDIR(meta.st_mode) and meta.st_mode & stat.S_ISVTX:
                found.append((shared / str(uid), top))
        except OSError:
            pass
        found.append((top / f".Trash-{uid}", top))
    return [(folder, top) for folder, top in found if (folder / "info").is_dir()]


def parse(text, top):
    """Path and deletion time from a .trashinfo file. Raises ValueError if it is not one."""
    lines = [line.strip() for line in text.splitlines()]
    if "[Trash Info]" not in lines:
        raise ValueError("Ingen [Trash Info]")
    values = {}
    for line in lines[lines.index("[Trash Info]") + 1:]:
        if line.startswith("["):
            break
        key, sep, value = line.partition("=")
        if sep:
            values.setdefault(key.strip(), value.strip())
    raw = values.get("Path")
    if not raw:
        raise ValueError("Ingen Path")
    path = Path(unquote(raw))
    if not path.is_absolute():
        if top is None:
            raise ValueError(T("Relativ sökväg i hemmets papperskorg"))
        path = Path(top) / path
    if ".." in path.parts:
        raise ValueError(T("Sökvägen lämnar disken"))
    try:
        deleted = datetime.fromisoformat(values.get("DeletionDate", ""))
    except ValueError:
        deleted = None
    return path, deleted


def info_text(origin, top, when):
    """What GIO writes, so a file trashed by KLART restores in any other program too."""
    path = str(Path(origin).relative_to(top)) if top else str(origin)
    return f"[Trash Info]\nPath={quote(path)}\nDeletionDate={when:%Y-%m-%dT%H:%M:%S}\n"


def read(places_list):
    items = []
    for folder, top in places_list:
        try:
            infos = sorted((folder / "info").iterdir())
        except OSError:
            continue
        for info in infos:
            if info.suffix != ".trashinfo":
                continue
            name = info.name[:-len(".trashinfo")]
            file = folder / "files" / name
            try:
                origin, deleted = parse(info.read_text(encoding="utf-8", errors="replace"), top)
                meta = file.lstat()
            except (OSError, ValueError):
                continue  # An info file without its file is left for the user's other tools.
            items.append(Item(name, origin, deleted, stat.S_ISDIR(meta.st_mode), meta.st_size, file, info))
    items.sort(key=lambda item: item.deleted or datetime.min, reverse=True)
    return items


def restore(item):
    """Put one item back where it was. Never replaces anything."""
    target = item.origin
    if target.exists() or target.is_symlink():
        raise FileExistsError(T("{target} finns redan. Byt namn på den först.", target=target))
    target.parent.mkdir(parents=True, exist_ok=True)
    meta = item.file.lstat()
    if meta.st_dev == target.parent.stat().st_dev:
        rename_new(item.file, target)
    else:
        move_across(item.file, meta, target)
    item.info.unlink(missing_ok=True)
    return target


def remove(path):
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def purge(items):
    """Delete for good. The info file goes last, so an interrupted purge is still listed."""
    done = 0
    for item in items:
        try:
            remove(item.file)
            item.info.unlink(missing_ok=True)
        except OSError as err:
            raise OSError(T("{done} av {n} raderade.", done=done, n=len(items)) + f" {err}") from err
        done += 1
    return done


def describe(item, home):
    """Name, the folder it came from in the user's words, and when."""
    folder = item.origin.parent
    try:
        where = "Hem" if folder == home else str(folder.relative_to(home))
    except ValueError:
        where = str(folder)
    when = item.deleted.strftime("%Y-%m-%d  %H:%M") if item.deleted else ""
    return item.origin.name, where, when
