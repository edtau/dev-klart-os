"""Hämta och spela direkt: arkivens spelfiler hamnar i rätt systemmapp, inget annat packas upp."""
import io
import zipfile
from pathlib import Path

from emu import i18n
from emu.online import unpack
from emu.online.models import RemoteFile, RemoteItem

from .test_app import FakeProvider, service
from .test_online import FakeHttp


def zipped(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_zip_games_go_to_their_system_folder_and_the_archive_goes(tmp_path):
    root = tmp_path / "Spel"
    archive = root / "inkorg" / "pack.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(zipped({"Giana/giana.d64": b"C64", "disk1.adf": b"AMIGA", "readme.txt": b"hej",
                                "../../../etc/evil.adf": b"NO"}))
    archive.with_name("pack.zip.source.json").write_text('{"license": "Freeware"}')
    found = unpack.unpack(archive, root)
    assert sorted(p.relative_to(root).as_posix() for p in found) == ["amiga/disk1.adf", "amiga/evil.adf", "c64/giana.d64"]
    assert (root / "c64" / "giana.d64").read_bytes() == b"C64"
    assert not archive.exists() and not (tmp_path / "etc").exists()
    assert (root / "c64" / "giana.d64.source.json").read_text() == '{"license": "Freeware"}'
    assert not (root / "readme.txt").exists()


def test_an_archive_without_games_stays(tmp_path):
    archive = tmp_path / "inkorg" / "tool.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(zipped({"tool.exe": b"x"}))
    assert unpack.unpack(archive, tmp_path) == []
    assert archive.exists()
    (tmp_path / "broken.zip").write_bytes(b"not a zip")
    assert unpack.unpack(tmp_path / "broken.zip", tmp_path) == []


def test_lha_through_lhasa_in_an_empty_folder(tmp_path):
    archive = tmp_path / "inkorg" / "game.lha"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"LHA")
    seen = []

    class Done:
        returncode = 0

    def run(argv, cwd, **kw):
        seen.append((argv, cwd))
        Path(cwd, "Game").mkdir()
        Path(cwd, "Game", "Disk1.adf").write_bytes(b"A1")
        Path(cwd, "Game", "Game.info").write_bytes(b"i")
        return Done()
    found = unpack.unpack(archive, tmp_path, run=run, which=lambda name: "/usr/bin/lha")
    assert [p.relative_to(tmp_path).as_posix() for p in found] == ["amiga/Disk1.adf"]
    assert seen[0][0][:2] == ["/usr/bin/lha", "xq"]
    assert Path(seen[0][1]) != tmp_path
    assert unpack.unpack(tmp_path / "x.lha", tmp_path, which=lambda name: None) == []


def test_fetch_unpacks_and_finds_the_game_to_start(tmp_path, monkeypatch):
    root = tmp_path / "roms"
    root.mkdir()

    class ZipProvider(FakeProvider):
        def files(self, item):
            return [RemoteFile("pack.zip", "u")]
    http = FakeHttp(payload=zipped({"Lotus.adf": b"AMIGA"}))
    svc, _ = service(tmp_path, root, providers=[ZipProvider("aminet")], http=http)
    item = RemoteItem("aminet", "game/race/lotus.zip", "Lotus", system_id="amiga")
    [file] = svc.online_files(item)
    found = svc.fetch(item, file)
    assert found == [root / "amiga" / "Lotus.adf"]
    assert svc.game_for(found[0]).title == "Lotus"
    assert svc.game_for(root / "none.adf") is None


def test_english_when_the_desktop_is_english(monkeypatch):
    monkeypatch.setenv("LANGUAGE", "en_GB:en")
    assert i18n._("Hämta och spela") == "Download and play"
    assert i18n._("{n} spel hittades", n=3) == "3 games found"
    monkeypatch.setenv("LANGUAGE", "sv_SE:sv")
    assert i18n._("Hämta och spela") == "Hämta och spela"
    assert i18n._("Okänd rad") == "Okänd rad"
    assert i18n.english({"LANG": "en_US.UTF-8"}) and not i18n.english({"LANG": "C.UTF-8"})
