"""Offline mixer, SDL2 playback, presets and optional local Ollama control."""

import ctypes as C
from dataclasses import dataclass, asdict
import http.client
import json
import re
import secrets
import threading
import time
import wave
from pathlib import Path

RATE, BLOCK = 48000, 960
MODES = ("Fokus", "Driv", "Balans", "Skapa", "Vila")
DESC = (
    "Stadig puls och mjuka syntklanger",
    "Tydlig bas och tätare rytm",
    "Luftiga ackord med lätt puls",
    "Lekfull rytm och ljusa toner",
    "Långa klanger utan trummor",
)
PRESETS = [
    (116, 63, 38, 44, 65),
    (124, 88, 60, 62, 79),
    (94, 38, 22, 42, 52),
    (108, 68, 31, 76, 53),
    (68, 17, 9, 24, 34),
]
KEYS = ("tempo", "energy", "pulse", "light", "bass")
LIMITS = [(55, 150)] + [(0, 100)] * 4


@dataclass(frozen=True)
class Mix:
    mode: int
    seed: int
    tempo: int
    energy: int
    pulse: int
    light: int
    bass: int

    def __post_init__(self):
        checks = zip(asdict(self).values(), [(0, 4), (1, 4294967295)] + LIMITS)
        if any(type(x) is not int or not lo <= x <= hi for x, (lo, hi) in checks):
            raise ValueError("Ogiltiga ljudinställningar")

    def args(self):
        return [self.tempo, self.energy / 100, self.pulse / 100, self.light / 100, self.bass / 100]


def new_seed():
    return secrets.randbelow(4294967295) + 1


def preset(mode=0, seed=None, prefs=None):
    vals = PRESETS[mode]
    if prefs and str(mode) in prefs:
        vals = [round(0.25 * a + 0.75 * b) for a, b in zip(vals, prefs[str(mode)])]
    return Mix(mode, seed or new_seed(), *vals)


def learn(prefs, mix):
    values = [getattr(mix, k) for k in KEYS]
    key = str(mix.mode)
    before = prefs.get(key, values)
    prefs[key] = [round(0.4 * a + 0.6 * b) for a, b in zip(before, values)]


dll = C.CDLL(str(Path(__file__).resolve().with_name("libflow.so")))
P, D, I = C.c_void_p, C.c_double, C.c_int
dll.flow_new.argtypes = [C.c_uint32, I] + [D] * 5
dll.flow_new.restype = P
dll.flow_free.argtypes = [P]
dll.flow_render.argtypes = [P, P, I] + [D] * 6
dll.flow_pcm.argtypes = [P, P, P, I] + [D] * 4
for f in (dll.flow_free, dll.flow_pcm, dll.flow_render):
    f.restype = None


class Voice:
    def __init__(self, mix):
        self.mix = mix
        self.ptr = dll.flow_new(mix.seed, mix.mode, *mix.args())
        if not self.ptr:
            raise MemoryError()
        self.samples = (C.c_float * (BLOCK * 2))()

    def __del__(self):
        if getattr(self, "ptr", None):
            dll.flow_free(self.ptr)

    def render(self, n, volume):
        dll.flow_render(self.ptr, self.samples, n, *self.mix.args(), volume)
        return self.samples


class Mixer:
    def __init__(self, mix):
        self.voice = Voice(mix)
        self.old = None
        self.frames = self.cross = 0
        self.out = (C.c_int16 * (BLOCK * 2))()
        self.gain = 0.0

    def block(self, mix, volume=1.0, end=0, n=BLOCK, fade_out=False):
        if not 0 < n <= BLOCK or not 0 <= volume <= 1:
            raise ValueError("Ogiltig blockstorlek eller volym")
        cur = self.voice.mix
        if (mix.seed, mix.mode) != (cur.seed, cur.mode):
            if not self.old:
                self.old, self.voice = self.voice, Voice(mix)
                self.cross = 0
        else:
            self.voice.mix = mix
        b = self.voice.render(n, volume)
        a = self.old.render(n, volume) if self.old else None
        start = self.cross
        self.cross = min(1.0, start + n / (1.6 * RATE))
        self.frames += n
        gain = min(1.0, self.frames / (RATE * 0.6))
        if end:
            gain *= max(0.0, min(1.0, (end - self.frames) / min(2 * RATE, end * 0.35)))
        if fade_out:
            gain = 0.0
        dll.flow_pcm(self.out, a if self.old else b, b if self.old else None, n, start, self.cross, self.gain, gain)
        if self.cross >= 1:
            self.old = None
        self.gain = gain
        return self.out


def render(mix, seconds, path=None, progress=None):
    if not 0 < seconds <= 4 * 3600:
        raise ValueError("Välj högst fyra timmar")
    total = round(seconds * RATE)
    engine = Mixer(mix)
    target = wave.open(str(path), "wb") if path else None
    try:
        if target:
            target.setparams((2, 2, RATE, 0, "NONE", ""))
        while engine.frames < total:
            n = min(total - engine.frames, BLOCK)
            buf = engine.block(mix, end=total, n=n)
            if target:
                target.writeframesraw(memoryview(buf).cast("B")[: n * 4])
            if progress and engine.frames % RATE == 0:
                progress(engine.frames / total)
    finally:
        if target:
            target.close()


class Spec(C.Structure):
    _fields_ = [
        ("freq", I),
        ("format", C.c_uint16),
        ("channels", C.c_uint8),
        ("silence", C.c_uint8),
        ("samples", C.c_uint16),
        ("padding", C.c_uint16),
        ("size", C.c_uint32),
        ("callback", P),
        ("userdata", P),
    ]


class Device:
    def __init__(self):
        s = self.s = C.CDLL("libSDL2-2.0.so.0")
        s.SDL_GetError.restype = C.c_char_p
        s.SDL_QueueAudio.argtypes = [C.c_uint32, P, C.c_uint32]
        if s.SDL_InitSubSystem(16):
            raise RuntimeError(s.SDL_GetError().decode())
        self.id = s.SDL_OpenAudioDevice(None, 0, C.byref(Spec(RATE, 0x8010, 2, 0, 1024)), None, 0)
        if not self.id:
            err = s.SDL_GetError().decode()
            s.SDL_QuitSubSystem(16)
            raise RuntimeError(err)
        s.SDL_PauseAudioDevice(self.id, 0)

    def close(self):
        self.s.SDL_CloseAudioDevice(self.id)
        self.s.SDL_QuitSubSystem(16)

    def queued(self):
        return self.s.SDL_GetQueuedAudioSize(self.id) // 4

    def put(self, buf):
        if self.s.SDL_QueueAudio(self.id, buf, C.sizeof(buf)):
            raise RuntimeError(self.s.SDL_GetError().decode())


def wav_bytes(seconds):
    """The size of a WAV file from Flow: 48 kHz, 16-bit stereo, and its 44-byte header."""
    return 44 + round(seconds * RATE) * 4


class Player:
    """Only this thread operates SDL. Immutable settings cross the thread boundary. Paused, the
    thread sleeps until playing is set again or the player closes: no wake-ups while it is quiet."""

    def __init__(self, mix):
        self.wake = threading.Event()
        self.mix = mix
        self.volume = 0.48
        self.limit = 0
        self.playing = self.closed = False
        self.seconds = 0
        self.epoch = 0
        self.error = ""
        self.finished = False
        self.thread = threading.Thread(target=self.worker, daemon=True)
        self.thread.start()

    @property
    def playing(self):
        return self._playing

    @playing.setter
    def playing(self, value):
        self._playing = bool(value)
        if value:
            self.wake.set()

    def reset(self):
        self.epoch += 1
        self.seconds = 0
        self.finished = False

    def worker(self):
        # A device is only opened after the engine is made, so the fade-out always has one.
        device = engine = None
        epoch = -1
        while not self.closed:
            try:
                if not self.playing:
                    if device:
                        device.put(engine.block(engine.voice.mix, self.volume, fade_out=True))
                        time.sleep(min(0.16, device.queued() / RATE + 0.025))
                        device.close()
                        device = None
                    self.wake.clear()
                    if not self.playing and not self.closed:  # Set again after the clear: no wait.
                        self.wake.wait()
                    continue
                if epoch != self.epoch:
                    epoch = self.epoch
                    engine = Mixer(self.mix)
                if not device:
                    device = Device()
                if device.queued() > BLOCK * 4:
                    time.sleep(0.009)
                    continue
                end = self.limit * RATE
                if end and engine.frames >= end:
                    self.playing = False
                    self.finished = True
                    continue
                buf = engine.block(self.mix, self.volume, end)
                device.put(buf)
                if epoch == self.epoch:
                    self.seconds = engine.frames / RATE
            except Exception as exc:
                if device:
                    device.close()
                    device = None
                self.playing = False
                self.error = str(exc)
        if device:
            device.close()

    def close(self):
        self.closed = True
        self.playing = False
        self.wake.set()
        self.thread.join(0.6)


def ollama(path, data=None):
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=90 if data else 3)
    try:
        conn.request(
            "POST" if data else "GET", path, json.dumps(data) if data else None, {"Content-Type": "application/json"}
        )
        r = conn.getresponse()
        if r.status != 200:
            raise ValueError("Ollama svarade med felkod " + str(r.status))
        return json.loads(r.read(1024 * 1024))
    finally:
        conn.close()


def interpret(text):
    models = ollama("/api/tags")["models"]
    local = [
        m
        for m in models
        if not m.get("remote_host")
        and not m.get("remote_model")
        and "cloud" not in m["name"].lower()
        and m.get("size", 0) > 0
        and not re.search("embed|bge-|nomic-", m["name"], re.I)
    ]
    if not local:
        raise ValueError("Ingen lokal textmodell hittades")
    model = min(local, key=lambda m: m["size"])["name"]
    schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            k: {"type": "integer", "minimum": lo, "maximum": hi}
            for k, (lo, hi) in zip(("mode",) + KEYS + ("minutes",), [(0, 4)] + LIMITS + [(0, 240)])
        },
    }
    schema["required"] = list(schema["properties"])
    prompt = (
        "Translate the music request to settings. mode 0 focus, 1 drive, "
        "2 balance, 3 creative, 4 rest. tempo in bpm. energy controls rhythm, pulse "
        "is modulation, light is brightness, bass is bass level. Each 0 to 100. "
        "minutes 0 unless duration given. Return JSON only. Request: " + text[:600]
    )
    result = ollama(
        "/api/generate",
        dict(
            model=model,
            prompt=prompt,
            format=schema,
            stream=False,
            options={"temperature": 0.1, "num_predict": 180, "num_ctx": 2048},
        ),
    )
    obj = json.loads(result["response"])
    mins = obj.pop("minutes")
    if type(mins) is not int or not 0 <= mins <= 240:
        raise ValueError("Ogiltig tid")
    return Mix(seed=new_seed(), **obj), mins, model


def rules(text, current):
    s = text.casefold()
    m = current.mode
    for i, words in enumerate(
        (
            "fokus|programmer|koncentr|arbete|focus|coding",
            "energi|driv|träna|pigg|snabb|energetic",
            "balans|lugn|mjuk|balance|calm",
            "kreativ|skapa|skriva|create|creative",
            "vila|sov|somna|utan trummor|rest|no drums",
        )
    ):
        if re.search(words, s):
            m = i
    data = asdict(preset(m))
    for k, words, v in [
        ("light", "mörk|dov|dark", 20),
        ("light", "ljus|bright", 80),
        ("bass", "djup bas|mörk bas|tung bas|mer bas|deep bass|more bass", 86),
        ("bass", "utan bas", 0),
        ("bass", "mindre bas", 26),
        ("pulse", "tydlig puls|jämn puls", 55),
        ("pulse", "utan puls", 0),
        ("energy", "stillsam|låg energi", 19),
        ("energy", "energirik|hög energi", 89),
    ]:
        if re.search(words, s):
            data[k] = v
    bpm = re.search(r"(\d+)\s*bpm", s)
    if bpm:
        data["tempo"] = min(150, max(55, int(bpm[1])))
    t = re.search(r"(\d+|en|ett|två|tre|fyra)\s*(tim|min|h\b)", s)
    mins = 0
    if t:
        v = {"en": 1, "ett": 1, "två": 2, "tre": 3, "fyra": 4}.get(t[1]) or int(t[1])
        mins = min(240, v * (1 if t[2] == "min" else 60))
    return Mix(**data), mins
