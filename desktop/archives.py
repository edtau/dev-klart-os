"""Packa upp, every kind there is: zip and tar with Python alone (unpack.py), one packed file (.gz, .bz2, .xz), and
with the programs that come with Xarchiver in the store also 7z, rar and the older ones. No GTK.

As with zip and tar, all of it is unpacked into a hidden folder first, nothing is ever replaced, and an archive
that breaks off half way leaves nothing behind.
"""
import bz2
import gzip
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from lang import T
import unpack as zips

ONE = {".gz": gzip.open, ".bz2": bz2.open, ".xz": lzma.open}  # One file, smaller, and no list of names.
# With a program from the store: (the endings, the commands that read them, the first that is there).
UNAR, SEVEN = ("unar", "-quiet", "-no-directory", "-output-directory"), ("7z", "x", "-y", "-bd")
OTHER = {".7z": (SEVEN, UNAR), ".rar": (UNAR, SEVEN), ".tar.zst": (SEVEN, UNAR), ".lzh": (UNAR, SEVEN),
         ".lha": (UNAR, SEVEN), ".arj": (UNAR, SEVEN), ".cab": (UNAR, SEVEN)}
ENDINGS = tuple(sorted({*zips.ENDINGS, *ONE, *OTHER}, key=len, reverse=True))  # .tar.gz before .gz.
ROOM = 64 << 20  # Left on the disk, whatever the archive holds.


class Missing(Exception):
    """This kind needs Xarchiver from the store."""


class Locked(ValueError):
    """It has a password."""


def ending(path):
    name = Path(path).name.lower()
    return next((one for one in ENDINGS if name.endswith(one) and len(name) > len(one)), None)


def name_of(path):
    """Semester.tar.gz is unpacked as Semester."""
    return Path(path).name[:-len(ending(path))].strip() or Path(path).name


def reader(kind, which=shutil.which):
    return next((list(command) for command in OTHER[kind] if which(command[0])), None)


def single(path, folder, opened):
    with opened(path) as source, open(folder / name_of(path), "wb") as out:
        while piece := source.read(1 << 20):
            if shutil.disk_usage(folder).free < ROOM:
                raise OSError(T("{name} får inte plats på disken.", name=path.name))
            out.write(piece)


def other(path, folder, kind):
    command = reader(kind)
    if command is None:
        raise Missing(path)
    if command[0] == "unar":
        command += [str(folder), str(path)]
    else:
        command += [f"-o{folder}", str(path)]
    # No password to type: without a keyboard both programs say that it is wrong, and stop.
    done = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace",
                          env={**os.environ, "LC_ALL": "C.UTF-8"})
    if done.returncode:
        said = (done.stdout + done.stderr).lower()
        if "password" in said or "encrypted" in said:
            raise Locked(T("{name} har ett lösenord. Xarchiver i Program kan öppna den.", name=path.name))
        raise EOFError
    if kind == ".tar.zst":  # 7-Zip takes off the outer half only.
        inner = next((one for one in folder.iterdir() if one.suffix == ".tar"), None)
        if inner:
            zips.untar(inner, folder, lambda share: None)
            inner.unlink()
    for one in folder.rglob("*"):  # A link that leads out of what was unpacked.
        if one.is_symlink() and not one.resolve().is_relative_to(folder.resolve()):
            one.unlink()


def unpack(path, told=lambda share: None):
    """What was made: the one file or folder inside, or a folder named after the archive. told(share) hears how far
    a zip or tar has come; the others say nothing on their way."""
    path = Path(path)
    if zips.ending(path.name):
        return zips.unpack(path, told)
    kind = ending(path)
    if kind is None:
        raise ValueError(T("Det är inget arkiv."))
    with tempfile.TemporaryDirectory(prefix=".klart-", dir=path.parent) as base:
        work = Path(base) / "allt"
        work.mkdir()
        try:
            single(path, work, ONE[kind]) if kind in ONE else other(path, work, kind)
        except (EOFError, lzma.LZMAError, gzip.BadGzipFile, *zips.BROKEN):
            raise ValueError(T("{name} är skadad eller inte färdighämtad. Hämta den igen.", name=path.name)) from None
        found = list(work.iterdir())
        if not found:
            raise ValueError(T("{name} är tom.", name=path.name))
        return zips.publish(found[0], path.parent, found[0].name) if len(found) == 1 else zips.publish(work, path.parent, name_of(path))
