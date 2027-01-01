"""Packa upp: what Enter on a zip does in Utforskaren. No GTK here.

zip and tar need nothing but Python, so they work on every KLART. 7z, rar and the rest are read by 7-Zip
and The Unarchiver, which come with Xarchiver in the store.

An archive is someone else's list of names. Everything is unpacked in a hidden folder beside it and
moved to its place only when all of it is there, under a name that is free. Nothing is written outside that
folder, nothing is replaced, and what was interrupted leaves no trace.
"""
import bz2
import gzip
import lzma
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import tarfile
import tempfile
import zipfile

from lang import T
from model import rename_new

TAR = (".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tbz", ".tar.xz", ".txz")
ONE = {".gz": gzip.open, ".bz2": bz2.open, ".xz": lzma.open}  # One file, smaller, and no list of names.
# With a program from the store: (the endings, the commands that read them, the first that is there).
UNAR, SEVEN = ("unar", "-quiet", "-no-directory", "-output-directory"), ("7z", "x", "-y", "-bd")
OTHER = {".7z": (SEVEN, UNAR), ".rar": (UNAR, SEVEN), ".tar.zst": (SEVEN, UNAR), ".lzh": (UNAR, SEVEN),
         ".lha": (UNAR, SEVEN), ".arj": (UNAR, SEVEN), ".cab": (UNAR, SEVEN)}
ENDINGS = tuple(sorted({".zip", *TAR, *ONE, *OTHER}, key=len, reverse=True))  # .tar.gz before .gz.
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


def free(folder, name):
    """name, or "name 2": nothing is ever replaced."""
    target, n = folder / name, 2
    while target.exists() or target.is_symlink():
        target, n = folder / f"{name} {n}", n + 1
    return target


def safe(name):
    """Where a name in an archive belongs, or None for one that points out of it."""
    place = PurePosixPath(name.replace("\\", "/"))
    if place.is_absolute() or ".." in place.parts or "\0" in name or (place.parts and place.parts[0].endswith(":")):
        return None
    return place


def room(size, folder):
    if size > shutil.disk_usage(folder).free - ROOM:
        raise OSError(T("Det som ligger i arkivet får inte plats på disken."))


def zipped(path, folder):
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        if any(member.flag_bits & 1 for member in members):
            raise Locked(path)
        room(sum(member.file_size for member in members), folder)
        for member in members:
            name = member.filename
            if not member.flag_bits & 0x800 and not name.isascii():
                try:  # A Mac writes UTF-8 without saying so. Otherwise it is DOS's own letters, which Python knows.
                    name = name.encode("cp437").decode("utf-8")
                except (UnicodeEncodeError, UnicodeDecodeError):
                    pass
            place, mode = safe(name), member.external_attr >> 16
            if place is None or stat.S_ISLNK(mode) or place.parts[:1] == ("__MACOSX",):
                continue
            target = folder / place
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            left = member.file_size  # What it says. An archive that lies about it would fill the disk.
            with archive.open(member) as source, open(target, "wb") as out:
                while piece := source.read(1 << 20):
                    left -= len(piece)
                    if left < 0:
                        raise ValueError(T("Arkivet är skadat."))
                    out.write(piece)
            if mode & 0o100:
                target.chmod(0o755)


def tarred(path, folder):
    with tarfile.open(path) as archive:
        members = archive.getmembers()
        room(sum(member.size for member in members), folder)
        for member in members:
            try:  # Python's own rules: no way out of the folder, no devices, no odd rights.
                archive.extract(member, folder, filter="data")
            except tarfile.FilterError:
                continue


def single(path, folder, opened):
    with opened(path) as source, open(folder / name_of(path), "wb") as out:
        while piece := source.read(1 << 20):
            if shutil.disk_usage(folder).free < ROOM:
                raise OSError(T("Det som ligger i arkivet får inte plats på disken."))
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
        raise Locked(path) if "password" in said or "encrypted" in said else ValueError(T("Arkivet är skadat."))
    if kind == ".tar.zst":  # 7-Zip takes off the outer half only.
        inner = next((one for one in folder.iterdir() if one.suffix == ".tar"), None)
        if inner:
            tarred(inner, folder)
            inner.unlink()
    for one in folder.rglob("*"):  # A link that leads out of what was unpacked.
        if one.is_symlink() and not one.resolve().is_relative_to(folder.resolve()):
            one.unlink()


def unpack(path, folder=None):
    """Unpack beside the archive. One file or folder inside keeps its own name; more get a folder named
    after the archive. Returns what was made."""
    path = Path(path)
    folder, kind = Path(folder or path.parent), ending(path)
    if kind is None:
        raise ValueError(T("Det är inget arkiv."))
    with tempfile.TemporaryDirectory(prefix=".klart-", dir=folder) as work:
        inside = Path(work) / "inside"
        inside.mkdir()
        try:
            if kind == ".zip":
                zipped(path, inside)
            elif kind in TAR:
                tarred(path, inside)
            elif kind in ONE:
                single(path, inside, ONE[kind])
            else:
                other(path, inside, kind)
        except (zipfile.BadZipFile, tarfile.TarError, EOFError, lzma.LZMAError, NotImplementedError) as err:
            raise ValueError(T("Arkivet är skadat.")) from err
        found = list(inside.iterdir())
        if not found:
            raise ValueError(T("Arkivet är tomt."))
        made, name = (found[0], found[0].name) if len(found) == 1 else (inside, name_of(path))
        target = free(folder, name)
        rename_new(made, target)
        if made is inside:
            target.chmod(0o755)
        return target
