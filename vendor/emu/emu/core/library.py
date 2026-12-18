"""Skannar spelmappar och bygger upp biblioteket.

Rekommenderad struktur (samma som EmulationStation/RetroArch):

    ~/Games/roms/amiga/Lemmings.adf
    ~/Games/roms/amiga/Monkey Island (Disk 1 of 4).adf   <- grupperas till ett spel
    ~/Games/roms/nes/Micro Mages.nes
    ~/Games/roms/dos/Doom/dosbox.conf                    <- en mapp = ett spel
    ~/Games/roms/whatever/Spelet/emu.toml                <- egen beskrivning

Filer i okända mappar känns igen på unika filändelser (.adf, .gba …).
"""

from __future__ import annotations

import re
import tomllib
from collections import defaultdict
from collections.abc import Iterable, Sequence
from pathlib import Path

from . import systems
from .models import Game, System

SIDECAR = "emu.toml"
_DISK = re.compile(
    r"[\s_\-]*[\(\[]?\s*(?:disk|disc|side|cd)[\s_\-]*(?P<n>\d+|[a-h])\b(?:\s*of\s*\d+)?\s*[\)\]]?",
    re.IGNORECASE,
)
_TAG = re.compile(r"[\(\[]([^\)\]]+)[\)\]]")
_DOS_SKIP = re.compile(r"setup|install|config|uninst|readme|setsound", re.IGNORECASE)


def clean_title(stem: str) -> tuple[str, tuple[str, ...]]:
    tags = tuple(t.strip() for t in _TAG.findall(stem) if t.strip())
    title = _TAG.sub(" ", stem).replace("_", " ")
    title = re.sub(r"\s+", " ", title).strip(" -")
    return title or stem, tags


def _disk_key(stem: str) -> tuple[str, int] | None:
    m = _DISK.search(stem)
    if not m:
        return None
    n = m.group("n").lower()
    index = int(n) if n.isdigit() else ord(n) - ord("a") + 1
    base = (stem[: m.start()] + stem[m.end():]).strip()
    return base, index


def parse_m3u(path: Path) -> list[Path]:
    out = []
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append((path.parent / line).resolve())
    return out


class LibraryScanner:
    def __init__(self, roots: Sequence[Path]) -> None:
        self._roots = [Path(r).expanduser() for r in roots]

    def scan(self) -> list[Game]:
        games: list[Game] = []
        for root in self._roots:
            if root.is_dir():
                games.extend(self._walk(root, systems.find(root.name), is_system_root=True))
        unique = {g.id: g for g in games}
        return sorted(unique.values(), key=lambda g: (g.title.lower(), g.system_id))

    # ------------------------------------------------------------------ walk
    def _walk(self, d: Path, system: System | None, is_system_root: bool) -> list[Game]:
        sidecar = d / SIDECAR
        if sidecar.is_file():
            game = self._from_sidecar(sidecar, system)
            return [game] if game else []
        if system and system.layout == "folder" and not is_system_root:
            game = self._from_folder(d, system)
            return [game] if game else []

        try:
            entries = sorted(p for p in d.iterdir() if not p.name.startswith("."))
        except OSError:
            return []

        games: list[Game] = []
        files = [p for p in entries if p.is_file()]
        games.extend(self._from_files(files, system))
        for sub in (p for p in entries if p.is_dir()):
            if system:
                games.extend(self._walk(sub, system, is_system_root=False))
            else:
                child = systems.find(sub.name)
                games.extend(self._walk(sub, child, is_system_root=child is not None))
        return games

    # ----------------------------------------------------------------- files
    def _from_files(self, files: Iterable[Path], system: System | None) -> list[Game]:
        candidates: list[tuple[Path, System]] = []
        for f in files:
            sys_ = self._system_for_file(f, system)
            if sys_:
                candidates.append((f, sys_))

        games: list[Game] = []
        consumed: set[Path] = set()
        for f, sys_ in candidates:
            if f.suffix.lower() == ".m3u":
                disks = parse_m3u(f)
                consumed.update(disks)
                title, tags = clean_title(f.stem)
                paths = tuple(disks) if sys_.id == "amiga" and disks else (f,)
                games.append(Game(title, sys_.id, paths, tags))
                consumed.add(f)

        groups: dict[tuple, list[tuple[int, Path]]] = defaultdict(list)
        for f, sys_ in candidates:
            if f in consumed or f.resolve() in consumed:
                continue
            if sys_.layout == "folder" and f.suffix.lower() != ".conf":
                continue  # lösa .exe i dos-roten är inga spel
            key = _disk_key(f.stem)
            if key:
                groups[(sys_.id, key[0].lower(), f.suffix.lower())].append((key[1], f))
            else:
                title, tags = clean_title(f.stem)
                games.append(Game(title, sys_.id, (f,), tags))

        for (sys_id, _, _), disks in groups.items():
            disks.sort()
            first = disks[0][1]
            base, _ = _disk_key(first.stem)
            title, tags = clean_title(base)
            games.append(Game(title, sys_id, tuple(p for _, p in disks), tags))
        return games

    @staticmethod
    def _system_for_file(f: Path, system: System | None) -> System | None:
        ext = f.suffix.lower()
        if system:
            return system if ext in system.extensions else None
        return systems.by_unique_extension(ext)

    # --------------------------------------------------------------- folders
    def _from_folder(self, d: Path, system: System) -> Game | None:
        title, tags = clean_title(d.name)
        if system.id == "scummvm":
            return Game(title, system.id, (d,), tags)
        rom = self._pick_dos_entry(d)
        return Game(title, system.id, (rom,), tags) if rom else None

    @staticmethod
    def _pick_dos_entry(d: Path) -> Path | None:
        files = sorted(p for p in d.iterdir() if p.is_file())
        by_name = {p.name.lower(): p for p in files}
        if "dosbox.conf" in by_name:
            return by_name["dosbox.conf"]
        confs = [p for p in files if p.suffix.lower() == ".conf"]
        if confs:
            return confs[0]
        runnable = [p for p in files if p.suffix.lower() in (".bat", ".exe", ".com")
                    and not _DOS_SKIP.search(p.stem)]
        if not runnable:
            return None
        folder = d.name.lower().replace(" ", "")
        runnable.sort(key=lambda p: (p.stem.lower() not in folder, p.suffix.lower() != ".bat",
                                     p.name.lower()))
        return runnable[0]

    # --------------------------------------------------------------- sidecar
    @staticmethod
    def _from_sidecar(path: Path, system: System | None) -> Game | None:
        try:
            data = tomllib.loads(path.read_text())
        except (tomllib.TOMLDecodeError, OSError):
            return None
        sys_ = systems.find(str(data.get("system", ""))) or system
        if not sys_:
            return None
        rom = data.get("rom", ".")
        roms = rom if isinstance(rom, list) else [rom]
        paths = tuple((path.parent / r).resolve() for r in roms)
        title = data.get("title") or clean_title(path.parent.name)[0]
        return Game(
            title=title,
            system_id=sys_.id,
            paths=paths,
            tags=tuple(data.get("tags", ())),
            emulator_id=data.get("emulator"),
            extra_args=tuple(data.get("args", ())),
            model=data.get("model"),
        )
