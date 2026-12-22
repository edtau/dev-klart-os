"""EmuService – den enda ytan som gränssnitten (TUI, GTK, CLI) pratar med.

Alla beroenden injiceras; ``EmuService.create()`` bygger standarduppsättningen.
"""

from __future__ import annotations

from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from .core import systems
from .core.config import Config, Paths
from .core.detect import EmulatorDetector
from .core.launcher import Launcher
from .core.library import LibraryScanner
from .core.models import Game, InstalledEmulator, LaunchResult
from .core.search import search
from .core.store import GameState, LibraryCache
from .online.downloader import Downloader
from .online.http import HttpError, Progress
from .online.models import RemoteFile, RemoteItem, SearchProvider
from .i18n import _


@dataclass
class OnlineResults:
    items: list[RemoteItem] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)


class EmuService:
    def __init__(
        self,
        config: Config,
        scanner: LibraryScanner,
        cache: LibraryCache,
        state: GameState,
        detector: EmulatorDetector,
        launcher: Launcher,
        providers: Sequence[SearchProvider] = (),
        downloader: Downloader | None = None,
    ) -> None:
        self.config = config
        self._scanner = scanner
        self._cache = cache
        self.state = state
        self._detector = detector
        self._launcher = launcher
        self._providers = list(providers)
        self._downloader = downloader
        self._games: list[Game] | None = None
        self._emulators: list[InstalledEmulator] | None = None

    @classmethod
    def create(cls, paths: Paths | None = None, config: Config | None = None) -> "EmuService":
        from .online.aminet import AminetProvider
        from .online.github import GitHubProvider
        from .online.http import UrllibClient

        paths = paths or Paths.from_env()
        config = config or Config.load(paths.config / "config.toml")
        http = UrllibClient()
        return cls(
            config=config,
            scanner=LibraryScanner(config.library),
            cache=LibraryCache(paths.cache / "library.json"),
            state=GameState(paths.data / "state.json"),
            detector=EmulatorDetector(specs=config.specs, command_overrides=config.commands),
            launcher=Launcher(kickstarts=config.kickstarts),
            providers=[AminetProvider(http), GitHubProvider(http, token=config.github_token)],
            downloader=Downloader(http, config.download_dir),
        )

    # -------------------------------------------------------------- library
    def games(self) -> list[Game]:
        if self._games is None:
            cached = self._cache.load()
            self._games = cached if cached is not None else self.rescan()
        return self._games

    def rescan(self) -> list[Game]:
        self._games = self._scanner.scan()
        self._cache.save(self._games)
        return self._games

    def find(self, query: str = "", system_id: str | None = None,
             favorites_only: bool = False, limit: int | None = None) -> list[Game]:
        pool = self.games()
        if favorites_only:
            pool = [g for g in pool if g.id in self.state.favorites]
        results = search(pool, query, system_id)
        if not query.strip():
            # Utan sökord: favoriter och senast spelade först.
            results.sort(key=lambda g: (g.id not in self.state.favorites,
                                        -self.state.last_played(g.id)))
        return results[:limit] if limit else results

    def systems_in_library(self) -> list[tuple[str, str, int]]:
        counts: dict[str, int] = {}
        for g in self.games():
            counts[g.system_id] = counts.get(g.system_id, 0) + 1
        return sorted(((sid, systems.get(sid).name, n) for sid, n in counts.items()),
                      key=lambda t: t[1])

    def toggle_favorite(self, game: Game) -> bool:
        return self.state.toggle_favorite(game.id)

    # ------------------------------------------------------------ emulators
    def installed_emulators(self) -> list[InstalledEmulator]:
        if self._emulators is None:
            self._emulators = self._detector.detect()
        return self._emulators

    def emulators_for(self, game: Game) -> list[InstalledEmulator]:
        """Installerade emulatorer som kan köra spelet, bästa valet först."""
        usable = [e for e in self.installed_emulators() if e.can_run(game)]
        wanted = [game.emulator_id, self.state.last_emulator(game.id),
                  self.config.preferred.get(game.system_id)]
        rank = {eid: i for i, eid in enumerate(w for w in wanted if w)}
        return sorted(usable, key=lambda e: (rank.get(e.id, len(rank)), e.spec.priority))

    def launch(self, game: Game, emulator_id: str | None = None) -> LaunchResult:
        candidates = self.emulators_for(game)
        if emulator_id:
            candidates = [e for e in candidates if e.id == emulator_id]
        if not candidates:
            name = systems.get(game.system_id).name
            return LaunchResult(False, message=_("Ingen installerad emulator för {name}. "
                                                 "Kör 'emu emulators' för förslag.", name=name))
        emulator = candidates[0]
        result = self._launcher.launch(game, emulator)
        if result.ok:
            self.state.record_play(game.id, emulator.id)
        return result

    def command_for(self, game: Game, emulator_id: str | None = None) -> list[str] | None:
        cands = self.emulators_for(game)
        if emulator_id:
            cands = [e for e in cands if e.id == emulator_id]
        return self._launcher.build_command(game, cands[0]) if cands else None

    def is_terminal_launch(self, game: Game, emulator_id: str | None = None) -> bool:
        cands = self.emulators_for(game)
        if emulator_id:
            cands = [e for e in cands if e.id == emulator_id]
        return bool(cands) and cands[0].spec.terminal

    # --------------------------------------------------------------- online
    @property
    def providers(self) -> list[SearchProvider]:
        return list(self._providers)

    def online_search(self, query: str, system_id: str | None = None,
                      provider_ids: Sequence[str] | None = None) -> OnlineResults:
        chosen = [p for p in self._providers
                  if p.supports(system_id) and (not provider_ids or p.id in provider_ids)]
        out = OnlineResults()
        if not chosen:
            return out
        with ThreadPoolExecutor(max_workers=len(chosen)) as pool:
            futures = {p.id: pool.submit(p.search, query, system_id) for p in chosen}
        for pid, fut in futures.items():
            try:
                out.items.extend(fut.result())
            except (HttpError, ValueError, KeyError) as exc:
                out.errors[pid] = str(exc)
        return out

    def online_files(self, item: RemoteItem) -> list[RemoteFile]:
        provider = next(p for p in self._providers if p.id == item.provider)
        return provider.files(item)

    def fetch(self, item: RemoteItem, file: RemoteFile,
              progress: Progress | None = None) -> list[Path]:
        """Hämta och packa upp: spelfilerna som går att starta, i rätt systemmapp. Tom lista när
        ett arkiv inte innehöll någon spelfil (det ligger då kvar i inkorgen)."""
        from .online import unpack
        if self._downloader is None:
            raise RuntimeError("Ingen nedladdare konfigurerad")
        path = self._downloader.download(item, file, progress)
        found = (unpack.unpack(path, self._downloader.root, hint=item.system_id)
                 if unpack.is_archive(path) else [path])
        self.rescan()
        return found

    def game_for(self, path: Path) -> Game | None:
        """Spelet i biblioteket som en fil hör till, efter en hämtning."""
        path = Path(path)
        return next((g for g in self.games() if path in g.paths), None)

    def download(self, item: RemoteItem, file: RemoteFile,
                 progress: Progress | None = None) -> Path:
        if self._downloader is None:
            raise RuntimeError("Ingen nedladdare konfigurerad")
        path = self._downloader.download(item, file, progress)
        self.rescan()
        return path
