"""Be: what is asked for in Sök in a whole sentence, understood and put as a plan. No GTK, and nothing is done here.

"gör en bok av kapitel 1 till 3, med kartan först" is a verb, some files and how they are to lie. read() takes the
sentence apart and plan() finds the files, and says in words what will happen. Only Enter does it (deeds.py), and
everything that can be asked for can be taken back: new files, moves, new names and Papperskorgen. Nothing else is
here to be asked for, so nothing else can happen, whatever the sentence says.

A sentence that is put in another way can be read by the local model instead (by_model). It gives back the same few
words, a verb and what, and never a path or a command: it goes the same way through plan(), and is shown first.
"""
from dataclasses import dataclass, field, replace
import json
import os
from pathlib import Path
import re

from lang import T
from model import natural
import notes
import search

BOOK, PACK, UNPACK, MOVE, COPY, RENAME, SHRINK, TRASH = VERBS = ("book", "pack", "unpack", "move", "copy", "rename", "shrink", "trash")
TEXTS = (".odt", ".docx", ".md", ".txt")
PICTURES = (".jpg", ".jpeg", ".png", ".webp", ".svg", ".gif", ".tif", ".tiff", ".bmp")
ARCHIVES = (".zip", ".7z", ".rar", ".tar", ".tgz", ".gz", ".bz2", ".xz", ".tbz2", ".txz", ".zst", ".lzh", ".lha", ".arj", ".cab")
BROAD = ("kapitel", "chapters", "chapter", "text", "texter", "allmant", "general", "sidor", "pages", "dokument", "documents")
MANY = 400  # More than this is not one thing to ask for.


class Doubt(ValueError):
    """The sentence is understood, but not what it is about. The words are for the one who wrote it."""


@dataclass
class Wish:
    verb: str
    what: str
    where: str = ""  # For a move or a copy the folder, for a new name the name.
    first: str = ""
    last: str = ""
    name: str = ""  # "som heter Sommaren"
    said: str = ""  # All of it.


@dataclass
class Plan:
    verb: str
    items: list  # [Path], in the order they are to have.
    target: Path  # What is made, or the folder they go to.
    lines: list  # What will happen, a sentence each.
    promise: str  # What will not.
    names: list = field(default_factory=list)  # A new name for each.
    fresh: bool = False  # The folder is made first.


# ------------------------------------------------------------------ the sentence
_LIST = r"(?P<what>.+?)"
GRAMMAR = [(verb, re.compile(pattern, re.I)) for verb, pattern in (
    (BOOK, r"(?:göra?|skapa|bygga?|sätta? ihop|make|create|build)\s+(?:(?:en|ett|a|an)\s+)?(?:bok|pdf(?:-?fil)?|e-?bok|book|pdf file)\s+(?:av|utav|från|med|of|from|out of|with)\s+(?P<what>.+)"),
    (BOOK, r"(?:slå|sätta?|foga|föra?)\s+(?:ihop|samman)\s+" + _LIST + r"(?:\s+(?:till|i|som)\s+(?:(?:en|ett)\s+)?(?:bok|pdf(?:-?fil)?|fil|dokument))?"),
    (BOOK, r"(?:merge|join|combine)\s+" + _LIST + r"(?:\s+(?:into|to|as)\s+(?:(?:a|an|one)\s+)?(?:book|pdf|file|document))?"),
    (UNPACK, r"(?:packa\s+upp|extrahera|unpack|extract|unzip)\s+(?P<what>.+)"),
    (PACK, r"(?:packa(?:\s+(?:ihop|ner|ned|in))?|zippa|komprimera|pack|zip|compress)\s+(?!upp\b|up\b)" + _LIST + r"(?:\s+(?:till|i|som|into|to|as)\s+(?:(?:en|ett|a|an)\s+)?(?:zip(?:-?fil|\s+file)?|arkiv|archive))?"),
    (RENAME, r"(?:byta?\s+namn\s+på|döpa?\s+om|rename)\s+(?P<what>.+)\s+(?:till|to)\s+(?P<where>.+)"),
    (MOVE, r"(?:flytta|lägga?|move|put)\s+(?P<what>.+)\s+(?:till|i|into|to|in)\s+(?P<where>.+)"),
    (COPY, r"(?:kopiera|copy)\s+(?P<what>.+)\s+(?:till|to|into)\s+(?P<where>.+)"),
    (SHRINK, r"(?:göra?|make)\s+(?P<what>.+?)\s+(?:mindre|smaller)"),
    (SHRINK, r"(?:förminska|krympa?|shrink|resize)\s+(?P<what>.+)"),
    (TRASH, r"(?:slänga?|kasta|radera|ta\s+bort|delete|remove|throw\s+away)\s+(?P<what>.+)"),
)]
FIRST = r"(?:först|längst\s+fram|i\s+början|first|at\s+the\s+beginning)"
LAST = r"(?:sist|längst\s+bak|i\s+slutet|last|at\s+the\s+end)"
PLACED = re.compile(r"(?:\s*,\s*|\s+)(?:och\s+|and\s+)?(?:med|with)\s+(?P<what>[^,]+?)\s+(?:(?P<first>" + FIRST + ")|(?P<last>" + LAST + r"))(?=$|[\s,])", re.I)
CALLED = re.compile(r"(?:\s*,\s*|\s+)(?:(?:och|and)\s+)?(?:som\s+(?:ska\s+)?het(?:er|a)|kalla\s+(?:den|det|boken)|med\s+namnet|called|named|call\s+it)\s+(?P<name>.+)$", re.I)


def read(text):
    """The Wish in a sentence, or None when it is no request."""
    text = " ".join(text.split()).strip(" .!")
    for lead in ("kan du ", "snälla ", "var snäll och ", "please ", "can you "):
        if text.casefold().startswith(lead):
            text = text[len(lead):]
    name = CALLED.search(text)
    text = text[:name.start()] if name else text
    first = last = ""
    for placed in PLACED.finditer(text):
        first, last = placed["what"] if placed["first"] else first, placed["what"] if placed["last"] else last
    text = PLACED.sub("", text)
    for verb, pattern in GRAMMAR:
        found = pattern.fullmatch(text.strip(" ,"))
        if found:
            parts = found.groupdict()
            return Wish(verb, parts["what"].strip(" ,"), (parts.get("where") or "").strip(" ,"), first, last, bare(name["name"]) if name else "", text.strip(" ,"))
    return None


def bare(words):
    return words.strip(" ,.\"'”“’»«")


# ------------------------------------------------------------------ the files
SMALL = frozenset(search.fold(word) for word in "den det de min mitt mina alla all allt samtliga över av på för från i the my of on for every some".split())
ENDINGS = ("arna", "erna", "orna", "na", "en", "et", "an", "n", "t", "s")
KINDS = {"picture": ("bild", "bilder", "bilderna", "foto", "foton", "fotona", "pictures", "images", "photos"),
         "pdf": ("pdf", "pdfer", "pdferna", "pdfs"), "archive": ("arkiv", "arkiven", "zip", "zipfiler", "zipfilerna", "archives", "zips"),
         "text": ("dokument", "dokumenten", "documents", "texter", "texterna"), "chapter": ("kapitel", "kapitlen", "chapters"),
         "sound": ("ljud", "ljudfiler", "ljudfilerna", "latar", "latarna", "musik", "musiken", "songs", "sounds"),
         "film": ("filmer", "filmerna", "videor", "videorna", "videos", "films"),
         "all": ("filer", "filerna", "allt", "files", "everything")}
SUFFIXES = {"picture": PICTURES, "pdf": (".pdf",), "archive": ARCHIVES, "text": (*TEXTS, ".pdf", ".rtf", ".doc"), "chapter": TEXTS,
            "sound": (".mp3", ".flac", ".ogg", ".opus", ".wav", ".m4a"), "film": (".mp4", ".mkv", ".webm", ".mov", ".avi")}
THESE = re.compile(r"(?:de(?:n|t)?\s+här|dessa|detta|(?:de[nt]?\s+|det\s+(?:jag\s+har\s+)?)?markera(?:de|t)(?:\s+\w+)?|(?:these|this)(?:\s+\w+)?|(?:the\s+)?select(?:ed|ion)(?:\s+\w+)?)", re.I)
RANGE = re.compile(r"(?P<stem>.+?)\s*(?P<a>\d+)\s*(?:till\s+och\s+med|t\.?\s?o\.?\s?m\.?|till|to|through|-|–|—)\s*(?P<b>\d+)", re.I)
INSIDE = re.compile(r"(?P<kind>.+?)\s+(?:som\s+ligger\s+)?(?:i|in|inne\s+i|från|from|ur|på|on)\s+(?P<folder>.+)", re.I)
SPLIT = re.compile(r"\s*,\s*(?:och\s+|and\s+)?|\s+(?:och|and|samt|&|\+)\s+", re.I)
PARTS = re.compile(r"\d+|[^\W\d_]+")
STANDARD = {"skrivbordet": "DESKTOP", "hamtat": "DOWNLOAD", "hamtningar": "DOWNLOAD", "downloads": "DOWNLOAD", "dokument": "DOCUMENTS", "documents": "DOCUMENTS",
            "bilder": "PICTURES", "pictures": "PICTURES", "musik": "MUSIC", "music": "MUSIC", "video": "VIDEOS", "videor": "VIDEOS", "videos": "VIDEOS", "desktop": "DESKTOP"}


def pieces(name):
    """A name's words and numbers, to compare by: Kapitel_01 and kapitel 1 are the same."""
    return [part.lstrip("0") or "0" if part.isdigit() else part for part in PARTS.findall(search.fold(name))]


def forms(word):
    """A word as it may stand in a name: kartan is karta, brevet is brev, kapitlet is kapitel."""
    found = {word}
    if len(word) > 3 and not word.isdigit():
        found |= {word[:-len(end)] for end in ENDINGS if word.endswith(end) and len(word) - len(end) >= 3}
        if word.endswith("let"):
            found.add(word[:-3] + "el")
    return found


def alike(wanted, name):
    """How well a name (pieces) answers to what was asked for ([forms]), 0 when it does not."""
    if len(wanted) == len(name) and all(part in form for form, part in zip(wanted, name)):
        return 4
    if len(wanted) < len(name) and all(part in form for form, part in zip(wanted, name)):
        return 3
    if all(any(part in form for part in name) for form in wanted):
        return 2
    if all(any(part in form or len(part) > 4 and any(len(one) > 3 and part.startswith(one) for one in form) for part in name) for form in wanted):
        return 1
    return 0


def below(folder, depth=3):
    """Every file in a folder and the folders in it, a folder at a time and in order. Nothing hidden."""
    inside = sorted((path for path in folder.iterdir() if path.name[0] != "."), key=lambda path: natural(path.name))
    out = [path for path in inside if path.is_file()]
    for path in inside if depth else ():
        if path.is_dir() and not path.is_symlink():
            out += below(path, depth - 1)
    return out


class Finder:
    """Where the words lead. files: the name index (search.Files) or None. here: the folder in front, and what is
    marked in it. used(path): how much it has been opened."""

    def __init__(self, home, files=None, here=None, chosen=(), used=lambda path: 0, folders=None):
        self.home, self.here, self.chosen, self.used = Path(home), here and Path(here), [Path(path) for path in chosen], used
        self.folders = folders or {}  # {"DOWNLOAD": Path}
        self.paths = files.paths if files else self.look()
        self.names = files.names if files else [search.padded(path.rstrip("/").rpartition("/")[2]) for path in self.paths]

    def look(self):
        """Without an index: what lies in the home folder, three levels down."""
        found, depth = [], str(self.home).count("/") + 3
        for folder, inside, files in os.walk(self.home):
            inside[:] = [name for name in inside if name[0] != "."] if folder.count("/") < depth else []
            found += [f"{folder}/{name}/" for name in inside] + [f"{folder}/{name}" for name in files if name[0] != "."]
            if len(found) > 20000:
                break
        return found

    def called(self, words, kinds=None, folder=False):
        """[(how well, path)] for a name."""
        wanted = [forms(part) for part in pieces(words) if part not in SMALL] or [forms(part) for part in pieces(words)]
        if not wanted:
            return []
        suffix = os.path.splitext(words)[1].lower()
        suffix = suffix if suffix[1:].isalnum() and not suffix[1:].isdigit() else ""
        if suffix:
            wanted = [forms(part) for part in pieces(words[:-len(suffix)])]
        longest = max(wanted, key=lambda form: max(map(len, form)))
        number = all(part.isdigit() for part in longest)
        found = []
        for path, name in zip(self.paths, self.names):
            if (path[-1] == "/") != folder or not number and not any(form in name for form in longest):
                continue
            stem, end = (path.rstrip("/").rpartition("/")[2], "") if folder else os.path.splitext(path.rpartition("/")[2])
            if suffix and end.lower() != suffix or kinds and end.lower() not in kinds:
                continue
            fit = alike(wanted, pieces(stem))
            if fit:
                found.append((fit, Path(path)))
        return [(fit, path) for fit, path in found if path.exists()] if len(found) < 500 else found[:500]

    def best(self, found, near=None, beside=None):
        """The one that fits best: by name, then in the folder in front or with the others, then what is used.
        beside: what it goes together with. The map in the book's own folder is meant, and not a better map
        elsewhere."""
        def order(hit):
            fit, path = hit
            shared = len(Path(os.path.commonpath((path, beside))).parts) if beside else 0
            close = max(0, shared - len(self.home.parts)) if beside and beside.is_relative_to(self.home) else 0
            return (close if fit > 1 else 0, fit, path.parent == near if near else False, path.parent == self.here, self.used(str(path)),
                    -len(path.parts), path.name)
        return max(found, key=order)[1] if found else None

    def folder(self, words, there=False):
        """The folder by that name. there: it must be one; otherwise None when none is called so."""
        words = re.sub(r"^(?:mappen|katalogen|the\s+folder|folder)\s+", "", bare(words), flags=re.I)
        known = STANDARD.get("".join(pieces(words)))
        if known and known in self.folders:
            return self.folders[known]
        if self.here and re.fullmatch(r"(?:den\s+)?här|mappen|here|this\s+folder", words, re.I):
            return self.here
        good = [hit for hit in self.called(words, folder=True) if hit[0] >= (2 if there else 4)]
        found = self.best(good)
        if there and found is None:
            raise Doubt(T("Det finns ingen mapp som heter {name}.", name=words))
        return found

    def inside(self, folder, kind):
        """Every file of a kind in a folder, in the order a person would say them."""
        names = below(folder) if kind in ("chapter", "text") else [path for path in folder.iterdir() if path.is_file() and path.name[0] != "."]
        if kind != "all":
            names = [path for path in names if path.suffix.lower() in SUFFIXES[kind]]
        if kind == "chapter":
            names = [path for path in names if {"kapitel", "chapter"} & set(pieces(path.stem))]
        return names if kind in ("chapter", "text") else sorted(names, key=lambda path: natural(path.name))

    def those(self, words, kinds=None, beside=None):
        """Every file the words are about, in the order they are said. beside: a folder they belong with."""
        words = bare(words)
        if not words:
            return []
        if THESE.fullmatch(words):
            if not self.chosen:
                raise Doubt(T("Markera filerna i Utforskaren först, eller skriv vad de heter."))
            return list(self.chosen)
        whole = [hit for hit in self.called(words, kinds) if hit[0] == 4] if beside is None else []
        if whole and not RANGE.fullmatch(words):
            return [self.best(whole, None, beside)]
        asked = []  # [(how it was said, what to look for)]: every one is one file.
        for part in filter(None, map(bare, SPLIT.split(words))):
            kind = self.kind(part)
            if kind is not None:
                asked.append(kind)
                continue
            span = RANGE.fullmatch(part)
            if span:
                a, b = int(span["a"]), int(span["b"])
                if abs(b - a) >= MANY:
                    raise Doubt(T("Det är för många på en gång."))
                asked += [f"{span['stem'].strip()} {n}" for n in range(a, b + (1 if b >= a else -1), 1 if b >= a else -1)]
            elif part.isdigit() and asked and isinstance(asked[-1], str):  # Kapitel 1, 2 och 3.
                asked.append(re.sub(r"\s*\d+$", "", asked[-1]) + " " + part)
            else:
                asked.append(part)
        names = [one for one in asked if isinstance(one, str)]
        hits = {name: self.called(name, kinds) for name in names}
        near = self.together(hits)
        out = []
        for one in asked:
            if not isinstance(one, str):
                out += one
                continue
            found = self.best(hits[one], near, beside) or (None if kinds else self.folder(one))
            if found is None:
                found = self.folder(one) if kinds else None
            if found is None:
                raise Doubt(T("Jag hittar inget som heter {name}.", name=one))
            out.append(found)
        return list(dict.fromkeys(out))

    def together(self, hits):
        """The folder where most of them lie: chapter 1 to 3 of the same book. None when there is only one."""
        places = {}
        for name, found in hits.items():
            for fit, path in found:
                if fit >= 3:
                    places.setdefault(path.parent, {})[name] = max(fit, places.get(path.parent, {}).get(name, 0))
        if len(hits) < 2 or not places:
            return None
        return max(places, key=lambda folder: (len(places[folder]), folder == self.here, sum(places[folder].values()),
                                               max(self.used(str(path)) for found in hits.values() for _fit, path in found if path.parent == folder), str(folder)))

    def kind(self, words):
        """The files for "alla bilder i Hämtat" or "kapitlen", or None when it is a name."""
        found = INSIDE.fullmatch(words)
        said = [part for part in pieces(found["kind"] if found else words) if part not in SMALL]
        kind = next((kind for kind, names in KINDS.items() if "".join(said) in names), None)
        if kind is None:
            return None
        if found:
            place = self.folder(found["folder"], there=True)
        elif self.here and (self.inside(self.here, kind) or kind in ("all", "picture", "text")):
            place = self.here
        elif kind == "chapter":  # The book that was worked on last.
            place = self.together({"1": self.called("kapitel 1", TEXTS), "2": self.called("kapitel 2", TEXTS)})
            if place is None:
                return None
        else:
            raise Doubt(T("I vilken mapp? Skriv till exempel: {words} i Hämtat", words=words))
        every = self.inside(place, kind)
        if not every:
            raise Doubt(T("Det finns inga sådana filer i {folder}.", folder=place.name))
        return every


# ------------------------------------------------------------------ what will happen
def listed(words):
    return words[0] if len(words) == 1 else T("{many} och {last}", many=", ".join(words[:-1]), last=words[-1])


def said(paths, most=4):
    """Kapitel 1, 2 och 3. Kartan och Brevet. Or how many, when they are more than can be read."""
    stems = [path.name if path.is_dir() else path.stem for path in paths]
    if len(stems) > 1:
        cut = [re.fullmatch(r"(.*\D)(\d+)", stem) for stem in stems]
        if all(cut) and len({found[1] for found in cut}) == 1:
            numbers = [found[2] for found in cut]
            straight = [int(n) for n in numbers]
            if len(numbers) > most and straight == list(range(straight[0], straight[0] + len(numbers))):
                return T("{first} till {last}", first=cut[0][1] + numbers[0], last=numbers[-1])
            if len(numbers) <= 8:
                return cut[0][1] + listed(numbers)
    if len(stems) <= most:
        return listed(stems)
    return counted(paths)


def counted(paths):
    n = len(paths)
    if all(path.suffix.lower() in PICTURES for path in paths):
        return T("{n} bilder", n=n)
    return T("{n} filer", n=n)


def home_name(paths):
    """What a book of these is called: the folder they lie in, or the one over it when it is only "Kapitel"."""
    folder = paths[0].parent
    while search.fold(folder.name).strip() in BROAD and folder.parent != folder:
        folder = folder.parent
    return folder.name


def plan(wish, finder):
    """What a Wish comes to, or a Doubt."""
    kinds = {BOOK: (*TEXTS, *PICTURES, ".pdf"), UNPACK: ARCHIVES, SHRINK: PICTURES}.get(wish.verb)
    unclear = None
    while True:
        try:
            items = finder.those(wish.what, kinds)
            break
        except Doubt as err:  # "byt namn på brevet till Till Anna": the one before was the one that parts them.
            parted = re.fullmatch(r"(.+)\s+(?:till|to|into|i|in)(?:\s+(.+))?", wish.what, re.I) if wish.where and wish.said else None
            unclear = unclear or err
            if not parted:
                raise unclear from None
            wish = replace(wish, what=parted[1], where=wish.said[wish.said.index(parted[1]) + len(parted[1]):].split(None, 1)[1])
    for words, end in ((wish.first, 0), (wish.last, None)):
        if words:
            more = finder.those(words, kinds, Path(items[0]).parent)
            items = [path for path in items if path not in more]
            items[:] = more + items if end == 0 else items + more
    items = [Path(path) for path in items]
    if len(items) > MANY:
        raise Doubt(T("Det är för många på en gång."))
    if any(path in (finder.home, *finder.home.parents) for path in items):
        raise Doubt(T("Hela hemmappen är för mycket på en gång."))
    return {BOOK: book, PACK: pack, UNPACK: unpack, MOVE: carry, COPY: carry, RENAME: rename, SHRINK: shrink, TRASH: trash}[wish.verb](wish, items, finder)


def spread(items, suffixes):
    """Folders as the files in them."""
    out = []
    for path in items:
        out += [one for one in below(path) if one.suffix.lower() in suffixes] if path.is_dir() else [path]
    return out


def book(wish, items, finder):
    texts = [path for path in items if path.suffix.lower() not in PICTURES]
    folders = [path for path in items if path.is_dir()]
    name = folders[0].name if folders else home_name(texts or items) if len(items) > 1 else items[0].stem
    items = spread(items, (*TEXTS, ".pdf"))
    if not items:
        raise Doubt(T("Det finns inget att göra en bok av där."))
    home = (folders[0] if folders else (texts or items)[0].parent)
    target = notes.free(home, notes.clean(wish.name or name), ".pdf")
    lines, rest = [], items
    if len(items) > 1 and items[0].suffix.lower() in PICTURES:
        lines.append(T("{name} ligger på första sidan.", name=items[0].stem))
        rest = items[1:]
    follow = said(rest)
    lines.append(T("{names} följer i ordning.", names=follow) if len(rest) > 1 or lines else T("{names} blir en PDF.", names=follow))
    words = "Boken heter {name} och läggs i {folder}." if len(items) > 1 else "Den heter {name} och läggs i {folder}."
    lines.append(T(words, name=target.name, folder=home.name))
    return Plan(BOOK, items, target, lines, T("Filerna själva ändras inte."))


def pack(wish, items, _finder):
    name = wish.name or (items[0].name if items[0].is_dir() else items[0].stem) if len(items) == 1 or wish.name else home_name(items)
    target = notes.free(items[0].parent, notes.clean(re.sub(r"\.zip$", "", name, flags=re.I)), ".zip")
    return Plan(PACK, items, target, [T("{names} packas ihop.", names=said(items)), T("Arkivet heter {name} och läggs i {folder}.", name=target.name, folder=target.parent.name)],
                T("Filerna själva ligger kvar."))


def unpack(_wish, items, _finder):
    if len(items) > 1:
        raise Doubt(T("Packa upp ett arkiv i taget."))
    import archives
    target = archives.free(items[0].parent, archives.name_of(items[0]))
    return Plan(UNPACK, items, target, [T("{name} packas upp.", name=items[0].name), T("Det som är i det läggs i {folder}.", folder=target.name)], T("Arkivet ligger kvar."))


def carry(wish, items, finder):
    if wish.verb == MOVE and search.fold(wish.where).strip() in ("papperskorgen", "trash", "the trash", "the bin"):
        return trash(wish, items, finder)
    place = finder.folder(wish.where)
    fresh = place is None
    if fresh:
        name = notes.clean(re.sub(r"^(?:(?:en|a)\s+(?:ny\s+|new\s+)?(?:mapp|folder)\s+(?:som\s+heter\s+|called\s+)?|mappen\s+|folder\s+)", "", bare(wish.where), flags=re.I))
        place = items[0].parent / name
    items = [path for path in items if path.parent != place] if wish.verb == MOVE else items
    if not items:
        raise Doubt(T("De ligger redan i {folder}.", folder=place.name))
    if any(place == path or path in place.parents for path in items):
        raise Doubt(T("En mapp kan inte placeras i sig själv."))
    taken = [path.name for path in items if (place / path.name).exists()]
    if taken:
        raise Doubt(T("Det finns redan en {name} i {folder}.", name=taken[0], folder=place.name))
    lines = [T("Mappen {folder} finns inte än och skapas i {parent}.", folder=place.name, parent=place.parent.name)] if fresh else []
    words = "{names} flyttas från {here} till {there}." if wish.verb == MOVE else "{names} kopieras från {here} till {there}."
    lines.append(T(words, names=said(items), here=items[0].parent.name, there=place.name))
    return Plan(wish.verb, items, place, lines, T("Inget skrivs över.") if wish.verb == MOVE else T("Filerna själva ligger kvar."), fresh=fresh)


def rename(wish, items, _finder):
    name = notes.clean(bare(wish.where))
    if len(items) == 1:
        path = items[0]
        end = "" if path.is_dir() or name.lower().endswith(path.suffix.lower()) else path.suffix
        if name + end == path.name:
            raise Doubt(T("Den heter redan så."))
        if (path.parent / (name + end)).exists():
            raise Doubt(T("Det finns redan en {name} i {folder}.", name=name + end, folder=path.parent.name))
        return Plan(RENAME, items, path.parent, [T("{old} får namnet {new}.", old=path.name, new=name + end)], T("Innehållet ändras inte."), [name + end])
    names = [f"{name} {n}{path.suffix}" for n, path in enumerate(items, 1)]
    taken = [new for new, path in zip(names, items) if (path.parent / new).exists() and path.parent / new not in items]
    if taken:
        raise Doubt(T("Det finns redan en {name} i {folder}.", name=taken[0], folder=items[0].parent.name))
    return Plan(RENAME, items, items[0].parent, [T("{names} får nya namn.", names=said(items)), T("De heter {first} till {last}, i samma ordning som nu.", first=Path(names[0]).stem, last=Path(names[-1]).stem)],
                T("Innehållet ändras inte."), names)


SMALLER = 1600  # Points across: good on a screen and in a letter.


def shrink(_wish, items, _finder):
    items = [path for path in spread(items, PICTURES) if path.suffix.lower() != ".svg"]
    if not items:
        raise Doubt(T("Det finns inga sådana filer i {folder}.", folder="–"))
    place = notes.free(items[0].parent, T("{name}, mindre", name=items[0].stem if len(items) == 1 else items[0].parent.name))
    return Plan(SHRINK, items, place, [T("{names} görs högst {n} punkter breda.", names=said(items), n=SMALLER) if len(items) > 1 else T("{names} görs högst {n} punkter bred.", names=said(items), n=SMALLER),
                                       T("De läggs i den nya mappen {folder}.", folder=place.name)], T("Originalen ändras inte."), fresh=True)


def trash(_wish, items, _finder):
    return Plan(TRASH, items, items[0].parent, [T("{names} läggs i Papperskorgen.", names=said(items)), T("Det ligger i {folder} nu.", folder=items[0].parent.name)], T("Det går att ta tillbaka därifrån."))


# ------------------------------------------------------------------ put in another way
FORM = {"type": "object", "properties": {
    "verb": {"type": "string", "enum": [*VERBS, "none"]}, **{name: {"type": "string"} for name in ("what", "where", "first", "last", "name")}},
    "required": ["verb", "what"]}
TASK = ("You sort a request about files into fields. Answer only with JSON. verb is one of: book (join texts and pictures into one PDF), pack (make a zip), "
        "unpack, move, copy, rename, shrink (make pictures smaller), trash, or none when it is not one of these. what: the files, in the words of the request, "
        "as a short list with commas, for example \"kapitel 1 till 3\" or \"alla bilder i Hämtat\". where: for move and copy the folder, for rename the new name. "
        "first and last: a file that is to lie first or last. name: what the result is to be called. Leave out what is not said. Copy words as they are, and never translate them.")
EXAMPLES = (("jag skulle vilja ha kapitlen 1, 2 och 3 som en enda bok där kartan kommer allra först", {"verb": "book", "what": "kapitel 1, 2 och 3", "first": "kartan"}),
            ("fotona från i somras ligger i Hämtat, kan de inte ligga i Bilder i stället", {"verb": "move", "what": "fotona i Hämtat", "where": "Bilder"}),
            ("kvittot ska vara kvar men behövs i Bokföring också", {"verb": "copy", "what": "kvittot", "where": "Bokföring"}),
            ("hunden.png heter fel, den heter Molly", {"verb": "rename", "what": "hunden.png", "where": "Molly"}),
            ("I need what is inside photos.rar", {"verb": "unpack", "what": "photos.rar"}),
            ("är det fint väder i dag", {"verb": "none", "what": ""}))


def by_model(client, model, text, cancelled=lambda: False):
    """The Wish a local model reads in the sentence. Words only, and only words that are in it."""
    talk = [{"role": "system", "content": TASK}]
    for words, answer in EXAMPLES:
        talk += [{"role": "user", "content": words}, {"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)}]
    answer = client.chat(model, [*talk, {"role": "user", "content": text[:400]}], cancelled=cancelled, limit=200, temperature=0, form=FORM)
    return checked(answer, text)


def checked(answer, text):
    """A Wish from the model's answer, or a Doubt: every word in it has to have been written by the person."""
    try:
        found = json.loads(answer)
        fields = {name: str(found.get(name) or "") for name in ("verb", "what", "where", "first", "last", "name")}
    except (ValueError, AttributeError) as err:
        raise Doubt(T("Jag förstår inte. Skriv det på ett annat sätt.")) from err
    written = set().union(*map(forms, pieces(text))) | {"och", "and", "till", "to", "i", "in"}
    invented = [part for name in ("what", "where", "first", "last", "name") for part in pieces(fields[name]) if not forms(part) & written]
    if fields["verb"] not in VERBS or not fields["what"].strip() or invented:
        raise Doubt(T("Jag förstår inte. Skriv det på ett annat sätt."))
    wish = Wish(**fields)
    if wish.verb in (MOVE, COPY, RENAME) and not wish.where:
        raise Doubt(T("Vart? Skriv till exempel: flytta {what} till Bilder", what=wish.what))
    return replace(wish, what=wish.what.strip())
