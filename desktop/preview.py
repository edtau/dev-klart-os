"""Snabbvisning in Utforskaren: what a file is and how its preview is made. Space shows a picture,
the first page of a PDF, the start of a text or a film without sound; the arrows step through the
folder. GTK-free, so it is tested without a screen; quicklook.py draws it."""
from pathlib import Path

from ai import TEXT_FILES

PICTURES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".svg", ".ico"}
FILMS = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".ogv", ".mpg", ".mpeg"}
TEXT_LIMIT = 64 * 1024  # The start of a long log is enough to recognise it.


def kind(path):
    """bild, pdf, text, film, mapp, or None for a file without a preview."""
    path = Path(path)
    if path.is_dir():
        return "mapp"
    suffix = path.suffix.lower()
    if suffix in PICTURES:
        return "bild"
    if suffix == ".pdf":
        return "pdf"
    if suffix in FILMS:
        return "film"
    if suffix in TEXT_FILES or suffix in {".log", ".conf", ".ini", ".sh", ".py"}:
        return "text"
    return None


def excerpt(path, limit=TEXT_LIMIT):
    """(text, cut): the start of a text file, decoded as UTF-8 whatever it holds."""
    with open(path, "rb") as source:
        data = source.read(limit + 1)
    return data[:limit].decode("utf-8", errors="replace"), len(data) > limit


def pdf_command(path, prefix, width=900):
    """pdftoppm renders the first page alone to prefix.png, no wider than width."""
    return ["pdftoppm", "-f", "1", "-l", "1", "-singlefile", "-png", "-scale-to-x", str(width),
            "-scale-to-y", "-1", "--", str(path), str(prefix)]


def step(names, current, delta):
    """The next or previous name in the folder's order, staying at the ends."""
    if not names:
        return None
    try:
        index = names.index(current)
    except ValueError:
        return names[0]
    return names[max(0, min(len(names) - 1, index + delta))]


def fit(width, height, box_w, box_h):
    """A picture's size inside the box, never larger than it is."""
    if width <= 0 or height <= 0:
        return box_w, box_h
    scale = min(box_w / width, box_h / height, 1)
    return max(1, round(width * scale)), max(1, round(height * scale))
