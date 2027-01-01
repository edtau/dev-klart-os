"""Local AI in KLART: which models fit this computer, and a small client for Ollama.

No GTK here, so every rule is tested. Ollama runs on this computer only (127.0.0.1) and
nothing is sent anywhere else. Models are downloaded from the Ollama library when the user
asks for one.

One vision model covers writing and pictures, so a small computer downloads one model for
both. Code gets its own small coder model.
"""
from dataclasses import dataclass, field
import base64
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import zipfile
import lang
from lang import T
import models
from models import SIZES

HOST = "http://127.0.0.1:11434"
LANGUAGE = re.compile(r"[A-Za-z][A-Za-z0-9+#._-]{0,19}")
GB = 1000 ** 3

# The AI window's first page: what each mode does, in one line.
GUIDE = {"skriva": "Skriv, förbättra, översätt eller sammanfatta text.",
         "kod": "Förklara kod, få ett exempel eller hitta felet i ett felmeddelande.",
         "bild": "Beskriv en bild så görs den här. Bifoga en, så svarar AI på frågor om den.",
         "datorn": "Frågor om KLART OS och den här datorn: uppdatera, installera, nätverk, fel.",
         "samtal": "Någon att resonera med: säger emot, frågar tillbaka och ger skäl.",
         "musik": "Beskriv musik så görs den här, med eller utan sång."}
WHAT = {"skriva": "skriva", "kod": "kod", "bild": "bilder", "datorn": "frågor om datorn", "samtal": "samtal"}


def help_actions(terminal):
    """What the AI window offers when the local AI cannot start or a model cannot be fetched: the
    way forward as buttons, not only a sentence. (label, command); None is the window's own retry.
    The log is Ollama's own, from this boot, in a terminal that stays open."""
    return (("Försök igen", None),
            ("Öppna AI-inställningar", ("klart", "settings", "AI")),
            ("Visa logg", (terminal, "--hold", "journalctl", "--user", "-u", "ollama", "-b", "-n", "80", "--no-pager")))


def model_status(mode, name, has):
    """One line about the mode's model: not checked yet (None), here (True) or missing (False)."""
    size = SIZES.get(name)
    name = T(models.title(name))
    sized = f"{name} ({size_text(size)})" if size else name
    if has is None:
        return T("Modell: {sized} · kontrollerar …", sized=sized)
    if has:
        return T("{name} finns på datorn. Skriv din fråga i fältet nedan.", name=name)
    return T("För {what} behövs {sized}. Den hämtas en gång och körs sedan utan internet.", what=T(WHAT[mode]), sized=sized)


# (name, least memory in GB, text and pictures, code). Smallest first.
TIERS = (
    ("Lätt", 0, "qwen3.5:0.8b", "qwen2.5-coder:0.5b"),
    ("Lagom", 6, "qwen3.5:2b", "qwen2.5-coder:1.5b"),
    ("Stark", 12, "qwen3.5:4b", "qwen2.5-coder:3b"),
    ("Kraftfull", 24, "qwen3.5:9b", "qwen2.5-coder:7b"),
    ("Arbetsstation", 48, "qwen3.5:9b", "qwen2.5-coder:14b"),
)

MODES = {
    "skriva": ("Skriva", "Du är skrivhjälpen i KLART OS. Svara på samma språk som frågan, kort och "
               "tydligt. Hjälp till att skriva, förbättra, översätta och sammanfatta text. Ett bifogat "
               "dokument står mellan <<< och >>>: utgå från det när frågan gäller det."),
    "kod": ("Kod", "Du är programmeringshjälpen i KLART OS. Svara kort, på samma språk som frågan. Lägg kod i "
            "kodblock med programspråket angivet och förklara bara det som behövs. En bifogad fil står mellan <<< och >>>."),
    "bild": ("Bild", "Du tittar på bilder som användaren bifogar i KLART OS. Beskriv vad som syns, "
             "läs av text och svara på frågor om bilden. Svara på samma språk som frågan."),
    # KLART-hjälpen (expert.py): the text model, given KLART's and Debian's documentation and facts
    # about this computer with every question. Its system text is expert.SYSTEM.
    "datorn": ("Datorn", "Du är KLART-hjälpen."),
    "samtal": ("Samtal", "Du är en samtalspartner i KLART OS. Resonera med personen: säg vad du håller med om och "
               "vad du tvivlar på, ge skäl, och ställ högst en fråga tillbaka. Håll inte med för sakens skull. Säg "
               "när du är osäker och hitta inte på fakta. Svara kort, på samma språk som frågan."),
    "musik": ("Musik", ""),  # Made and not written: create.py, with an engine of its own.
}
# The setting that holds the model chosen for a mode. Empty: KLART's own choice.
SETTING = {"skriva": "ai_text", "datorn": "ai_text", "kod": "ai_code", "bild": "ai_see", "samtal": "ai_talk"}


@dataclass
class Hardware:
    ram_gb: float
    cores: int
    avx2: bool
    free_gb: float
    cpu: str = ""
    gpus: list = field(default_factory=list)  # (maker, name, memory in GB or None)


GPU_MAKERS = {"0x10de": "NVIDIA", "0x1002": "AMD", "0x8086": "Intel"}


def read_hardware(proc=Path("/proc"), sysfs=Path("/sys"), home=None):
    ram = 0.0
    try:
        for line in (proc / "meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                ram = int(line.split()[1]) * 1024 / GB
                break
    except (OSError, ValueError, IndexError):
        pass
    flags, cpu = set(), ""
    try:
        for line in (proc / "cpuinfo").read_text().splitlines():
            key, _, value = line.partition(":")
            if key.strip() == "flags" and not flags:
                flags = set(value.split())
            elif key.strip() == "model name" and not cpu:
                cpu = " ".join(value.split())
    except OSError:
        pass
    gpus = []
    for card in sorted((sysfs / "class/drm").glob("card[0-9]")):
        device = card / "device"
        try:
            maker = GPU_MAKERS.get((device / "vendor").read_text().strip(), "Annan")
        except OSError:
            continue
        memory = None
        try:
            memory = int((device / "mem_info_vram_total").read_text()) / GB  # amdgpu only
        except (OSError, ValueError):
            pass
        gpus.append((maker, card.name, memory))
    try:
        free = shutil.disk_usage(home or Path.home()).free / GB
    except OSError:
        free = 0.0
    return Hardware(round(ram, 1), os.cpu_count() or 1, "avx2" in flags, round(free, 1), cpu, gpus)


@dataclass
class Advice:
    tier: str
    text: str
    code: str
    notes: list


def recommend(hw):
    """The largest models this computer runs comfortably, from RAM, CPU and free disk.

    Ollama in KLART runs on the processor, so working memory decides. Without AVX2 a model
    runs several times slower, so KLART picks one size smaller.
    """
    level = max(n for n, tier in enumerate(TIERS) if hw.ram_gb >= tier[1] - 0.6)  # 8 GB shows as 7.6
    notes = []
    if not hw.avx2 and level:
        level -= 1
        notes.append("Processorn saknar AVX2, så en mindre modell väljs som svarar snabbare.")
    while level and SIZES[TIERS[level][2]] + SIZES[TIERS[level][3]] + 1 > hw.free_gb:
        level -= 1
        if "disk" not in " ".join(notes):
            notes.append("Det finns lite ledigt diskutrymme, så mindre modeller väljs.")
    if any(maker == "NVIDIA" for maker, _, _ in hw.gpus):
        notes.append("Grafikkortet från NVIDIA körs med den öppna drivrutinen. Mät under Den här datorn "
                     "för att se om AI blir snabbare med det.")
    name, _, text, code = TIERS[level]
    return Advice(name, text, code, notes)


def model_for(mode, prefs, advice):
    """The model a mode uses: the one chosen for it, else the one chosen for writing where that can do
    it too, else KLART's own choice for this computer."""
    chosen = prefs.get(SETTING[mode])
    if chosen or mode == "kod":
        return chosen or advice.code
    writing = prefs.get("ai_text") or advice.text
    return writing if models.suits(writing, mode) else advice.text


def own(mode, prefs, advice):
    """What a mode uses when no model has been chosen for it."""
    return model_for(mode, {**prefs, SETTING[mode]: ""}, advice)


def size_text(gb):
    return lang.gigabytes(gb)


class Unavailable(Exception):
    """Ollama is not installed or does not answer. The message is for the user."""


class Ollama:
    def __init__(self, base=HOST, opener=None):
        self.base = base.rstrip("/")
        self.open = opener or urllib.request.urlopen

    def request(self, path, body=None, timeout=10, method=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            return self.open(req, timeout=timeout)
        except urllib.error.HTTPError as err:
            try:
                detail = json.loads(err.read() or b"{}").get("error", "")
            except ValueError:
                detail = ""
            raise Unavailable(detail or T("Ollama svarade {code}", code=err.code)) from err
        except (urllib.error.URLError, OSError) as err:
            raise Unavailable(T("Ollama svarar inte.")) from err

    def version(self):
        with self.request("/api/version", timeout=2) as response:
            return json.load(response).get("version", "")

    def models(self):
        with self.request("/api/tags") as response:
            return [(m["name"], m.get("size", 0)) for m in json.load(response).get("models", [])]

    def has(self, name):
        wanted = name if ":" in name else name + ":latest"
        return any(found == wanted for found, _ in self.models())

    def stream(self, path, body, timeout):
        with self.request(path, body, timeout=timeout) as response:
            for line in response:
                if line.strip():
                    item = json.loads(line)
                    if item.get("error"):
                        raise Unavailable(item["error"])
                    yield item

    def pull(self, name, progress=lambda done, total, status: None, cancelled=lambda: False):
        for item in self.stream("/api/pull", {"model": name, "stream": True}, timeout=600):
            progress(item.get("completed", 0), item.get("total", 0), item.get("status", ""))
            if cancelled():
                return False
        return True

    def sees(self, name):
        """Whether a model can look at pictures (Ollama's /api/show)."""
        with self.request("/api/show", {"model": name}) as response:
            return "vision" in (json.load(response).get("capabilities") or [])

    def rest(self):
        """Every model out of memory, now and not after Ollama's five minutes. They come back when asked."""
        try:
            with self.request("/api/ps", timeout=3) as response:
                running = [item.get("name") for item in json.load(response).get("models", [])]
            for name in running:
                self.request("/api/generate", {"model": name, "keep_alive": 0}, timeout=30).close()
        except Unavailable:
            pass

    def delete(self, name):
        self.request("/api/delete", {"model": name}, method="DELETE").close()

    def chat(self, model, messages, token=lambda text: None, cancelled=lambda: False, gpu=True, limit=None,
             temperature=None, form=None):
        """Stream an answer. think=False keeps thinking models from writing their reasoning.
        self.speed is the answer's speed in tokens a second, from Ollama's own count. gpu=False
        keeps the model off the graphics card (num_gpu 0); limit caps the answer's tokens; form is a
        JSON schema the answer is held to."""
        parts = []
        self.speed = None
        body = {"model": model, "messages": messages, "stream": True, "think": False}
        if form:
            body["format"] = form
        options = {}
        if sum(len(m.get("content", "")) for m in messages) > 6000:  # A document: room to read it.
            options["num_ctx"] = LONG_CONTEXT
        if not gpu:
            options["num_gpu"] = 0
        if limit:
            options["num_predict"] = limit
        if temperature is not None:  # KLART-hjälpen: facts, not ideas.
            options["temperature"] = temperature
        if options:
            body["options"] = options
        for item in self.answer(body):
            piece = item.get("message", {}).get("content", "")
            if piece:
                parts.append(piece)
                token(piece)
            if cancelled():
                break
            if item.get("done"):
                self.speed = speed(item)
                break
        return "".join(parts)

    def answer(self, body):
        """The stream of an answer. Not every model can be told not to think: then it is asked plainly."""
        try:
            yield from self.stream("/api/chat", body, timeout=900)
        except Unavailable as err:
            if "think" not in str(err):
                raise
            yield from self.stream("/api/chat", {k: v for k, v in body.items() if k != "think"}, timeout=900)

    def where(self, model):
        """Where a loaded model runs: processor, grafik, or grafik och processor (Ollama's /api/ps)."""
        with self.request("/api/ps", timeout=3) as response:
            running = json.load(response).get("models", [])
        wanted = model if ":" in model else model + ":latest"
        for item in running:
            if item.get("name") == wanted or item.get("model") == wanted:
                return place(item.get("size", 0), item.get("size_vram", 0))
        return None


def speed(done):
    """Tokens a second from Ollama's last message (eval_count over eval_duration in ns), or None."""
    count, duration = done.get("eval_count") or 0, done.get("eval_duration") or 0
    return round(count / (duration / 1e9), 1) if count and duration else None


def place(size, vram):
    """What runs the model, from Ollama's sizes: all in video memory, part, or none."""
    if not vram:
        return "processor"
    return "grafik" if vram >= size * 0.95 else "grafik och processor"


def status_line(model, where=None, rate=None, live=False):
    """Beside the tabs, two short lines so they never crowd them: Lokalt · qwen3.5:4b, then where it
    ran and how fast it answered, processor · 8 token/s, once there has been an answer."""
    first = " · ".join([T("Lokalt") + (" · " + T("livesystem") if live else ""), model])
    second = [T(where)] if where else []
    if rate:
        number = f"{rate:.0f}" if rate >= 10 else f"{rate:.1f}"
        second.append(T("{n} token/s", n=lang.point(number)))
    return first + ("\n" + " · ".join(second) if second else "")


# Documents in a question: their text goes with it. About 12 000 characters, 3–4 thousand tokens,
# is what a small local model can still read with room left for the answer.
DOCUMENT_LIMIT = 12000
LONG_CONTEXT = 8192  # Ollama's context for a question with a document; the default is too short.
TEXT_FILES = {".txt", ".md", ".markdown", ".rst", ".tex", ".csv", ".tsv", ".json", ".xml", ".html", ".htm",
              ".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".log", ".py", ".sh", ".c", ".h", ".cpp",
              ".hpp", ".js", ".ts", ".css", ".sql", ".rs", ".go", ".java", ".kt", ".dart", ".gd", ".lua", ".rb"}
DOCUMENTS = TEXT_FILES | {".odt", ".ods", ".odp", ".docx", ".pdf"}
ZIP_LIMIT = 64 * 1024 * 1024  # A document's XML larger than this is not unpacked.


class DocumentError(ValueError):
    """The document could not be read as text. The message is for the user."""


def _zip_xml(path, member):
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo(member)
        if info.file_size > ZIP_LIMIT:
            raise DocumentError(T("{name} är för stort för AI.", name=Path(path).name))
        return archive.read(info).decode("utf-8", "replace")


def _xml_text(xml, breaks, tabs):
    """Paragraphs as lines, tabs as tabs, every other tag removed."""
    xml = re.sub(breaks, "\n", xml)
    xml = re.sub(tabs, "\t", xml)
    xml = re.sub(r'<text:s text:c="(\d+)"\s*/>', lambda m: " " * min(int(m[1]), 40), xml)
    xml = re.sub(r"<text:s\s*/>", " ", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def document_text(path, run=subprocess.run, limit=DOCUMENT_LIMIT):
    """(text, cut) from a text file, an OpenDocument or Word document, or a PDF. cut is True
    when the text was longer than limit and only its beginning came along."""
    path = Path(path)
    suffix = path.suffix.lower()
    try:
        if suffix in (".odt", ".ods", ".odp"):
            text = _xml_text(_zip_xml(path, "content.xml"), r"</text:(?:p|h)>|<text:(?:p|h)\b[^>]*/>|<text:line-break\s*/>"
                             r"|</table:table-row>", r"<text:tab\s*/>|</table:table-cell>")
        elif suffix == ".docx":
            text = _xml_text(_zip_xml(path, "word/document.xml"), r"</w:p>|<w:br\s*/>|</w:tr>", r"<w:tab\s*/>|</w:tc>")
        elif suffix == ".pdf":
            done = run(["pdftotext", "-enc", "UTF-8", "-l", "60", str(path), "-"], capture_output=True, timeout=60)
            if done.returncode != 0:
                raise DocumentError(T("PDF-filen {name} kunde inte läsas.", name=path.name))
            text = done.stdout.decode("utf-8", "replace") if isinstance(done.stdout, bytes) else done.stdout
        elif suffix in TEXT_FILES:
            with open(path, "rb") as source:
                text = source.read(limit * 4 + 4).decode("utf-8", "replace")
        else:
            raise DocumentError(T("KLART kan inte läsa {name} som text.", name=path.name))
    except (zipfile.BadZipFile, KeyError) as err:
        raise DocumentError(T("{name} kunde inte läsas.", name=path.name)) from err
    except (OSError, subprocess.TimeoutExpired) as err:
        raise DocumentError(T("{name} kunde inte läsas.", name=path.name)) from err
    text = re.sub(r"\n{3,}", "\n\n", text.replace("\r\n", "\n").replace("\x0c", "\n")).strip()
    if not text:
        raise DocumentError(T("{name} innehåller ingen text.", name=path.name))
    return text[:limit], len(text) > limit


def message(mode, text, images=(), document=None):
    """One user turn. Pictures go as base64, which is what Ollama expects. document is
    (name, text, cut): its text goes with the question, and "shown" is what the chat prints."""
    turn = {"role": "user", "content": text}
    encoded = [base64.b64encode(Path(p).read_bytes()).decode() for p in images]
    if encoded:
        turn["images"] = encoded
    if document:
        name, body, cut = document
        note = "\n" + T("(Bara början av dokumentet kom med.)") if cut else ""
        turn["content"] = (f"{T('Dokument')}: {name}\n<<<\n{body}\n>>>{note}\n\n{text}")
        turn["shown"] = f"{text}\n[{name}]"
    return turn


# Datorns hälsa → Fråga AI. The model explains; it cannot act, and must not invent ways to.
HEALTH = ("Du hjälper till med datorns hälsa i KLART OS. En hälsorapport står mellan <<< och >>>. Förklara den "
          "enkelt och kort, på samma språk som frågan, och börja med det viktigaste (rader med !). Du kan inte "
          "köra kommandon eller ändra något själv. Personen gör det med knapparna i Inställningar → System → "
          "Datorns hälsa, och de står i rapporten som [knapp: …]. Hitta aldrig på knappar, kommandon, program "
          "eller siffror som inte står i rapporten.")


def conversation(mode, turns):
    """What goes to Ollama: only the fields it knows. A turn marked fresh starts its own thread, so an
    earlier chat in the window does not steer the answer; its own system text replaces the mode's.
    The system text is in KLART's language: told in Swedish, a small model answers English in Swedish."""
    start = max((n for n, turn in enumerate(turns) if turn.get("fresh")), default=0)
    turns = [turn for turn in turns[start:] if not turn.get("made")]  # What was made is not talked about.
    system = (turns[0].get("system") if turns and turns[0].get("fresh") else None) or MODES[mode][1]
    return [{"role": "system", "content": T(system)},
            *({k: v for k, v in turn.items() if k in ("role", "content", "images")} for turn in turns)]


def start(client, run=subprocess.run, spawn=subprocess.Popen, wait=time.sleep, tries=40):
    """Start Ollama if it is not running: the user service first, then the program itself."""
    try:
        return client.version()
    except Unavailable:
        pass
    if not shutil.which("ollama"):
        raise Unavailable(T("Ollama är inte installerat."))
    started = run(["systemctl", "--user", "start", "ollama.service"],
                  capture_output=True, timeout=20).returncode == 0
    if not started:
        env = {**os.environ, "OLLAMA_HOST": "127.0.0.1:11434"}
        spawn(["ollama", "serve"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
              start_new_session=True)
    for _ in range(tries):
        try:
            return client.version()
        except Unavailable:
            wait(0.25)
    raise Unavailable(T("Ollama startade inte."))


def models_folder(home=None, env=os.environ):
    return Path(env.get("OLLAMA_MODELS") or (home or Path.home()) / ".ollama/models")


def live_session(medium=Path("/run/live/medium")):
    return medium.is_dir()


def blocks(text):
    """Split an answer into (is_code, text) for display. Code fences become monospace."""
    parts, code = [], False
    for n, piece in enumerate(text.split("```")):
        if code:
            first, _, rest = piece.partition("\n")
            if LANGUAGE.fullmatch(first.strip()):
                piece = rest  # ```python names the language; it is not code.
        if piece.strip("\n"):
            parts.append((code, piece.strip("\n")))
        code = not code
    return parts
