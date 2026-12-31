"""Logga ut, Starta om and Stäng av (Ström): every window is asked to close, as with its own ×, and the
session ends, or the computer, once they have. A window that stays has something to say, most often whether to save: then nothing ends,
and that window comes to the front. No GTK, so the rules can be tested anywhere.

Neither Wayfire nor Labwc asks the windows anything when it ends (SIGTERM): their programs lose the
screen at once, with whatever was not saved. So the windows are closed first.
"""
import os
from pathlib import Path
import signal
import socket
import struct

COMPOSITORS = ("wayfire", "labwc")
STEP = 200  # Milliseconds between looks at which windows are left.
PATIENCE = 5000  # A window still open after this is asking something.
ENDED = "klart-utloggad"  # klart-session: this end was asked for, however short the session was.


class Leave:
    """windows() lists what is open, close(window) asks one to close, end() ends the session,
    stay(window) shows the one that is left, schedule(ms, call) runs call later."""

    def __init__(self, windows, close, end, stay, schedule):
        self.windows, self.close, self.end, self.stay, self.schedule = windows, close, end, stay, schedule
        self.waited = 0

    def start(self):
        for window in self.windows():
            self.close(window)
        self.look()

    def look(self):
        left = self.windows()
        if not left:
            self.end()
        elif self.waited >= PATIENCE:
            self.stay(left[0])
        else:
            self.waited += STEP
            self.schedule(STEP, self.look)
        return False  # Once per timer.


def compositor(env=os.environ):
    """The process that answers on the session's Wayland socket, as the kernel knows it."""
    with socket.socket(socket.AF_UNIX) as line:
        line.connect(str(Path(env["XDG_RUNTIME_DIR"]) / env["WAYLAND_DISPLAY"]))
        return struct.unpack("3i", line.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[0]


def name_of(pid):
    return Path(f"/proc/{pid}/comm").read_text().strip()


def end(env=os.environ, kill=os.kill, name=name_of):
    """End the session: the login comes back. Only ever KLART's own compositor. 0 when it is done."""
    try:
        pid = compositor(env)
        if name(pid) not in COMPOSITORS:
            return 1
        (Path(env["XDG_RUNTIME_DIR"]) / ENDED).touch()
        kill(pid, signal.SIGTERM)
    except (KeyError, OSError):
        return 1
    return 0
