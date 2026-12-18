"""Choose an emulator for a retro game file. No GTK, so the rules can be tested anywhere.

KLART OS ships free emulators only. Firmware that belongs to someone else, such as
Commodore ROMs or an Amiga Kickstart, is never bundled. The user adds it, and this
module says where when it is missing.
"""
import os
from pathlib import Path
import shutil

CORES = Path("/usr/lib/x86_64-linux-gnu/libretro")
GAMES = "/usr/games"  # Debian installs some emulators here, and not every PATH has it


def find(program, which=None):
    which = which or shutil.which
    return which(program) or which(program, path=GAMES)


class System:
    """One emulator and the file name extensions it opens.

    game=False marks an extension that also means something else (.md is Markdown,
    .crt a certificate), so search keeps such files plain and Thunar keeps its default.
    """

    def __init__(self, name, package, program, extensions, args=(), option=None, core=None, game=True):
        self.name, self.package, self.program = name, package, program
        self.extensions, self.args, self.option, self.core, self.game = extensions, tuple(args), option, core, game

    def library(self):
        return CORES / f"{self.core}_libretro.so" if self.core else None

    def command(self, path):
        if self.core:
            return [self.program, "-L", str(self.library()), str(path)]
        if self.option:
            return [self.program, f"{self.option}={path}"]
        return [self.program, *self.args, str(path)]


def Core(name, package, core, extensions):
    return System(name, package, "retroarch", extensions, core=core)


SYSTEMS = (
    System("Amiga", "fs-uae", "fs-uae", ("adf", "adz", "dms", "ipf"), option="--floppy_drive_0"),
    System("Commodore 64", "vice", "x64sc", ("d64", "g64", "t64", "prg", "p00"), ("-autostart",)),
    System("Commodore 64", "vice", "x64sc", ("tap",), ("-autostart",), game=False),
    System("Commodore 64", "vice", "x64sc", ("crt",), ("-cartcrt",), game=False),
    Core("NES", "libretro-nestopia", "nestopia", ("nes", "fds")),
    Core("SNES", "libretro-bsnes-mercury-balanced", "bsnes_mercury_balanced", ("sfc", "smc")),
    Core("Game Boy", "libretro-gambatte", "gambatte", ("gb", "gbc")),
    Core("Game Boy Advance", "libretro-mgba", "mgba", ("gba",)),
    System("Mega Drive", "blastem", "blastem", ("gen", "smd")),
    System("Mega Drive", "blastem", "blastem", ("md",), game=False),
    System("Atari 2600", "stella", "stella", ("a26",)),
    System("DOS", "dosbox-x", "dosbox-x", ("exe", "com", "bat"), ("-fastlaunch",), game=False),
)
BY_EXTENSION = {ext: system for system in SYSTEMS for ext in system.extensions}
DOS = BY_EXTENSION["exe"]


class Missing(Exception):
    """A message for the user. Nothing was started."""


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


def command(path, home=Path.home(), which=None, shared=Path("/usr/share/vice")):
    path = Path(path)
    system = system_for(path)
    if system is None:
        raise Missing(f"KLART känner inte igen {path.name} som ett spel.")
    if not path.exists():
        raise Missing(f"{path.name} finns inte längre.")
    if find(system.program, which) is None:
        raise Missing(f"{system.name} kräver paketet {system.package}. Installera med: sudo apt install {system.package}")
    if system.core and not system.library().is_file():
        raise Missing(f"{system.name} kräver paketet {system.package}. Installera med: sudo apt install {system.package}")
    if system.package == "vice" and not has_c64_roms(home, shared):
        raise Missing("Commodore 64 behöver ROM-filerna kernal, basic och chargen. "
                      "Lägg dem i ~/.local/share/vice/C64. KLART får inte följa med dem.")
    return system.command(path.resolve())


def main(argv, run=os.execvp, tell=print, show=print):
    """tell explains a problem to the user. show prints the --dry-run command."""
    dry = argv[:1] == ["--dry-run"]
    args = argv[1:] if dry else argv
    if len(args) != 1:
        tell("Använd: klart-spela FIL")
        return 2
    try:
        cmd = command(args[0])
    except Missing as err:
        tell(str(err))
        return 1
    if dry:
        show(" ".join(cmd))
        return 0
    run(find(cmd[0]) or cmd[0], cmd)
    return 0


# ---------------------------------------------------------------- emu, the game library window
# Folder names follow emu's system ids, so the window sorts games without any setup.
LIBRARY = ("amiga", "c64", "nes", "snes", "gb", "gba", "megadrive", "atari2600", "dos")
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
