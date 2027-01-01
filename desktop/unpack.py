"""Packa upp: an archive opened in Utforskaren becomes what is in it, beside the archive. No GTK.

All of it is unpacked into a hidden folder in the same place first and gets its name only when every
file is there, so an archive that breaks off half way leaves nothing behind. Nothing is ever replaced:
a name that is taken gets a number. Only Python's own zipfile and tarfile, no other program.
"""
import io
import lzma
import os
from pathlib import Path
import shutil
import stat
import tarfile
import tempfile
import time
import zipfile
import zlib

from lang import T
from model import rename_new

TARS = (".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz")
# By name, never by what the file holds: .odt, .epub, .jar and .apk are zip files too, and not to be unpacked.
ENDINGS = (".zip", *TARS)
DESKTOP = "klart-packa-upp.desktop"
# An editor shows an archive as noise. One that has been chosen for them, often by mistake, gives way.
EDITORS = frozenset({"com.visualstudio.CodeOSS.desktop", "codium.desktop", "geany.desktop"})
BROKEN = (zipfile.BadZipFile, tarfile.ReadError, zlib.error, lzma.LZMAError, EOFError)
MAC = ("__MACOSX", ".DS_Store")  # What a Mac puts in its zip files for itself.


class Read(io.FileIO):
    """An archive that says how much of it has been read, also in the middle of one large file."""

    def __init__(self, path):
        super().__init__(path)
        self.size, self.told = max(1, path.stat().st_size), lambda share: None

    def readinto(self, buffer):
        count = super().readinto(buffer)
        self.told(min(1, self.tell() / self.size))
        return count


def ending(name):
    return next((end for end in sorted(ENDINGS, key=len, reverse=True) if name.lower().endswith(end)), "")


def usable(path):
    return bool(ending(path.name)) and path.is_file()


def ours(app_id):
    """Does KLART unpack it when it is opened? Yes, unless another program than an editor was chosen."""
    return app_id is None or app_id == DESKTOP or app_id in EDITORS


def numbered(name, n, folder):
    """Resa, Resa 2, Resa 3 … The number comes before a file's ending, never inside a folder's name."""
    if n == 1:
        return name
    stem, dot = (name, "") if folder else os.path.splitext(name)
    return f"{stem} {n}{dot}"


def publish(source, folder, name):
    """Give what is unpacked its name in folder: the first one that is free."""
    n, is_folder = 1, source.is_dir()
    while True:
        made = folder / numbered(name, n, is_folder)
        try:
            rename_new(source, made)
            return made
        except FileExistsError:
            n += 1


def lettered(entry):
    """A Mac writes its letters as UTF-8 without saying so: then å comes out as two signs of DOS's."""
    if entry.flag_bits & 0x800 or entry.filename.isascii():
        return entry.filename
    try:
        return entry.filename.encode("cp437").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return entry.filename  # DOS's own letters, which Python knows.


def unzip(path, work, told):
    with Read(path) as raw, io.BufferedReader(raw, 1 << 20) as file, zipfile.ZipFile(file) as archive:
        for entry in archive.infolist():
            entry.filename = lettered(entry)
        entries = [e for e in archive.infolist() if not set(e.filename.split("/")) & set(MAC)]
        if any(e.flag_bits & 1 for e in entries):
            raise ValueError(T("{name} har ett lösenord. Xarchiver i Program kan öppna den.", name=path.name))
        if sum(e.file_size for e in entries) > shutil.disk_usage(work).free:
            raise OSError(T("{name} får inte plats på disken.", name=path.name))
        raw.told = told  # Not before: the list of contents comes last in a zip file.
        links = []
        for entry in entries:
            mode = entry.external_attr >> 16 if entry.create_system == 3 else 0  # 3: packed on Unix.
            target = Path(archive.extract(entry, work))  # Never outside work, whatever the name says.
            if stat.S_ISLNK(mode):
                links.append(target)
            elif not entry.is_dir():
                if mode & 0o111:  # A program stays one, for those who may read it.
                    now = target.stat().st_mode
                    target.chmod(now | (now & 0o444) >> 2)
                try:
                    when = time.mktime((*entry.date_time, 0, 0, -1))
                    os.utime(target, (when, when))
                except (ValueError, OverflowError, OSError):
                    pass  # A date that does not exist: the file is new today.
        # Links last, when no file can be written through them, and only those that stay inside.
        for link in links:
            to = os.fsdecode(link.read_bytes())
            inside = os.path.realpath(link.parent / to)
            if not os.path.isabs(to) and Path(inside).is_relative_to(os.path.realpath(work)):
                link.unlink()
                link.symlink_to(to)


def untar(path, work, told):
    with Read(path) as raw, io.BufferedReader(raw, 1 << 20) as file, tarfile.open(fileobj=file, mode="r:*") as archive:
        raw.told = told
        entries = (entry for entry in archive if not set(entry.name.split("/")) & set(MAC))
        try:
            archive.extractall(work, members=entries, filter="data")
        except tarfile.FilterError:
            raise ValueError(T("{name} har filer som vill hamna utanför mappen, och packades inte upp.",
                               name=path.name)) from None


def unpack(path, told=lambda share: None):
    """What was unpacked: the one folder or file the archive holds, or else a folder with the archive's
    name. told(share) hears how far it has come, from 0 to 1."""
    folder = path.parent
    with tempfile.TemporaryDirectory(prefix=".klart-", dir=folder) as base:
        work = Path(base) / "allt"
        work.mkdir()
        try:
            (unzip if ending(path.name) == ".zip" else untar)(path, work, told)
        except BROKEN:
            raise ValueError(T("{name} är skadad eller inte färdighämtad. Hämta den igen.", name=path.name)) from None
        except NotImplementedError:
            raise ValueError(T("{name} är packad på ett sätt som KLART inte kan läsa. Prova Xarchiver i Program.",
                               name=path.name)) from None
        found = list(work.iterdir())
        if not found:
            raise ValueError(T("{name} är tom.", name=path.name))
        if len(found) == 1:
            return publish(found[0], folder, found[0].name)
        return publish(work, folder, path.name[:-len(ending(path.name))].strip() or T("Uppackat"))
