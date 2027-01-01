"""Skärmklipp: which part of the screen was chosen, and what its picture is called. No GTK here.

clipper.py draws it. Measures on the screen are logical pixels, as the pointer's; the picture from
grim has the screen's real ones, so a clip on a laptop at 150 % is as sharp as the screen.
"""
from pathlib import Path

from lang import T

LEAST = 4  # A press that moved less than this was a click, not a clip.


def chosen(start, end, size):
    """The rectangle between two points, whichever way it was drawn and never outside the screen:
    (x, y, width, height), or None for a mere click."""
    (left, right), (top, bottom) = (sorted(max(0, min(round(p[n]), size[n])) for p in (start, end)) for n in (0, 1))
    if right - left < LEAST or bottom - top < LEAST:
        return None
    return left, top, right - left, bottom - top


def pixels(area, size, picture):
    """A rectangle on a screen of this size, in the pixels of its picture. Every pixel that is at
    least half inside comes with, and there is always one."""
    x, y, width, height = area
    across, down = picture[0] / size[0], picture[1] / size[1]
    left, top = min(round(x * across), picture[0] - 1), min(round(y * down), picture[1] - 1)
    right, bottom = round((x + width) * across), round((y + height) * down)
    return left, top, max(1, min(right, picture[0]) - left), max(1, min(bottom, picture[1]) - top)


def ppm(data):
    """(width, height, where the pixels begin) in a picture from grim -t ppm: three bytes a pixel,
    nothing to unpack."""
    parts = data[:64].split(None, 4)
    if len(parts) < 4 or parts[0] != b"P6" or parts[3] != b"255":
        raise ValueError("not a picture from grim")
    width, height = int(parts[1]), int(parts[2])
    start = data.index(b"255", data.index(parts[2], data.index(parts[1]) + len(parts[1])) + len(parts[2])) + 4
    if width < 1 or height < 1 or len(data) - start < width * height * 3:
        raise ValueError("half a picture from grim")
    return width, height, start


def grim_args(area):
    """The screen as it is, without the pointer, in the quickest form."""
    return ["grim", "-g", "{},{} {}x{}".format(*area), "-t", "ppm", "-"]


def folder(pictures):
    """Skärmklipp in Bilder: clips on their own, not among the photos."""
    return Path(pictures) / T("Skärmklipp")


def file_for(place, now):
    """A name by the time, and never one that is taken."""
    name = f"{T('Skärmklipp')} {now:%Y-%m-%d %H.%M.%S}"
    path, number = Path(place) / f"{name}.png", 2
    while path.exists():
        path, number = Path(place) / f"{name} ({number}).png", number + 1
    return path
