"""Streck: what is drawn by hand on a page, kept as an ordinary SVG picture beside it. No GTK here.

A stroke is the points the pen passed, fewer and softer: those that lie on the way between two others are
left out, and the curve goes past the middle between the rest. The file has nothing of KLART's own in it,
so any program shows it, and the same file opens again to be drawn on (sketchpad.py).
"""
import re

WIDTH, HEIGHT = 520, 220
PEN = 1.8
GREY = "#6f7a80"  # Readable on white paper and on dark; on the page it is drawn in the text's own colour.
NEAR = .8  # Points: closer than this to the line between its neighbours a point says nothing.
HEAD = ('<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">\n'
        f'<g fill="none" stroke="{GREY}" stroke-width="{PEN}" stroke-linecap="round" stroke-linejoin="round">\n')
PATH = re.compile(r'<path d="([^"]*)"')
NUMBERS = re.compile(r"-?\d+(?:\.\d+)?")


def fewer(points, near=NEAR):
    """The points that matter (Ramer, Douglas and Peucker), without recursion: a stroke can be long."""
    if len(points) < 3:
        return list(points)
    keep, todo = {0, len(points) - 1}, [(0, len(points) - 1)]
    while todo:
        first, last = todo.pop()
        (ax, ay), (bx, by) = points[first], points[last]
        dx, dy = bx - ax, by - ay
        length = (dx * dx + dy * dy) ** .5
        far, at = near, None
        for n in range(first + 1, last):
            x, y = points[n]
            away = abs(dy * (x - ax) - dx * (y - ay)) / length if length else ((x - ax) ** 2 + (y - ay) ** 2) ** .5
            if away > far:
                far, at = away, n
        if at is not None:
            keep.add(at)
            todo += [(first, at), (at, last)]
    return [points[n] for n in sorted(keep)]


def number(value):
    return f"{value:.1f}".rstrip("0").rstrip(".")


def path(points):
    """M a Q b (middle of b and c) … z: the points themselves are in it, to be read again."""
    words = [f"M{number(points[0][0])} {number(points[0][1])}"]
    if len(points) == 1:
        words.append(f"L{number(points[0][0] + .1)} {number(points[0][1])}")  # A dot.
    for n in range(1, len(points) - 1):
        (x, y), (ahead_x, ahead_y) = points[n], points[n + 1]
        words.append(f"Q{number(x)} {number(y)} {number((x + ahead_x) / 2)} {number((y + ahead_y) / 2)}")
    if len(points) > 1:
        words.append(f"L{number(points[-1][0])} {number(points[-1][1])}")
    return " ".join(words)


def points(text):
    """The stroke's own points again, from path()."""
    out = []
    for command, rest in re.findall(r"([MQL])([^MQL]*)", text):
        found = [float(one) for one in NUMBERS.findall(rest)]
        if len(found) >= 2:
            out.append((found[0], found[1]))
    return out[:1] if len(out) == 2 and abs(out[0][0] - out[1][0]) < .2 and out[0][1] == out[1][1] else out


def write(strokes, width=WIDTH, height=HEIGHT):
    return (HEAD.format(width=width, height=height)
            + "".join(f'<path d="{path(fewer(stroke))}"/>\n' for stroke in strokes if stroke) + "</g>\n</svg>\n")


def read(text):
    return [points(one) for one in PATH.findall(text)]


def ours(text):
    """Whether the picture was drawn here, and can be drawn on again."""
    return text.startswith(HEAD[:40]) and f'stroke="{GREY}"' in text


def coloured(text, colour):
    """The drawing in the colour of the text around it."""
    return text.replace(f'stroke="{GREY}"', f'stroke="{colour}"')
