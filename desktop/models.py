"""AI-modeller: the models KLART offers for local AI, what each is good for and whether it fits this
computer. The page (modelspage.py) is a store of them, the AI window chooses among those on the computer.

A model is fetched by Ollama from its own library, by name, or from Hugging Face (hf.py). Sizes are what
Ollama's library says is fetched, read on 31 December 2026. The two that make pictures and music are fetched
with engines of their own (create.py). No GTK here.
"""
from dataclasses import dataclass
import threading
import create
from lang import T

# What a model is used for: (key, title, what it is). The order of the side panel.
USES = (
    ("skriva", "Skriva", "Skriva, förbättra, översätta och sammanfatta."),
    ("samtal", "Samtal", "Någon att resonera med: säger emot, frågar tillbaka och ger skäl."),
    ("kod", "Kod", "Skriva, förklara och rätta kod."),
    ("bild", "Se på bilder", "Beskriva bilder, läsa av text och svara på frågor om dem."),
    ("rita", "Skapa bilder", "Göra bilder av det du beskriver. Allt görs på den här datorn."),
    ("musik", "Skapa musik", "Göra musik av det du beskriver, med eller utan sång."),
    ("fri", "Utan spärrar", "Tränade för att inte vägra svara. Kontrollera själv det de säger."),
)
TITLES = {key: title for key, title, _about in USES}


@dataclass(frozen=True)
class Model:
    key: str  # Ollama's name for it.
    name: str
    maker: str
    size: float  # GB to fetch, and about what it takes on the disk.
    uses: tuple
    about: str
    ram: int = 0  # GB of memory, where it has been measured. Else worked out from its size.

    @property
    def memory(self):
        return self.ram or memory(self.size)

    def fits(self, ram):
        return ram >= self.memory - 0.8  # A computer with 8 GB says 7.6.


ALL = ("skriva", "samtal", "bild")
WORDS = ("skriva", "samtal")
MODELS = (
    Model("qwen3.5:0.8b", "Qwen 3.5 minst", "Alibaba", 1.3, ALL, "Snabb även på en gammal dator. Gör fel ibland."),
    Model("qwen3.5:2b", "Qwen 3.5 liten", "Alibaba", 2.7, ALL, "Text och bilder. En bra början med 8 GB minne."),
    Model("qwen3.5:4b", "Qwen 3.5 mellan", "Alibaba", 3.3, ALL, "Text och bilder. Säkrare på svenska än de mindre."),
    Model("qwen3.5:9b", "Qwen 3.5 stor", "Alibaba", 6.6, ALL, "Text och bilder. Bäst i familjen på en vanlig dator."),
    Model("gemma4:e2b", "Gemma 4 liten", "Google", 4.6, ALL, "Text och bilder. Gjord för små datorer."),
    Model("gemma4:e4b", "Gemma 4 mellan", "Google", 6.6, ALL, "Text och bilder, med längre och jämnare svar."),
    Model("gemma4:12b", "Gemma 4 stor", "Google", 8.0, ALL, "Text och bilder, för en dator med gott om minne."),
    Model("ministral-3:3b", "Ministral 3 liten", "Mistral", 3.0, WORDS, "Europeisk. Skriver kort och rakt."),
    Model("ministral-3:8b", "Ministral 3 mellan", "Mistral", 6.0, WORDS, "Europeisk. Bra på längre texter."),
    Model("qwen3:4b", "Qwen 3 mellan", "Alibaba", 2.5, WORDS, "Bara text. Lätt att köra."),
    Model("qwen3:8b", "Qwen 3 stor", "Alibaba", 5.2, WORDS, "Bara text. Jämnare svar än den mellersta."),
    Model("gpt-oss:20b", "GPT-OSS 20B", "OpenAI", 13.8, ("samtal", "skriva", "kod"), "Grundlig. Behöver mycket minne."),
    Model("qwen2.5-coder:0.5b", "Qwen Coder minst", "Alibaba", 0.4, ("kod",), "Korta kodrader på en gammal dator."),
    Model("qwen2.5-coder:1.5b", "Qwen Coder liten", "Alibaba", 1.0, ("kod",), "Enkla funktioner och förklaringar."),
    Model("qwen2.5-coder:3b", "Qwen Coder mellan", "Alibaba", 1.9, ("kod",), "Vardagskod i de flesta språk."),
    Model("qwen2.5-coder:7b", "Qwen Coder stor", "Alibaba", 4.7, ("kod",), "Längre kod och felsökning."),
    Model("qwen2.5-coder:14b", "Qwen Coder störst", "Alibaba", 9.0, ("kod",), "Säkrast i familjen. Behöver mycket minne."),
    Model("devstral-small-2:24b", "Devstral Small 2", "Mistral", 15.2, ("kod",), "För hela projekt, på en kraftfull dator."),
    Model("qwen3-coder:30b", "Qwen 3 Coder", "Alibaba", 18.6, ("kod",), "För hela projekt, på en kraftfull dator."),
    Model("dolphin-phi:2.7b", "Dolphin Phi", "Dolphin", 1.6, ("fri", *WORDS), "Liten och snabb. Bäst på engelska."),
    Model("huihui_ai/qwen3.5-abliterated:4b", "Qwen 3.5 mellan utan spärrar", "huihui_ai", 3.3, ("fri", *WORDS),
          "Qwen 3.5 där vägran är borttagen."),
    Model("dolphin3:8b", "Dolphin 3", "Dolphin", 4.9, ("fri", *WORDS, "kod"), "Den mest använda utan spärrar. Följer dina egna regler."),
    Model("huihui_ai/qwen3-abliterated:8b", "Qwen 3 stor utan spärrar", "huihui_ai", 5.0, ("fri", *WORDS),
          "Qwen 3 där vägran är borttagen."),
    # Only as their makers publish them.
    *(Model(kind.key, kind.name, kind.maker, kind.size, (kind.key,), kind.about, kind.ram) for kind in create.KINDS.values()),
)
BY_KEY = {model.key: model for model in MODELS}
SIZES = {model.key: model.size for model in MODELS}
MEMORY = (4, 6, 8, 12, 16, 24, 32, 48, 64, 128)  # GB, as computers are sold.


def memory(size):
    """The memory a computer should have for a model: the model itself, its context, and room for the
    desktop and a browser."""
    wanted = size * 1.2 + 2.3
    return next((step for step in MEMORY if step >= wanted), MEMORY[-1])


def fits(size, ram):
    return ram >= memory(size) - 0.8


def full(name):
    """Ollama's own spelling: a name without a tag means :latest."""
    return name if ":" in name else name + ":latest"


def title(key):
    """What a model is called in the window: the store's name, or the end of a longer one."""
    if key in BY_KEY:
        return BY_KEY[key].name
    return key.removesuffix(":latest").rsplit("/", 1)[-1]


def suits(key, use, sees=lambda _key: False):
    """Whether a model on the computer can be chosen for a use. Only pictures and code are special: a
    model that cannot see is no help with a picture, and one made for code writes poor letters."""
    model = BY_KEY.get(key)
    if use == "bild":
        return "bild" in model.uses if model else sees(key)
    if use == "kod":
        return True
    return model is None or model.uses != ("kod",)


def instead(use, here, ram):
    """The largest model on the computer that is made for a use and fits, or None. For the first time the
    AI is used, before anyone has chosen."""
    able = [key for key in here if key in BY_KEY and use in BY_KEY[key].uses and BY_KEY[key].fits(ram)]
    return max(able, key=lambda key: SIZES[key], default=None)


def translates(key):
    """Whether a model is good enough to put Swedish descriptions into English (create.english). The smallest
    made a red apple orange and a lighthouse a number: then the words do better as they are."""
    return SIZES.get(key, 9) >= 2


def groups(use, here, ram, advised=()):
    """[(heading, [Model, ...]), ...] for the page: on the computer, those that fit it with KLART's own
    choice first and then the largest, and those that ask for more memory. here: the names Ollama has."""
    chosen = [model for model in MODELS if use is None or use in model.uses]
    have = [model for model in chosen if model.key in here]
    rest = [model for model in chosen if model.key not in here]
    good = sorted((model for model in rest if model.fits(ram)), key=lambda model: (model.key not in advised, -model.size))
    large = [model for model in rest if model not in good]
    return [(name, found) for name, found in (("På datorn", have), ("Passar den här datorn", good),
                                              ("Kräver mer minne", large)) if found]


def other(name, size):
    """A model on the computer that the store does not have: fetched in the terminal or from Hugging Face."""
    return Model(name, title(name), "", round(size, 1), (), "Hämtad utanför listan.")


def from_hf(item):
    """A row for one of hf.search's answers."""
    owner, _, repo = item["repo"].partition("/")
    return Model(item["name"], repo.removesuffix("-GGUF").removesuffix("-gguf"), owner, item["size_gb"], (),
                 T("Från {owner}. Inte provad av KLART.", owner=owner))


def matches(model, text):
    words = text.casefold().split()
    about = " ".join((model.name, model.maker, model.key, model.about, *(TITLES[use] for use in model.uses))).casefold()
    return all(word in about for word in words)


class Shop:
    """Where a model comes from: Ollama's library, or an engine with its models (create.py). As ai.Ollama."""

    def __init__(self, client):
        self.client = client

    def pull(self, name, progress, cancelled):
        if name in create.KINDS:
            return create.fetch(create.KINDS[name], lambda done, total: progress(done, total, ""), cancelled)
        return self.client().pull(name, progress, cancelled)

    def delete(self, name):
        return create.remove(create.KINDS[name]) if name in create.KINDS else self.client().delete(name)


def made_here():
    """{key: bytes} of what can make pictures and music on this computer now, as Ollama says of its own."""
    return {key: sum(file.size for file in kind.files) for key, kind in create.KINDS.items() if create.here(kind)}


class Fetching:
    """The models on their way, for the whole desktop: a page that is closed and opened again shows the
    same. One thread each and not the desktop's own four, which would leave none for the folders."""

    def __init__(self, client, changed, spawn=lambda work: threading.Thread(target=work, daemon=True).start()):
        self.client, self.changed, self.spawn = client, changed, spawn
        self.now = {}  # name -> {"done": 0–1 or None, "stop": bool, "error": text}

    def busy(self, name):
        return name in self.now and not self.now[name]["error"]

    def start(self, name):
        if self.busy(name):
            return False
        state = self.now[name] = {"done": None, "stop": False, "error": ""}

        def progress(done, total, _status):
            if total:
                state["done"] = done / total
                self.changed(name)

        def work():
            try:
                self.client().pull(name, progress, lambda: state["stop"])
                self.now.pop(name, None)
            except Exception as err:  # Said on the row, with Hämta to try again.
                state["error"] = str(err)
                if state["stop"]:
                    self.now.pop(name, None)
            self.changed(name)
        self.spawn(work)
        self.changed(name)
        return True

    def stop(self, name):
        if name in self.now:
            self.now[name]["stop"] = True
