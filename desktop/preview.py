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


# Snabbvisning's size follows the file: a short text or a small picture does not open a window
# the size of the screen with one line in its corner.
SMALL = (480, 240)  # The line with the keys fits; never smaller.
CHROME = (48, 120)  # The border, the heading and the line with the keys around the content.
CHAR, LINE = 8, 18  # A monospace character and line at KLART's text size, near enough.
WRAP = 100  # Longer lines wrap in the window.


def text_extent(content):
    """(columns, lines) a short text needs, lines longer than WRAP wrapped."""
    lines = content.splitlines() or [""]
    columns = min(WRAP, max(len(line) for line in lines))
    return columns, sum(max(1, -(-len(line) // WRAP)) for line in lines)


def window_size(what, full, natural=None):
    """Snabbvisning's size for one file. full (w, h) for films, PDFs and anything without a known
    size; a text by its (columns, lines), a picture by its (width, height), each with what it needs
    and no more than full; a file without a preview, or a folder, the smallest."""
    if what in ("film", "pdf"):
        return full
    if what in ("text", "bild"):
        if not natural or min(natural) <= 0:
            return full
        width, height = natural
        if what == "text":
            width, height = width * CHAR + 16, height * LINE + 8  # The text's own margins.
        return (max(SMALL[0], min(full[0], width + CHROME[0])), max(SMALL[1], min(full[1], height + CHROME[1])))
    return min(full[0], SMALL[0]), min(full[1], SMALL[1])


def fit(width, height, box_w, box_h):
    """A picture's size inside the box, never larger than it is."""
    if width <= 0 or height <= 0:
        return box_w, box_h
    scale = min(box_w / width, box_h / height, 1)
    return max(1, round(width * scale)), max(1, round(height * scale))
