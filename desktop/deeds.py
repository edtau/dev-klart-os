"""Be, when Enter has been pressed: a Plan (ask.py) is done, and can be taken back. Runs off the GTK loop.

Everything that is made is new and has a name of its own. Nothing is written over, and nothing is ever deleted:
what is thrown goes to Papperskorgen. do() gives a function that puts everything back as it was.
"""
from pathlib import Path
import os
import tempfile
import zipfile

import ask
from lang import T
import model


def trash(path):
    from gi.repository import Gio
    Gio.File.new_for_path(str(path)).trash(None)


def untrash(paths):
    """Back from Papperskorgen, each to where it lay."""
    from gi.repository import Gio
    wanted = {str(path) for path in paths}
    bin_ = Gio.File.new_for_uri("trash:///")
    for info in bin_.enumerate_children("standard::name,trash::orig-path,trash::deletion-date", 0, None):
        where = info.get_attribute_byte_string("trash::orig-path")
        if where in wanted and not os.path.lexists(where):
            bin_.get_child(info.get_name()).move(Gio.File.new_for_path(where), Gio.FileCopyFlags.NOFOLLOW_SYMLINKS, None, None, None)


def made(path):
    """Takes back something new: to Papperskorgen, never gone."""
    return lambda: trash(path) if os.path.lexists(path) else None


def published(target, make):
    """A file under its name only when it is whole."""
    with tempfile.TemporaryDirectory(prefix=".klart-", dir=target.parent) as work:
        ready = Path(work) / target.name
        make(ready)
        model.rename_new(ready, target)


def packed(items, target):
    with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED, strict_timestamps=False) as archive:
        for item in items:
            if item.is_symlink():
                continue
            if not item.is_dir():
                archive.write(item, item.name)
                continue
            for folder, inside, files in os.walk(item):
                place = Path(folder)
                for name in files:
                    if not (place / name).is_symlink() and (place / name).is_file():
                        archive.write(place / name, (place / name).relative_to(item.parent))
                if not inside and not files:
                    archive.write(place, place.relative_to(item.parent))


def smaller(path, folder):
    """The picture, at the most SMALLER points across, as it was turned. A small one is copied as it is."""
    import shutil
    from gi.repository import GdkPixbuf
    kind, wide, tall = GdkPixbuf.Pixbuf.get_file_info(str(path))
    if kind is None:
        raise OSError(T("{name} kunde inte läsas.", name=path.name))
    if max(wide, tall) <= ask.SMALLER:
        shutil.copy2(path, model.child(folder, path.name))
        return
    found = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), ask.SMALLER, ask.SMALLER, True).apply_embedded_orientation()
    clear = found.get_has_alpha()
    target = folder / (path.stem + (".png" if clear else ".jpg"))
    number = 2
    while target.exists():
        target, number = folder / f"{path.stem} {number}{target.suffix}", number + 1
    found.savev(str(target), "png" if clear else "jpeg", [] if clear else ["quality"], [] if clear else ["88"])


def do(plan):
    """(what it came to, a function that takes it back)."""
    verb, items, target = plan.verb, plan.items, plan.target
    gone = [path for path in items if not os.path.lexists(path)]
    if gone:
        raise OSError(T("{name} finns inte längre.", name=gone[0].name))
    if verb == ask.BOOK:
        import bookpdf
        published(target, lambda ready: bookpdf.write(items, ready, target.stem))
        return target, made(target)
    if verb == ask.PACK:
        published(target, lambda ready: packed(items, ready))
        return target, made(target)
    if verb == ask.UNPACK:
        import archives
        out = archives.unpack(items[0])
        return out, made(out)
    if verb == ask.SHRINK:
        target.mkdir()
        try:
            for path in items:
                smaller(path, target)
        except Exception:
            for path in target.iterdir():
                path.unlink()
            target.rmdir()
            raise
        return target, made(target)
    if verb == ask.TRASH:
        for path in items:
            trash(path)
        return plan.target, lambda: untrash(items)
    if verb == ask.RENAME:
        return renamed(plan)
    if plan.fresh:
        target.mkdir()
    try:
        out = model.transfer(items, target, verb == ask.MOVE)
    except Exception:
        empty(target, plan.fresh)
        raise

    def back():
        for new, old in zip(out, items):
            if verb == ask.MOVE:
                model.transfer((new,), old.parent, True)
            else:
                trash(new)
        empty(target, plan.fresh)
    return target, back


def empty(folder, fresh):
    """A folder that was made for this goes again when nothing is left in it."""
    if fresh and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()


def renamed(plan):
    """New names all at once: by way of a folder of their own, so that Båten 2 can become Båten 1."""
    pairs = [(path, path.with_name(new)) for path, new in zip(plan.items, plan.names)]
    swap(pairs)
    return plan.target if len(pairs) > 1 else pairs[0][1], lambda: swap([(new, old) for old, new in pairs])


def swap(pairs):
    folders = {old.parent for old, _new in pairs}
    for folder in folders:
        here = [(old, new) for old, new in pairs if old.parent == folder]
        work = Path(tempfile.mkdtemp(prefix=".klart-", dir=folder))
        held, out = [], []
        try:
            for n, (old, new) in enumerate(here):
                model.rename_new(old, work / str(n))
                held.append((work / str(n), old, new))
            for at, old, new in held:
                model.rename_new(at, new)
                out.append((new, old))
        except OSError:
            done = {old for _new, old in out}
            for new, old in out:
                os.rename(new, work / f"back {old.name}")
            for _new, old in out:
                os.rename(work / f"back {old.name}", old)
            for at, old, _new in held:
                if old not in done:
                    os.rename(at, old)
            raise
        finally:
            if not any(work.iterdir()):  # Never with something in it: those are the person's files.
                work.rmdir()
