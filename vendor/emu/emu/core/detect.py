"""Hittar installerade emulatorer – via PATH, Flatpak och libretro-kärnor.

Alla beroenden mot systemet injiceras så att detekteringen kan testas.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from .emulators import EMULATORS
from .models import EmulatorSpec, InstalledEmulator

Which = Callable[[str], str | None]
FlatpakLister = Callable[[], set[str]]


def list_flatpak_apps() -> set[str]:
    if not shutil.which("flatpak"):
        return set()
    try:
        out = subprocess.run(
            ["flatpak", "list", "--app", "--columns=application"],
            capture_output=True, text=True, timeout=5, check=False,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return {line.strip() for line in out.splitlines() if line.strip()}


def default_core_dirs() -> list[Path]:
    home = Path.home()
    xdg = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config"))
    return [
        xdg / "retroarch" / "cores",
        home / ".var/app/org.libretro.RetroArch/config/retroarch/cores",
        Path("/usr/lib/libretro"),
        Path("/usr/lib64/libretro"),
        Path("/usr/lib/x86_64-linux-gnu/libretro"),
        Path("/usr/local/lib/libretro"),
    ]


class EmulatorDetector:
    def __init__(
        self,
        specs: Iterable[EmulatorSpec] = EMULATORS,
        which: Which = shutil.which,
        flatpak_apps: FlatpakLister = list_flatpak_apps,
        core_dirs: Sequence[Path] | None = None,
        command_overrides: dict[str, Sequence[str]] | None = None,
    ) -> None:
        self._specs = list(specs)
        self._which = which
        self._flatpak_apps = flatpak_apps
        self._core_dirs = list(core_dirs) if core_dirs is not None else default_core_dirs()
        self._overrides = {k: tuple(v) for k, v in (command_overrides or {}).items()}

    def detect(self) -> list[InstalledEmulator]:
        flatpaks: set[str] | None = None
        found: list[InstalledEmulator] = []
        for spec in self._specs:
            command = self._overrides.get(spec.id) or self._native(spec)
            if command is None and spec.flatpak:
                if flatpaks is None:
                    flatpaks = self._flatpak_apps()
                if spec.flatpak in flatpaks:
                    command = ("flatpak", "run", spec.flatpak)
            if command is None:
                continue
            cores = self._cores(spec)
            if spec.cores and not cores:
                continue  # RetroArch utan kärnor kan inte starta något
            found.append(InstalledEmulator(spec=spec, command=command, cores=cores))
        return found

    def _native(self, spec: EmulatorSpec) -> tuple[str, ...] | None:
        for exe in spec.executables:
            path = self._which(exe)
            if path:
                return (path,)
        return None

    def _cores(self, spec: EmulatorSpec) -> dict[str, Path]:
        resolved: dict[str, Path] = {}
        for system_id, names in spec.cores.items():
            for name in names:
                path = self._find_core(name)
                if path:
                    resolved[system_id] = path
                    break
        return resolved

    def _find_core(self, name: str) -> Path | None:
        for d in self._core_dirs:
            p = d / f"{name}_libretro.so"
            if p.exists():
                return p
        return None
