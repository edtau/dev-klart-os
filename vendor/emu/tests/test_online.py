import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from emu.online.aminet import AminetProvider, parse_results
from emu.online.downloader import Downloader, safe_filename
from emu.online.github import GitHubProvider, guess_system
from emu.online.http import HttpError
from emu.online.models import RemoteFile, RemoteItem

FX = Path(__file__).parent / "fixtures"


class FakeHttp:
    def __init__(self, json_by_prefix=None, text=None, payload=b"ROM", error=None):
        self.json_by_prefix = json_by_prefix or {}
        self.text = text
        self.payload = payload
        self.error = error
        self.requests = []

    def get_json(self, url, headers=None):
        self.requests.append((url, headers))
        if self.error:
            raise self.error
        for prefix, data in self.json_by_prefix.items():
            if url.startswith(prefix):
                return data
        raise AssertionError(f"oväntad url {url}")

    def get_text(self, url, headers=None):
        self.requests.append((url, headers))
        return self.text

    def download(self, url, dest, progress=None):
        self.requests.append((url, None))
        if self.error:
            raise self.error
        dest.write_bytes(self.payload)
        if progress:
            progress(len(self.payload), len(self.payload))


# ------------------------------------------------------------------ GitHub
def gh_search_data():
    return json.loads((FX / "github_search.json").read_text())


def test_github_search_maps_repos():
    http = FakeHttp({"https://api.github.com/search": gh_search_data()})
    items = GitHubProvider(http, token="tok").search("platformer")
    tobu = next(i for i in items if i.id == "SimonLarsen/tobutobugirl")
    assert tobu.system_id == "gb"
    assert tobu.license == "MIT" and tobu.popularity == 306
    assert tobu.title == "tobutobugirl"
    assert tobu.page_url == "https://github.com/SimonLarsen/tobutobugirl"
    # Hårdvaruprojekt utan system och emulatorprojekt filtreras bort.
    ids = {i.id for i in items}
    assert "dwaq/Homebrew-Gameboy-Cartridge" in ids  # nämner Gameboy i beskrivningen
    assert "SuperDisk/hUGETracker" not in ids  # ämnet gameboy-emulator
    url, headers = http.requests[0]
    assert parse_qs(urlparse(url).query)["q"] == ["platformer homebrew game"]
    assert headers["Authorization"] == "Bearer tok"


def test_github_query_uses_system_keyword():
    gh = GitHubProvider(FakeHttp())
    assert gh.build_query("shooter", "amiga") == "shooter amiga game"
    assert gh.build_query("", "nes") == "nes game"


def test_github_without_token_sends_no_auth():
    http = FakeHttp({"https://api.github.com/search": {"items": []}})
    GitHubProvider(http).search("x")
    assert "Authorization" not in http.requests[0][1]


def test_guess_system():
    assert guess_system(["c64"], "") == "c64"
    assert guess_system([], "A cool game for the Sega Genesis") == "megadrive"
    assert guess_system([], "just a library") is None


def test_github_files_picks_newest_non_draft_rom_assets():
    releases = json.loads((FX / "github_releases.json").read_text())
    http = FakeHttp({"https://api.github.com/repos/SimonLarsen/tobutobugirl/releases": releases})
    item = RemoteItem("github", "SimonLarsen/tobutobugirl", "tobu", system_id="gb")
    files = GitHubProvider(http).files(item)
    assert [f.name for f in files] == ["tobutobugirl.gb"]
    assert files[0].size == 262144


def test_github_files_missing_repo_is_empty():
    http = FakeHttp(error=HttpError("nej", 404))
    assert GitHubProvider(http).files(RemoteItem("github", "a/b", "b")) == []


def test_github_other_errors_propagate():
    http = FakeHttp(error=HttpError("rate limit", 403))
    with pytest.raises(HttpError):
        GitHubProvider(http).files(RemoteItem("github", "a/b", "b"))


# ------------------------------------------------------------------ Aminet
def test_aminet_parser_reads_rows():
    rows = parse_results((FX / "aminet_search.html").read_text())
    assert [r["name"] for r in rows] == [
        "3D_Core.lha", "1941ED_MOS.lha", "LemmingsDemo.lha", "iGame.lha", "stateart.lha"]
    core = rows[0]
    assert core["path"] == "game/shoot" and core["date"] == "1999-01-01"
    assert core["size"] == 477 * 1024 and core["arch"] == "m68k-amigaos"
    assert core["desc"].startswith("Nearly finish")
    assert rows[2]["version"] == "1.2" and rows[2]["desc"] == "Playable demo & levels"


def test_aminet_search_filters_sections_and_arch():
    http = FakeHttp(text=(FX / "aminet_search.html").read_text())
    items = AminetProvider(http).search("lemmings demo")
    assert http.requests[0][0] == "https://aminet.net/search?query=lemmings%20demo"
    assert [i.id for i in items] == [
        "game/shoot/3D_Core.lha", "game/think/LemmingsDemo.lha", "demo/aga/stateart.lha"]
    lem = items[1]
    assert lem.title == "LemmingsDemo 1.2" and lem.system_id == "amiga"
    assert lem.files[0].url == "https://aminet.net/game/think/LemmingsDemo.lha"
    assert lem.page_url == "https://aminet.net/package/game/think/LemmingsDemo"
    assert AminetProvider(http).files(lem) == list(lem.files)


def test_aminet_only_for_amiga():
    http = FakeHttp(text="")
    a = AminetProvider(http)
    assert a.search("x", "nes") == [] and a.search("  ") == []
    assert http.requests == []
    assert a.supports(None) and a.supports("amiga") and not a.supports("snes")


# -------------------------------------------------------------- Downloader
def test_safe_filename():
    assert safe_filename("../../etc/passwd") == "passwd"
    assert safe_filename("Game (Disk 1).adf") == "Game (Disk 1).adf"
    assert safe_filename("a;b|c.nes") == "a_b_c.nes"
    with pytest.raises(ValueError):
        safe_filename("..")


def test_download_into_system_folder_with_source_info(tmp_path):
    http = FakeHttp()
    item = RemoteItem("aminet", "game/think/x.lha", "X", system_id="amiga",
                      license="Aminet (fritt distribuerbar)")
    progress = []
    dest = Downloader(http, tmp_path).download(
        item, RemoteFile("x.lha", "https://aminet.net/game/think/x.lha"),
        progress=lambda d, t: progress.append((d, t)))
    assert dest == tmp_path / "amiga" / "x.lha" and dest.read_bytes() == b"ROM"
    meta = json.loads((tmp_path / "amiga" / "x.lha.source.json").read_text())
    assert meta["license"].startswith("Aminet") and progress == [(3, 3)]
    assert not list(tmp_path.rglob("*.part"))


def test_download_unique_extension_decides_folder(tmp_path):
    item = RemoteItem("github", "a/b", "b", system_id="gb")
    d = Downloader(FakeHttp(), tmp_path)
    assert d.target(item, RemoteFile("b.gbc", "u")) == tmp_path / "gbc" / "b.gbc"
    assert d.target(RemoteItem("github", "a/b", "b"), RemoteFile("b.zip", "u")) == \
        tmp_path / "inkorg" / "b.zip"


def test_download_skips_existing_and_cleans_partial(tmp_path):
    item = RemoteItem("github", "a/b", "b", system_id="nes")
    (tmp_path / "nes").mkdir()
    (tmp_path / "nes" / "b.nes").write_bytes(b"old")
    http = FakeHttp()
    Downloader(http, tmp_path).download(item, RemoteFile("b.nes", "u"))
    assert http.requests == []

    broken = FakeHttp(error=HttpError("avbrott"))
    with pytest.raises(HttpError):
        Downloader(broken, tmp_path).download(item, RemoteFile("c.nes", "u"))
    assert not list(tmp_path.rglob("*.part")) and not (tmp_path / "nes" / "c.nes").exists()
