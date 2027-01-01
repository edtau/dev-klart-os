"""Stilla and Klart: the text straight on the landscape, and what it turns into. No GTK here (stillpage.py).

Only the sentence being written is lit. What came before is dimmed but can still be read: never below WCAG's
4.5 : 1, whatever the picture is, because the picture is veiled just as much as that takes and no more.

And on an empty desktop there is nothing to open. You begin to write, and it is a letter because it begins as
one, a list because it is one, and a page otherwise.
"""
import re

import palette
import sums

DIM, LIT = 4.6, 9.0  # Contrast against the worst spot behind the text.
END = re.compile(r"[.!?…]+[\"”’»)]*(?=\s|$)")
SHORT = re.compile(r"(?:^|\s)(?:t\.?ex|bl\.?a|dvs|osv|m\.?m|ca|kl|nr|st|jfr|resp|f\.?d|s\.?k|dr|mr|mrs|e\.g|i\.e|etc)\.$", re.I)


def sentence(text, at):
    """(start, end) of the sentence around a place in the text. A line is the most it can be."""
    first = text.rfind("\n", 0, at) + 1
    last = text.find("\n", at)
    last = len(text) if last < 0 else last
    line, place = text[first:last], at - first
    start, end = 0, len(line)
    for found in END.finditer(line):
        after = line[found.end():].lstrip()
        if SHORT.search(line[:found.end()]) or after[:1].islower():
            continue  # kl. 12, t.ex. that: the sentence goes on.
        if found.end() < place or found.end() == place and after:
            start = found.end()
        elif found.end() >= place:
            end = found.end()
            break
    start += len(line[start:]) - len(line[start:].lstrip())
    if start > place:  # In the space between two: the one that comes.
        start = min(start, len(line))
    return first + start, first + max(start, end)


# ------------------------------------------------------------------ to be read on any picture
def mix(one, other, share):
    """share of one over other."""
    return tuple(a * share + b * (1 - share) for a, b in zip(one, other))


INK = {True: (244, 246, 246), False: (22, 32, 38)}
VEIL = {True: (8, 16, 22), False: (247, 246, 241)}


def worst(pixels, dark):
    """The spot that is hardest to read on: the lightest for light text, the darkest for dark. Not a single
    grain, but the one that a hundredth of the picture is beyond."""
    ranked = sorted(pixels, key=palette.luminance, reverse=dark)
    return ranked[len(ranked) // 100]


def readable(rows, dark):
    """([how much veil behind each row], the ink, the dimmed ink) for a text over rows of pixels [(r, g, b)], from
    the top: mist over dark water and a clear sky, for dark text. The dimmed ink is the same all over."""
    spots, ink, veil = [worst(row, dark) for row in rows], INK[dark], VEIL[dark]
    needed = [next((step / 20 for step in range(20) if palette.contrast(ink, mix(veil, spot, step / 20)) >= LIT), .95) for spot in spots]
    # A row takes as much as its neighbours do, so that it holds between them as well.
    veils = [max(needed[max(0, n - 1):n + 2]) for n in range(len(needed))]
    behind = [mix(veil, spot, share) for spot, share in zip(spots, veils)]
    hardest = min(behind, key=lambda colour: palette.contrast(ink, colour))
    dim = next((mix(ink, hardest, part / 20) for part in range(8, 20) if all(
        palette.contrast(mix(ink, hardest, part / 20), colour) >= DIM for colour in behind)), ink)
    return veils, ink, tuple(map(round, dim))


# ------------------------------------------------------------------ what it turns into
LETTER, LIST, SUM, PAGE = "letter", "list", "sum", "page"
GREETING = re.compile(r"(?:kära|käre|käraste|hej|hejsan|hallå|tjena|god morgon|god kväll|bästa|bäste|till|dear|hi|hello|good morning|to)"
                      r"\s+(?P<name>[^\W\d_][\w .&-]{0,40}?)\s*[,!]\s*$", re.I)
ITEM = re.compile(r"\s*(?:[-*•]|\d+[.)])\s+\S")


def kind(text):
    """(what this is, whom or what it is about). It says so itself, by how it begins."""
    lines = [line.strip() for line in text.strip().split("\n") if line.strip()]
    if not lines:
        return PAGE, ""
    greeted = GREETING.match(lines[0]) if len(lines[0].split()) <= 6 else None
    if greeted:
        return LETTER, greeted["name"].strip()
    items = [line for line in lines if ITEM.match(line)]
    heading = "" if ITEM.match(lines[0]) or sums.figure(lines[0]) else lines[0]
    figures = [line for line in lines if sums.figure(line)]
    if len(figures) > 1 and len(figures) * 2 >= len(lines):
        return SUM, heading
    if len(items) > 1 and len(items) * 2 >= len(lines) or (
            lines[0].endswith(":") and len(lines) > 2 and all(len(line.split()) <= 5 for line in lines[1:])):
        return LIST, heading
    return PAGE, lines[0]


SECTIONS = {LETTER: "Brev", LIST: "Listor", SUM: "Uträkningar", PAGE: "Allmänt"}


def title(text, words=6):
    """What the page is called, from what it says."""
    import notes
    from lang import T
    what, about = kind(text)
    if what == LETTER:
        name = T("Brev till {name}", name=about)
    else:
        bare = re.sub(r"[#*`>\[\]_]|^\s*[-•]\s+|^\s*\d+[.)]\s+", "", about or text.strip().split("\n")[0]).strip(" :,.")
        name = " ".join(bare.split()[:words])
        if not name or what in (LIST, SUM) and not about:
            name = {LIST: T("Lista"), SUM: T("Uträkning")}.get(what, name or T("Ny sida"))
    return notes.clean(name[:80])


def place(base, text):
    """The section a page that was begun on the desktop belongs in: the first notebook's own."""
    import notes
    from lang import T
    books = notes.notebooks(base)
    book = books[0] if books else base / T("Min anteckningsbok")
    return book / T(SECTIONS[kind(text)[0]])
