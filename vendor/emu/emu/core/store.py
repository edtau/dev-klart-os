"""Beständig lagring: bibliotekscache (snabb uppstart) och spelstatus."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path

from .models import Game

CACHE_VERSION = 1


def _atomic_write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    tmp.replace(path)


class LibraryCache:
    def __init__(self, path: Path) -> None:
        self.path = path

    def save(self, games: list[Game]) -> None:
        _atomic_write(self.path, {
            "version": CACHE_VERSION,
            "games": [{
                "title": g.title, "system": g.system_id, "paths": [str(p) for p in g.paths],
                "tags": list(g.tags), "emulator": g.emulator_id,
                "args": list(g.extra_args), "model": g.model,
            } for g in games],
        })

    def load(self) -> list[Game] | None:
        try:
            data = json.loads(self.path.read_text())
        except (OSError, ValueError):
            return None
        if data.get("version") != CACHE_VERSION:
            return None
        return [Game(
            title=d["title"], system_id=d["system"], paths=tuple(Path(p) for p in d["paths"]),
            tags=tuple(d.get("tags", ())), emulator_id=d.get("emulator"),
            extra_args=tuple(d.get("args", ())), model=d.get("model"),
        ) for d in data.get("games", [])]


class GameState:
    """Favoriter, antal starter och senast spelad."""

    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        self.path = path
        self._clock = clock
        try:
            raw = json.loads(path.read_text())
        except (OSError, ValueError):
            raw = {}
        self.favorites: set[str] = set(raw.get("favorites", []))
        self.plays: dict[str, dict] = raw.get("plays", {})

    def _save(self) -> None:
        _atomic_write(self.path, {"favorites": sorted(self.favorites), "plays": self.plays})

    def toggle_favorite(self, game_id: str) -> bool:
        if game_id in self.favorites:
            self.favorites.discard(game_id)
        else:
            self.favorites.add(game_id)
        self._save()
        return game_id in self.favorites

    def record_play(self, game_id: str, emulator_id: str) -> None:
        entry = self.plays.setdefault(game_id, {"count": 0})
        entry["count"] += 1
        entry["last"] = self._clock()
        entry["emulator"] = emulator_id
        self._save()

    def last_played(self, game_id: str) -> float:
        return self.plays.get(game_id, {}).get("last", 0.0)

    def last_emulator(self, game_id: str) -> str | None:
        return self.plays.get(game_id, {}).get("emulator")
