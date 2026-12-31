"""Pictures of windows for Alt + Tab. No GTK, so the rules can be tested anywhere.

A picture is taken of the window in use: shortly after it comes to the front, and again
right before KLART itself switches away from it. Nothing records the screen continuously.
Pictures live in memory only, are dropped when their window closes, and all of them are
dropped when the session locks. Programs on the private list never get a picture.
"""
from windows import app_id

WIDTH = 224  # Picture width in the switcher, in pixels.


def region(geometry):
    """The screen the window is on, as x, y, width, height. Labwc 0.8 cannot copy one window."""
    x, y, width, height = geometry
    return x, y, max(0, width), max(0, height)


def grim_args(area, width=WIDTH):
    """Arguments for grim. The scale makes grim do the shrinking, so the copy stays small."""
    x, y, w, h = area
    if w <= 0 or h <= 0:
        raise ValueError("empty area")
    scale = min(1.0, width / w)
    return ["grim", "-g", f"{x},{y} {w}x{h}", "-s", f"{scale:.4f}", "-t", "ppm", "-"]


def private_programs(apps, standard, installed):
    """[(name, its ids)]: the programs that never get a picture, by the names people know. One program
    can have several ids, as KeePassXC has. The ones KLART itself puts on the list are said only when
    they are on the computer. installed(id) is the program's name there, or None."""
    groups = {}
    for app in apps:
        groups.setdefault(app.rsplit(".", 1)[-1].casefold(), []).append(app)
    found = []
    for ids in groups.values():
        name = next(filter(None, map(installed, ids)), None)
        if name or any(app not in standard for app in ids):
            found.append((name or ids[0].rsplit(".", 1)[-1], ids))
    return found


class Pictures:
    """grab(window) returns a picture or raises OSError. allowed(app) applies the settings."""

    def __init__(self, grab, allowed):
        self.grab, self.allowed = grab, allowed
        self.store = {}

    def take(self, window):
        if not self.allowed(app_id(window)):
            self.store.pop(window, None)
            return None
        try:
            picture = self.grab(window)
        except (OSError, ValueError):
            return self.store.get(window)
        if picture is not None:
            self.store[window] = picture
        return picture

    def get(self, window):
        if not self.allowed(app_id(window)):
            self.store.pop(window, None)
            return None
        return self.store.get(window)

    def drop(self, window):
        self.store.pop(window, None)

    def keep(self, windows):
        for window in [w for w in self.store if w not in windows]:
            del self.store[window]

    def forget(self):
        self.store.clear()


def allowed(prefs):
    def check(app):
        return prefs["thumbs"] and app not in prefs["private_apps"]
    return check
