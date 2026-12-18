"""Deklarativt emulatorregister.

Varje emulator beskrivs som data. Mallarnas platshållare fylls i av
``emu.core.launcher``:

    {rom}       spelets första fil (eller mapp)
    {rom_dir}   mappen spelet ligger i
    {rom_stem}  filnamnet utan ändelse (MAME-setnamn)
    {disk0}..   varje diskett/skiva i ett flerdiskspel
    {core}      libretro-kärna (RetroArch)
    {model}     Amiga-modell (A500, A1200, CD32 …)
    {kickstart} sökväg till Kickstart-ROM, om en är konfigurerad

En grupp ``("-1", "{disk1}")`` tas bort helt om platshållaren saknar värde.
Användaren kan skriva över allt via config.toml.
"""

from __future__ import annotations

from .models import EmulatorSpec

# Disk 1 i DF0, alla diskar i bytlistan (byts med F12-menyn i FS-UAE).
_FLOPPIES_FSUAE = ("--floppy_drive_0={disk0}",) + tuple(
    f"--floppy_image_{i}={{disk{i}}}" for i in range(10)
)

EMULATORS: tuple[EmulatorSpec, ...] = (
    # ------------------------------------------------------------------ Amiga
    EmulatorSpec(
        id="amiberry", name="Amiberry", systems=("amiga", "cd32", "cdtv"),
        executables=("amiberry", "amiberry-lite"), flatpak="com.blitterstudio.amiberry",
        args=(("--model", "{model}"), ("-0", "{disk0}"), ("-1", "{disk1}"),
              ("-2", "{disk2}"), ("-3", "{disk3}"), ("-r", "{kickstart}"), "-G"),
        args_by_ext={
            # WHDLoad-arkiv och CD-avbilder startas med autoload.
            ".lha": ("--autoload", "{rom}", "-G"),
            ".lzh": ("--autoload", "{rom}", "-G"),
            ".cue": (("--model", "{model}"), "--autoload", "{rom}", "-G"),
            ".iso": (("--model", "{model}"), "--autoload", "{rom}", "-G"),
            ".chd": (("--model", "{model}"), "--autoload", "{rom}", "-G"),
        },
        priority=10,
    ),
    EmulatorSpec(
        id="fs-uae", name="FS-UAE", systems=("amiga", "cd32", "cdtv"),
        executables=("fs-uae",), flatpak="net.fsuae.FS-UAE",
        args=("--amiga_model={model}", "--kickstart_file={kickstart}") + _FLOPPIES_FSUAE,
        args_by_ext={
            ".hdf": ("--amiga_model={model}", "--kickstart_file={kickstart}",
                     "--hard_drive_0={rom}"),
            ".cue": ("--amiga_model={model}", "--kickstart_file={kickstart}",
                     "--cdrom_drive_0={rom}"),
            ".iso": ("--amiga_model={model}", "--kickstart_file={kickstart}",
                     "--cdrom_drive_0={rom}"),
        },
        extensions=(".adf", ".adz", ".dms", ".ipf", ".hdf", ".cue", ".iso", ".m3u"),
        priority=20,
    ),
    # ----------------------------------------------------------- Multisystem
    EmulatorSpec(
        id="retroarch", name="RetroArch",
        systems=("nes", "snes", "n64", "gb", "gbc", "gba", "nds", "sms", "megadrive",
                 "gamegear", "segacd", "saturn", "dreamcast", "psx", "psp", "pce",
                 "atari2600", "atari7800", "lynx", "ngp", "wonderswan", "vectrex",
                 "arcade", "amiga", "cd32", "c64", "vic20", "zxspectrum", "msx",
                 "amstradcpc", "atarist", "atari800", "dos", "virtualboy", "3ds"),
        executables=("retroarch",), flatpak="org.libretro.RetroArch",
        args=("-L", "{core}", "{rom}"),
        cores={
            "nes": ("mesen", "nestopia", "fceumm"),
            "snes": ("snes9x", "bsnes", "bsnes_mercury_balanced"),  # sista: Debians paket
            "n64": ("mupen64plus_next", "parallel_n64"),
            "gb": ("gambatte", "sameboy", "mgba"),
            "gbc": ("gambatte", "sameboy", "mgba"),
            "gba": ("mgba", "vba_next"),
            "nds": ("melonds", "desmume"),
            "sms": ("genesis_plus_gx", "picodrive"),
            "megadrive": ("genesis_plus_gx", "picodrive"),
            "gamegear": ("genesis_plus_gx",),
            "segacd": ("genesis_plus_gx", "picodrive"),
            "saturn": ("mednafen_saturn", "yabasanshiro"),
            "dreamcast": ("flycast",),
            "psx": ("swanstation", "mednafen_psx_hw", "pcsx_rearmed"),
            "psp": ("ppsspp",),
            "pce": ("mednafen_pce_fast", "mednafen_pce"),
            "atari2600": ("stella", "stella2014"),
            "atari7800": ("prosystem",),
            "lynx": ("handy", "mednafen_lynx"),
            "ngp": ("mednafen_ngp",),
            "wonderswan": ("mednafen_wswan",),
            "vectrex": ("vecx",),
            "arcade": ("fbneo", "mame", "mame2003_plus"),
            "amiga": ("puae", "puae2021"),
            "cd32": ("puae",),
            "c64": ("vice_x64sc", "vice_x64"),
            "vic20": ("vice_xvic",),
            "zxspectrum": ("fuse",),
            "msx": ("bluemsx", "fmsx"),
            "amstradcpc": ("cap32", "crocods"),
            "atarist": ("hatari",),
            "atari800": ("atari800",),
            "dos": ("dosbox_pure",),
            "virtualboy": ("mednafen_vb",),
            "3ds": ("citra",),
        },
        priority=40,
    ),
    EmulatorSpec(
        id="ares", name="ares",
        systems=("nes", "snes", "n64", "gb", "gbc", "gba", "sms", "megadrive", "gamegear",
                 "segacd", "pce", "msx", "ngp", "wonderswan", "atari2600"),
        executables=("ares",), flatpak="dev.ares.ares", priority=30,
    ),
    EmulatorSpec(
        id="mednafen", name="Mednafen",
        systems=("nes", "snes", "gb", "gbc", "gba", "sms", "megadrive", "gamegear", "psx",
                 "saturn", "pce", "lynx", "ngp", "wonderswan", "virtualboy"),
        executables=("mednafen",), priority=45,
    ),
    EmulatorSpec(id="mame", name="MAME", systems=("arcade",), executables=("mame",),
                 flatpak="org.mamedev.MAME",
                 args=("-rompath", "{rom_dir}", "{rom_stem}"), priority=20),
    # -------------------------------------------------------------- Nintendo
    EmulatorSpec(id="mesen", name="Mesen", systems=("nes", "snes", "gb", "gbc", "pce", "sms"),
                 executables=("mesen", "Mesen"), priority=15),
    EmulatorSpec(id="nestopia", name="Nestopia UE", systems=("nes",),
                 executables=("nestopia",), flatpak="ca._0ldsk00l.Nestopia", priority=25),
    EmulatorSpec(id="fceux", name="FCEUX", systems=("nes",), executables=("fceux",),
                 priority=30),
    EmulatorSpec(id="snes9x", name="Snes9x", systems=("snes",),
                 executables=("snes9x-gtk", "snes9x"), flatpak="com.snes9x.Snes9x", priority=20),
    EmulatorSpec(id="mgba", name="mGBA", systems=("gb", "gbc", "gba"),
                 executables=("mgba-qt", "mgba"), flatpak="io.mgba.mGBA", priority=15),
    EmulatorSpec(id="rmg", name="Rosalie's Mupen GUI", systems=("n64",),
                 executables=("RMG", "rmg"), flatpak="com.github.Rosalie241.RMG", priority=15),
    EmulatorSpec(id="mupen64plus", name="Mupen64Plus", systems=("n64",),
                 executables=("mupen64plus",), priority=25),
    EmulatorSpec(id="melonds", name="melonDS", systems=("nds",),
                 executables=("melonDS", "melonds"), flatpak="net.kuribo64.melonDS", priority=15),
    EmulatorSpec(id="azahar", name="Azahar (3DS)", systems=("3ds",),
                 executables=("azahar", "lime3ds", "citra-qt"), priority=15),
    EmulatorSpec(id="dolphin", name="Dolphin", systems=("gc", "wii"),
                 executables=("dolphin-emu",), flatpak="org.DolphinEmu.dolphin-emu",
                 args=("-b", "-e", "{rom}"), priority=10),
    EmulatorSpec(id="cemu", name="Cemu", systems=("wiiu",), executables=("cemu", "Cemu"),
                 flatpak="info.cemu.Cemu", args=("-g", "{rom}"), priority=10),
    # ------------------------------------------------------------------ Sega
    EmulatorSpec(id="blastem", name="BlastEm", systems=("megadrive",),
                 executables=("blastem",), priority=15),
    EmulatorSpec(id="flycast", name="Flycast", systems=("dreamcast",),
                 executables=("flycast",), flatpak="org.flycast.Flycast", priority=10),
    # ------------------------------------------------------------------ Sony
    EmulatorSpec(id="duckstation", name="DuckStation", systems=("psx",),
                 executables=("duckstation-qt", "duckstation"), priority=10),
    EmulatorSpec(id="pcsx2", name="PCSX2", systems=("ps2",), executables=("pcsx2-qt", "pcsx2"),
                 flatpak="net.pcsx2.PCSX2", args=("-batch", "{rom}"), priority=10),
    EmulatorSpec(id="ppsspp", name="PPSSPP", systems=("psp",),
                 executables=("PPSSPPSDL", "ppsspp", "PPSSPPQt"), flatpak="org.ppsspp.PPSSPP",
                 priority=10),
    EmulatorSpec(id="rpcs3", name="RPCS3", systems=("ps3",), executables=("rpcs3",),
                 flatpak="net.rpcs3.RPCS3", priority=10),
    EmulatorSpec(id="xemu", name="xemu", systems=("xbox",), executables=("xemu",),
                 flatpak="app.xemu.xemu", args=("-dvd_path", "{rom}"), priority=10),
    # -------------------------------------------------------- Hemdatorer
    EmulatorSpec(id="vice-c64", name="VICE (C64)", systems=("c64",),
                 executables=("x64sc", "x64"), args=("-autostart", "{rom}"), priority=10),
    EmulatorSpec(id="vice-vic20", name="VICE (VIC-20)", systems=("vic20",),
                 executables=("xvic",), args=("-autostart", "{rom}"), priority=10),
    EmulatorSpec(id="vice-c128", name="VICE (C128)", systems=("c128",),
                 executables=("x128",), args=("-autostart", "{rom}"), priority=10),
    EmulatorSpec(id="vice-plus4", name="VICE (Plus/4)", systems=("plus4",),
                 executables=("xplus4",), args=("-autostart", "{rom}"), priority=10),
    EmulatorSpec(id="hatari", name="Hatari", systems=("atarist",), executables=("hatari",),
                 priority=10),
    EmulatorSpec(id="fuse", name="Fuse", systems=("zxspectrum",),
                 executables=("fuse-gtk", "fuse-sdl", "fuse"), priority=10),
    EmulatorSpec(id="openmsx", name="openMSX", systems=("msx",), executables=("openmsx",),
                 priority=10),
    EmulatorSpec(id="stella", name="Stella", systems=("atari2600",), executables=("stella",),
                 priority=10),
    EmulatorSpec(id="atari800", name="Atari800", systems=("atari800",),
                 executables=("atari800",), priority=10),
    # ------------------------------------------------------------ DOS m.m.
    EmulatorSpec(
        id="dosbox-staging", name="DOSBox Staging", systems=("dos",),
        executables=("dosbox-staging", "dosbox"), flatpak="io.github.dosbox-staging",
        args=("{rom}",), args_by_ext={".conf": ("-conf", "{rom}")}, priority=10,
    ),
    EmulatorSpec(
        id="dosbox-x", name="DOSBox-X", systems=("dos",), executables=("dosbox-x",),
        flatpak="com.dosbox_x.DOSBox-X",
        args=("{rom}",), args_by_ext={".conf": ("-conf", "{rom}")}, priority=20,
    ),
    EmulatorSpec(id="scummvm", name="ScummVM", systems=("scummvm",), executables=("scummvm",),
                 flatpak="org.scummvm.ScummVM", args=("-p", "{rom}", "--auto-detect"),
                 priority=10),
    EmulatorSpec(id="gargoyle", name="Gargoyle", systems=("if",),
                 executables=("gargoyle", "gargoyle-free"), priority=10),
    EmulatorSpec(id="frotz", name="Frotz", systems=("if",), executables=("frotz", "dfrotz"),
                 extensions=(".z1", ".z2", ".z3", ".z4", ".z5", ".z6", ".z7", ".z8",
                             ".zblorb", ".zlb"),
                 terminal=True, priority=20),
    EmulatorSpec(id="pico8", name="PICO-8", systems=("pico8",), executables=("pico8",),
                 args=("-run", "{rom}"), priority=10),
)

_BY_ID = {e.id: e for e in EMULATORS}


def get(emulator_id: str) -> EmulatorSpec:
    return _BY_ID[emulator_id]


def for_system(system_id: str) -> list[EmulatorSpec]:
    return sorted((e for e in EMULATORS if system_id in e.systems), key=lambda e: e.priority)
