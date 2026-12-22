"""Packar upp hämtade arkiv så att spelet går att starta direkt.

Aminet lägger nästan allt i .lha, och många spel kommer som .zip. Spelfilerna i arkivet
(.adf, .dms, .d64, .prg …, allt med en filändelse som bara ett system använder) flyttas till
rätt systemmapp, och arkivet tas bort när något kom ut. Inget annat i arkivet packas upp:
filerna läses en och en och sparas under säkra namn, så ett arkiv kan aldrig skriva utanför
biblioteket.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from ..core import systems
from .downloader import safe_filename

ARCHIVES = (".zip", ".lha", ".lzh")
MEMBER_LIMIT = 256 * 1024 * 1024  # En spelfil större än så är inget spel för de här systemen.


def is_archive(path: Path) -> bool:
    return path.suffix.lower() in ARCHIVES


# Systems whose games are a folder of files, not one file: an .exe alone is not a DOS game.
FOLDER_SYSTEMS = {"dos"}


def _system_for(name: str, hint: str | None = None) -> str | None:
    """The system a file in an archive is for: the only one using its extension, else the one the
    search was for, else the Commodore 64 for the formats it shares with its siblings."""
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if not ext:
        return None
    candidates = [s.id for s in systems.SYSTEMS if ext in s.extensions and s.id not in FOLDER_SYSTEMS]
    if len(candidates) == 1:
        return candidates[0]
    if hint in candidates:
        return hint
    return "c64" if "c64" in candidates else None


def _place(root: Path, name: str, data_source, system_id: str) -> Path:
    dest = root / system_id / safe_filename(name)
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    try:
        with open(part, "wb") as out:
            shutil.copyfileobj(data_source, out, 1 << 20)
        part.replace(dest)
    finally:
        part.unlink(missing_ok=True)
    return dest


def _from_zip(archive: Path, root: Path, hint: str | None = None) -> list[Path]:
    found = []
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            system_id = _system_for(info.filename, hint)
            if info.is_dir() or system_id is None or info.file_size > MEMBER_LIMIT:
                continue
            with zf.open(info) as src:
                found.append(_place(root, info.filename, src, system_id))
    return found


def _from_lha(archive: Path, root: Path, run=subprocess.run, which=shutil.which,
              hint: str | None = None) -> list[Path]:
    """lha (Lhasa) packar upp i en tom tillfällig mapp; bara spelfiler flyttas därifrån."""
    tool = which("lha")
    if tool is None:
        return []
    found = []
    with tempfile.TemporaryDirectory(prefix="emu-lha-") as tmp:
        done = run([tool, "xq", str(archive.resolve())], cwd=tmp, capture_output=True, timeout=120)
        if done.returncode != 0:
            return []
        base = Path(tmp).resolve()
        for path in sorted(base.rglob("*")):
            if path.is_symlink() or not path.is_file() or base not in path.resolve().parents:
                continue
            system_id = _system_for(path.name, hint)
            if system_id is None or path.stat().st_size > MEMBER_LIMIT:
                continue
            with open(path, "rb") as src:
                found.append(_place(root, path.name, src, system_id))
    return found


def unpack(archive: Path, root: Path, run=subprocess.run, which=shutil.which,
           hint: str | None = None) -> list[Path]:
    """Spelfilerna ur ett arkiv, i rätt systemmapp under root. Arkivet tas bort om något kom ut.
    hint: systemet som sökningen gällde, för filändelser som flera system delar (.d64, .prg)."""
    archive = Path(archive)
    try:
        if archive.suffix.lower() == ".zip":
            found = _from_zip(archive, root, hint)
        elif archive.suffix.lower() in (".lha", ".lzh"):
            found = _from_lha(archive, root, run, which, hint)
        else:
            return []
    except (zipfile.BadZipFile, OSError, subprocess.TimeoutExpired):
        return []
    if found:
        source = archive.with_name(archive.name + ".source.json")
        try:
            note = source.read_text(encoding="utf-8")
        except OSError:
            note = ""
        for game in found:  # Where each game came from, and its licence, stays beside it.
            meta = game.with_name(game.name + ".source.json")
            if note and not meta.exists():
                meta.write_text(note, encoding="utf-8")
        archive.unlink(missing_ok=True)
        source.unlink(missing_ok=True)
    return sorted(set(found))
