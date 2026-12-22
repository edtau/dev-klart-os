"""Choose an emulator for a retro game file. No GTK, so the rules can be tested anywhere.

KLART OS ships free emulators only. Firmware that belongs to someone else, such as
Commodore ROMs or an Amiga Kickstart, is never bundled. The user adds it, and this
module says where when it is missing.
"""
import os
from pathlib import Path
import shutil
import textwrap

from lang import T

GAMES = "/usr/games"  # Debian installs some emulators here, and not every PATH has it


def find(program, which=None):
    which = which or shutil.which
    return which(program) or which(program, path=GAMES)


class System:
    """One emulator and the file name extensions it opens.

    game=False marks an extension that also means something else (.md is Markdown,
    .crt a certificate), so search keeps such files plain and other programs keep their default.
    """

    def __init__(self, name, package, program, extensions, args=(), option=None, game=True):
        self.name, self.package, self.program = name, package, program
        self.extensions, self.args, self.option, self.game = extensions, tuple(args), option, game

    def command(self, path):
        if self.option:
            return [self.program, f"{self.option}={path}"]
        return [self.program, *self.args, str(path)]


def Mednafen(name, extensions, game=True):
    """One small emulator for the Nintendo handhelds and consoles, and the first PlayStation.
    Replaced RetroArch in 0.5 Alfa 8, which needed 450 MB of menu graphics and fonts."""
    return System(name, "mednafen", "mednafen", extensions, game=game)


SYSTEMS = (
    System("Amiga", "fs-uae", "fs-uae", ("adf", "adz", "dms", "ipf"), option="--floppy_drive_0"),
    System("Commodore 64", "vice", "x64sc", ("d64", "g64", "t64", "prg", "p00"), ("-autostart",)),
    System("Commodore 64", "vice", "x64sc", ("tap",), ("-autostart",), game=False),
    System("Commodore 64", "vice", "x64sc", ("crt",), ("-cartcrt",), game=False),
    Mednafen("NES", ("nes", "fds")),
    Mednafen("SNES", ("sfc", "smc")),
    Mednafen("Game Boy", ("gb", "gbc")),
    Mednafen("Game Boy Advance", ("gba",)),
    System("Mega Drive", "blastem", "blastem", ("gen", "smd")),
    System("Mega Drive", "blastem", "blastem", ("md",), game=False),
    System("Atari 2600", "stella", "stella", ("a26",)),
    # PlayStation: a disc image's .cue/.ccd/.toc file (beside its .bin). .cue also describes music
    # rips, so other programs keep it; klart-spela and the game library still start it.
    Mednafen("PlayStation", ("cue", "ccd", "toc"), game=False),
    System("DOS", "dosbox-x", "dosbox-x", ("exe", "com", "bat"), ("-fastlaunch",), game=False),
)
BY_EXTENSION = {ext: system for system in SYSTEMS for ext in system.extensions}
DOS = BY_EXTENSION["exe"]


# The emulator's own name, for "Commodore 64 behöver VICE".
EMULATORS = {"vice": "VICE", "fs-uae": "FS-UAE", "mednafen": "Mednafen", "blastem": "BlastEm",
             "stella": "Stella", "dosbox-x": "DOSBox-X"}


class Missing(Exception):
    """A message for the user. Nothing was started.

    title is a short heading, text the explanation. code is a command or folder for its own row,
    package an emulator the store can install (catalog key), folder a place to open."""

    def __init__(self, text, title="", code="", package="", folder=None):
        super().__init__(" ".join(part for part in (title and title + ".", text, code) if part))
        self.title, self.text, self.code, self.package, self.folder = title, text, code, package, folder


def system_for(path):
    path = Path(path)
    if path.is_dir():
        return DOS
    return BY_EXTENSION.get(path.suffix[1:].lower())


def game(path):
    """The system to name in search, or None for files that are not clearly games."""
    stem, _, ext = path.rpartition("/")[2].rpartition(".")
    system = BY_EXTENSION.get(ext.lower()) if stem else None
    return system if system and system.game else None


def vice_roms(home, shared=Path("/usr/share/vice")):
    return [home / ".local/share/vice/C64", shared / "C64"]


def has_c64_roms(home, shared=Path("/usr/share/vice")):
    for folder in vice_roms(home, shared):
        try:
            names = {p.name.lower() for p in folder.iterdir() if p.is_file()}
        except OSError:
            continue
        if all(any(n.startswith(part) for n in names) for part in ("kernal", "basic", "chargen")):
            return True
    return False


PSX_BIOS = ("scph5500.bin", "scph5501.bin", "scph5502.bin")  # Japan, North America, Europe


def has_psx_bios(home):
    """Mednafen looks for the console's own BIOS in ~/.mednafen/firmware."""
    try:
        names = {p.name.lower() for p in (home / ".mednafen/firmware").iterdir() if p.is_file()}
    except OSError:
        return False
    return bool(names & set(PSX_BIOS))


def command(path, home=Path.home(), which=None, shared=Path("/usr/share/vice")):
    path = Path(path)
    system = system_for(path)
    if system is None:
        raise Missing(T("KLART vet inte vilket program som öppnar {name}.", name=path.name),
                      T("Inget spel KLART känner igen"))
    if not path.exists():
        raise Missing(T("{name} har flyttats eller tagits bort.", name=path.name), T("Filen finns inte längre"))
    if find(system.program, which) is None:
        emulator = EMULATORS.get(system.package, system.package)
        raise Missing(T("{emulator} är programmet som spelar {system}-spel. Installera det här, eller med "
                        "kommandot nedan i en terminal.", emulator=emulator, system=system.name),
                      T("{system} behöver {emulator}", system=system.name, emulator=emulator),
                      f"sudo apt install {system.package}", system.package)
    if system.package == "vice" and not has_c64_roms(home, shared):
        raise Missing(T("Lägg filerna kernal, basic och chargen i mappen nedan. De tillhör Commodores "
                        "rättighetsinnehavare, så KLART får inte följa med dem."),
                      T("Commodore 64 behöver ROM-filer"), "~/.local/share/vice/C64",
                      folder=home / ".local/share/vice/C64")
    if system.name == "PlayStation" and not has_psx_bios(home):
        raise Missing(T("Lägg scph5500.bin (Japan), scph5501.bin (Nordamerika) eller scph5502.bin (Europa), "
                        "samma region som skivan, i mappen nedan. Den tillhör Sony, så KLART får inte "
                        "följa med den."),
                      T("PlayStation behöver konsolens BIOS"), "~/.mednafen/firmware",
                      folder=home / ".mednafen/firmware")
    return system.command(path.resolve())


def message_lines(text, width=52):
    """A message for fuzzel, which shows one row per line and cuts what does not fit: wrapped
    into rows of at most width characters, with the size options that show all of them."""
    lines = textwrap.wrap(" ".join(text.split()), width, break_on_hyphens=False) or [""]
    return lines, ["--lines", str(len(lines)), "--width", str(width + 4)]


def main(argv, run=os.execvp, tell=print, show=print):
    """tell explains a problem to the user: a text, or the Missing itself (its str() is the whole
    message), so klart-spela can show its parts. show prints the --dry-run command."""
    dry = argv[:1] == ["--dry-run"]
    args = argv[1:] if dry else argv
    if len(args) != 1:
        tell("Använd: klart-spela FIL")
        return 2
    try:
        cmd = command(args[0])
    except Missing as err:
        tell(err)
        return 1
    if dry:
        show(" ".join(cmd))
        return 0
    run(find(cmd[0]) or cmd[0], cmd)
    return 0


# ---------------------------------------------------------------- emu, the game library window
# Folder names follow emu's system ids, so the window sorts games without any setup.
LIBRARY = ("amiga", "c64", "nes", "snes", "gb", "gba", "megadrive", "atari2600", "psx", "dos")
EMU_CONFIG = """# Skapad av KLART OS. Ändra fritt; KLART skriver aldrig över filen.
# Fler inställningar: /usr/share/klart/vendor/emu/config.example.toml
library = ["~/Spel"]
download_dir = "~/Spel"
"""


def emu_config(home, env):
    base = env.get("XDG_CONFIG_HOME", "")
    return (Path(base) if base.startswith("/") else home / ".config") / "emu/config.toml"


def first_run(home, env=os.environ):
    """Point emu at ~/Spel once. An existing config is the user's and stays untouched."""
    config = emu_config(home, env)
    if config.exists():
        return False
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(EMU_CONFIG, encoding="utf-8")
    for name in LIBRARY:
        (home / "Spel" / name).mkdir(parents=True, exist_ok=True)
    return True


def emu_environment(prefs, env=os.environ):
    """libadwaita ignores GTK themes. Follow KLART's light or dark choice unless the user set one."""
    if "ADW_DEBUG_COLOR_SCHEME" in env:
        return {}
    return {"ADW_DEBUG_COLOR_SCHEME": "prefer-dark" if prefs.get("dark") else "prefer-light"}
