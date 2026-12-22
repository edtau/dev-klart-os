"""Local AI in KLART: which models fit this computer, and a small client for Ollama.

No GTK here, so every rule is tested. Ollama runs on this computer only (127.0.0.1) and
nothing is sent anywhere else. Models are downloaded from the Ollama library when the user
asks for one.

One vision model covers writing and pictures, so a small computer downloads one model for
both. Code gets its own small coder model.
"""
from dataclasses import dataclass, field
import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from lang import T

HOST = "http://127.0.0.1:11434"
LANGUAGE = re.compile(r"[A-Za-z][A-Za-z0-9+#._-]{0,19}")
GB = 1000 ** 3

# Download sizes from ollama.com/library, rounded up. Used to explain and to check disk space.
SIZES = {
    "qwen3.5:0.8b": 1.3, "qwen3.5:2b": 3.1, "qwen3.5:4b": 4.0, "qwen3.5:9b": 7.6,
    "qwen2.5-coder:0.5b": 0.4, "qwen2.5-coder:1.5b": 1.0, "qwen2.5-coder:3b": 1.9,
    "qwen2.5-coder:7b": 4.7, "qwen2.5-coder:14b": 9.0,
}

# The AI window's first page: what each mode does, in one line.
GUIDE = {"skriva": "Skriv, förbättra, översätt eller sammanfatta text.",
         "kod": "Förklara kod, få ett exempel eller hitta felet i ett felmeddelande.",
         "bild": "Bifoga en bild: AI beskriver den, läser av text och svarar på frågor."}
WHAT = {"skriva": "skriva", "kod": "kod", "bild": "bilder"}


def model_status(mode, name, has):
    """One line about the mode's model: not checked yet (None), here (True) or missing (False)."""
    size = SIZES.get(name)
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
               "tydligt. Hjälp till att skriva, förbättra, översätta och sammanfatta text."),
    "kod": ("Kod", "Du är programmeringshjälpen i KLART OS. Svara kort. Lägg kod i kodblock med "
            "språket angivet och förklara bara det som behövs."),
    "bild": ("Bild", "Du tittar på bilder som användaren bifogar i KLART OS. Beskriv vad som syns, "
             "läs av text och svara på frågor om bilden. Svara på samma språk som frågan."),
}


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
        notes.append("Grafikkortet används inte än. AI räknar på processorn.")
    name, _, text, code = TIERS[level]
    return Advice(name, text, code, notes)


def model_for(mode, prefs, advice):
    if mode == "kod":
        return prefs.get("ai_code") or advice.code
    return prefs.get("ai_text") or advice.text


def size_text(gb):
    return f"{gb:.1f} GB".replace(".", ",") if gb < 10 else f"{gb:.0f} GB"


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

    def delete(self, name):
        self.request("/api/delete", {"model": name}, method="DELETE").close()

    def chat(self, model, messages, token=lambda text: None, cancelled=lambda: False):
        """Stream an answer. think=False keeps thinking models from writing their reasoning."""
        parts = []
        body = {"model": model, "messages": messages, "stream": True, "think": False}
        for item in self.stream("/api/chat", body, timeout=900):
            piece = item.get("message", {}).get("content", "")
            if piece:
                parts.append(piece)
                token(piece)
            if cancelled():
                break
            if item.get("done"):
                break
        return "".join(parts)


def message(mode, text, images=()):
    """One user turn. Pictures go as base64, which is what Ollama expects."""
    turn = {"role": "user", "content": text}
    encoded = [base64.b64encode(Path(p).read_bytes()).decode() for p in images]
    if encoded:
        turn["images"] = encoded
    return turn


def conversation(mode, turns):
    return [{"role": "system", "content": MODES[mode][1]}, *turns]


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
