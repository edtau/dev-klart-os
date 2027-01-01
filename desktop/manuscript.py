"""A writer's own document, Writer's .odt or Word's .docx, read by the paragraph and saved again with changes.

Everything the changes do not touch is the same, byte for byte: formatting, notes, pictures, what other programs
have put there. A change is written for real when the writer has said yes to it, and otherwise as a tracked change,
which Writer and Word show and ask about. Before anything is saved the new text is read back and compared.
"""
from dataclasses import dataclass, field
from pathlib import Path
import html
import os
import re
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

from lang import T

LIMIT = 256 * 2**20  # Unpacked. A long novel is about ten.
AUTHOR = "KLART"
SUFFIXES = (".odt", ".docx")
TOKEN = re.compile(r"<!--.*?-->|<\?.*?\?>|<(?:[^<>\"']|\"[^\"]*\"|'[^']*')*>|[^<]+", re.S)
NAME = re.compile(r"</?([\w:.-]+)")
CHAPTER = re.compile(r"(?:kapitel|chapter|del|part|prolog|epilog|prologue|epilogue)\b.{0,60}$|(?:\d{1,3}|[IVXLC]{1,7})\.?$", re.I)


class Trouble(ValueError):
    """What the writer is told when a document cannot be used."""


@dataclass
class Piece:
    """Text in the document's XML: which tokens hold it, and what is around it."""
    text: str
    first: int
    last: int  # Tokens first..last, both included.
    plain: bool = True  # Ordinary text. Tabs, line breaks and the like stay where they are.
    around: tuple = ()  # .odt: the spans it stands in.


@dataclass
class Run:
    """.docx: a stretch of text with one look."""
    first: int
    last: int
    look: str
    pieces: list = field(default_factory=list)


@dataclass
class Paragraph:
    text: str
    level: int  # 1 and up: a heading.
    opening: str
    runs: list = field(default_factory=list)


def escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def attribute(tag, name):
    found = re.search(rf"\s{re.escape(name)}\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", tag)
    return html.unescape(found[1] if found[1] is not None else found[2]) if found else ""


class Reader:
    """The tokens of an XML text, with the way from a tag to its end."""

    def __init__(self, xml):
        xml = re.sub(r"<!\[CDATA\[(.*?)\]\]>", lambda m: escape(m[1]), xml, flags=re.S)
        self.tokens = TOKEN.findall(xml)
        if sum(map(len, self.tokens)) != len(xml):
            raise Trouble(T("Dokumentet kunde inte läsas."))
        self.names = [(NAME.match(token) or ("", ""))[1] if token[0] == "<" else "" for token in self.tokens]

    def opens(self, at):
        return bool(self.names[at]) and not self.tokens[at].startswith("</")

    def end(self, at):
        """The last token of the element that opens here."""
        if self.tokens[at].endswith("/>"):
            return at
        name, depth = self.names[at], 0
        for index in range(at, len(self.tokens)):
            if self.names[index] == name and not self.tokens[index].endswith("/>"):
                depth += -1 if self.tokens[index].startswith("</") else 1
                if not depth:
                    return index
        raise Trouble(T("Dokumentet kunde inte läsas."))


class Word:
    """word/document.xml"""
    member = "word/document.xml"
    tracked = re.compile(r"<w:(?:ins|del|moveFrom|moveTo)\b[^>]*>(?=\s*<w:r\b)")
    WHOLE = {"mc:AlternateContent", "w:fldSimple", "w:pict", "w:object", "w:drawing", "w:pPr"}
    SIGNS = {"w:tab": "\t", "w:br": "\n", "w:cr": "\n", "w:noBreakHyphen": "\u2011"}

    @staticmethod
    def level(reader, at, end):
        """A heading by its style: Heading1 in most languages, Rubrik1 in a Swedish Word."""
        for index in range(at, min(at + 40, end)):
            if reader.names[index] == "w:pStyle":
                found = re.match(r"(?:heading|rubrik|title)[\s_-]?(\d?)$", attribute(reader.tokens[index], "w:val"), re.I)
                return int(found[1] or 1) if found else 0
            if reader.names[index] == "w:r":
                break
        return 0

    @classmethod
    def paragraphs(cls, reader):
        out, at, tokens, names = [], 0, reader.tokens, reader.names
        now = None
        while at < len(tokens):
            name = names[at]
            if name == "w:p" and not tokens[at].endswith("/>"):
                if tokens[at].startswith("</"):
                    if now and not now.opening.startswith("field"):
                        out.append(now)
                    now = None
                else:
                    now = Paragraph("", cls.level(reader, at, len(tokens)), tokens[at])
            elif now and name == "w:r" and reader.opens(at):
                end = reader.end(at)
                run = cls.run(reader, at, end)
                if any(names[index] in ("w:fldChar", "w:instrText") for index in range(at, end)):
                    now.opening = "field"  # A table of contents, a page number: written by the program.
                if run:
                    now.runs.append(run)
                    now.text += "".join(piece.text for piece in run.pieces)
                at = end
            elif name in cls.WHOLE and reader.opens(at):
                at = reader.end(at)
            at += 1
        return out

    @classmethod
    def run(cls, reader, first, last):
        if first == last:
            return None
        run, at = Run(first, last, ""), first + 1
        while at < last:
            end = reader.end(at)
            name = reader.names[at]
            if name == "w:rPr":
                run.look = "".join(reader.tokens[at:end + 1])
            elif name == "w:t":
                run.pieces.append(Piece(html.unescape("".join(reader.tokens[at + 1:end])), at, end))
            else:
                page = name == "w:br" and attribute(reader.tokens[at], "w:type") in ("page", "column")
                run.pieces.append(Piece("" if page else cls.SIGNS.get(name, ""), at, end, False))
            at = end + 1
        return run

    @classmethod
    def write(cls, reader, work, when):
        """The tokens with the changes in them. work: [(Paragraph, [(Change, tracked), ...]), ...]"""
        tokens = list(reader.tokens)
        number = max((int(n) for n in re.findall(r'\bw:id="(\d+)"', "".join(t for t in tokens if "w:id=" in t))), default=0)

        def mark():
            nonlocal number
            number += 1
            return f'w:id="{number}" w:author="{AUTHOR}" w:date="{when}Z"'
        for paragraph, changes in work:
            at = 0
            for run in paragraph.runs:
                size = sum(len(piece.text) for piece in run.pieces)
                mine = [(change, tracked) for change, tracked in changes if
                        change.start < at + size and change.end > at or change.start == change.end and at < change.end <= at + size
                        or change.start == change.end == at == 0]
                if mine:
                    opening = tokens[run.first]
                    out, held = [], []

                    def text(words, tag="w:t"):
                        return f'<{tag} xml:space="preserve">{escape(words)}</{tag}>' if words else ""

                    def close():
                        if "".join(held):
                            out.append(f"{opening}{run.look}{''.join(held)}</w:r>")
                        held.clear()
                    spot = at
                    for piece in run.pieces:
                        end, here = spot + len(piece.text), spot
                        if not piece.plain:
                            held.append("".join(tokens[piece.first:piece.last + 1]))
                            spot = end
                            continue
                        for change, tracked in mine:
                            inside = change.start < end and change.end > spot
                            added = change.start == change.end and (spot < change.end <= end or change.end == spot == at == 0)
                            if not inside and not added:
                                continue
                            a, b = max(change.start, spot), min(change.end, end)
                            held.append(text(piece.text[here - spot:a - spot]))
                            here = b
                            new = change.new if change.start >= spot and (change.start >= at) else ""
                            if not tracked:
                                held.append(text(new))
                                continue
                            close()
                            if b > a:
                                out.append(f"<w:del {mark()}>{opening}{run.look}{text(piece.text[a - spot:b - spot], 'w:delText')}</w:r></w:del>")
                            if new:
                                out.append(f"<w:ins {mark()}>{opening}{run.look}{text(new)}</w:r></w:ins>")
                        held.append(text(piece.text[here - spot:]))
                        spot = end
                    close()
                    tokens[run.first] = "".join(out)
                    for index in range(run.first + 1, run.last + 1):
                        tokens[index] = ""
                at += size
        return "".join(tokens)

    @staticmethod
    def without(xml):
        """The text as it is when every tracked change is said no to."""
        xml = re.sub(r"<w:ins [^>]*>.*?</w:ins>", "", xml, flags=re.S)
        return re.sub(r"</?w:del(?: [^>]*)?>", "", xml).replace("w:delText", "w:t")


class Writer:
    """content.xml"""
    member = "content.xml"
    tracked = re.compile(r"<text:changed-region\b")
    WHOLE = {"text:table-of-content", "text:illustration-index", "text:table-index", "text:object-index", "text:user-index",
             "text:alphabetical-index", "text:bibliography", "text:tracked-changes", "office:annotation", "office:forms",
             "text:sequence-decls", "text:variable-decls", "text:user-field-decls"}
    THROUGH = {"text:span", "text:a"}

    @classmethod
    def paragraphs(cls, reader):
        out, at, tokens, names = [], 0, reader.tokens, reader.names
        now, spans = None, []
        while at < len(tokens):
            name, token = names[at], tokens[at]
            if now is None:
                if name in cls.WHOLE and reader.opens(at):
                    at = reader.end(at)
                elif name in ("text:p", "text:h") and reader.opens(at) and not token.endswith("/>"):
                    level = attribute(token, "text:outline-level") if name == "text:h" else ""
                    now, spans = Paragraph("", int(level) if level.isdigit() else int(name == "text:h"), token), []
            elif name in ("text:p", "text:h"):
                out.append(now)
                now = None
            elif not name:
                cls.piece(now, Piece(html.unescape(token), at, at, True, tuple(spans)))
            elif name == "text:s":
                cls.piece(now, Piece(" " * min(int(attribute(token, "text:c") or 1), 200), at, reader.end(at), True, tuple(spans)))
                at = reader.end(at)
            elif name in ("text:tab", "text:line-break"):
                cls.piece(now, Piece("\t" if name == "text:tab" else "\n", at, reader.end(at), False, tuple(spans)))
                at = reader.end(at)
            elif name in cls.THROUGH:
                if token.startswith("</"):
                    spans.pop()
                elif not token.endswith("/>"):
                    spans.append(token)
            elif reader.opens(at):  # A note, a picture, a field: it stays, and is not part of what is read.
                at = reader.end(at)
            at += 1
        return out

    @staticmethod
    def piece(paragraph, piece):
        paragraph.runs.append(Run(piece.first, piece.last, "", [piece]))
        paragraph.text += piece.text

    @staticmethod
    def text(words, last=" "):
        """A space that would be lost is written out: one after another, or first in a paragraph. last is what stands before."""
        return re.sub("(?<= ) ", "<text:s/>", last[-1:] + escape(words))[len(last[-1:]):]

    @classmethod
    def write(cls, reader, work, when):
        tokens, regions = list(reader.tokens), []

        def region(kind, inside=""):
            name = f"klart{len(regions) + 1}"
            regions.append(f'<text:changed-region xml:id="{name}" text:id="{name}"><text:{kind}><office:change-info>'
                           f'<dc:creator xmlns:dc="http://purl.org/dc/elements/1.1/">{AUTHOR}</dc:creator>'
                           f'<dc:date xmlns:dc="http://purl.org/dc/elements/1.1/">{when}</dc:date></office:change-info>{inside}'
                           f"</text:{kind}></text:changed-region>")
            return name
        for paragraph, changes in work:
            style, at, last = attribute(paragraph.opening, "text:style-name"), 0, " "
            for run in paragraph.runs:
                piece, = run.pieces
                end, here, out = at + len(piece.text), at, []
                for change, tracked in changes:
                    inside = change.start < end and change.end > at
                    added = change.start == change.end and (at < change.end <= end or change.end == at == 0)
                    if not piece.plain or not inside and not added:
                        continue
                    a, b = max(change.start, at), min(change.end, end)
                    out.append(cls.text(piece.text[here - at:a - at], last))
                    last = piece.text[here - at:a - at] or last
                    here = b
                    new = cls.text(change.new, last) if change.start >= at else ""
                    last = change.new if new else last
                    if not tracked:
                        out.append(new)
                        continue
                    if b > a:
                        look = f' text:style-name="{html.escape(style)}"' if style else ""
                        gone = "".join(piece.around) + cls.text(piece.text[a - at:b - at]) + "".join(
                            f"</{NAME.match(tag)[1]}>" for tag in reversed(piece.around))
                        out.append(f'<text:change text:change-id="{region("deletion", f"<text:p{look}>{gone}</text:p>")}"/>')
                    if new:
                        name = region("insertion")
                        out.append(f'<text:change-start text:change-id="{name}"/>{new}<text:change-end text:change-id="{name}"/>')
                if out:
                    tokens[run.first] = "".join(out) + cls.text(piece.text[here - at:], last)
                    for index in range(run.first + 1, run.last + 1):
                        tokens[index] = ""
                last = piece.text[here - at:] or last
                at = end
        if regions:
            cls.declare(reader, tokens, "".join(regions))
        return "".join(tokens)

    @staticmethod
    def declare(reader, tokens, regions):
        """The list of changes stands first in the text, after any forms."""
        body = reader.names.index("office:text")
        for index in range(body, min(body + 400, len(tokens))):
            if reader.names[index] == "text:tracked-changes" and reader.opens(index):
                if tokens[index].endswith("/>"):
                    tokens[index] = f"<text:tracked-changes>{regions}</text:tracked-changes>"
                else:
                    tokens[index] += regions
                return
        if body + 1 < len(tokens) and reader.names[body + 1] == "office:forms":
            body = reader.end(body + 1)
        tokens[body] += f"<text:tracked-changes>{regions}</text:tracked-changes>"

    @staticmethod
    def without(xml):
        gone = {name: inside for name, inside in re.findall(r'<text:changed-region xml:id="(klart\d+)"[^>]*><text:deletion>.*?</office:change-info>'
                                                           r"<text:p[^>]*>(.*?)</text:p></text:deletion>", xml, flags=re.S)}
        xml = re.sub(r'<text:change-start text:change-id="(klart\d+)"/>.*?<text:change-end text:change-id="\1"/>', "", xml, flags=re.S)
        return re.sub(r'<text:change text:change-id="(klart\d+)"/>', lambda m: gone.get(m[1], ""), xml)


class Manuscript:
    def __init__(self, path):
        self.path = Path(path)
        self.kind = {".docx": Word, ".odt": Writer}.get(self.path.suffix.lower())
        name = self.path.name
        if not self.kind:
            raise Trouble(T("{name} är inget dokument från Writer eller Word (.odt eller .docx).", name=name))
        try:
            with zipfile.ZipFile(self.path) as archive:
                info = archive.getinfo(self.kind.member)
                if info.file_size > LIMIT:
                    raise Trouble(T("{name} är för stort för AI.", name=name))
                self.xml = archive.read(info).decode("utf-8")
            ET.fromstring(self.xml)
        except (OSError, KeyError, zipfile.BadZipFile, UnicodeDecodeError, ET.ParseError, RuntimeError) as err:
            raise Trouble(T("{name} kunde inte läsas.", name=name)) from err
        if self.kind.tracked.search(self.xml):
            raise Trouble(T("{name} har redan spårade ändringar. Godkänn eller avvisa dem först, i Writer under Redigera.", name=name))
        self.reader = Reader(self.xml)
        self.parts = self.kind.paragraphs(self.reader)
        self.paragraphs = [part.text for part in self.parts]
        if not any(text.strip() for text in self.paragraphs):
            raise Trouble(T("{name} innehåller ingen text.", name=name))

    def words(self, start=0, end=None):
        return sum(len(text.split()) for text in self.paragraphs[start:end])

    def chapters(self):
        """[(title, first, after the last), ...] by the headings, or by lines that look like them. One when there are none."""
        levels = [part.level for part in self.parts if part.level and part.text.strip()]
        top = min((level for level in set(levels) if levels.count(level) > 1), default=0)
        starts = [index for index, part in enumerate(self.parts) if part.text.strip() and
                  (0 < part.level <= top if top else CHAPTER.match(part.text.strip()))]
        if len(starts) < 2:
            return [(self.path.stem, 0, len(self.parts))]
        if any(text.strip() for text in self.paragraphs[:starts[0]]):
            starts.insert(0, 0)
        found = []
        for start, end in zip(starts, [*starts[1:], len(self.parts)]):
            title = next((text.strip() for text in self.paragraphs[start:end] if text.strip()), "")
            if self.words(start, end) > 20 or not found:
                found.append((title[:60], start, end))
            else:  # A title page, a part's name on its own: with what follows it.
                found[-1] = (found[-1][0], found[-1][1], end)
        return found

    def fits(self, index, change):
        """Whether a change lies in ordinary text, and not over a tab, a line break or the like."""
        at = 0
        for run in self.parts[index].runs:
            for piece in run.pieces:
                end = at + len(piece.text)
                if not piece.plain and change.start < end and change.end > at:
                    return False
                at = end
        return 0 <= change.start <= change.end <= at and self.paragraphs[index][change.start:change.end] == change.old

    def save(self, dest, edits):
        """Write dest: this document with edits, {paragraph: [(Change, tracked), ...]}, those not tracked for real."""
        work, kept = [], list(self.paragraphs)
        for index, changes in sorted(edits.items()):
            changes = sorted((pair for pair in changes if self.fits(index, pair[0])), key=lambda pair: pair[0].start)
            changes = [pair for n, pair in enumerate(changes) if not n or pair[0].start >= changes[n - 1][0].end]
            if changes:
                work.append((self.parts[index], changes))
                for change, tracked in reversed(changes):
                    if not tracked:
                        kept[index] = kept[index][:change.start] + change.new + kept[index][change.end:]
        xml = self.kind.write(self.reader, work, time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()))
        try:
            ET.fromstring(xml)
            back = [part.text for part in self.kind.paragraphs(Reader(self.kind.without(xml)))]
        except (ET.ParseError, IndexError) as err:
            raise Trouble(T("Ändringarna kunde inte skrivas in utan att skada dokumentet. Originalet är orört.")) from err
        if back != kept:
            raise Trouble(T("Ändringarna kunde inte skrivas in utan att skada dokumentet. Originalet är orört."))
        dest = Path(dest)
        handle, name = tempfile.mkstemp(dir=dest.parent, prefix=".klart-", suffix=dest.suffix)
        os.close(handle)
        try:
            with zipfile.ZipFile(self.path) as source, zipfile.ZipFile(name, "w") as out:
                for info in source.infolist():
                    out.writestr(info, xml.encode("utf-8") if info.filename == self.kind.member else source.read(info), info.compress_type)
            os.chmod(name, self.path.stat().st_mode & 0o666)
            os.replace(name, dest)
        finally:
            Path(name).unlink(missing_ok=True)
        return dest
