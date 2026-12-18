"""Katalog över system. Mappnamn i biblioteket matchas mot id och alias."""

from __future__ import annotations

from .models import System

_ARCHIVES = (".zip", ".7z")
_DISC = (".cue", ".chd", ".iso", ".bin", ".m3u")

SYSTEMS: tuple[System, ...] = (
    # --- Amiga-familjen ---
    System("amiga", "Commodore Amiga",
           (".adf", ".adz", ".dms", ".ipf", ".hdf", ".lha", ".lzh", ".m3u", ".zip"),
           aliases=("amiga500", "amiga1200", "a500", "a1200", "whdload", "uae"),
           keywords=("amiga", "amiga-game", "amigaos")),
    System("cd32", "Amiga CD32", (".cue", ".iso", ".chd"), aliases=("amigacd32",),
           keywords=("cd32",)),
    System("cdtv", "Commodore CDTV", (".cue", ".iso", ".chd"), keywords=("cdtv",)),
    # --- Commodore 8-bit ---
    System("c64", "Commodore 64",
           (".d64", ".d71", ".d81", ".t64", ".tap", ".prg", ".crt", ".g64", ".p00"),
           aliases=("commodore64",), keywords=("c64", "commodore-64")),
    System("vic20", "Commodore VIC-20", (".prg", ".d64", ".tap", ".crt", ".20", ".60", ".a0"),
           keywords=("vic20",)),
    System("c128", "Commodore 128", (".d64", ".d71", ".d81", ".prg"), keywords=("c128",)),
    System("plus4", "Commodore Plus/4", (".d64", ".prg", ".tap"), keywords=("plus4",)),
    # --- Andra hemdatorer ---
    System("atarist", "Atari ST", (".st", ".msa", ".stx", ".dim", ".ipf"),
           aliases=("st", "atari-st"), keywords=("atari-st",)),
    System("zxspectrum", "ZX Spectrum", (".tzx", ".tap", ".z80", ".sna", ".szx", ".dsk", ".trd"),
           aliases=("zx", "spectrum", "zx-spectrum"), keywords=("zx-spectrum", "zxspectrum")),
    System("msx", "MSX", (".rom", ".mx1", ".mx2", ".dsk", ".cas"),
           aliases=("msx1", "msx2"), keywords=("msx",)),
    System("amstradcpc", "Amstrad CPC", (".dsk", ".sna", ".cdt"), aliases=("cpc",),
           keywords=("amstrad-cpc",)),
    System("atari800", "Atari 8-bit", (".atr", ".xex", ".xfd", ".cas", ".car"),
           aliases=("atari8bit", "atarixl"), keywords=("atari-8bit",)),
    System("dos", "MS-DOS", (".conf", ".exe", ".com", ".bat"),
           aliases=("msdos", "pc", "dosbox"), layout="folder", keywords=("dos", "ms-dos")),
    System("scummvm", "ScummVM", (), layout="folder", keywords=("scummvm",)),
    System("if", "Interaktiv fiktion",
           (".z1", ".z2", ".z3", ".z4", ".z5", ".z6", ".z7", ".z8", ".zblorb", ".zlb",
            ".ulx", ".gblorb", ".glb", ".blb", ".t3", ".gam"),
           aliases=("zmachine", "frotz", "infocom", "textadventure"),
           keywords=("interactive-fiction", "zmachine", "inform7")),
    # --- Nintendo ---
    System("nes", "Nintendo NES", (".nes", ".unf", ".fds") + _ARCHIVES,
           aliases=("famicom", "fc"), keywords=("nes", "nes-homebrew", "famicom")),
    System("snes", "Super Nintendo", (".sfc", ".smc", ".fig", ".swc") + _ARCHIVES,
           aliases=("superfamicom", "sfc"), keywords=("snes", "snes-homebrew")),
    System("n64", "Nintendo 64", (".n64", ".z64", ".v64") + _ARCHIVES,
           keywords=("n64", "nintendo64")),
    System("gb", "Game Boy", (".gb",) + _ARCHIVES, aliases=("gameboy",),
           keywords=("gameboy", "game-boy", "gameboy-homebrew")),
    System("gbc", "Game Boy Color", (".gbc",) + _ARCHIVES, aliases=("gameboycolor",),
           keywords=("gameboy-color", "game-boy-color")),
    System("gba", "Game Boy Advance", (".gba",) + _ARCHIVES, aliases=("gameboyadvance",),
           keywords=("gba", "gba-homebrew", "gameboy-advance")),
    System("nds", "Nintendo DS", (".nds",) + _ARCHIVES, aliases=("ds",),
           keywords=("nds", "nintendo-ds")),
    System("3ds", "Nintendo 3DS", (".3ds", ".cci", ".cxi", ".3dsx"), aliases=("n3ds",),
           keywords=("3ds",)),
    System("gc", "Nintendo GameCube", (".iso", ".gcm", ".rvz", ".ciso", ".gcz"),
           aliases=("gamecube", "ngc"), keywords=("gamecube",)),
    System("wii", "Nintendo Wii", (".iso", ".wbfs", ".rvz", ".wad"), keywords=("wii",)),
    System("wiiu", "Nintendo Wii U", (".wud", ".wux", ".rpx", ".wua"), keywords=("wiiu",)),
    System("virtualboy", "Virtual Boy", (".vb",), aliases=("vb",), keywords=("virtualboy",)),
    # --- Sega ---
    System("sms", "Sega Master System", (".sms",) + _ARCHIVES, aliases=("mastersystem",),
           keywords=("master-system", "sms")),
    System("megadrive", "Sega Mega Drive / Genesis", (".md", ".gen", ".smd", ".bin") + _ARCHIVES,
           aliases=("genesis", "md"), keywords=("megadrive", "mega-drive", "genesis")),
    System("gamegear", "Sega Game Gear", (".gg",) + _ARCHIVES, aliases=("gg",),
           keywords=("gamegear",)),
    System("segacd", "Sega CD / Mega-CD", _DISC, aliases=("megacd",), keywords=("sega-cd",)),
    System("saturn", "Sega Saturn", _DISC, keywords=("saturn",)),
    System("dreamcast", "Sega Dreamcast", (".cdi", ".gdi", ".chd", ".cue", ".m3u"),
           aliases=("dc",), keywords=("dreamcast",)),
    # --- Sony ---
    System("psx", "PlayStation", _DISC + (".pbp", ".ecm"), aliases=("ps1", "playstation"),
           keywords=("psx", "ps1")),
    System("ps2", "PlayStation 2", (".iso", ".chd", ".cso", ".bin", ".cue"), keywords=("ps2",)),
    System("psp", "PlayStation Portable", (".iso", ".cso", ".pbp", ".chd"), keywords=("psp",)),
    System("ps3", "PlayStation 3", (".iso", ".pkg", ".self"), keywords=("ps3",)),
    # --- Övrigt ---
    System("xbox", "Microsoft Xbox", (".iso", ".xiso"), keywords=("xbox",)),
    System("pce", "PC Engine / TurboGrafx-16", (".pce", ".sgx") + _DISC + _ARCHIVES,
           aliases=("pcengine", "tg16", "turbografx"), keywords=("pc-engine", "pce")),
    System("atari2600", "Atari 2600", (".a26", ".bin") + _ARCHIVES, aliases=("2600", "vcs"),
           keywords=("atari2600", "atari-2600")),
    System("atari7800", "Atari 7800", (".a78", ".bin") + _ARCHIVES, aliases=("7800",),
           keywords=("atari7800",)),
    System("lynx", "Atari Lynx", (".lnx",) + _ARCHIVES, keywords=("atari-lynx", "lynx")),
    System("ngp", "Neo Geo Pocket", (".ngp", ".ngc") + _ARCHIVES, aliases=("ngpc",),
           keywords=("neogeo-pocket",)),
    System("wonderswan", "WonderSwan", (".ws", ".wsc") + _ARCHIVES, aliases=("ws", "wsc"),
           keywords=("wonderswan",)),
    System("vectrex", "Vectrex", (".vec", ".gam") + _ARCHIVES, keywords=("vectrex",)),
    System("arcade", "Arkad (MAME/FBNeo)", _ARCHIVES + (".chd",),
           aliases=("mame", "fbneo", "neogeo", "cps1", "cps2"), keywords=("arcade", "mame")),
    System("pico8", "PICO-8", (".p8", ".png"), aliases=("pico-8",), keywords=("pico-8", "pico8")),
)

_BY_ID = {s.id: s for s in SYSTEMS}
_BY_NAME: dict[str, System] = {}
for _s in SYSTEMS:
    for _n in (_s.id, *_s.aliases):
        _BY_NAME[_n.lower().replace(" ", "").replace("_", "")] = _s


def get(system_id: str) -> System:
    return _BY_ID[system_id]


def find(name: str) -> System | None:
    """Matcha ett mappnamn eller alias, t.ex. 'Amiga 500' -> amiga."""
    key = name.lower().replace(" ", "").replace("_", "")
    if key in _BY_NAME:
        return _BY_NAME[key]
    return _BY_NAME.get(key.replace("-", ""))


def by_unique_extension(ext: str) -> System | None:
    """System för en filändelse som bara ett system använder (t.ex. .adf, .gba)."""
    ext = ext.lower()
    hits = [s for s in SYSTEMS if ext in s.extensions]
    return hits[0] if len(hits) == 1 else None
