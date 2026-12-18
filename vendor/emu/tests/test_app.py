from pathlib import Path

import pytest

from emu.app import EmuService
from emu.core import emulators
from emu.core.config import Config
from emu.core.detect import EmulatorDetector
from emu.core.launcher import Launcher
from emu.core.library import LibraryScanner
from emu.core.store import GameState, LibraryCache
from emu.online.downloader import Downloader
from emu.online.http import HttpError
from emu.online.models import RemoteFile, RemoteItem

from .conftest import touch
from .test_online import FakeHttp


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, cmd, terminal):
        self.calls.append(list(cmd))


class FakeProvider:
    def __init__(self, pid, items=(), error=None, systems_=None):
        self.id, self.name = pid, pid
        self._items, self._error, self._systems = list(items), error, systems_
        self.queries = []

    def supports(self, system_id):
        return self._systems is None or system_id in self._systems

    def search(self, query, system_id=None):
        self.queries.append((query, system_id))
        if self._error:
            raise self._error
        return self._items

    def files(self, item):
        return [RemoteFile("x.nes", "u")]


@pytest.fixture
def lib(tmp_path):
    root = tmp_path / "roms"
    touch(root / "amiga" / "Lemmings.adf")
    touch(root / "amiga" / "Turrican.lha")
    touch(root / "nes" / "Micro Mages.nes")
    touch(root / "if" / "Zork.z5")
    return root


def service(tmp_path, root, installed=("fs-uae", "amiberry", "mesen", "frotz"),
            preferred=None, providers=(), http=None):
    which = {exe: f"/bin/{exe}" for eid in installed for exe in emulators.get(eid).executables}
    runner = Recorder()
    cfg = Config(library=(root,), download_dir=root, preferred=preferred or {})
    svc = EmuService(
        config=cfg,
        scanner=LibraryScanner([root]),
        cache=LibraryCache(tmp_path / "cache.json"),
        state=GameState(tmp_path / "state.json", clock=iter(range(1, 999)).__next__),
        detector=EmulatorDetector(which=which.get, flatpak_apps=set, core_dirs=[]),
        launcher=Launcher(runner=runner),
        providers=providers,
        downloader=Downloader(http or FakeHttp(), root),
    )
    return svc, runner


def by_title(svc, title):
    return next(g for g in svc.games() if g.title == title)


def test_first_load_scans_and_caches(tmp_path, lib):
    svc, _ = service(tmp_path, lib)
    assert len(svc.games()) == 4
    assert (tmp_path / "cache.json").exists()
    touch(lib / "nes" / "New.nes")
    svc2, _ = service(tmp_path, lib)
    assert len(svc2.games()) == 4  # cachen används, ingen omskanning
    assert len(svc2.rescan()) == 5


def test_find_and_system_summary(tmp_path, lib):
    svc, _ = service(tmp_path, lib)
    assert [g.title for g in svc.find("lem")] == ["Lemmings"]
    assert [s[0] for s in svc.systems_in_library()] == ["amiga", "if", "nes"]
    assert ("amiga", "Commodore Amiga", 2) in svc.systems_in_library()


def test_favorites_and_recent_float_to_top(tmp_path, lib):
    svc, _ = service(tmp_path, lib)
    svc.launch(by_title(svc, "Zork"))
    svc.toggle_favorite(by_title(svc, "Turrican"))
    assert [g.title for g in svc.find("")][:2] == ["Turrican", "Zork"]
    assert [g.title for g in svc.find("", favorites_only=True)] == ["Turrican"]


def test_emulator_order_sidecar_last_used_preferred_priority(tmp_path, lib):
    svc, _ = service(tmp_path, lib, preferred={"amiga": "fs-uae"})
    lem = by_title(svc, "Lemmings")
    assert [e.id for e in svc.emulators_for(lem)] == ["fs-uae", "amiberry"]
    svc.launch(lem, "amiberry")
    assert [e.id for e in svc.emulators_for(lem)][0] == "amiberry"


def test_lha_only_runs_in_amiberry(tmp_path, lib):
    svc, runner = service(tmp_path, lib)
    res = svc.launch(by_title(svc, "Turrican"))
    assert res.ok and runner.calls[0][:2] == ["/bin/amiberry", "--autoload"]


def test_launch_without_emulator_gives_hint(tmp_path, lib):
    svc, runner = service(tmp_path, lib, installed=())
    res = svc.launch(by_title(svc, "Micro Mages"))
    assert not res.ok and "Nintendo NES" in res.message and runner.calls == []


def test_terminal_launch_flag(tmp_path, lib):
    svc, _ = service(tmp_path, lib)
    assert svc.is_terminal_launch(by_title(svc, "Zork"))
    assert not svc.is_terminal_launch(by_title(svc, "Lemmings"))


def test_online_search_combines_and_reports_errors(tmp_path, lib):
    good = FakeProvider("github", [RemoteItem("github", "a/b", "B", system_id="nes")])
    bad = FakeProvider("aminet", error=HttpError("nere"))
    amiga_only = FakeProvider("amigaonly", systems_={None, "amiga"})
    svc, _ = service(tmp_path, lib, providers=[good, bad, amiga_only])
    res = svc.online_search("mario", "nes")
    assert [i.id for i in res.items] == ["a/b"]
    assert res.errors == {"aminet": "nere"}
    assert amiga_only.queries == []
    svc.online_search("x", provider_ids=["github"])
    assert bad.queries == [("mario", "nes")]


def test_download_lands_in_library_and_rescans(tmp_path, lib):
    gh = FakeProvider("github")
    svc, _ = service(tmp_path, lib, providers=[gh])
    item = RemoteItem("github", "a/b", "Brand New", system_id="nes")
    [file] = svc.online_files(item)
    path = svc.download(item, file)
    assert path == lib / "nes" / "x.nes"
    assert "x" in [g.title for g in svc.games()]
