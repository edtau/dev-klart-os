"""What the desktop's process had open, and how often it stopped by an error. No GTK here.

klart-vakt starts the desktop again when it stops by an error (live/config/includes.chroot/
usr/local/bin/klart-vakt) and notes each time in ~/.local/state/klart/omstarter, one line with the
time and the exit code. The desktop notes here which of its own program windows are open
(Anteckningar and AI), so that after such a stop they open again, on the page they had. A normal
logout leaves the list as it was, but only a restart after an error reads it.

Isolation that learns: when the desktop stopped by an error with one of them open in it, the
error may have been theirs. From then on they open as programs of their own, which no error in
the desktop can reach, until KLART is updated (the build in ui.py changes). Inställningar →
Fönster can make that the rule (the preference "separate").
"""
from pathlib import Path  # Nothing more at the top: the launcher reads separate() on every start.

KINDS = ("notes", "ai")
HERE = Path(__file__).resolve().parent
ISOLATED = "egna-fonster"  # In ~/.local/state/klart: the build that learned to keep them apart.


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
        from model import write_atomic
        write_atomic(path, "".join(kind + "\n" for kind in KINDS if kind in kinds))
    except OSError:
        pass  # Only a help after an error: the desktop goes on without it.


def opened(state, kind):
    _write(state, {*open_kinds(state), kind})


def closed(state, kind):
    _write(state, set(open_kinds(state)) - {kind})


def build(here=HERE):
    """This KLART's build, cheaply: when its ui.py was written. Another after an update."""
    try:
        return str((Path(here) / "ui.py").stat().st_mtime_ns)
    except OSError:
        return ""


def isolate(state, here=HERE):
    """After an error with Anteckningar or AI open in the desktop: apart until the next update."""
    mark = build(here)
    if mark:
        try:
            folder(state).mkdir(parents=True, exist_ok=True)
            from model import write_atomic
            write_atomic(folder(state) / ISOLATED, mark + "\n")
        except OSError:
            pass


def isolated(state, here=HERE):
    """Kept apart since an error, and KLART not updated since."""
    mark = build(here)
    try:
        return bool(mark) and (folder(state) / ISOLATED).read_text().strip() == mark
    except OSError:
        return False


def separate(state, preferences, here=HERE):
    """Anteckningar and AI as programs of their own: learned after an error, or always (Inställningar).
    Read without model.py: the launcher asks this each time and must stay quick."""
    if isolated(state, here):
        return True
    try:
        text = Path(preferences).read_text(encoding="utf-8")
        if '"separate"' not in text:
            return False  # The usual case, without loading json.
        import json
        return json.loads(text).get("separate") is True
    except (OSError, ValueError, AttributeError):
        return False


def restarts(state, now=None, hours=24):
    """[(when, exit code)] for each restart klart-vakt noted in the last hours, oldest first."""
    from datetime import datetime, timedelta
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
