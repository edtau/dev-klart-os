"""KLART Anteckningar: notebooks, sections and pages as ordinary files. No GTK here.

    ~/Anteckningar/<anteckningsbok>/<avsnitt>/<sida>.md

A notebook and a section are folders, a page is a Markdown file, and pasted pictures go in
the section's hidden .bilder folder. Any editor, backup or sync tool can read them, and
Super + Space finds pages by name like any other file.
"""
from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
import re
from urllib.parse import quote, unquote
import lang
from lang import T
import sums
from model import natural, write_atomic

EXTENSIONS = (".md", ".txt")
PICTURES = ".bilder"
WELCOME = """Anteckningar sparas som vanliga textfiler i mappen Anteckningar. Allt sparas medan du skriver.

## Ordning

- En **anteckningsbok** väljs uppe till vänster.
- **Avsnitt** är flikarna i raden överst.
- **Sidor** listas till vänster. Ctrl + N gör en ny sida.

## Skriva

- [ ] Klicka i en ruta för att bocka av
- [x] Listor fortsätter när du trycker Enter
- Ctrl + B **fet**, Ctrl + I *kursiv*, Ctrl + 1, 2 och 3 rubriker
- Ctrl + L gör raden till en bockruta
- Klistra in en bild med Ctrl + V

## Hitta

Ctrl + F söker i alla anteckningar. Super + Mellanslag hittar sidor på namn.
"""
WELCOME_EN = """Notes are kept as plain text files in the Anteckningar folder in your home folder. Everything is saved as you type.

## Order

- A **notebook** is chosen at the top left.
- **Sections** are the tabs in the top row.
- **Pages** are listed on the left. Ctrl + N makes a new page.

## Writing

- [ ] Click a box to tick it off
- [x] Lists continue when you press Enter
- Ctrl + B **bold**, Ctrl + I *italic*, Ctrl + 1, 2 and 3 headings
- Ctrl + L turns the line into a checkbox
- Paste a picture with Ctrl + V

## Finding

Ctrl + F searches all notes. Super + Space finds pages by name.
"""


def root(home=None):
    return (home or Path.home()) / "Anteckningar"


def clean(name):
    """A title the user typed, as a file or folder name. Raises ValueError if nothing is left."""
    name = " ".join(str(name).replace("/", "-").replace("\0", "").split())
    name = name.strip(".")
    if not name:
        raise ValueError("Ange ett namn.")
    if len(name.encode()) > 200:
        raise ValueError(T("Namnet är för långt."))
    return name


def folders(path):
    try:
        found = [p for p in path.iterdir() if p.is_dir() and not p.name.startswith(".") and not p.is_symlink()]
    except OSError:
        return []
    return sorted(found, key=lambda p: natural(p.name))


def notebooks(base):
    return folders(base)


def sections(notebook):
    return folders(notebook)


def pages(section):
    try:
        found = [p for p in section.iterdir() if p.suffix.lower() in EXTENSIONS and p.is_file()
                 and not p.name.startswith(".")]
    except OSError:
        return []
    return sorted(found, key=lambda p: natural(p.stem))


def title(page):
    return page.stem


def free(folder, name, suffix=""):
    """folder/name+suffix, or 'name 2', 'name 3' … if it is taken. Never replaces anything."""
    candidate = folder / (name + suffix)
    n = 2
    while candidate.exists() or candidate.is_symlink():
        candidate = folder / f"{name} {n}{suffix}"
        n += 1
    return candidate


def first_run(base):
    """One notebook, one section and a welcome page, unless the user has notebooks already."""
    if notebooks(base):
        return None
    # Named in the language KLART speaks now; once made, the names are the person's own.
    page = base / T("Min anteckningsbok") / T("Allmänt") / (T("Välkommen") + ".md")
    page.parent.mkdir(parents=True, exist_ok=True)
    save(page, lang.pick(WELCOME, WELCOME_EN))
    return page


def new_notebook(base, name):
    folder = free(base, clean(name))
    (folder / T("Allmänt")).mkdir(parents=True)
    return folder


def new_section(notebook, name):
    folder = free(notebook, clean(name))
    folder.mkdir()
    return folder


def new_page(section, name="Ny sida"):
    page = free(section, clean(name), ".md")
    save(page, "")
    return page


def rename(path, name):
    """Rename a page, section or notebook. Returns the new path; the old one if unchanged."""
    name = clean(name)
    suffix = path.suffix if path.is_file() else ""
    if name == path.stem if suffix else name == path.name:
        return path
    target = free(path.parent, name, suffix)
    os.rename(path, target)
    if suffix:
        import rings
        rings.moved(path, target)  # What the page has been goes with it.
    return target


def load(page):
    return page.read_text(encoding="utf-8", errors="replace")


def save(page, text):
    """Write the whole page or nothing: a crash never leaves half a note."""
    write_atomic(page, text)


def picture_path(page, ending=".png"):
    folder = page.parent / PICTURES
    folder.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return free(folder, f"{page.stem}-{stamp}", ending)


def picture_link(page, picture):
    return f"![]({quote(picture.relative_to(page.parent).as_posix())})"  # A name with a space would end the link.


IMAGE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")


def pictures(page, text):
    """(line number, absolute path) for each picture line whose file exists beside the page."""
    found = []
    for n, line in enumerate(text.split("\n")):
        match = IMAGE.fullmatch(line.strip())
        if match:
            target = (page.parent / unquote(match.group(1))).resolve()
            if target.is_relative_to(page.parent.resolve()) and target.is_file():
                found.append((n, target))
    return found


@dataclass
class Hit:
    page: Path
    line: str      # The matching line, trimmed for the list.
    in_title: bool


def search(base, query, limit=200):
    """Every page whose name or text contains all the words, title hits first."""
    words = [w.casefold() for w in query.split()]
    if not words:
        return []
    hits = []
    for notebook in notebooks(base):
        for section in sections(notebook):
            for page in pages(section):
                name = page.stem.casefold()
                try:
                    text = load(page)
                except OSError:
                    continue
                folded = text.casefold()
                if not all(w in name or w in folded for w in words):
                    continue
                line = ""
                for row in text.split("\n"):
                    if any(w in row.casefold() for w in words):
                        line = " ".join(row.replace("#", "").split())[:120]
                        break
                hits.append(Hit(page, line, all(w in name for w in words)))
                if len(hits) >= limit:
                    return sorted(hits, key=lambda h: (not h.in_title, natural(h.page.stem)))
    return sorted(hits, key=lambda h: (not h.in_title, natural(h.page.stem)))


def where(base, page):
    """'Anteckningsbok · Avsnitt' for a page, for search results and Super + Space."""
    try:
        parts = page.relative_to(base).parts
    except ValueError:
        return str(page.parent)
    return "  ·  ".join(parts[:-1])


# ---------------------------------------------------------------------------- formatting
HEADING = re.compile(r"(#{1,3}) ")
CHECK = re.compile(r"(\s*[-*] \[( |x|X)\] )")
BULLET = re.compile(r"(\s*(?:[-*]|\d+\.) )")
QUOTE = re.compile(r"(> )")
INLINE = (
    ("bold", re.compile(r"(\*\*)(?=\S)(.+?)(?<=\S)(\*\*)")),
    ("italic", re.compile(r"(?<![*\w])(\*)(?=[^\s*])(.+?)(?<=[^\s*])(\*)(?![*\w])")),
    ("code", re.compile(r"(`)([^`]+)(`)")),
    ("link", re.compile(r"(\[)([^\]]+)(\]\([^)]+\))")),
)


def fences(lines):
    """For each line, whether it starts inside a code block (``` to ```)."""
    out, inside = [], False
    for line in lines:
        out.append(inside)
        if line.startswith("```"):
            inside = not inside
    return out


def line_spans(line, fenced=False, answered=False):
    """(tag, start, end) to style in one line. The Markdown stays in the text, quiet. answered: KLART worked
    out what comes after its equals sign (sums.known).

    Tags: h1 h2 h3, marker (list dashes and code fences, always shown, dimmed), syntax (the
    # ** * ` > and link signs: hidden except on the line being written, so the page reads as
    formatted text), check, done (ticked line), quote, code (inline and fenced), bold, italic,
    link, picture, answer.
    """
    end = len(line)
    if line.startswith("```"):
        return [("code", 0, end), ("marker", 0, end)]
    if fenced:
        return [("code", 0, end)]
    out = []
    heading, check, bullet = HEADING.match(line), CHECK.match(line), BULLET.match(line)
    if heading:
        out += [(f"h{len(heading.group(1))}", 0, end), ("syntax", 0, heading.end())]
    elif check:
        out.append(("check", 0, check.end()))
        if check.group(2) in "xX":
            out.append(("done", check.end(), end))
    elif bullet:
        out.append(("marker", 0, bullet.end()))
    elif QUOTE.match(line):
        out += [("quote", 0, end), ("syntax", 0, 2)]
    if IMAGE.fullmatch(line.strip()):
        out.append(("picture", 0, end))
        if line != line.rstrip():  # The picture itself stands there (notesapp.OBJECT): then its address is a sign too.
            out.append(("syntax", 0, len(line.rstrip())))
        return out
    answer = sums.answers(line) if answered else None
    if answer:  # "blir det Tillsammans / 4 = 485 kr var" reads "blir det 485 kr var" (sums.py).
        asked = sums.question(line, answer[0])
        out += [("answer", *answer), *([("syntax", *asked)] if asked else [])]
    for tag, pattern in INLINE:
        for match in pattern.finditer(line):
            out += [(tag, match.start(2), match.end(2)), ("syntax", match.start(1), match.end(1)),
                    ("syntax", match.start(3), match.end(3))]
    return out


def spans(text):
    """(tag, start, end) in the whole text: every line's, moved to where the line stands."""
    out, offset, lines = [], 0, text.split("\n")
    inside = fences(lines)
    known = sums.known(lines, inside)
    for n, (line, fenced) in enumerate(zip(lines, inside)):
        out += [(tag, offset + start, offset + end) for tag, start, end in line_spans(line, fenced, n in known)]
        offset += len(line) + 1
    return out


def continuation(line):
    """What Enter should start the next line with, or None.

    Returns "" to mean: the list item was empty, so end the list.
    """
    check = CHECK.match(line)
    if check:
        if line[check.end():].strip() == "":
            return ""
        return check.group(1).replace("[x]", "[ ]").replace("[X]", "[ ]")
    bullet = BULLET.match(line)
    if bullet:
        if line[bullet.end():].strip() == "":
            return ""
        marker = bullet.group(1)
        number = re.match(r"(\s*)(\d+)\. ", marker)
        return f"{number.group(1)}{int(number.group(2)) + 1}. " if number else marker
    return None


def toggle_check(line):
    """The line with its box ticked or unticked, or made a box if it was not one."""
    check = CHECK.match(line)
    if check:
        mark = " " if check.group(2) in "xX" else "x"
        start = check.start(2)
        return line[:start] + mark + line[start + 1:]
    bullet = BULLET.match(line)
    if bullet and not re.match(r"\s*\d+\.", bullet.group(1)):
        return bullet.group(1) + "[ ] " + line[bullet.end():]
    indent = len(line) - len(line.lstrip())
    return line[:indent] + "- [ ] " + line[indent:]


def heading(line, level):
    """Make the line a heading of this level, or plain text if it already is one."""
    body = HEADING.sub("", line, count=1) if HEADING.match(line) else line
    current = HEADING.match(line)
    if current and len(current.group(1)) == level:
        return body
    return "#" * level + " " + body


def words(text):
    return len(re.findall(r"\w+", text))
