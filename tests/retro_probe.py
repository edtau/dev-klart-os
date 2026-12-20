"""Start real emulators in a Debian 13 container without a display.

Run as an ordinary user with SDL_VIDEODRIVER=offscreen. Prints PASS lines and
fails on the first broken promise. Amiga is reported, not gated: FS-UAE has
no exit option, so the probe only checks that it keeps running.
"""
from pathlib import Path
import os
import runpy
import subprocess
import sys
import tempfile
import time

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import retro  # noqa: E402

HOME = Path.home()
SPELA = "/usr/bin/klart-spela"


def nes_rom(path):
    prg = bytearray([0xEA]) * 16384
    prg[0:3] = bytes([0x4C, 0x00, 0xC0])  # JMP $C000
    prg[0x3FFA:0x4000] = bytes([0x00, 0xC0] * 3)
    path.write_bytes(b"NES\x1a\x01\x01\x00\x00" + bytes(8) + prg + bytes(8192))


def main():
    work = Path(tempfile.mkdtemp(prefix="spel-", dir=HOME))
    kinds = {}
    for system in retro.SYSTEMS:
        for ext in system.extensions:
            sample = work / f"prov.{ext}"
            sample.write_bytes(b"x")
            kind, _ = Gio.content_type_guess(str(sample), None)
            if system.game:
                app = Gio.AppInfo.get_default_for_type(kind, False)
                assert kind.startswith("application/x-klart-"), (ext, kind)
                assert app and app.get_id() == "klart-spela.desktop", (ext, kind, app and app.get_id())
            else:
                assert not kind.startswith("application/x-klart-"), (ext, kind)
            kinds[ext] = kind
    print("PASS file types", " ".join(f"{e}={k}" for e, k in sorted(kinds.items())))

    for system in {s.program: s for s in retro.SYSTEMS}.values():
        assert retro.find(system.program), system.program
    print("PASS every emulator is installed")

    ids = {app.get_id() for app in Gio.AppInfo.get_all()}
    launcher = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
    vice = {name for name in launcher["HIDDEN"] if name.startswith("x")}
    assert vice and vice <= ids, vice - ids
    assert {"x64.desktop", "xvic.desktop", "klart-amiga.desktop"} <= ids
    print("PASS hidden Commodore launchers exist and the C64 stays visible")

    no_roms = subprocess.run([SPELA, str(work / "prov.d64")], capture_output=True, text=True,
                             stdin=subprocess.DEVNULL, timeout=30)
    assert no_roms.returncode == 1 and "~/.local/share/vice/C64" in no_roms.stderr, no_roms
    print("PASS C64 without ROMs explains where they go and starts nothing")

    dos = work / "dos"
    dos.mkdir()
    (dos / "RUN.BAT").write_bytes(b"echo KLART> C:\\UT.TXT\r\nexit\r\n")
    started = time.monotonic()
    subprocess.run([SPELA, str(dos / "RUN.BAT")], timeout=60, check=True, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert (dos / "UT.TXT").read_bytes().strip() == b"KLART", list(dos.iterdir())
    print(f"PASS DOS batch file ran in DOSBox-X through klart-spela in {time.monotonic() - started:.1f} s")

    rom = work / "slinga.nes"
    nes_rom(rom)
    cmd = subprocess.run([SPELA, "--dry-run", str(rom)], capture_output=True, text=True, check=True)
    assert cmd.stdout.startswith("mednafen "), cmd
    # Mednafen has no frame limit option. It must load the game and keep running.
    # softfb draws without OpenGL, which the offscreen SDL driver lacks.
    nes = subprocess.Popen([retro.find("mednafen"), "-sound", "0", "-video.driver", "softfb", str(rom)],
                           stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    time.sleep(6)
    alive = nes.poll() is None
    nes.kill()
    log = nes.communicate()[0]
    assert alive, log[-2000:]
    assert "Using module: nes" in log, log[-2000:]
    print("PASS NES program loaded and kept running in Mednafen")

    adf = work / "tom.adf"
    adf.write_bytes(bytes(901120))
    amiga = subprocess.Popen([SPELA, str(adf)], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(8)
    alive = amiga.poll() is None
    amiga.kill()
    amiga.wait()
    made = sorted(str(p.relative_to(HOME)) for p in HOME.glob("*/FS-UAE"))
    assert alive, f"FS-UAE exited with {amiga.returncode}"
    assert made == ["Dokument/FS-UAE"], made
    print("PASS Amiga disk started FS-UAE with AROS; Kickstarts go in ~/Dokument/FS-UAE/Kickstarts")
    (HOME / "retro-ok").touch()


if __name__ == "__main__":
    main()
