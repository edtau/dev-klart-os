"""KLART Terminal's command line and titles, without GTK (terminal.py uses them; tests too).

  klart-terminal [--working-directory=MAPP] [--title=TITEL] [--hold] [KOMMANDO [ARGUMENT …]]

The options are foot's, so KLART can start either terminal with the same words.
"""
from pathlib import Path
import shlex
import shutil
from urllib.parse import unquote, urlparse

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


# ---------------------------------------------------------------------- search, paths, AI, done
# A path in the terminal's text: /usr/share, ~/Projekt, ./build, ../x or a relative dir/file.
PATH = r"(?:~|\.\.?)?/[^\s'\"<>|;()`]+|[\w.+-]+/[^\s'\"<>|;()`]*"
EXPLAIN = "förklara:"
EXPLAIN_LIMIT = 4000  # The end of a long error is where it says what went wrong.


def search_pattern(needle):
    """What was typed in Sök, as a PCRE2 pattern that finds exactly those characters."""
    import re
    return re.escape(needle)


def path_target(text, cwd, home=None):
    """A path Ctrl + click found, as a Path that exists, or None. Relative paths are the folder's."""
    text = text.strip().rstrip(".,:;!?")
    if not text:
        return None
    home = Path(home or Path.home())
    path = home / text[2:] if text.startswith("~/") else home if text == "~" else Path(text)
    if not path.is_absolute():
        path = Path(cwd) / path
    try:
        return path if path.exists() else None
    except OSError:
        return None


def folder_of(path):
    """Utforskaren opens a folder; for a file, the folder it is in."""
    return path if path.is_dir() else path.parent


def explain_argument(selected):
    """klart ai's argument for Förklara med AI: the selected text, its last part when long."""
    text = (selected or "").strip()
    return EXPLAIN + text[-EXPLAIN_LIMIT:] if text else None


def explain_question(text, folder=None):
    """The question the AI gets: what the text means and what to do, in the folder it came from."""
    where = T(" Det kom i terminalen i {folder}.", folder=folder) if folder else ""
    return (T("Förklara kort vad det här betyder och vad jag kan göra.") + where +
            "\n\n```\n" + text.strip() + "\n```")


class Finished:
    """A tab's foreground program: True once when one that ran a long while ends. The tab then
    gets a small dot if you are in another tab. No notification."""

    def __init__(self, long=10.0):
        self.long, self.since = long, None

    def update(self, busy, now):
        if busy and self.since is None:
            self.since = now
        elif not busy and self.since is not None:
            took, self.since = now - self.since, None
            return took >= self.long
        return False


def dropped(uris):
    """Files dropped on the terminal, as words for the shell: quoted, and a space for what comes next. Never a
    line break, so nothing is run."""
    paths = [unquote(urlparse(uri).path) for uri in uris or () if uri.startswith("file://")]
    return "".join(shlex.quote(path) + " " for path in paths if not any(ord(c) < 32 for c in path))
