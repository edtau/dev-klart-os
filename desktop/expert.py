"""KLART-hjälpen: a small local AI that knows KLART OS, Debian 13 and this very computer.

A small model knows a little about everything and invents the rest. Here it gets three things
with every question, so it answers from facts instead:

  1. KLART's own documentation and a knowledge base about Debian 13 (docs/kunskap/debian.md),
     searched with BM25 for the few sections the question is about.
  2. Facts read from this computer when the question is asked: KLART's version, Debian's, the
     desktop, the hardware, the package sources, whether apt has its lists, failed services.
  3. The --help text of the commands the question names (apt, systemctl, nmcli …).

All of it stays on the computer, like the rest of KLART's AI. The model only writes: it cannot run
anything, and a command in its answer is run by the person, in the terminal.

  klart fråga "Hur uppdaterar jag KLART?"     the answer in the terminal
  klart fråga --underlag "…"                  only what the model would be given
  klart fråga --prov                          the built-in questions: right facts, and time
"""
from dataclasses import dataclass
import math
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time

from lang import T

HERE = Path(__file__).resolve().parent
# In the package: /usr/share/klart/kunskap (scripts/desktop-deb). From the source tree: the repository.
SHIPPED = HERE / "kunskap"
SOURCE = HERE.parent
DOCS = ("README.md", "docs/UPPDATERING.md", "docs/INSTALLERA.md", "docs/AI.md", "docs/FLUTTER.md", "docs/UNITY.md",
        "docs/BEGRANSNINGAR.md", "docs/ANTECKNINGAR.md", "docs/GRANSSNITT.md", "docs/FARGTEMAN.md",
        "docs/kunskap/debian.md")
LIMIT = 1600         # Characters of documentation per question: a small model on a processor
PIECE = 900          # reads about 30 words a second, so less is faster and stays on topic.
LINES = 8            # Of each section found, the lines the question is about.
HELP_LIMIT = 900
# Commands whose --help is read when the question names them: only ones where --help is harmless.
HELPFUL = ("apt", "apt-get", "apt-cache", "dpkg", "systemctl", "journalctl", "nmcli", "ip", "lsblk", "df",
           "findmnt", "wpctl", "bluetoothctl", "lspci", "lsusb", "timedatectl", "localectl", "resolvectl",
           "udisksctl", "ollama", "klart-update", "klart-flutter", "flatpak")
STOP = frozenset("""
att och i en ett det som på är av för med till den har de inte om så jag du vi ni han hon man kan ska vill
hur vad var när varför vilken vilket vilka min mitt mina din ditt dina sin sitt sina från eller men också
bara får fick göra gör gjorde finns blir mig dig sig oss er här där nu då ja nej något några någon alla
the a an to of and or in on is are it how what why where when which do does can i my me you your for with
open change make turn set get use want need should would there please from this that between
""".split())


@dataclass
class Piece:
    source: str   # "UPPDATERING", "debian", "KLART"
    title: str
    text: str
    also: str = ""  # Other words it is found by, never shown.


# --------------------------------------------------------------------------------- knowledge

ENDINGS = ("arna", "erna", "orna", "ande", "ende", "heten", "het", "en", "et", "er", "ar", "or", "na", "an", "s")


def stem(word):
    """A Swedish word without its common ending: låser and lås, skärmen and skärm, backar and
    backa meet."""
    for ending in ENDINGS:
        if word.endswith(ending) and len(word) - len(ending) >= 3:
            return word[:-len(ending)]
    if word.endswith("a") and len(word) >= 5:  # The infinitive: backa, installera.
        return word[:-1]
    return word


def variants(text):
    """Each word with its forms: itself, its stem and for long words its first six letters.
    uppdatera, uppdateringar and uppdaterad meet as "uppdat", which plain word matching would
    keep apart in Swedish."""
    groups = []
    for word in re.findall(r"[a-zåäöéü0-9][a-zåäöéü0-9+_.-]*[a-zåäöéü0-9+]|[a-zåäöéü0-9]", text.lower()):
        if word in STOP:
            continue
        forms = [word]
        if re.search(r"[-_.]", word):  # klart-update also as klart and update.
            groups += [(part,) for part in re.split(r"[-_.]+", word) if len(part) > 1 and part not in STOP]
        if word.isalpha():
            forms.append(stem(word))
            if len(word) >= 7:
                forms.append(word[:6])
        groups.append(tuple(dict.fromkeys(forms)))
    return groups


def words(text):
    return [form for forms in variants(text) for form in forms]


def sections(text, source):
    """Markdown cut at its headings, outside code blocks, into pieces a small model can read."""
    pieces, title, body, fence = [], source, [], False

    def flush():
        joined = "\n".join(body).strip()
        while joined:
            cut = joined[:PIECE]
            if len(joined) > PIECE + PIECE // 3:  # A short tail stays with its piece, not on its own.
                stop = cut.rfind("\n")
                if stop <= PIECE // 2:  # One long line: cut it between two sentences instead.
                    stop = cut.rfind(". ") + 1
                cut = cut[:stop] if stop > PIECE // 2 else cut
            else:
                cut = joined
            pieces.append(Piece(source, title, cut.strip()))
            joined = joined[len(cut):].strip()
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
        heading = not fence and re.match(r"#{1,4} +(.+)", line)
        if heading:
            flush()
            title, body = heading.group(1).strip(), []
        else:
            body.append(line)
    flush()
    return [p for p in pieces if len(p.text) > 20]


def klart_facts():
    """What KLART's own modules know, so the knowledge never falls behind the code: every key,
    every program in Program and the AI's modes."""
    pieces = []
    import lang
    spoken = lang.current()
    try:
        import shortcuts
        lang.use("sv")  # The knowledge is Swedish; the window goes on in its own language below.
        # One piece per key: a question about one thing ("hur låser jag?") finds its one line,
        # which a long list of every key would bury.
        for title, rows in shortcuts.sections():
            for key, what in rows:
                pieces.append(Piece("KLART", f"Kortkommando, {title}", f"{key}: {what}"))
    except Exception:  # noqa: BLE001 - the help still works without the key list.
        pass
    finally:
        lang.use(spoken)
    try:
        import catalog
        names = {key: sv for key, sv, _en in catalog.CATEGORIES}
        for key, sv in names.items():
            offers = [o for o in catalog.STORE if o.category == key]
            if offers:
                pieces.append(Piece("KLART", f"Program att installera: {sv}",
                                    f"Utforskaren → Program → {sv}:\n" +
                                    "\n".join(f"- {o.name}: {o.sv}" for o in offers)))
    except Exception:  # noqa: BLE001
        pass
    try:
        import ai
        pieces.append(Piece("KLART", "AI i KLART", "AI-fönstret (Super + A) har lägena " +
                            ", ".join(f"{title} ({ai.GUIDE.get(key, '')})" for key, (title, _s) in ai.MODES.items()) +
                            ". Modellerna körs på datorn med Ollama och hämtas en gång."))
    except Exception:  # noqa: BLE001
        pass
    return pieces


def in_other_words():
    """The keys, and where each setting is, in the window's own language when that is not Swedish: an
    English question finds nothing in Swedish knowledge but the words the two share."""
    import lang
    spoken = lang.current()
    if spoken == "sv":
        return []
    pieces = []
    try:
        import entries
        import shortcuts
        items = entries.items((), spoken)
        also = {item.title: item.also + " ".join(item.called) for item in items}  # As Sök knows them.
        for title, rows in shortcuts.sections():
            pieces += [Piece(spoken, title, f"{key}: {what}", also.get(what.split(" ")[0].strip(",:"), "")) for key, what in rows]
        for item in items:
            if item.command[:2] == ("klart", "settings") and len(item.command) > 2:
                way = " → ".join([T("Inställningar"), *(T(part) for part in item.command[2:])])
                pieces.append(Piece(spoken, item.title, f"{item.title}: {way}", also[item.title]))
            elif item.command[0] == "klart" and len(item.command) == 2 and item.note:
                pieces.append(Piece(spoken, item.title, f"{item.title}: {item.note}", also[item.title]))
    except Exception:  # noqa: BLE001 - the help still works with the Swedish knowledge alone.
        pass
    return pieces


def knowledge():
    """Every piece the help can search: KLART's documents, Debian's knowledge base, KLART's facts."""
    pieces = []
    for name in DOCS:
        for folder in (SHIPPED, SOURCE):
            path = folder / (Path(name).name if folder == SHIPPED else name)
            if path.is_file():
                source = "debian" if name.endswith("debian.md") else Path(name).stem
                pieces += sections(path.read_text(errors="replace"), source)
                break
    return pieces + klart_facts() + in_other_words()


class Index:
    """BM25 over the pieces: enough to find the three sections a question is about, in a few
    milliseconds, with no extra model to download."""

    def __init__(self, pieces, k1=1.4, b=0.5):
        self.pieces, self.k1, self.b = pieces, k1, b
        self.docs = [words(p.title + " " + p.title + " " + p.text + " " + p.also) for p in pieces]  # Titles count twice.
        self.average = sum(map(len, self.docs)) / max(len(self.docs), 1)
        df = {}
        for doc in self.docs:
            for word in set(doc):
                df[word] = df.get(word, 0) + 1
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}

    def search(self, question, k=3):
        """Each word of the question counts once, by its best form: "skärmen" is one word even
        though skärmen, skärm and skärme all match."""
        groups = list(dict.fromkeys(variants(question)))
        scored = []
        for piece, doc in zip(self.pieces, self.docs):
            counts = {}
            for word in doc:
                counts[word] = counts.get(word, 0) + 1
            norm = self.k1 * (1 - self.b + self.b * len(doc) / self.average)
            score = 0.0
            for forms in groups:
                score += max((self.idf[w] * counts[w] * (self.k1 + 1) / (counts[w] + norm)
                              for w in forms if w in counts), default=0.0)
            if score:
                scored.append((score, piece))
        scored.sort(key=lambda s: -s[0])
        return [piece for _score, piece in scored[:k]]


# ----------------------------------------------------------------------------- this computer

def _out(run, argv, timeout=3):
    try:
        done = run(argv, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def sources(root=Path("/")):
    """The package sources apt uses: suite and components, from both file formats."""
    found = []
    folder = root / "etc/apt"
    files = [folder / "sources.list", *sorted((folder / "sources.list.d").glob("*.list")),
             *sorted((folder / "sources.list.d").glob("*.sources"))]
    for path in files:
        try:
            text = path.read_text(errors="replace")
        except OSError:
            continue
        if path.suffix == ".sources":
            for stanza in re.split(r"\n\s*\n", text):
                fields = dict(re.findall(r"^(\w[\w-]*):\s*(.+)$", stanza, re.M))
                if fields.get("Enabled", "yes").lower() != "no" and "Suites" in fields:
                    found.append(f"{fields['Suites']} ({fields.get('Components', '')})")
        else:
            for line in text.splitlines():
                parts = line.split("#", 1)[0].split()
                if len(parts) >= 3 and parts[0] == "deb":
                    rest = [p for p in parts[1:] if not p.startswith("[")]
                    if len(rest) >= 2:
                        found.append(f"{rest[1]} ({' '.join(rest[2:])})")
    return list(dict.fromkeys(found))


def computer(run=subprocess.run, root=Path("/"), env=os.environ):
    """Facts about this computer, read now. Nothing personal: no names of people, files or networks."""
    lines = []
    version = _out(run, ["dpkg-query", "-W", "-f=${Version}", "klart-desktop"])
    if version:
        lines.append(f"KLART OS: klart-desktop {version}")
    try:
        # The base system's own file: /etc/os-release says KLART OS (packaging/namn).
        release = dict(re.findall(r'^(\w+)="?([^"\n]*)"?$', (root / "usr/lib/os-release").read_text(), re.M))
        lines.append(f"Bygger på: {release.get('PRETTY_NAME', 'Debian')}")
    except OSError:
        pass
    lines.append(f"Kärna: {platform.release()}")
    desktop = env.get("XDG_CURRENT_DESKTOP", "")
    if desktop:
        lines.append(f"Skrivbord: {desktop}" + (" (frostat glas)" if desktop == "wayfire" else " (utan glas)"))
    if (root / "run/live/medium").is_dir():
        lines.append("Livesystem från USB: inget sparas vid omstart, och installation görs med Installera KLART OS.")
    try:
        import ai
        hw = ai.read_hardware(root / "proc", root / "sys")
        gpus = ", ".join(maker for maker, _card, _mem in hw.gpus) or "ingen hittad"
        lines.append(f"Dator: {hw.cpu or 'processor'}, {hw.cores} kärnor, {hw.ram_gb:g} GB minne, "
                     f"grafik {gpus}, {hw.free_gb:g} GB ledigt i hemmappen")
    except Exception:  # noqa: BLE001
        pass
    found = sources(root)
    if found:
        lines.append("Paketkällor: " + "; ".join(found[:5]))
    lists = root / "var/lib/apt/lists"
    if not any(lists.glob("*_Packages")) and not any(lists.glob("*_Packages.*")):
        lines.append("Paketlistor: saknas. Kör sudo apt update innan något installeras.")
    failed = _out(run, ["systemctl", "--failed", "--no-legend", "--plain"])
    units = [line.split()[0] for line in failed.splitlines() if line.split()]
    lines.append("Misslyckade tjänster: " + (", ".join(units[:5]) if units else "inga"))
    if (root / "run/reboot-required").exists():
        lines.append("Omstart behövs efter en uppdatering.")
    status = _out(run, ["/usr/sbin/klart-update", "status"]) if (root / "usr/sbin/klart-update").exists() else ""
    if status:
        lines.append("KLART-uppdatering: " + "; ".join(status.splitlines()[1:4]))
    return lines


def named_commands(question):
    words_in = set(re.findall(r"[a-z][a-z0-9-]+", question.lower()))
    return [c for c in HELPFUL if c in words_in][:2]


def helps(question, run=subprocess.run, which=shutil.which):
    """The --help of up to two commands the question names, cut short."""
    found = []
    for command in named_commands(question):
        if not which(command):
            found.append(f"$ {command}: finns inte på datorn.")
            continue
        text = _out(run, [command, "--help"], timeout=4)
        if text:
            found.append(f"$ {command} --help\n" + "\n".join(text.splitlines()[:30])[:HELP_LIMIT // 2])
    return "\n\n".join(found)


# ----------------------------------------------------------------------------------- prompt

# Short and plain: the smallest model follows a few clear rules better than many. The sources are
# shown by the window itself (sources()), so the model does not have to name them.
SYSTEM = (
    "Du är KLART-hjälpen för KLART OS, som bygger på Debian 13. Svara kort, på samma språk som frågan. "
    "Använd bara underlaget mellan <<< och >>>: skriv av kommandon och tangenter exakt som de står där. "
    "Står svaret inte i underlaget, säg att du inte vet. Hitta aldrig på kommandon, menyer eller inställningar. "
    "Kalla systemet KLART OS i svaret. "
    "Lägg kommandon i ett kodblock. Varna före kommandon som raderar filer eller diskar. "
    "Du kan inte köra något själv: personen gör det i terminalen."
)

_INDEX = {}  # The window's language: its index.


def index():
    import lang
    spoken = lang.current()
    if spoken not in _INDEX:
        _INDEX[spoken] = Index(knowledge())
    return _INDEX[spoken]


def focus(piece, question, keep=LINES):
    """The lines of a section the question is about, in their own order: "hur låser jag" gets
    the line with Super + L, not the whole list. A section none of whose lines match keeps its start."""
    groups = list(dict.fromkeys(variants(question)))
    lines = [line for line in piece.text.splitlines() if line.strip() and not line.strip().startswith("```")]
    scored = []
    for n, line in enumerate(lines):
        forms = set(words(line))
        hits = sum(1 for group in groups if forms & set(group))
        if hits:
            scored.append((hits, n))
    chosen = sorted(n for _hits, n in sorted(scored, key=lambda s: (-s[0], s[1]))[:keep]) or range(min(keep, len(lines)))
    return "\n".join(lines[n] for n in chosen)


def material(question, run=subprocess.run, which=shutil.which, root=Path("/"), env=os.environ, found=None):
    """Everything the model gets with the question, short enough for a small model. The best
    section comes last, nearest the question, where a small model looks hardest."""
    facts = computer(run, root, env)
    pieces = index().search(question) if found is None else found
    parts = ["Fakta om datorn:\n" + "\n".join(f"- {line}" for line in facts)]
    helped = helps(question, run, which)
    if helped:
        parts.append(helped)
    budget, texts = LIMIT, []
    for piece in pieces:
        text = focus(piece, question)[:budget]
        if not text:
            break
        texts.append(f"{piece.title}:\n{text}")
        budget -= len(text)
    parts += reversed(texts)
    return "\n\n".join(parts)


NAMES = {"README": "Om KLART", "UPPDATERING": "Uppdatering", "INSTALLERA": "Installera", "AI": "AI",
         "FLUTTER": "Flutter", "UNITY": "Unity", "BEGRANSNINGAR": "Begränsningar", "ANTECKNINGAR": "Anteckningar",
         "GRANSSNITT": "Gränssnitt", "FARGTEMAN": "Färgteman", "debian": "Systemet", "KLART": "KLART:s tangenter och program"}


def tidy(line):
    """A line of Markdown as plain text: a table row as "Uppdatera nu: sudo klart-update apply"."""
    line = line.strip()
    if line.startswith("|") and set(line) <= set("|-: "):
        return ""
    if line.startswith("|"):
        cells = [c.strip() for c in line.strip("|").split("|") if c.strip()]
        line = ": ".join(cells[:2]) if len(cells) > 1 else (cells[0] if cells else "")
    return re.sub(r"\*\*(.+?)\*\*", r"\1", line)


CODE = re.compile(r"`[^`]+`|\b(Super|Ctrl|Alt) \+|→")


SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÅÄÖ`])")


def line_score(line, groups, idf):
    """How much one line answers the question, by its best sentence, and the text to show: the
    line, or only that sentence when the line is long. Rare words count most, a long sentence
    counts a little less, and one that holds a command, a key or a menu path counts more, since
    that is what a how-question wants."""
    best, shown = 0, line
    sentences = SENTENCE.split(line)
    for sentence in sentences:
        found = words(sentence)
        forms = set(found)
        score = sum(max((idf.get(w, 0) for w in group if w in forms), default=0) for group in groups)
        score /= 1 + max(0, len(found) - 20) / 20
        score *= 1.5 if score and CODE.search(sentence) else 1
        if score > best:
            best, shown = score, sentence
    return best, (line if len(sentences) <= 2 else shown)


KEY = re.compile(r"\b(?:Super|Ctrl|Alt|Shift)(?: \+ (?:[A-ZÅÄÖ0-9]\w*|[←→↑↓]|F\d+))+")


def shown(question, found=None):
    """KLART's own lines under the answer, in the window's language. The knowledge is written in
    Swedish, so in English its own keys and settings come whole, and of the rest only what reads the
    same in both: commands and keys."""
    import lang
    found = index().search(question, k=5) if found is None else found
    text = quick(question, found)
    if lang.current() == "sv":
        return text
    lines = ["- " + piece.text for piece in found[:3] if piece.source == lang.current()]
    said = "\n".join(lines)
    for line in text.splitlines()[1:]:
        if line.endswith(":") and not line.startswith("- "):
            continue  # Said, or a heading from the Swedish knowledge.
        parts = [part for part in dict.fromkeys(re.findall(r"`[^`]+`", line) or KEY.findall(line)) if part not in said]
        if parts:
            lines.append("- " + ", ".join(parts))
    return "\n".join([lang.T("Ur KLART:s dokumentation:")] + lines) if lines else ""


def logical(text):
    """Markdown lines with hard-wrapped paragraphs and list items joined, so each is one thought."""
    out, blank = [], True
    for line in text.splitlines():
        bare = line.strip()
        if not bare or bare.startswith("```"):
            blank = True
            continue
        starts = blank or re.match(r"([-*|>]|\d+\.)\s", bare) or bare.startswith("|")
        if starts or not out:
            out.append(bare)
        else:
            out[-1] += " " + bare
        blank = False
    return out


def quick(question, found=None, keep=4):
    """The lines that answer the question best, word for word, from at most two sections: shown
    under the model's own words, so the right command is there even when a small model gets it
    wrong."""
    found = index().search(question, k=5) if found is None else found
    groups = list(dict.fromkeys(variants(question)))
    idf = index().idf
    lines = []
    for rank, piece in enumerate(found):
        plain = [line for line in logical(piece.text) if tidy(line)]
        for n, line in enumerate(plain):
            if n == len(plain) - 1 and len(piece.text) > PIECE * 0.9 and not re.search(r"[.:`)]$", line):
                line += " …"  # The piece was cut in the middle of this line.
            score, shown = line_score(line, groups, idf)
            if score > 0:
                lines.append((score, rank, n, shown))
    if not lines:
        return ""
    lines.sort(key=lambda e: (-e[0], e[1]))
    top, first = lines[0][0], lines[0][1]
    chosen = [e for e in lines if e[0] >= (top / 2 if e[1] == first else top * 0.7)]
    out, seen = [], set()
    for rank in list(dict.fromkeys(e[1] for e in chosen))[:2]:
        mine = [tidy(e[3]) for e in sorted((e for e in chosen if e[1] == rank), key=lambda e: e[2])[:keep]]
        mine = [line for line in mine if line.lstrip("- ")[:12] not in seen]
        if not mine:
            continue
        seen.update(line.lstrip("- ")[:12] for line in mine)
        piece = found[rank]
        out.append(f"{NAMES.get(piece.source, piece.source)} · {piece.title}:")
        out += [line if re.match(r"(- |\d+\. )", line) else "- " + line for line in mine]
    return "\n".join(out)


def prompt(question, **kw):
    return f"<<<\n{material(question, **kw)}\n>>>\n\n{T('Fråga')}: {question}"


def conversation(turns):
    """For the AI window's Datorn mode: the latest question with its material, the earlier ones
    as asked, so the thread stays short enough for a small model."""
    messages = [{"role": "system", "content": T(SYSTEM)}]
    for n, turn in enumerate(turns):
        last = n == len(turns) - 1
        if turn["role"] == "user":
            question = turn.get("question") or turn.get("content", "")
            messages.append({"role": "user", "content": prompt(question) if last else question})
        else:
            messages.append({"role": "assistant", "content": turn.get("content", "")[:1200]})
    return messages


# ------------------------------------------------------------------------------- the trial

# Questions with facts a right answer contains (any of each group). For --prov on the computer
# and for tests of the search: each question's best section must be among those it finds.
TRIAL = (
    ("Hur uppdaterar jag KLART nu?", (("klart-update apply",),), "UPPDATERING"),
    ("apt säger Unable to locate package git, vad gör jag?", (("apt update",),), "debian"),
    ("Hur ansluter jag till Wi-Fi från terminalen?", (("nmcli", "nmtui"),), "debian"),
    ("Vilken tjänst har misslyckats och hur ser jag loggen?", (("journalctl",), ("systemctl",)), "debian"),
    ("Hur installerar jag NVIDIAs egen drivrutin?", (("nvidia-driver",), ("non-free",)), "debian"),
    ("Hur gör jag en Android-app i Flutter?", (("klart-flutter",),), "FLUTTER"),
    ("Hur låser jag skärmen?", (("super + l",),), "KLART"),
    ("Hur ser jag hur mycket diskutrymme som är ledigt?", (("df -h",),), "debian"),
    ("Hur stänger jag av det frostade glaset?", (("frostat glas",),), "debian"),
    ("Hur backar jag en uppdatering av KLART?", (("klart-update rollback",),), "UPPDATERING"),
)


def found_for(question, k=3):
    return index().search(question, k)


def trial(client=None, model=None, out=print):
    """Ask the trial questions and count the facts in the answers, with the time each took."""
    import ai
    client = client or ai.Ollama()
    right = with_lines = 0
    for question, groups, _source in TRIAL:
        started = time.monotonic()
        answer = client.chat(model, [{"role": "system", "content": T(SYSTEM)},
                                     {"role": "user", "content": prompt(question)}], temperature=0.2, limit=400)
        seconds = time.monotonic() - started
        ok = all(any(word in answer.lower() for word in group) for group in groups)
        shown = (answer + "\n" + quick(question)).lower()
        right += ok
        with_lines += all(any(word in shown for word in group) for group in groups)
        out(f"{'RÄTT' if ok else 'FEL '} {seconds:5.1f} s  {question}")
        if not ok:
            out("       " + " ".join(answer.split())[:220])
    out(f"{right} av {len(TRIAL)} rätt med {model}")
    out(f"{with_lines} av {len(TRIAL)} rätt med KLART:s egna rader under svaret")
    return right


def chosen_model():
    import ai
    try:
        import json
        prefs = json.loads((Path.home() / ".config/klart/preferences.json").read_text())
    except (OSError, ValueError):
        prefs = {}
    return ai.model_for("skriva", prefs, ai.recommend(ai.read_hardware()))


def main(argv):
    import ai
    import lang
    try:  # In the desktop's language, as the AI window.
        from model import Preferences
        import xdg
        lang.use(Preferences(xdg.preferences()).values["language"])
    except (ImportError, OSError, KeyError, ValueError):
        pass
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.split("\n\n")[-1].strip())
        return 0
    if argv[0] == "--underlag":
        print(prompt(" ".join(argv[1:])))
        return 0
    question = " ".join(argv)
    if argv[0] != "--prov":
        lines = shown(question)
        if lines:  # At once, before the AI has even started: it takes a minute on an old processor.
            print(lines + "\n", flush=True)
    client = ai.Ollama()
    try:
        ai.start(client)
    except ai.Unavailable as err:
        print(err)
        return 1
    model = chosen_model()
    if not client.has(model):
        print(lang.T("Modellen {model} finns inte på datorn. Hämta den i AI-fönstret (Super + A).", model=model))
        return 1
    if argv[0] == "--prov":
        return 0 if trial(client, model) == len(TRIAL) else 1
    client.chat(model, [{"role": "system", "content": T(SYSTEM)}, {"role": "user", "content": prompt(question)}],
                lambda piece: print(piece, end="", flush=True), temperature=0.2)
    print()
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    sys.exit(main(sys.argv[1:]))
