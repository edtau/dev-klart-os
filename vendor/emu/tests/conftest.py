from __future__ import annotations

from pathlib import Path

import pytest

from emu.core import emulators
from emu.core.models import Game, InstalledEmulator


def touch(path: Path, data: bytes = b"x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def installed(emulator_id: str, *command: str, cores=None) -> InstalledEmulator:
    return InstalledEmulator(
        spec=emulators.get(emulator_id),
        command=tuple(command) or (f"/usr/bin/{emulator_id}",),
        cores=cores or {},
    )


@pytest.fixture
def game_factory():
    def make(title="Spel", system="amiga", *paths, **kw) -> Game:
        ps = tuple(Path(p) for p in paths) or (Path(f"/roms/{system}/{title}.adf"),)
        return Game(title=title, system_id=system, paths=ps, **kw)

    return make
