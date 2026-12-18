from pathlib import Path

from emu.core.config import Config, Paths
from emu.core.store import GameState, LibraryCache


def test_defaults_when_file_missing(tmp_path):
    cfg = Config.load(tmp_path / "nope.toml", env={})
    assert cfg.library[0].name == "roms"
    assert cfg.github_token is None


def test_full_config(tmp_path):
    f = tmp_path / "config.toml"
    f.write_text("""
library = ["/games/roms", "/media/usb/roms"]
github_token = "abc"
[preferred]
amiga = "fs-uae"
[kickstarts]
A1200 = "/k/kick31.rom"
[emulators.amiberry]
command = ["/opt/amiberry"]
[emulators.fs-uae]
args = ["--x", "{rom}"]
[emulators.minemu]
name = "Min"
systems = ["nes"]
command = ["minemu"]
args = ["--fs", "{rom}"]
""")
    cfg = Config.load(f, env={})
    assert cfg.library == (Path("/games/roms"), Path("/media/usb/roms"))
    assert cfg.download_dir == Path("/games/roms")
    assert cfg.preferred == {"amiga": "fs-uae"}
    assert cfg.kickstarts == {"A1200": Path("/k/kick31.rom")}
    assert cfg.commands["amiberry"] == ("/opt/amiberry",)
    specs = {s.id: s for s in cfg.specs}
    assert specs["fs-uae"].args == ("--x", "{rom}") and specs["fs-uae"].args_by_ext == {}
    assert specs["minemu"].systems == ("nes",) and specs["minemu"].args == ("--fs", "{rom}")
    assert cfg.github_token == "abc"


def test_token_from_env():
    assert Config.from_dict({}, env={"GITHUB_TOKEN": "t"}).github_token == "t"


def test_xdg_paths():
    p = Paths.from_env({"HOME": "/h", "XDG_CACHE_HOME": "/c"})
    assert p.config == Path("/h/.config/emu")
    assert p.cache == Path("/c/emu")
    assert p.data == Path("/h/.local/share/emu")


def test_cache_roundtrip(tmp_path, game_factory):
    cache = LibraryCache(tmp_path / "lib.json")
    assert cache.load() is None
    games = [game_factory("A", "amiga", "/r/1.adf", "/r/2.adf", tags=("AGA",),
                          emulator_id="fs-uae", extra_args=("-x",), model="A1200")]
    cache.save(games)
    assert cache.load() == games


def test_cache_ignores_garbage_and_old_versions(tmp_path):
    f = tmp_path / "lib.json"
    f.write_text("{trasig")
    assert LibraryCache(f).load() is None
    f.write_text('{"version": 0, "games": []}')
    assert LibraryCache(f).load() is None


def test_state_favorites_and_plays_persist(tmp_path):
    f = tmp_path / "state.json"
    s = GameState(f, clock=lambda: 123.0)
    assert s.toggle_favorite("g1") is True
    s.record_play("g1", "fs-uae")
    s.record_play("g1", "amiberry")
    again = GameState(f)
    assert again.favorites == {"g1"}
    assert again.plays["g1"]["count"] == 2
    assert again.last_played("g1") == 123.0
    assert again.last_emulator("g1") == "amiberry"
    assert again.toggle_favorite("g1") is False
