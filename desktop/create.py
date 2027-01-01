"""Pictures and music made on this computer: what is fetched for it, how long it takes here, and the work
itself. The store (modelspage.py) and the AI window use it. No GTK here.

Ollama only writes, so each kind has an engine of its own beside its models: stable-diffusion.cpp for
FLUX.2 klein and acestep.cpp for ACE-Step. They are programs that run once and end: nothing stays in memory
between two pictures. Everything is fetched into the person's own folder, without the administrator, and each
file is the one KLART has tried: its checksum stands here. Nothing is sent anywhere but the request for it.

A picture is made from words only. It is not made from someone's photo.
"""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
import zlib

import lang
from lang import T
import xdg

GB = 1000 ** 3
HF = "https://huggingface.co/{repo}/resolve/{revision}/{path}"
PIECE = 1 << 20
STEPS, DRAFT = 4, 2  # FLUX.2 klein is trained to be done in four. Two are nearly as good, in half the time.
PATIENCE = 6 * 60  # Seconds: a computer that needs longer for four steps takes two.


class Trouble(Exception):
    """What went wrong, in words for the person."""


@dataclass(frozen=True)
class File:
    name: str  # In the kind's own folder.
    url: str
    size: int
    sha256: str
    unpack: bool = False  # An engine: a folder of its own, and the archive is thrown away.


@dataclass(frozen=True)
class Kind:
    key: str
    name: str
    maker: str
    about: str
    ram: int  # GB the computer should have.
    needs: float  # GB of free memory while it works, as measured.
    files: tuple

    @property
    def size(self):
        return round(sum(file.size for file in self.files) / GB, 1)


def hugging(repo, revision, path, size, sha256):
    return File(path.rsplit("/", 1)[-1], HF.format(repo=repo, revision=revision, path=path), size, sha256)


PICTURE = Kind(
    "rita", "FLUX.2 klein", "Black Forest Labs", "Gör en bild av det du beskriver, på svenska eller engelska.", 8, 4.6, (
        File("motor", "https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1352-400a530/"
             "sd-master-400a530-bin-Linux-Ubuntu-24.04-x86_64-vulkan.zip", 40653433,
             "62a5d3f3913ec80cda499c2d2bd52e6d2e49eff6aa021dfbb2a5aa2bb8193d61", True),
        hugging("leejet/FLUX.2-klein-4B-GGUF", "3b1f5a9dc3abb32238b053aeb3d823c30afdacbd", "flux-2-klein-4b-Q4_0.gguf", 2460378560,
                "d1023499ef3f2f82ff7c50e6778495195c1b6cc34835741778868428111f9ff4"),
        hugging("unsloth/Qwen3-4B-GGUF", "22c9fc8a8c7700b76a1789366280a6a5a1ad1120", "Qwen3-4B-Q4_K_M.gguf", 2497281312,
                "f6f851777709861056efcdad3af01da38b31223a3ba26e61a4f8bf3a2195813a"),
        hugging("black-forest-labs/FLUX.2-small-decoder", "a3efc24f613ef42d9428af62fdbd6f5fd8856c4a",
                "full_encoder_small_decoder.safetensors", 249519092,
                "ea4273f02d1fafbf8e1d1c2cf6018ed8748652eb0bf34f2dd91171f16f15ab62")))
ACE = "666ac70204440867d8c01ba4b119cc79c95b370a"
MUSIC = Kind(
    "musik", "ACE-Step 1.5", "ACE Studio", "Gör musik av det du beskriver, med eller utan sång.", 6, 2.9, (
        File("motor", "https://github.com/edtau/dev-klart-os/releases/download/motorer-1/klart-musikmotor.tar.xz", 7468868,
             "28b0c4c856dd92e88714bad6b25b5c7c24863b12976cf54daee375d9007baaec", True),
        hugging("Serveurperso/ACE-Step-1.5-GGUF", ACE, "acestep-v15-turbo-Q4_K_M.gguf", 1445710272,
                "55b4d8514850f3d0f82536f37e99673aaf48df802b5ae5b153eea32a2e2daa5e"),
        hugging("Serveurperso/ACE-Step-1.5-GGUF", ACE, "acestep-5Hz-lm-0.6B-Q8_0.gguf", 709846656,
                "bdaf9e292d4470f31c19cafeaca1b74936a114667e3a85e5d33b65247e9908ec"),
        hugging("Serveurperso/ACE-Step-1.5-GGUF", ACE, "Qwen3-Embedding-0.6B-Q8_0.gguf", 784144960,
                "972f23255e46adfe744a0eb9a0039f3c63988f65753b0968d776e8b27168c321"),
        hugging("Serveurperso/ACE-Step-1.5-GGUF", ACE, "vae-BF16.gguf", 337420928,
                "0599862ac5d15cd308e1d2e368373aea6c02e25ebd1737ad4a4562a0901b0ef8")))
KINDS = {kind.key: kind for kind in (PICTURE, MUSIC)}


# ---------------------------------------------------------------------- what is on the computer
def home():
    return xdg.data() / "klart" / "skapa"


def place(kind, name=""):
    return home() / kind.key / name


def here(kind):
    """Whether all of it is on the computer: noted once every file has been checked."""
    try:
        noted = json.loads(place(kind, "klart.json").read_text())
    except (OSError, ValueError):
        return False
    return noted == [file.sha256 for file in kind.files] and all(
        (place(kind, file.name)).is_dir() if file.unpack else sized(place(kind, file.name)) == file.size for file in kind.files)


def sized(path):
    try:
        return path.stat().st_size
    except OSError:
        return -1


def remove(kind):
    shutil.rmtree(place(kind), ignore_errors=True)


def fetch(kind, progress=lambda done, total: None, cancelled=lambda: False, opener=urllib.request.urlopen, pause=time.sleep):
    """All its files, checked. What had come before a stop or a lost connection is kept, and the next time
    goes on from there. False when cancelled."""
    folder = place(kind)
    folder.mkdir(parents=True, exist_ok=True)
    total, before = sum(file.size for file in kind.files), 0
    if shutil.disk_usage(folder).free < total - used(folder) + GB:
        raise Trouble(T("Det finns för lite plats på disken. {size} behövs.", size=lang.gigabytes(round(total / GB + 1, 1))))
    for file in kind.files:
        target = place(kind, file.name)
        if target.is_dir() if file.unpack else sized(target) == file.size:
            before += file.size
            progress(before, total)
            continue
        part = place(kind, file.name + ".del")
        for attempt in range(4):
            try:
                if not download(file, part, lambda done, start=before: progress(start + done, total), cancelled, opener):
                    return False
                break
            except (urllib.error.URLError, OSError) as err:
                if isinstance(err, urllib.error.HTTPError) and err.code < 500 or attempt == 3:
                    raise Trouble(T("Hämtningen avbröts. Det som kommit sparas: tryck Hämta igen för att fortsätta.")) from err
                pause(2 * (attempt + 1))
        unpack(part, target) if file.unpack else part.replace(target)
        before += file.size
    place(kind, "klart.json").write_text(json.dumps([file.sha256 for file in kind.files]))
    return True


def used(folder):
    return sum(sized(path) for path in folder.rglob("*") if path.is_file())


def address(file):
    """Where a file is fetched. KLART_SKAPA_HYLLA names a folder that is looked in first, for a computer without
    the internet and for trials: the checksum is the same wherever it comes from."""
    near = Path(os.environ.get("KLART_SKAPA_HYLLA") or "/nonexistent") / file.url.rsplit("/", 1)[-1]
    return near.as_uri() if near.is_file() else file.url


def download(file, part, progress, cancelled, opener):
    """One file, on from where it stopped. Raises Trouble when it is not the file KLART has tried."""
    seen, had = hashlib.sha256(), max(0, sized(part))
    if had > file.size:
        part.unlink()
        had = 0
    if had:
        with open(part, "rb") as old:
            while piece := old.read(PIECE):
                seen.update(piece)
    if had < file.size:
        asked = urllib.request.Request(address(file), headers={"User-Agent": "KLART-OS", **({"Range": f"bytes={had}-"} if had else {})})
        with opener(asked, timeout=60) as answer:
            if had and getattr(answer, "status", 200) != 206:  # It begins from the start again.
                seen, had = hashlib.sha256(), 0
            with open(part, "ab" if had else "wb") as out:
                while piece := answer.read(PIECE):
                    out.write(piece)
                    seen.update(piece)
                    had += len(piece)
                    progress(had)
                    if cancelled():
                        return False
        if had < file.size:
            raise OSError("the connection ended early")
    if seen.hexdigest() != file.sha256:
        part.unlink()
        raise Trouble(T("Filen som kom är inte den KLART har provat, så den kastades. Försök igen senare."))
    return True


def unpack(archive, target):
    """An engine in a folder of its own, which stands there whole or not at all."""
    folder = Path(tempfile.mkdtemp(prefix="motor-", dir=target.parent))
    try:
        if zipfile.is_zipfile(archive):
            with zipfile.ZipFile(archive) as packed:
                packed.extractall(folder)  # Never outside it, and the archive is the one its checksum says.
        else:
            with tarfile.open(archive) as packed:
                packed.extractall(folder, filter="data")
        for path in folder.rglob("*"):
            if path.is_file() and not path.suffix:
                path.chmod(0o755)
        folder.chmod(0o755)
        folder.rename(target)
    except (OSError, zipfile.BadZipFile, tarfile.TarError):
        shutil.rmtree(folder, ignore_errors=True)
        raise
    archive.unlink()


# ---------------------------------------------------------------------- what is asked for
SHAPES = {"fyrkantig": (512, 512), "liggande": (688, 384), "stående": (384, 688)}  # As large, so as quick.
LARGE = {"fyrkantig": (768, 768), "liggande": (1024, 576), "stående": (576, 1024)}
# A word on its own, between commas or last: "en katt, liggande" is a wide picture of a cat, and "en katt liggande
# på en soffa" is a cat lying down. Said to the engine too it would paint the one as the other.
FORMS = {"liggande": r"liggande(?: format| bild)?|bredbild|landscape(?: format)?|wide(?:screen)?",
         "stående": r"stående(?: format| bild)?|porträttformat|portrait(?: format)?|tall",
         "stor": r"stor(?: bild)?|högupplöst|large(?: picture| image)?|high resolution"}
FORM = re.compile(r"(?:^|,)\s*(?:%s)\s*(?=,|$)" % "|".join(f"(?P<{name}>{words})" for name, words in
                                                          zip(("wide", "tall", "large"), FORMS.values())), re.I)
LONGEST, USUAL = 240, 30  # Seconds of music.
SPAN = re.compile(r"\b(\d+(?:[.,]\d+)?|en|ett|halv|one|half a|a)\s*(sekunder|sekund|sek|seconds|second|minuter|minut|min|minutes|minute|s)\b", re.I)


def shape(text):
    """((width, height), the description without the words that said so)."""
    said = {name for found in FORM.finditer(text) for name, words in found.groupdict().items() if words}
    name = "liggande" if "wide" in said else "stående" if "tall" in said else "fyrkantig"
    return (LARGE if "large" in said else SHAPES)[name], tidy(FORM.sub(",", text)) if said else text.strip()


def tidy(text):
    """A description some words have been taken out of."""
    return re.sub(r"\s*,(?:\s*,)+", ",", re.sub(r"[ \t]+", " ", text)).strip(" ,.\t\n")


def span(text, longest=LONGEST):
    """Seconds of music asked for in the description: "2 minuter", "en minut", "45 sekunder"."""
    found = SPAN.search(text)
    if not found:
        return USUAL
    number, unit = found[1].lower(), found[2].lower()
    amount = {"en": 1, "ett": 1, "one": 1, "a": 1, "halv": .5, "half a": .5}.get(number) or float(number.replace(",", "."))
    return int(min(longest, max(10, amount * (60 if unit.startswith("m") else 1))))


def song(text):
    """(description, words to sing or None): what comes after an empty line, or after "Text:", is sung."""
    text = text.strip()
    parts = re.split(r"\n\s*\n|\n?\b(?:Text|Sångtext|Lyrics)\s*:\s*", text, maxsplit=1)
    words = parts[1].strip() if len(parts) > 1 else ""
    return parts[0].strip() or text, words or None


SMALL = {"i", "på", "med", "och", "vid", "av", "en", "ett", "till", "från", "som", "under", "utan", "den", "det",
         "in", "on", "with", "and", "by", "of", "a", "an", "the", "to", "from", "at", "under"}  # No name ends in one.


def file_name(text, words=8):
    """A picture or a tune is called what was asked for."""
    text = song(text)[0]
    text = tidy(FORM.sub(",", SPAN.sub("", text))) or text
    plain = re.sub(r"\s+", " ", re.sub(r"[^\w\s,–-]", " ", text)).strip()
    first = plain.split()[:words]
    while len(first) > 1 and first[-1].strip(",–-").casefold() in SMALL:
        first.pop()
    short = " ".join(first)[:80].strip(" ,–-")
    return short[:1].upper() + short[1:] if short else T("Utan namn")


def free(folder, name, suffix):
    """The first name that is free: Katt.png, Katt 2.png."""
    path, number = folder / (name + suffix), 1
    while path.exists():
        number += 1
        path = folder / f"{name} {number}{suffix}"
    return path


def shelf(kind):
    """Bilder or Musik, wherever the person has them, and in it a folder for what the AI has made."""
    key, usual = ("XDG_PICTURES_DIR", "Bilder") if kind is PICTURE else ("XDG_MUSIC_DIR", "Musik")
    folder = Path.home() / usual
    try:
        found = re.search(rf'^{key}="(.+)"', (xdg.config() / "user-dirs.dirs").read_text(), re.M)
        if found:
            folder = Path(found[1].replace("$HOME", str(Path.home())))
    except OSError:
        pass
    if folder == Path.home():
        folder = folder / usual
    return folder / T("Gjort med AI")


# ---------------------------------------------------------------------- how long it takes here
# Measured on 31 December 2026 on four threads of a server's processor, without a graphics card: seconds of
# work for one core. Without AVX2 the same picture took a fifth longer on the same processor, and processors
# without it are older in every other way too.
STEP, AROUND, TUNE = 210, 60, 9  # A step of a square picture, what is done before and after, a second of music.


def cores(cpuinfo="/proc/cpuinfo", threads=None):
    """The processor's cores, not its threads: two threads in one core do this work no faster than one."""
    threads = threads or os.cpu_count() or 1
    try:
        found = set(re.findall(r"^physical id\s*:\s*(\d+).*?^core id\s*:\s*(\d+)", Path(cpuinfo).read_text(), re.M | re.S))
    except OSError:
        found = ()
    return len(found) or max(1, threads // 2)


def notes_file():
    return xdg.state() / "klart" / "skapa.json"


def timed():
    try:
        found = json.loads(notes_file().read_text())
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def note(**what):
    try:
        notes_file().parent.mkdir(parents=True, exist_ok=True)
        notes_file().write_text(json.dumps({**timed(), **what}))
    except OSError:
        pass


def amount(kind, size=None, steps=STEPS):
    """How much work: a square picture's steps and what is around them, or seconds of music."""
    if kind is MUSIC:
        return (size or USUAL) * TUNE
    width, height = size or SHAPES["fyrkantig"]
    return (steps * STEP + AROUND) * width * height / 512 ** 2


def estimate(kind, avx2=True, size=None, steps=STEPS, count=None):
    """Seconds: from what this computer has needed before, else from its processor."""
    pace = timed().get(kind.key)
    if not isinstance(pace, (int, float)):
        pace = (1 if avx2 else 2) / (count or cores()) ** .9
    return amount(kind, size, steps) * pace


def measured(kind):
    """Whether the time comes from this computer, and not from what its processor ought to do."""
    return isinstance(timed().get(kind.key), (int, float))


def steps_for(avx2=True, size=None, count=None):
    return STEPS if estimate(PICTURE, avx2, size, STEPS, count) <= PATIENCE else DRAFT


def remember(kind, seconds, work):
    """This computer's own pace. The latest counts as much as all before it."""
    before, pace = timed().get(kind.key), seconds / work
    note(**{kind.key: round((before + pace) / 2 if isinstance(before, (int, float)) else pace, 6)})


def said(seconds):
    """A time as a person says it. A guess is not given by the second."""
    minutes = seconds / 60
    if minutes < 1.5:
        return T("en minut") if seconds > 40 else T("en halv minut")
    if minutes < 25:
        steps = 1 if minutes < 10 else 5
        return T("{n} minuter", n=max(2, round(minutes / steps) * steps))
    if minutes < 45:
        return T("en halvtimme")
    if minutes < 80:
        return T("en timme")
    return T("{n} timmar", n=round(minutes / 60))


def pace_text(kind, avx2=True):
    """For the store and the AI window: "Ungefär 3 minuter per bild här."."""
    if kind is MUSIC:
        return T("Ungefär {time} för {n} sekunder musik här.", time=said(estimate(kind, avx2)), n=USUAL)
    return T("Ungefär {time} per bild här.", time=said(estimate(kind, avx2, steps=steps_for(avx2))))


# ---------------------------------------------------------------------- in English
# Without anyone to translate: told that the words are Swedish, it painted the cat too.
TOLD = "A picture of this, described in Swedish: "
SWEDISH = re.compile(r"[åäöÅÄÖ]|\b(?:en|ett|och|i|med|som|av|till|den|det|under|vid|utan|bakom|framför|glad|lugn|sorglig|snabb)\b", re.I)
# Small models translate better from examples than from rules: of "glad svensk visa" one made a visa to Sweden.
TRANSLATOR = {
    "rita": """You translate short Swedish descriptions of pictures into English. Answer with the translation alone, on one line.
en röd stuga vid en sjö → a red cottage by a lake
kvinna framför en öppen spis → a woman in front of an open fireplace
katt som sover på en matta, akvarell → a cat sleeping on a rug, watercolour
en övergiven fyr, oljemålning → an abandoned lighthouse, oil painting
folk som dansar kring en midsommarstång → people dancing around a maypole""",
    "musik": """You translate short Swedish descriptions of music into English. Answer with the translation alone, on one line.
glad visa med gitarr → a cheerful folk song with guitar
lugn pianomusik, lite sorgsen → calm piano music, a little sad
åttiotalssynt till ett spel → eighties synth for a game
vaggvisa på speldosa → a lullaby on a music box
mörk musik med stråkar → dark music with strings
fartig dansbandslåt med kvinnlig sång → an upbeat dance band song with female vocals"""}


def english(text, chat, kind):
    """The description in English: the models learned from English words, and of "en katt i ett fönster" one of
    them painted the window without the cat. chat(messages) asks the writing model, when there is one. What it
    makes of it is only used when it looks like a translation."""
    if not SWEDISH.search(text):
        return text
    try:
        answer = chat([{"role": "system", "content": TRANSLATOR[kind.key]}, {"role": "user", "content": text + " →"}]).strip()
    except Exception:  # noqa: BLE001 - without it the words go as they are.
        return text
    answer = " ".join(answer.split()).strip(" \"'“”")
    answer = re.sub(r"^(?:Translation|English)\s*:\s*", "", answer, flags=re.I)
    return answer if answer and len(answer) <= 4 * len(text) + 40 and not re.search("[åäöÅÄÖ]", answer) else text


# ---------------------------------------------------------------------- the work
@dataclass
class Asked:
    """What is to be made: the person's own words, and what follows from them."""
    kind: Kind
    text: str
    size: object = None  # (width, height), or seconds of music.
    words: str = None  # To be sung.
    about: str = ""  # The description the model gets, in English when there was someone to ask.
    steps: int = STEPS
    seed: int = 0
    seconds: float = 0  # About how long it takes here.

    @property
    def work(self):
        return amount(self.kind, self.size, self.steps)


def ask(kind, text, avx2=True, seed=None):
    words = None
    if kind is MUSIC:
        about, words = song(text)
        size, about = span(about), tidy(SPAN.sub("", about)) or about
    else:
        size, about = shape(text)
        about = about or text.strip()
    steps = steps_for(avx2, size) if kind is PICTURE else 0
    return Asked(kind, text.strip(), size, words, about, steps, int.from_bytes(os.urandom(3), "big") if seed is None else seed,
                 estimate(kind, avx2, size, steps))


def commands(asked, folder):
    """[(command, share of the time), ...], each a program that runs once."""
    kind, engine = asked.kind, place(asked.kind, "motor")
    if kind is PICTURE:
        width, height = asked.size
        _motor, model, words, eye = (place(kind, file.name) for file in kind.files)
        return [([engine / "sd-cli", "--diffusion-model", model, "--llm", words, "--vae", eye, "--cfg-scale", "1.0",
                  "--steps", asked.steps, "-W", width, "-H", height, "--seed", asked.seed, "-p", TOLD + asked.about if SWEDISH.search(asked.about) else " " + asked.about,
                  "--preview", "proj", "--preview-path", folder / "steg.png", "--preview-interval", "1",
                  "-o", folder / "klar.png"], 1)]
    wanted = {"caption": asked.about, "lyrics": asked.words or "[Instrumental]", "duration": asked.size, "seed": asked.seed}
    if asked.words:
        wanted["vocal_language"] = "sv" if SWEDISH.search(asked.words) else "en"
    (folder / "a.json").write_text(json.dumps(wanted, ensure_ascii=False))
    return [([engine / "ace-lm", "--models", place(kind), "--request", folder / "a.json"], .2),
            ([engine / "ace-synth", "--models", place(kind), "--request", folder / "a0.json"], .8)]


STAGE = re.compile(r"\|\s*(\d+)/(\d+) - .*(?:s/it|it/s)|\[DiT\] Step (\d+)/(\d+)")
CARD = re.compile(r"Vulkan\d|Found [1-9]\d* Vulkan")  # The engine has found a graphics card.


def part_of(line, kind):
    """How far a line from the engine says it has come, 0 to 1 within its program, or None."""
    found = STAGE.search(line)
    if not found:
        return None
    if kind is PICTURE:
        return .03 + .9 * int(found[1]) / int(found[2]) if found[1] else None
    return .3 * int(found[3]) / int(found[4]) if found[3] else None


def pieces(stream):
    """Lines as they come. Progress is written over itself, so \\r ends one too."""
    kept = b""
    while piece := stream.read1(4096):
        *whole, kept = re.split(rb"[\r\n]", kept + piece)
        yield from (line.decode("utf-8", "replace") for line in whole)
    if kept:
        yield kept.decode("utf-8", "replace")


def run(command, folder, heard, cancelled, gpu=True, popen=subprocess.Popen):
    """One program to its end: its exit code. It gives way to everything else on the computer, and if the
    memory runs out it is the one that has to go and not the desktop."""
    env = {**os.environ, "LD_LIBRARY_PATH": str(Path(command[0]).parent), "LC_ALL": "C.UTF-8"}
    if not gpu:
        env["GGML_VK_VISIBLE_DEVICES"] = ""
    begun = popen(["nice", "-n", "10", *map(str, command)], cwd=folder, env=env, stdin=subprocess.DEVNULL,
                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        Path(f"/proc/{begun.pid}/oom_score_adj").write_text("700")
    except OSError:
        pass

    def listen():
        for line in pieces(begun.stdout):
            heard(line)
    listener = threading.Thread(target=listen, daemon=True)
    listener.start()
    while begun.poll() is None:
        if cancelled():
            for sign in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(begun.pid, sign)
                    begun.wait(3)
                    break
                except subprocess.TimeoutExpired:
                    continue
                except ProcessLookupError:
                    break
            break
        time.sleep(.2)
    listener.join(5)
    begun.stdout.close()
    return begun.returncode


def available(meminfo="/proc/meminfo"):
    """GB of memory that can be had now without moving anything out to the disk, or None."""
    try:
        return int(re.search(r"^MemAvailable:\s*(\d+) kB", Path(meminfo).read_text(), re.M)[1]) * 1024 / GB
    except (OSError, TypeError):
        return None


def log_file():
    return xdg.state() / "klart" / "skapa.log"


def make(asked, progress=lambda part, left: None, cancelled=lambda: False, seen=lambda path: None, gpu=True,
         runner=run, clock=time.monotonic):
    """A picture or a tune in Bilder or Musik, named after what was asked for: its path, or None when stopped.
    progress(part, seconds left); seen(path) with the picture as it stands after each step."""
    kind = asked.kind
    if not here(kind):
        raise Trouble(T("Hämta {name} först.", name=kind.name))
    left = available()
    if left is not None and left < .6 * kind.needs:  # The computer would stand still for an hour, and then give up.
        raise Trouble(T("Det behövs {size} ledigt minne. Stäng det du inte använder och försök igen.", size=lang.gigabytes(kind.needs)))
    gpu = gpu and timed().get("gpu_" + kind.key) is not False
    folder = Path(tempfile.mkdtemp(prefix="klart-skapa-"))
    progress(0, asked.seconds)
    begun, said_last = clock(), []
    try:
        done = 0
        for command, share in commands(asked, folder):
            def heard(line, before=done, share=share):
                if line.strip():
                    said_last.append(line)
                    del said_last[:-400]
                part = part_of(line, kind)
                if part is not None:
                    part = before + share * part
                    progress(part, (clock() - begun) / part * (1 - part))
                    if (folder / "steg.png").exists():
                        seen(folder / "steg.png")
            if done:
                progress(done, (clock() - begun) / done * (1 - done))
            code = runner(command, folder, heard, cancelled, gpu)
            if cancelled():
                return None
            if code and gpu and any(CARD.search(line) for line in said_last):  # The card could not: the processor can.
                note(**{"gpu_" + kind.key: False})
                gpu, begun = False, clock()
                code = runner(command, folder, heard, cancelled, gpu)
                if cancelled():
                    return None
            if code:
                raise Trouble(why(code, said_last))
            done += share
        made = next(iter(sorted(folder.glob("klar.png" if kind is PICTURE else "*.mp3"))), None)
        if made is None:
            raise Trouble(why(0, said_last))
        remember(kind, clock() - begun, asked.work)
        if kind is PICTURE:
            describe(made, kind.name)
        else:
            trim(made)
            label(made, file_name(asked.text), T("Gjord med AI på den egna datorn: {name}", name=kind.name))
        shelf(kind).mkdir(parents=True, exist_ok=True)
        path = free(shelf(kind), file_name(asked.text), made.suffix)
        shutil.move(made, path)
        path.chmod(0o644)
        progress(1, 0)
        return path
    finally:
        try:
            log_file().parent.mkdir(parents=True, exist_ok=True)
            log_file().write_text("\n".join(said_last) + "\n")
        except OSError:
            pass
        shutil.rmtree(folder, ignore_errors=True)


def why(code, lines):
    """The reason in words, from how the program ended."""
    if code in (-9, 137) or any("alloc" in line and "fail" in line for line in lines[-20:]):
        return T("Minnet tog slut. Stäng det du inte använder och försök igen.")
    if code in (-4, 132):
        return T("Motorn går inte att köra på den här processorn.")
    return T("Det gick inte. Vad motorn sa står i {path}.", path=str(log_file()).replace(str(Path.home()), "~"))


# ---------------------------------------------------------------------- a picture's file
def describe(path, name):
    """What the picture says of itself: that an AI made it, and which. The engine writes the words asked for
    there, and the whole way to its models with the person's own name in it. A picture is something one shares."""
    data, at, out = path.read_bytes(), 8, []
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return

    def chunk(kind, body):
        return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")
    while at + 8 <= len(data):
        kind, end = data[at + 4:at + 8], at + 12 + int.from_bytes(data[at:at + 4], "big")
        if kind not in (b"tEXt", b"iTXt", b"zTXt", b"eXIf"):
            out.append(data[at:end])
        if kind == b"IHDR":
            for key, said in ((b"Software", f"KLART OS, {name}"), (b"Comment", "Made with AI")):
                out.append(chunk(b"iTXt", key + b"\0\0\0\0\0" + said.encode()))
        at = end
    path.write_bytes(data[:8] + b"".join(out))


# ---------------------------------------------------------------------- a tune's file
RATES, SPEEDS = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320), (44100, 48000, 32000)
QUIET, TAIL, WORTH = 180, 1.0, 2.0  # A sample as low as nothing (-45 dB), seconds kept after the last tone, and worth a cut.


def frames(data):
    """[(where it begins, seconds), ...] for each frame of an MP3: it can be cut between any two."""
    out, at = [], 0
    while at + 4 <= len(data):
        head = data[at:at + 4]
        if head[0] != 0xFF or head[1] & 0xFE != 0xFA or head[2] >> 4 in (0, 15) or head[2] >> 2 & 3 == 3:
            at += 1
            continue
        speed = SPEEDS[head[2] >> 2 & 3]
        out.append((at, 1152 / speed))
        at += 144000 * RATES[head[2] >> 4] // speed + (head[2] >> 1 & 1)
    return out


def sounds_until(path, popen=subprocess.run):
    """When the last tone ends, in seconds, or None when it cannot be told. mpv plays it into a file."""
    import array
    import wave
    out = path.with_suffix(".wav")
    try:
        popen(["mpv", "--no-config", "--no-video", "--really-quiet", "--ao=pcm", f"--ao-pcm-file={out}", "--audio-format=s16",
               "--audio-channels=mono", str(path)], stdin=subprocess.DEVNULL, timeout=120, check=True)
        with wave.open(str(out)) as tune:
            speed, samples = tune.getframerate(), array.array("h", tune.readframes(tune.getnframes()))
    except (OSError, subprocess.SubprocessError, wave.Error, EOFError, ValueError):
        return None
    finally:
        out.unlink(missing_ok=True)
    window = speed // 20
    for start in range(len(samples) - window, -1, -window):
        part = samples[start:start + window]
        if max(part) > QUIET or min(part) < -QUIET:
            return (start + window) / speed
    return None


def trim(path, until=sounds_until):
    """A short tune often ends before the time asked for, and the rest is silence: that is cut away."""
    last = until(path)
    if last is None:
        return
    data = path.read_bytes()
    parts = frames(data)
    if sum(seconds for _at, seconds in parts) - last < WORTH + TAIL:
        return
    if parts and (b"Xing" in data[:400] or b"Info" in data[:400]):  # It says how long the tune was before.
        data, parts = data[parts[1][0]:], frames(data[parts[1][0]:])
    passed = 0
    for at, seconds in parts:
        if passed > last + TAIL:
            path.write_bytes(data[:at])
            return
        passed += seconds


def label(path, title, comment):
    """The tune's name in the players, and that an AI made it (ID3 2.3)."""
    def frame(name, body):
        return name + len(body).to_bytes(4, "big") + b"\0\0" + body
    body = frame(b"TIT2", b"\1" + title.encode("utf-16")) + frame(b"COMM", b"\1swe" + "\0".encode("utf-16") + comment.encode("utf-16"))
    size = bytes(len(body) >> shift & 0x7F for shift in (21, 14, 7, 0))
    path.write_bytes(b"ID3\3\0\0" + size + body + path.read_bytes())
