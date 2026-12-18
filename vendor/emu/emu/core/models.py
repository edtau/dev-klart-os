"""Domänmodeller. Alla är oföränderliga och fria från I/O."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

# Ett argument i en mall är antingen en sträng eller en grupp av strängar.
# En grupp tas bort i sin helhet om någon platshållare i den saknar värde,
# t.ex. ("-1", "{disk1}") försvinner när spelet bara har en diskett.
ArgToken = str | tuple[str, ...]


@dataclass(frozen=True)
class System:
    id: str
    name: str
    extensions: tuple[str, ...]
    aliases: tuple[str, ...] = ()
    # "file": varje fil är ett spel. "folder": varje undermapp är ett spel (DOS, ScummVM).
    layout: str = "file"
    # Nyckelord för nätsökning (GitHub-ämnen m.m.)
    keywords: tuple[str, ...] = ()


@dataclass(frozen=True)
class Game:
    title: str
    system_id: str
    paths: tuple[Path, ...]
    tags: tuple[str, ...] = ()
    emulator_id: str | None = None
    extra_args: tuple[str, ...] = ()
    model: str | None = None

    @property
    def id(self) -> str:
        key = f"{self.system_id}|{self.paths[0]}"
        return hashlib.sha1(key.encode()).hexdigest()[:12]

    @property
    def primary(self) -> Path:
        return self.paths[0]

    @property
    def is_multi_disk(self) -> bool:
        return len(self.paths) > 1


@dataclass(frozen=True)
class EmulatorSpec:
    id: str
    name: str
    systems: tuple[str, ...]
    executables: tuple[str, ...] = ()
    flatpak: str | None = None
    args: tuple[ArgToken, ...] = ("{rom}",)
    args_by_ext: dict[str, tuple[ArgToken, ...]] = field(default_factory=dict)
    # Begränsa till vissa filändelser (t.ex. Frotz kör bara Z-machine).
    extensions: tuple[str, ...] = ()
    # Körs i terminalen (textäventyr) – UI:t måste lämna ifrån sig terminalen.
    terminal: bool = False
    # Libretro-kärnor per system, i prioritetsordning (bara RetroArch).
    cores: dict[str, tuple[str, ...]] = field(default_factory=dict)
    priority: int = 50

    def supports(self, system_id: str, path: Path | None = None) -> bool:
        if system_id not in self.systems:
            return False
        if self.extensions and path is not None and not path.is_dir():
            return path.suffix.lower() in self.extensions
        return True

    def template_for(self, path: Path) -> tuple[ArgToken, ...]:
        return self.args_by_ext.get(path.suffix.lower(), self.args)


@dataclass(frozen=True)
class InstalledEmulator:
    spec: EmulatorSpec
    command: tuple[str, ...]
    # system_id -> sökväg till libretro-kärna
    cores: dict[str, Path] = field(default_factory=dict)

    @property
    def id(self) -> str:
        return self.spec.id

    def can_run(self, game: Game) -> bool:
        if not self.spec.supports(game.system_id, game.primary):
            return False
        if self.spec.cores:
            return game.system_id in self.cores
        return True


@dataclass(frozen=True)
class LaunchResult:
    ok: bool
    command: tuple[str, ...] = ()
    message: str = ""
