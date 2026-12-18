"""Konfiguration från ~/.config/emu/config.toml.

Exempel:

    library = ["~/Games/roms"]
    download_dir = "~/Games/roms"

    [preferred]            # system -> emulator
    amiga = "fs-uae"

    [kickstarts]           # Amiga-modell -> ROM (utan dessa används AROS)
    A500 = "~/Games/kickstarts/kick13.rom"
    A1200 = "~/Games/kickstarts/kick31.rom"

    [emulators.amiberry]   # skriv över kommando/argument
    command = ["/opt/amiberry/amiberry"]

    [emulators.minemu]     # helt ny emulator
    name = "Min emulator"
    systems = ["nes"]
    command = ["minemu"]
    args = ["--fullscreen", "{rom}"]
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import emulators
from .models import EmulatorSpec


@dataclass(frozen=True)
class Paths:
    config: Path
    cache: Path
    data: Path

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Paths":
        env = dict(os.environ if env is None else env)
        home = Path(env.get("HOME", str(Path.home())))
        return cls(
            config=Path(env.get("XDG_CONFIG_HOME", home / ".config")) / "emu",
            cache=Path(env.get("XDG_CACHE_HOME", home / ".cache")) / "emu",
            data=Path(env.get("XDG_DATA_HOME", home / ".local/share")) / "emu",
        )


def _p(value: str) -> Path:
    return Path(value).expanduser()


@dataclass(frozen=True)
class Config:
    library: tuple[Path, ...] = (Path("~/Games/roms").expanduser(),)
    download_dir: Path = Path("~/Games/roms").expanduser()
    preferred: dict[str, str] = field(default_factory=dict)
    kickstarts: dict[str, Path] = field(default_factory=dict)
    commands: dict[str, tuple[str, ...]] = field(default_factory=dict)
    specs: tuple[EmulatorSpec, ...] = emulators.EMULATORS
    github_token: str | None = None

    @classmethod
    def load(cls, path: Path, env: dict[str, str] | None = None) -> "Config":
        env = dict(os.environ if env is None else env)
        data = tomllib.loads(path.read_text()) if path.is_file() else {}
        return cls.from_dict(data, env)

    @classmethod
    def from_dict(cls, data: dict, env: dict[str, str] | None = None) -> "Config":
        env = env or {}
        library = tuple(_p(p) for p in data.get("library", ["~/Games/roms"]))
        specs = {s.id: s for s in emulators.EMULATORS}
        commands: dict[str, tuple[str, ...]] = {}
        for emu_id, table in data.get("emulators", {}).items():
            if "command" in table:
                commands[emu_id] = tuple(table["command"])
            if emu_id in specs:
                if "args" in table:
                    specs[emu_id] = replace(specs[emu_id], args=tuple(table["args"]),
                                            args_by_ext={})
            else:
                specs[emu_id] = EmulatorSpec(
                    id=emu_id,
                    name=table.get("name", emu_id),
                    systems=tuple(table.get("systems", ())),
                    executables=tuple(table.get("executables", ())),
                    args=tuple(table.get("args", ["{rom}"])),
                    terminal=bool(table.get("terminal", False)),
                    priority=int(table.get("priority", 5)),
                )
        return cls(
            library=library,
            download_dir=_p(data.get("download_dir", str(library[0]) if library else "~/Games/roms")),
            preferred=dict(data.get("preferred", {})),
            kickstarts={k: _p(v) for k, v in data.get("kickstarts", {}).items()},
            commands=commands,
            specs=tuple(specs.values()),
            github_token=data.get("github_token") or env.get("GITHUB_TOKEN"),
        )
