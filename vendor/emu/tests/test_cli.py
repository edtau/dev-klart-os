import io

from emu.cli import main
from emu.online.models import RemoteItem

from .test_app import FakeProvider, by_title, lib, service  # noqa: F401


def run(svc, *argv):
    out = io.StringIO()
    code = main(list(argv), service_factory=lambda: svc, out=out)
    return code, out.getvalue()


def test_list_and_filter(tmp_path, lib):  # noqa: F811
    svc, _ = service(tmp_path, lib)
    code, text = run(svc, "list", "-s", "Amiga")
    assert code == 0 and "Lemmings" in text and "Micro Mages" not in text
    assert run(svc, "list", "-s", "atari9000")[0] == 2


def test_play_dry_run_and_real(tmp_path, lib):  # noqa: F811
    svc, runner = service(tmp_path, lib)
    code, text = run(svc, "play", "-n", "lemm")
    assert code == 0 and text.strip().startswith("/bin/amiberry --model A500 -0")
    assert runner.calls == []
    code, text = run(svc, "play", "-e", "fs-uae", "lemmings")
    assert code == 0 and runner.calls[0][0] == "/bin/fs-uae"
    assert run(svc, "play", "finnsinte")[0] == 1


def test_emulators_report_missing(tmp_path, lib):  # noqa: F811
    svc, _ = service(tmp_path, lib, installed=("fs-uae",))
    _, text = run(svc, "emulators")
    assert "FS-UAE" in text and "Nintendo NES" in text and "Mesen" in text


def test_scan_and_systems(tmp_path, lib):  # noqa: F811
    svc, _ = service(tmp_path, lib)
    assert "4 spel i 3 system" in run(svc, "scan")[1]
    assert "Commodore Amiga" in run(svc, "systems")[1]


def test_online_list_and_get(tmp_path, lib):  # noqa: F811
    gh = FakeProvider("github", [RemoteItem("github", "a/b", "Cool Game", "desc", "nes",
                                            license="MIT")])
    svc, _ = service(tmp_path, lib, providers=[gh])
    code, text = run(svc, "online", "cool")
    assert code == 0 and "1. Cool Game – Nintendo NES (github) [MIT]" in text
    code, text = run(svc, "online", "cool", "--get", "1")
    assert code == 0 and "Sparad:" in text and (lib / "nes" / "x.nes").exists()
    assert run(svc, "online", "cool", "--get", "9")[0] == 2


def test_ui_without_dependency_gives_install_hint(tmp_path, lib, monkeypatch):  # noqa: F811
    import builtins
    real_import = builtins.__import__

    def fake_import(name, *a, **kw):
        if name.startswith("textual"):
            raise ImportError("nope", name="textual")
        return real_import(name, *a, **kw)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    import sys
    sys.modules.pop("emu.ui.tui", None)
    svc, _ = service(tmp_path, lib)
    code, text = run(svc)
    assert code == 2 and "emu[tui]" in text
