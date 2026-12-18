from pathlib import Path

from emu.core import emulators
from emu.core.detect import EmulatorDetector

from .conftest import touch


def make(which=None, flatpaks=(), core_dirs=(), overrides=None, specs=None):
    calls = []

    def lister():
        calls.append(1)
        return set(flatpaks)

    det = EmulatorDetector(
        specs=specs or emulators.EMULATORS,
        which=which or (lambda exe: None),
        flatpak_apps=lister,
        core_dirs=list(core_dirs),
        command_overrides=overrides,
    )
    return det, calls


def ids(found):
    return {e.id for e in found}


def test_finds_native_executables_on_path():
    det, _ = make(which=lambda exe: f"/usr/bin/{exe}" if exe in {"fs-uae", "x64sc"} else None)
    found = {e.id: e for e in det.detect()}
    assert set(found) == {"fs-uae", "vice-c64"}
    assert found["fs-uae"].command == ("/usr/bin/fs-uae",)


def test_tries_alternative_executable_names():
    det, _ = make(which=lambda exe: "/opt/x" if exe == "amiberry-lite" else None)
    assert ids(det.detect()) == {"amiberry"}


def test_falls_back_to_flatpak_and_lists_once():
    det, calls = make(flatpaks={"net.fsuae.FS-UAE", "org.DolphinEmu.dolphin-emu"})
    found = {e.id: e for e in det.detect()}
    assert found["fs-uae"].command == ("flatpak", "run", "net.fsuae.FS-UAE")
    assert "dolphin" in found
    assert len(calls) == 1


def test_native_wins_over_flatpak():
    det, calls = make(
        which=lambda exe: "/usr/bin/fs-uae" if exe == "fs-uae" else None,
        flatpaks={"net.fsuae.FS-UAE"},
        specs=[emulators.get("fs-uae")],
    )
    assert det.detect()[0].command == ("/usr/bin/fs-uae",)
    assert calls == []


def test_retroarch_needs_cores(tmp_path: Path):
    which = lambda exe: "/usr/bin/retroarch" if exe == "retroarch" else None  # noqa: E731
    det, _ = make(which=which, core_dirs=[tmp_path])
    assert "retroarch" not in ids(det.detect())

    touch(tmp_path / "fceumm_libretro.so")
    touch(tmp_path / "puae_libretro.so")
    touch(tmp_path / "mesen_libretro.so")
    ra = next(e for e in det.detect() if e.id == "retroarch")
    assert ra.cores["nes"] == tmp_path / "mesen_libretro.so"  # prioritetsordning
    assert ra.cores["amiga"] == tmp_path / "puae_libretro.so"
    assert "snes" not in ra.cores


def test_command_override_from_config():
    det, _ = make(overrides={"amiberry": ["/home/eddie/bin/amiberry"]},
                  specs=[emulators.get("amiberry")])
    assert det.detect()[0].command == ("/home/eddie/bin/amiberry",)


def test_debian_packages_cover_klart_os(tmp_path: Path):
    """Debian 13: bsnes finns bara som bsnes_mercury_balanced och Mega Drive som BlastEm."""
    for core in ("nestopia", "bsnes_mercury_balanced", "gambatte", "mgba"):
        touch(tmp_path / f"{core}_libretro.so")
    on_path = {"retroarch", "blastem", "fs-uae", "x64sc", "dosbox-x", "stella"}
    det, _ = make(which=lambda exe: f"/usr/bin/{exe}" if exe in on_path else None, core_dirs=[tmp_path])
    found = {e.id: e for e in det.detect()}
    assert {"retroarch", "blastem", "fs-uae", "vice-c64", "dosbox-x", "stella"} <= set(found)
    ra = found["retroarch"]
    assert ra.cores["snes"] == tmp_path / "bsnes_mercury_balanced_libretro.so"
    assert set(ra.cores) >= {"nes", "snes", "gb", "gbc", "gba"}
    assert found["blastem"].spec.priority < ra.spec.priority
