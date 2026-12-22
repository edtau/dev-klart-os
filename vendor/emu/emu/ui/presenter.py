"""UI-oberoende presentationslogik, delad av TUI och GTK (och testbar)."""

from __future__ import annotations

from dataclasses import dataclass

from ..app import EmuService
from ..core import systems
from ..core.models import Game
from ..online.models import RemoteItem
from ..i18n import _

ALL = "__all__"
FAVORITES = "__fav__"


@dataclass(frozen=True)
class SidebarEntry:
    key: str
    label: str
    count: int


@dataclass(frozen=True)
class GameRow:
    game: Game
    title: str
    system: str
    info: str
    favorite: bool


@dataclass(frozen=True)
class RemoteRow:
    item: RemoteItem
    title: str
    system: str
    source: str
    description: str


class LibraryPresenter:
    def __init__(self, service: EmuService) -> None:
        self.service = service
        self.query = ""
        self.filter = ALL

    def sidebar(self) -> list[SidebarEntry]:
        games = self.service.games()
        favs = sum(1 for g in games if g.id in self.service.state.favorites)
        entries = [SidebarEntry(ALL, _("Alla spel"), len(games)),
                   SidebarEntry(FAVORITES, _("★ Favoriter"), favs)]
        entries += [SidebarEntry(sid, name, n) for sid, name, n in self.service.systems_in_library()]
        return entries

    def rows(self, limit: int = 2000) -> list[GameRow]:
        system = None if self.filter in (ALL, FAVORITES) else self.filter
        games = self.service.find(self.query, system, favorites_only=self.filter == FAVORITES,
                                  limit=limit)
        favs = self.service.state.favorites
        return [GameRow(
            game=g, title=g.title, system=systems.get(g.system_id).name,
            info=self._info(g), favorite=g.id in favs,
        ) for g in games]

    @staticmethod
    def _info(g: Game) -> str:
        parts = []
        if g.is_multi_disk:
            parts.append(_("{n} diskar", n=len(g.paths)))
        parts.extend(g.tags[:3])
        return " · ".join(parts)

    def details(self, g: Game) -> str:
        emus = self.service.emulators_for(g)
        emu_text = (", ".join(e.spec.name for e in emus) if emus
                    else _("ingen installerad emulator"))
        plays = self.service.state.plays.get(g.id, {}).get("count", 0)
        return (f"{g.primary}\n" + _("Emulatorer: {names}", names=emu_text)
                + ("\n" + _("Spelat {n} gånger", n=plays) if plays else ""))


def remote_rows(items: list[RemoteItem]) -> list[RemoteRow]:
    rows = []
    for it in items:
        sys_name = systems.get(it.system_id).name if it.system_id else "?"
        source = it.provider + (f" · {it.license}" if it.license else "")
        if it.popularity:
            source += f" · ★{it.popularity}"
        rows.append(RemoteRow(it, it.title, sys_name, source, it.description))
    return rows
