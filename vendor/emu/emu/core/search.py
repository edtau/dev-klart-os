"""Snabb, toleransfull sökning i biblioteket (sök-medan-du-skriver)."""

from __future__ import annotations

from collections.abc import Iterable

from . import systems
from .models import Game


def _subsequence_gaps(needle: str, hay: str) -> int | None:
    pos, gaps, last = 0, 0, -1
    for ch in needle:
        idx = hay.find(ch, pos)
        if idx < 0:
            return None
        if last >= 0:
            gaps += idx - last - 1
        last, pos = idx, idx + 1
    return gaps


def score(query: str, game: Game) -> float | None:
    """Högre är bättre. None betyder ingen träff."""
    tokens = query.lower().split()
    if not tokens:
        return 0.0
    title = game.title.lower()
    try:
        sys_ = systems.get(game.system_id)
        meta = " ".join((sys_.id, sys_.name, *sys_.aliases, *game.tags)).lower()
    except KeyError:
        meta = " ".join((game.system_id, *game.tags)).lower()

    total = 0.0
    for tok in tokens:
        idx = title.find(tok)
        if idx >= 0:
            word_start = idx == 0 or not title[idx - 1].isalnum()
            total += 100 + (40 if idx == 0 else 20 if word_start else 0) - min(idx, 30)
            continue
        if tok in meta:
            total += 25
            continue
        gaps = _subsequence_gaps(tok, title)
        if gaps is not None and gaps <= len(tok) * 3:
            total += max(10, 50 - gaps * 3)
            continue
        return None
    # Kortare titlar vinner vid lika träff (”Doom” före ”Doom II Master Levels”).
    return total - len(title) * 0.1


def search(games: Iterable[Game], query: str, system_id: str | None = None,
           limit: int | None = None) -> list[Game]:
    pool = [g for g in games if system_id is None or g.system_id == system_id]
    if not query.strip():
        result = sorted(pool, key=lambda g: g.title.lower())
    else:
        scored = [(s, g) for g in pool if (s := score(query, g)) is not None]
        scored.sort(key=lambda sg: (-sg[0], sg[1].title.lower()))
        result = [g for _, g in scored]
    return result[:limit] if limit else result
