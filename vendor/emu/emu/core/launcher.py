"""Bygger och kör startkommandon. Processkörningen injiceras."""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from .models import ArgToken, Game, InstalledEmulator, LaunchResult
from ..i18n import _

_PLACEHOLDER = re.compile(r"\{(\w+)\}")

# Runner(kommando, terminal) -> None. Kastar OSError om start misslyckas.
Runner = Callable[[Sequence[str], bool], None]

_AMIGA_DEFAULT_MODEL = {"amiga": "A500", "cd32": "CD32", "cdtv": "CDTV"}
_AGA_TAGS = {"aga", "a1200", "a4000", "ecs-aga"}


def default_runner(command: Sequence[str], terminal: bool) -> None:
    if terminal:
        subprocess.run(list(command), check=False)
    else:
        subprocess.Popen(
            list(command), start_new_session=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
        )


def render_args(template: Sequence[ArgToken], values: Mapping[str, str]) -> list[str]:
    """Fyll i en mall. Tokens/grupper med platshållare utan värde tas bort."""
    out: list[str] = []
    for token in template:
        group = (token,) if isinstance(token, str) else token
        names = [n for t in group for n in _PLACEHOLDER.findall(t)]
        if any(not values.get(n) for n in names):
            continue
        out.extend(_PLACEHOLDER.sub(lambda m: values[m.group(1)], t) for t in group)
    return out


def amiga_model(game: Game) -> str | None:
    if game.system_id not in _AMIGA_DEFAULT_MODEL:
        return None
    if game.model:
        return game.model
    tags = {t.lower() for t in game.tags}
    if tags & _AGA_TAGS:
        return "A1200"
    return _AMIGA_DEFAULT_MODEL[game.system_id]


class Launcher:
    def __init__(
        self,
        runner: Runner = default_runner,
        kickstarts: Mapping[str, Path] | None = None,
    ) -> None:
        self._runner = runner
        self._kickstarts = dict(kickstarts or {})

    def placeholders(self, game: Game, emulator: InstalledEmulator) -> dict[str, str]:
        rom = game.primary
        values = {
            "rom": str(rom),
            "rom_dir": str(rom.parent),
            "rom_stem": rom.stem,
        }
        for i, p in enumerate(game.paths):
            values[f"disk{i}"] = str(p)
        core = emulator.cores.get(game.system_id)
        if core:
            values["core"] = str(core)
        model = amiga_model(game)
        if model:
            values["model"] = model
            kick = self._kickstarts.get(model)
            if kick:
                values["kickstart"] = str(kick)
        return values

    def build_command(self, game: Game, emulator: InstalledEmulator) -> list[str]:
        template = emulator.spec.template_for(game.primary)
        args = render_args(template, self.placeholders(game, emulator))
        return [*emulator.command, *args, *game.extra_args]

    def launch(self, game: Game, emulator: InstalledEmulator) -> LaunchResult:
        if not emulator.can_run(game):
            return LaunchResult(False, message=_("{emulator} kan inte köra {title}", emulator=emulator.spec.name, title=game.title))
        command = self.build_command(game, emulator)
        try:
            self._runner(command, emulator.spec.terminal)
        except OSError as exc:
            return LaunchResult(False, tuple(command), f"Kunde inte starta: {exc}")
        return LaunchResult(True, tuple(command), f"Startar {game.title} i {emulator.spec.name}")
