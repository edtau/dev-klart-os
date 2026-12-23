"""KLART Terminal's command line and titles, without GTK (terminal.py uses them; tests too).

  klart-terminal [--working-directory=MAPP] [--title=TITEL] [--hold] [KOMMANDO [ARGUMENT …]]

The options are foot's, so KLART can start either terminal with the same words.
"""
from pathlib import Path
import shutil

from lang import T


def parse(argv):
    """foot's options: the first word that is not an option starts the command."""
    options = {"cwd": None, "title": None, "hold": False, "command": []}
    rest = list(argv)
    while rest:
        word = rest[0]
        if word == "--":
            rest.pop(0)
            break
        if word.startswith("--working-directory="):
            options["cwd"] = word.split("=", 1)[1]
        elif word in ("--working-directory", "-D") and len(rest) > 1:
            rest.pop(0)
            options["cwd"] = rest[0]
        elif word.startswith("--title="):
            options["title"] = word.split("=", 1)[1]
        elif word in ("--title", "-T") and len(rest) > 1:
            rest.pop(0)
            options["title"] = rest[0]
        elif word in ("--hold", "-H"):
            options["hold"] = True
        elif word == "-e":
            rest.pop(0)
            break
        elif not word.startswith("-"):
            break
        rest.pop(0)  # foot's other options (fonts, sizes) are KLART's to decide here.
    options["command"] = rest
    return options


def folder_title(path, home=None):
    """How KLART names a folder in a title: Hem for the home folder, else the folder's name."""
    if not path:
        return T("Terminal")
    path, home = Path(path), Path(home or Path.home())
    if path == home:
        return T("Hem")
    return path.name or str(path)


def terminal(which=shutil.which):
    """The terminal KLART starts: its own, or foot if KLART Terminal is missing."""
    return "klart-terminal" if which("klart-terminal") else "foot"
