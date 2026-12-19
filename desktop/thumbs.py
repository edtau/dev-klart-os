"""Pictures of windows for the shelf. No GTK, so the rules can be tested anywhere.

A picture is taken of the window in front: shortly after it comes to the front, and again
right before KLART itself switches away from it. Nothing records the screen continuously.
Pictures live in memory only, are dropped when their window closes, and all of them are
dropped when the session locks. Programs on the private list never get a picture.
"""
from focus import app_id

WIDTH = 176  # Shelf picture width in pixels.


def region(geometry, shelf, right):
    """The part of a monitor that a window in front can cover. geometry is x, y, width, height.

    The shelf reserves its own column, so a maximized window fills the rest.
    """
    x, y, width, height = geometry
    shelf = max(0, min(shelf, width - 1))
    if not right:
        x += shelf
    return x, y, width - shelf, height


def grim_args(area, width=WIDTH):
    """Arguments for grim. The scale makes grim do the shrinking, so the copy stays small."""
    x, y, w, h = area
    if w <= 0 or h <= 0:
        raise ValueError("empty area")
    scale = min(1.0, width / w)
    return ["grim", "-g", f"{x},{y} {w}x{h}", "-s", f"{scale:.4f}", "-t", "ppm", "-"]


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
