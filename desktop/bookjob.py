"""A book read through by the local AI while nobody is there: one at a time, for as many nights as it takes.

The work is a process of its own (klart-ai bok), so windows can be closed meanwhile. After every few paragraphs
what was found is saved, and a computer that is turned off goes on where it was. Everything is kept by what a
paragraph says and not by where it stands: the writer may go on writing in the book, and only what is new is read.
Nothing is ever written in the book itself. What the writer says yes to goes into a copy beside it. No GTK here.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

import ai
import create
from lang import T
import manuscript
from manuscript import Trouble
import proof
import xdg

UNIT = "klart-bok"
TRIES, REST = 3, 30  # Times more that a reading is asked for when Ollama does not answer, and seconds between them.
# Letters a second on an older processor, until this computer has shown its own: measured in bokprov.yml on two
# cores without AVX2. The memory sets the pace there, so more cores are not counted on.
PACE = {"gemma4:e2b": 26, "gemma4:e4b": 13.5, "gemma4:12b": 5}


def place():
    return Path(os.environ.get("KLART_BOK") or xdg.state() / "klart/bok")


def load(name, default=None):
    try:
        return json.loads((place() / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def keep(name, data):
    folder = place()
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    text = json.dumps(data, ensure_ascii=False)
    handle, temporary = tempfile.mkstemp(dir=folder, prefix=".")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        out.write(text)
    os.replace(temporary, folder / name)


def key(text):
    return hashlib.sha256(text.strip().encode()).hexdigest()[:20]


class Job:
    """What is asked for and what has come of it: jobb.json, written by the work, and svar.json, by the writer."""

    def __init__(self, data):
        self.data = data

    @classmethod
    def latest(cls):
        data = load("jobb.json")
        return cls(data) if isinstance(data, dict) and data.get("book") else None

    @classmethod
    def new(cls, book, chapter, model, language="sv"):
        """chapter is "" for the whole book, else the chapter's title. An earlier job is forgotten."""
        if alive():
            raise Trouble(T("En bok läses redan. Vänta tills den är klar eller avbryt den."))
        for name in ("svar.json", "paus", "sedd"):
            (place() / name).unlink(missing_ok=True)
        job = cls({"book": str(Path(book).resolve()), "chapter": chapter, "model": model, "language": language, "found": [], "read": [],
                   "letters": 0, "seconds": 0, "left": None, "part": 0, "now": "", "over": False, "trouble": ""})
        job.save()
        return job

    def save(self):
        keep("jobb.json", self.data)

    def __getattr__(self, name):
        try:
            return self.__dict__["data"][name]
        except KeyError:
            raise AttributeError(name) from None

    @property
    def title(self):
        return Path(self.book).stem

    def count(self):
        return sum(len(part["changes"]) for part in self.found)


def part_of(book, chapter):
    """(first, after the last) paragraph of a chapter, by its title."""
    if not chapter:
        return 0, len(book.paragraphs)
    for title, first, last in book.chapters():
        if title == chapter:
            return first, last
    raise Trouble(T("Kapitlet {name} finns inte längre i boken.", name=chapter))


def language(text):
    """The language a book is written in, by its small words. The person's own may be another."""
    words = re.findall(r"\b(?:the|and|was|of|to|och|att|det|var|som)\b", text[:20000].lower())
    return "en" if sum(word in ("the", "and", "was", "of", "to") for word in words) > len(words) / 2 else "sv"


# ---------------------------------------------------------------- how long it takes
def pace(model):
    """Letters a second: what this computer did last time, else what its processor ought to do."""
    known = (load("takt.json") or {}).get(model)
    if isinstance(known, (int, float)) and known > 0:
        return known
    return PACE.get(model, 10) * (1.2 * (create.cores() / 2) ** .5 if ai.read_hardware().avx2 else 1)


def seconds(letters, model):
    return letters / pace(model)


# ---------------------------------------------------------------- the process
def alive():
    """Whether the work goes on right now: it holds the lock for as long as it lives."""
    try:
        with open(place() / "lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return False
    except BlockingIOError:
        return True
    except OSError:
        return False


def start(run=subprocess.run, spawn=subprocess.Popen):
    """The work on its own, in the person's own systemd where there is one."""
    (place() / "paus").unlink(missing_ok=True)
    command = [shutil.which("klart-ai") or "klart-ai", "bok", "fortsatt"]
    asked = ["systemd-run", "--user", "--collect", "--quiet", f"--unit={UNIT}", "--property=Nice=10"]
    asked += [f"--setenv={name}={os.environ[name]}" for name in
              ("LANGUAGE", "KLART_SHARE", "KLART_BOK", "OLLAMA_HOST", "WAYLAND_DISPLAY", "XDG_CURRENT_DESKTOP") if os.environ.get(name)]
    try:
        if run([*asked, *command], capture_output=True, timeout=20).returncode == 0:
            return
    except (OSError, subprocess.TimeoutExpired):
        pass
    spawn(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def pause():
    """The work stops within a few words, and waits until it is asked for again."""
    place().mkdir(parents=True, exist_ok=True, mode=0o700)
    (place() / "paus").touch()


def paused():
    return (place() / "paus").exists()


def unfinished():
    """A job that was under way when the computer was turned off: it goes on by itself."""
    job = Job.latest()
    return bool(job and not job.over and not job.trouble and not paused() and not alive())


def seen(now=None):
    """Whether the writer has looked at a finished job. seen(True) says so: nothing is said about it then."""
    if now and place().is_dir():
        (place() / "sedd").touch()
    return (place() / "sedd").exists()


def forget():
    for name in ("jobb.json", "svar.json", "paus", "sedd"):
        (place() / name).unlink(missing_ok=True)


def work(client=None, told=lambda job: None, clock=time.monotonic, gpu=True, rest=time.sleep):
    """Read what is left of the job. Returns it when there is no more to read, or it was paused."""
    place().mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(place() / "lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Trouble(T("En bok läses redan. Vänta tills den är klar eller avbryt den.")) from None
        job = Job.latest()
        if not job:
            raise Trouble(T("Ingen bok väntar på att läsas."))
        try:
            _work(job, client or ai.Ollama(), told, clock, gpu, rest)
        except (Trouble, ai.Unavailable) as err:
            job.data["trouble"] = str(err)
            job.save()
            raise
        return job


def _work(job, client, told, clock, gpu, rest):
    job.data["trouble"] = ""
    ai.start(client)
    book = manuscript.Manuscript(job.book)
    first, last = part_of(book, job.chapter)
    chapters, names = book.chapters(), proof.names("\n".join(book.paragraphs))
    known = set(job.read)
    left = [index for index in range(first, last) if proof.worth(book.paragraphs[index]) and key(book.paragraphs[index]) not in known]
    total = sum(len(text) for text in book.paragraphs[first:last] if proof.worth(text)) or 1
    waiting = sum(len(book.paragraphs[index]) for index in left)

    def chapter(index):
        return next((title for title, start, end in chapters if start <= index < end), "")

    def chat(messages):
        for left in range(TRIES, -1, -1):
            try:
                text = client.chat(job.model, messages, temperature=0, gpu=gpu, limit=proof.ROOM, cancelled=paused)
                break
            except ai.Unavailable:  # Something else took its memory, or it was updated. The night is not over for that.
                if not left or paused():
                    raise
                rest(REST)
                ai.start(client)
        if paused():
            raise Paused
        return text
    speed = pace(job.model)
    for together in proof.readings([book.paragraphs[index] if index in set(left) else "" for index in range(len(book.paragraphs))]):
        job.data.update(part=round(1 - waiting / total, 4), left=round(waiting / speed), now=chapter(together[0]))
        job.save()
        told(job)
        begun = clock()
        try:
            found = proof.read(book.paragraphs, together, chat, job.language, names)
        except Paused:
            return
        letters = sum(len(book.paragraphs[index]) for index in together)
        for index in together:
            changes = [change for change in found.get(index, ()) if book.fits(index, change)]
            if changes and key(book.paragraphs[index]) not in known:
                job.data["found"].append({"text": book.paragraphs[index], "chapter": chapter(index), "changes": [[c.start, c.end, c.old, c.new] for c in changes]})
            known.add(key(book.paragraphs[index]))
        job.data["read"] = sorted(known)
        job.data["letters"] += letters
        job.data["seconds"] += max(.001, clock() - begun)
        waiting -= letters
        if job.data["letters"] > 3 * proof.ROOM:  # The first answer also loads the model.
            speed = job.data["letters"] / job.data["seconds"]
            keep("takt.json", {**(load("takt.json") or {}), job.model: round(speed, 2)})
    (place() / "sedd").unlink(missing_ok=True)
    job.data.update(part=1, left=0, over=True, now="")
    job.save()
    told(job)


class Paused(Exception):
    pass


# ---------------------------------------------------------------- what the writer says
class Answers:
    """Yes, no, the writer's own words or nothing yet to each suggestion, in the order of the book as it was read."""

    def __init__(self, job):
        self.job, self.said = job, load("svar.json") or {}

    def all(self):
        """[(name, part, change), ...]"""
        return [(f"{key(part['text'])}:{number}", part, proof.Change(*change)) for part in self.job.found
                for number, change in enumerate(part["changes"])]

    def say(self, name, answer):
        self.said[name] = answer
        keep("svar.json", self.said)

    def taken(self):
        return sum(1 for name, _part, _change in self.all() if self.said.get(name) not in (None, False))

    def waiting(self):
        return [name for name, _part, _change in self.all() if name not in self.said]


def copy_name(book):
    """Boken rättad.odt beside the book, with a number when there is one already."""
    book = Path(book)
    for number in range(1, 1000):
        path = book.with_name(f"{book.stem} {T('rättad')}{f' {number}' if number > 1 else ''}{book.suffix}")
        if not path.exists():
            return path
    raise Trouble(T("{name} kunde inte sparas.", name=book.name))


def save(job, dest=None):
    """(path, lost): the book as it stands now with every yes in it. What has no answer is left as a tracked change
    for Writer to ask about. lost is how many lay in paragraphs the writer has changed since they were read."""
    book, answers = manuscript.Manuscript(job.book), Answers(job)
    where = {}
    for index, text in enumerate(book.paragraphs):
        where.setdefault(text, []).append(index)
    edits, lost = {}, 0
    for name, part, change in answers.all():
        answer = answers.said.get(name)
        if answer is False:
            continue
        if isinstance(answer, str):
            change = proof.Change(change.start, change.end, change.old, answer)
        if part["text"] not in where:
            lost += 1
        for index in where.get(part["text"], ()):
            edits.setdefault(index, []).append((change, answer is None))
    try:
        return book.save(dest or copy_name(job.book), edits), lost
    except OSError as err:
        raise Trouble(T("{name} kunde inte sparas.", name=Path(job.book).name)) from err
