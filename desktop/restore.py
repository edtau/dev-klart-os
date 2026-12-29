"""What the desktop's process had open, and how often it stopped by an error. No GTK here.

klart-vakt starts the desktop again when it stops by an error (live/config/includes.chroot/
usr/local/bin/klart-vakt) and notes each time in ~/.local/state/klart/omstarter, one line with the
time and the exit code. The desktop notes here which of its own program windows are open
(Anteckningar and AI), so that after such a stop they open again, on the page they had. A normal
logout leaves the list as it was, but only a restart after an error reads it.
"""
from datetime import datetime, timedelta
from pathlib import Path

KINDS = ("notes", "ai")


def folder(state):
    return Path(state) / "klart"


def _list(state):
    return folder(state) / "fonster-i-skrivbordet"


def open_kinds(state):
    """The program windows open in the desktop when it last wrote, in KINDS order."""
    try:
        found = set(_list(state).read_text(encoding="utf-8").split())
    except OSError:
        return []
    return [kind for kind in KINDS if kind in found]


def _write(state, kinds):
    path = _list(state)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".ny")
        temp.write_text("".join(kind + "\n" for kind in KINDS if kind in kinds), encoding="utf-8")
        temp.replace(path)
    except OSError:
        pass  # Only a help after an error: the desktop goes on without it.


def opened(state, kind):
    _write(state, {*open_kinds(state), kind})


def closed(state, kind):
    _write(state, set(open_kinds(state)) - {kind})


def restarts(state, now=None, hours=24):
    """[(when, exit code)] for each restart klart-vakt noted in the last hours, oldest first."""
    now = now or datetime.now()
    out = []
    try:
        lines = (folder(state) / "omstarter").read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines[-200:]:
        parts = line.split()
        try:
            when = datetime.strptime(" ".join(parts[:2]), "%Y-%m-%d %H:%M:%S")
            code = int(parts[2])
        except (ValueError, IndexError):
            continue
        if now - when <= timedelta(hours=hours):
            out.append((when, code))
    return out


def why(code):
    """An exit code as words: 139 is a crash (SIGSEGV), 134 an abort, 1 an error in the program."""
    signals = {134: "SIGABRT", 136: "SIGFPE", 137: "SIGKILL", 139: "SIGSEGV"}
    return signals.get(code, str(code))
