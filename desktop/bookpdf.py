"""Texts and pictures as one book: A5 pages to read or to print, in PDF. Drawn with cairo and Pango, which GTK brings.

A chapter begins on a page of its own. A page from Anteckningar is set as it is read, without its Markdown signs,
with its pictures and its sums. A document from Writer or Word gives its text and its headings; pictures inside it
do not come along, and whoever asks is told so first (ask.plan). A picture of its own gets a page of its own.

draw() gives a page at a time to whatever wants it, so what is shown before Enter is the book itself, and not a
likeness of it.
"""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import cairo
import gi

gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Pango, PangoCairo  # noqa: E402
import ask  # noqa: E402
import notes  # noqa: E402
from lang import T  # noqa: E402

WIDTH, HEIGHT = 420, 595  # A5 in points.
EDGE, TOP, FOOT = 54, 58, 62
SIZE, LINE = 10, 15.5
FACE = "Noto Serif, Liberation Serif, serif"
INK, QUIET = (.1, .12, .13), (.42, .46, .48)
SIZES = {"title": 19, "h1": 15, "h2": 12.5, "h3": 10.5}
FIGURES = 190  # Where a column of figures ends.
DPI = 220  # A picture is kept as sharp as print takes, and no larger.


class Block:
    __slots__ = ("kind", "text", "marks", "picture")

    def __init__(self, kind, text="", marks=(), picture=None):
        self.kind, self.text, self.marks, self.picture = kind, text, marks, picture


# ------------------------------------------------------------------ what there is to read
def page(path):
    """A page in Anteckningar, or any text with Markdown in it."""
    text = path.read_text(encoding="utf-8", errors="replace")
    pictures, fenced = dict(notes.pictures(path, text)), notes.fences(text.split("\n"))
    known, straight = notes.sums.known(text.split("\n"), fenced), notes.sums.columns(text.split("\n"))
    out = []
    for n, line in enumerate(text.split("\n")):
        if n in pictures:
            out.append(Block("picture", picture=pictures[n]))
            continue
        if not line.strip():
            out.append(Block("space"))
            continue
        if n in straight:  # A name and its figure, which stand under each other.
            start, end = straight[n]
            out.append(Block("figure", line[:start].strip(" =\t"), ("bold",) if "=" in line else (), line[end:].strip()))
            continue
        spans = notes.line_spans(line, fenced[n], n in known)
        tags = {tag for tag, _start, _end in spans}
        hidden = [(start, end) for tag, start, end in spans if tag == "syntax"]
        kept, place = [], []
        for at, letter in enumerate(line):
            place.append(len(kept))
            if not any(start <= at < end for start, end in hidden):
                kept.append(letter)
        place.append(len(kept))
        marks = [(tag, place[start], place[end]) for tag, start, end in spans if tag in ("bold", "italic", "code", "answer")]
        kind = next((tag for tag in ("h1", "h2", "h3", "quote", "code") if tag in tags and (tag != "code" or fenced[n])), "para")
        text = "".join(kept)
        if "marker" in tags or "check" in tags:
            kind = "item"
            text, marks = re.sub(r"^(\s*)[-*]\s+\[[ xX]\]\s+", lambda m: m[1] + ("☑ " if "x" in m[0].lower() else "☐ "), text), []
            text = re.sub(r"^(\s*)[-*] ", r"\1– ", text)
        if line.startswith("```"):
            continue
        out.append(Block(kind, text, marks))
    return out


def document(path):
    """A document from Writer or Word, by its paragraphs; any other as the text that can be read in it."""
    import manuscript
    try:
        parts = manuscript.Manuscript(path).parts
        return [Block(f"h{min(part.level, 3)}" if part.level else "para" if part.text.strip() else "space", part.text.strip()) for part in parts]
    except ValueError:  # Tracked changes, or nothing it knows.
        import ai
        text, _cut = ai.document_text(path, limit=20_000_000)
        return [Block("para" if line.strip() else "space", line.strip()) for line in text.split("\n")]


def parts(paths):
    """[(title, [Block])] for each file, title "" when the text begins with its own."""
    import manuscript
    out = []
    for path in paths:
        if path.suffix.lower() in ask.PICTURES:
            out.append(("", [Block("plate", picture=path)]))
            continue
        blocks = document(path) if path.suffix.lower() in (".odt", ".docx") else page(path)
        while blocks and blocks[0].kind == "space":
            blocks.pop(0)
        begins = blocks and (blocks[0].kind in ("h1", "h2", "h3") or manuscript.CHAPTER.match(blocks[0].text.strip()))
        if begins:
            blocks[0].kind = "title"
        out.append(("" if begins else path.stem, blocks))
    return out


# ------------------------------------------------------------------ the pages
class Setter:
    """Sets the type. turn(): gives a cairo context for the next page, or None when no more are wanted."""

    def __init__(self, turn):
        self.turn, self.cr, self.y, self.number, self.kept, self.full = turn, None, 0, 0, [], False

    def new(self, numbered=True):
        if self.full:
            return False
        self.close()
        self.cr = self.turn()
        if self.cr is None:
            self.full = True
            return False
        self.number, self.numbered, self.y = self.number + 1, numbered, TOP
        return True

    def close(self):
        if self.cr and self.numbered:
            foot = self.layout(str(self.number), 8, WIDTH)
            self.cr.set_source_rgb(*QUIET)
            self.cr.move_to(WIDTH / 2 - foot.get_pixel_size()[0] / 2, HEIGHT - 38)
            PangoCairo.show_layout(self.cr, foot)
        self.cr = None

    def layout(self, words, size, width, weight=Pango.Weight.NORMAL, italic=False, face=FACE):
        made = PangoCairo.create_layout(self.cr)
        context, options = made.get_context(), cairo.FontOptions()
        options.set_hint_style(cairo.HINT_STYLE_NONE)  # Letters where they belong, not where a screen has points.
        options.set_hint_metrics(cairo.HINT_METRICS_OFF)
        PangoCairo.context_set_font_options(context, options)
        PangoCairo.context_set_resolution(context, 72)
        if hasattr(context, "set_round_glyph_positions"):
            context.set_round_glyph_positions(False)
        made.context_changed()
        font = Pango.FontDescription(face)
        font.set_absolute_size(size * Pango.SCALE)
        font.set_weight(weight)
        font.set_style(Pango.Style.ITALIC if italic else Pango.Style.NORMAL)
        made.set_font_description(font)
        made.set_width(int(width * Pango.SCALE))
        made.set_wrap(Pango.WrapMode.WORD_CHAR)
        made.set_text(words, -1)
        return made

    def text(self, block, first):
        """A paragraph, over as many pages as it takes: never one line alone at the foot."""
        kind, heading = block.kind, block.kind in SIZES
        size, inset = SIZES.get(kind, SIZE), 18 if kind in ("quote", "item") else 0
        line = size * 1.3 if heading else LINE
        made = self.layout(block.text, size, WIDTH - 2 * EDGE - inset, Pango.Weight.SEMIBOLD if heading else Pango.Weight.NORMAL, kind == "quote",
                           "JetBrains Mono, monospace" if kind == "code" else FACE)
        if kind == "para" and not first:
            made.set_indent(14 * Pango.SCALE)
        if block.marks:
            listed = []
            at = [0]
            for letter in block.text:
                at.append(at[-1] + len(letter.encode()))
            for tag, start, end in block.marks:
                bold = tag in ("bold", "answer")
                listed.append(f"{at[start]} {at[end]} " + (f"weight {int(Pango.Weight.BOLD)}" if bold else "style italic" if tag == "italic" else "font-desc \"JetBrains Mono 9\""))
            try:
                made.set_attributes(Pango.AttrList.from_string("\n".join(listed)))
            except (AttributeError, TypeError):
                pass  # An older Pango: the words without their weight.
        if heading and kind != "title":
            self.y += 10
        lines, rest = made.get_lines_readonly(), made.get_line_count()
        left = EDGE + inset
        for n, one in enumerate(lines):
            bottom = HEIGHT - FOOT
            alone = heading and self.y + 4 * LINE > bottom or n == 0 and rest > 1 and self.y + 2 * line > bottom or n == rest - 2 and rest > 2 and self.y + 2 * line > bottom
            if self.y + line > bottom or alone:
                if not self.new():
                    return
                PangoCairo.update_layout(self.cr, made)
            self.cr.set_source_rgb(*INK)
            indent = made.get_indent() / Pango.SCALE if n == 0 else 0
            self.cr.move_to(left + indent, self.y + line * .76)
            PangoCairo.show_layout_line(self.cr, one)
            self.y += line
        self.y += {"title": 22, "h1": 6, "h2": 4, "h3": 3}.get(kind, 0)

    def figure(self, block):
        if self.y + LINE > HEIGHT - FOOT and not self.new():
            return
        self.cr.set_source_rgb(*INK)
        weight = Pango.Weight.BOLD if block.marks else Pango.Weight.NORMAL
        for words, right in ((block.text, False), (block.picture, True)):
            made = self.layout(words, SIZE, WIDTH, weight)
            self.cr.move_to(EDGE + (FIGURES - made.get_pixel_size()[0] if right else 0), self.y)
            PangoCairo.show_layout(self.cr, made)
        self.y += LINE

    def picture(self, path, plate):
        """In the text at its width, or on a page of its own, and never larger than it is."""
        found = loaded(path)
        if found is None:
            return
        pixbuf, data = found
        wide, tall = pixbuf.get_width(), pixbuf.get_height()
        room = HEIGHT - TOP - FOOT
        scale = min((WIDTH - 2 * EDGE) / wide, (room if plate else room * .6) / tall, 1e9 if plate else .75)
        if not plate and self.y + tall * scale > HEIGHT - FOOT and not self.new():
            return
        if plate:
            self.y = TOP + (room - tall * scale) / 2
        image = cairo.ImageSurface(cairo.FORMAT_ARGB32 if pixbuf.get_has_alpha() else cairo.FORMAT_RGB24, wide, tall)
        on = cairo.Context(image)
        Gdk.cairo_set_source_pixbuf(on, pixbuf, 0, 0)
        on.paint()
        if data:
            image.set_mime_data(cairo.MIME_TYPE_JPEG, data)  # The PDF gets the photo itself.
        self.kept.append((image, data))
        self.cr.save()
        self.cr.translate((WIDTH - wide * scale) / 2 if plate else EDGE, self.y)
        self.cr.scale(scale, scale)
        self.cr.set_source_surface(image, 0, 0)
        self.cr.paint()
        self.cr.restore()
        self.y += tall * scale + 10


def loaded(path):
    """(pixbuf, the JPEG file's own bytes when they can go in as they are)."""
    try:
        kind, wide, tall = GdkPixbuf.Pixbuf.get_file_info(str(path))
        most = round((HEIGHT - TOP - FOOT) / 72 * DPI)
        if kind is None:
            return None
        if "svg" in kind.get_name():  # A drawing has no size of its own.
            scale = most / max(wide, tall, 1)
            return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), round(wide * scale), round(tall * scale), True), None
        pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(path)) if max(wide, tall) <= most else GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), most, most, True)
        pixbuf = pixbuf.apply_embedded_orientation()
        if kind.get_name() != "jpeg":
            return pixbuf, None
        ok, data = pixbuf.save_to_bufferv("jpeg", ["quality"], ["88"])
        return pixbuf, bytes(data) if ok else None
    except GLib.Error:
        return None


def draw(chapters, turn):
    """Every page there is room for. Returns how many."""
    setter = Setter(turn)
    for title, blocks in chapters:
        plate = len(blocks) == 1 and blocks[0].kind == "plate"
        if not setter.new(not plate):
            break
        if title:
            setter.text(Block("title", title), True)
        first = True
        for block in blocks:
            if setter.full:
                break
            if block.kind == "space":
                setter.y += 0 if first else LINE * .5
                first = True
            elif block.kind == "figure":
                setter.figure(block)
                first = True
            elif block.picture:
                setter.picture(block.picture, block.kind == "plate")
                first = True
            else:
                setter.text(block, first or block.kind in SIZES)
                first = block.kind in SIZES
    setter.close()
    return setter.number


def sheets(chapters, count, scale):
    """The first pages as they will be, as pictures: [cairo.ImageSurface]."""
    made = []

    def turn():
        if len(made) >= count:
            return None
        sheet = cairo.ImageSurface(cairo.FORMAT_RGB24, round(WIDTH * scale), round(HEIGHT * scale))
        cr = cairo.Context(sheet)
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        cr.scale(scale, scale)
        made.append(sheet)
        return cr
    draw(chapters, turn)
    return made


def typeset(paths, target, title=""):
    """A PDF of the texts and pictures. Returns how many pages it has."""
    surface = cairo.PDFSurface(str(target), WIDTH, HEIGHT)
    if title:
        surface.set_metadata(cairo.PDF_METADATA_TITLE, title)
    cr, begun = cairo.Context(surface), []

    def turn():
        if begun:
            cr.show_page()
        begun.append(True)
        return cr
    number = draw(parts(paths), turn)
    surface.finish()
    return number


def write(paths, target, title=""):
    """The book. PDF files among them are put in as they are, by poppler's pdfunite."""
    if not any(path.suffix.lower() == ".pdf" for path in paths):
        typeset(paths, target, title)
        return
    if not shutil.which("pdfunite"):
        raise OSError(T("PDF-filer fogas ihop av poppler-utils, som inte finns på datorn."))
    with tempfile.TemporaryDirectory(prefix="klart-bok-") as work:
        ready, waiting = [], []

        def set_waiting():
            if waiting:
                ready.append(Path(work) / f"{len(ready)}.pdf")
                typeset(waiting, ready[-1])
                waiting.clear()
        for path in paths:
            if path.suffix.lower() == ".pdf":
                set_waiting()
                ready.append(path)
            else:
                waiting.append(path)
        set_waiting()
        done = subprocess.run(["pdfunite", *map(str, ready), str(target)], capture_output=True, text=True, timeout=300)
        if done.returncode:
            raise OSError(done.stderr.strip() or T("Det gick inte."))


def leaves_out(paths):
    """The documents that have pictures in them: those do not come along."""
    import zipfile
    found = []
    for path in paths:
        if path.suffix.lower() in (".odt", ".docx"):
            try:
                with zipfile.ZipFile(path) as archive:
                    if any(name.startswith(("Pictures/", "word/media/")) for name in archive.namelist()):
                        found.append(path)
            except (OSError, zipfile.BadZipFile):
                pass
    return found
