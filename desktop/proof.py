"""A manuscript read through by the local AI: what it would change, word by word. No GTK here.

A small model is a poor editor and a tireless one. It reads a few paragraphs at a time and writes them again
with the faults put right; what differs is found here, and each difference has to look like a correction before
it is shown: not another number, not another name, not a sentence it liked better. What is left are suggestions.
Nothing in the book is changed by them until the writer says so.
"""
from dataclasses import dataclass
from difflib import SequenceMatcher
import re

ROOM = 900  # Characters in one reading: a dialogue needs its neighbours, and a small model loses long texts.
WORD = r"\w+(?:[-’']\w+)*"
TOKEN = re.compile(WORD + r"|\s+|[^\w\s]")
QUOTES, DASHES = "\"”“„»«", "-–—"
TELL = {
    "sv": """Du är korrekturläsare för en svensk roman. Skriv av texten och rätta bara det som är fel:
- stavfel: "Han sätte sig på stollen." → "Han satte sig på stolen."
- särskrivningar: "en läder jacka och en kaffe kopp" → "en läderjacka och en kaffekopp"
- ord som står två gånger: "hon gick gick hem" → "hon gick hem"
- grammatik: "ett liten hund" → "en liten hund", "Dem gick." → "De gick.", "jag såg de" → "jag såg dem"
Allt annat står kvar precis som det är: stil, ordval, talspråk och dialekt i repliker, namn, siffror, korta och ofullständiga meningar.
Svara med hela texten i samma stycken och inget mer.""",
    "en": """You are the proofreader of a novel. Copy the text and correct only what is wrong:
- spelling: "He recieved a lettter." → "He received a letter."
- words wrongly split or joined: "He went in side." → "He went inside."
- words that stand twice: "she went went home" → "she went home"
- grammar: "they was late" → "they were late", "its raining" → "it's raining", "I should of known" → "I should have known"
Everything else stays exactly as it is: style, choice of words, slang and dialect in dialogue, names, numbers, short and incomplete sentences.
Answer with the whole text in the same paragraphs and nothing more.""",
}
# The models that were good enough at it, the best first, and the memory they want (tests/book_trial.py).
MODELS = (("gemma4:e4b", 10), ("gemma4:e2b", 0))


def model(ram_gb):
    return next(name for name, memory in MODELS if ram_gb >= memory)


@dataclass(frozen=True)
class Change:
    start: int  # Where in the paragraph, in characters.
    end: int
    old: str
    new: str


def same(token):
    """Tokens that only differ in how a quote or a dash is drawn are the same: the book's own stay."""
    if token in QUOTES:
        return '"'
    if token in DASHES:
        return "-"
    return " " if token.isspace() else token


def changes(before, after):
    """Every difference between a paragraph and the model's, as whole words."""
    one, two = TOKEN.findall(before), TOKEN.findall(after.replace("...", "…") if "…" in before else after)
    places, at = [], 0
    for token in one:
        places.append(at)
        at += len(token)
    places.append(at)
    spans = [[a, b, c, d] for kind, a, b, c, d in
             SequenceMatcher(None, [same(t) for t in one], [same(t) for t in two], autojunk=False).get_opcodes() if kind != "equal"]
    joined = []
    for span in spans:  # Two with only a space between are one: "i hop" to "ihop", and a turned round pair of words.
        if joined and "".join(one[joined[-1][1]:span[0]]).isspace():
            joined[-1][1], joined[-1][3] = span[1], span[3]
        else:
            joined.append(span)
    return [Change(places[a], places[b], "".join(one[a:b]), "".join(two[c:d])) for a, b, c, d in joined]


def alike(old, new):
    return SequenceMatcher(None, old.casefold(), new.casefold(), autojunk=False).ratio()


# Small words that are taken for each other, too short to look alike.
SMALL = {frozenset(pair.split("/")) for pair in (
    "de/dem han/honom hon/henne sin/hans sin/hennes sitt/hans sitt/hennes sina/deras var/vart en/ett den/det jag/mig du/dig vi/oss ni/er "
    "att/och enda/ända då/när än/ännu i/på som/där vist/visst är/var "
    "is/are was/were say/said of/have has/have do/does go/goes i/me he/him she/her they/them we/us who/whom a/an to/too then/than "
    "their/there lay/lie laid/lay see/saw come/came").split()}
# What people say, and a writer writes on purpose: never put right.
SPOKEN = frozenset(
    "nån nåt nåra nånting nånstans nånsin sån sånt såna dom mej dej sej sen va å ä e int inge nå la sa ska "
    "ain't gonna wanna gotta kinda sorta 'em em y'all ya cuz 'cause cause til 'til dunno lemme gimme nope yeah".split())


def correction(change, names=frozenset()):
    """Whether a difference looks like a fault put right, and not like something the model would rather have written."""
    old, new = change.old.strip(), change.new.strip()
    was, now = re.findall(WORD, old), re.findall(WORD, new)
    if re.findall(r"\d+", old) != re.findall(r"\d+", new):
        return False
    if now and any((word in names or word.casefold() in SPOKEN) and word not in now for word in was):
        return False
    if len(was) > 6 or len(now) > 6:
        return False
    if not was and not now:  # A comma or a full stop.
        return len(old) <= 2 and len(new) <= 2
    if not now:  # Taken away: only one of two that were the same.
        return len(was) == 1 and len(old) <= 12
    if not was:  # A small word that was missing.
        return len(now) == 1 and len(now[0]) <= 5
    if "".join(was).casefold() == "".join(now).casefold():
        return True  # Written apart or together, or a capital letter.
    if len(was) == len(now):
        return all(a == b or alike(a, b) >= .6 or frozenset((a.casefold(), b.casefold())) in SMALL for a, b in zip(was, now))
    return alike(old, new) >= .7


def repeated(before, change):
    """Whether what is taken away stands twice."""
    word = change.old.strip().casefold()
    return bool(re.search(rf"\b{re.escape(word)}\s+{re.escape(word)}\b", before, re.I))


def suggestions(before, after, names=frozenset()):
    """What is worth showing of a paragraph the model has written again. None when it wrote something else."""
    after = clean(after)
    if not after or not .7 <= len(after) / max(1, len(before)) <= 1.4:
        return None
    found = changes(before, after)
    if sum(len(change.old) for change in found) > .5 * len(before) and len(before) > 60:
        return None
    return [change for change in found if correction(change, names)
            and (change.new.strip() or not re.search(r"\w", change.old) or repeated(before, change))]


def clean(text):
    """The model's text without what it put around it."""
    text = re.sub(r"^```\w*\n|\n```$", "", text.strip())
    return text.strip()


def worth(text):
    """Whether there is anything to correct in a paragraph: a line of stars between two scenes is not read."""
    return len(re.findall(r"[^\W\d_]{2,}", text)) > 1


def readings(paragraphs, room=ROOM):
    """[[index, ...], ...]: which paragraphs are read together. Empty ones are left out."""
    out, held = [], 0
    for index, text in enumerate(paragraphs):
        if not worth(text):
            continue
        if out and held + len(text) <= room:
            out[-1].append(index)
            held += len(text)
        else:
            out.append([index])
            held = len(text)
    return out


def read(paragraphs, indexes, chat, task="sv", names=frozenset()):
    """{index: [Change, ...]} for paragraphs read together. chat(messages) asks the model. When it loses count
    of the paragraphs they are read one by one."""
    texts = [paragraphs[index].strip() for index in indexes]
    answer = clean(chat([{"role": "system", "content": TELL[task]}, {"role": "user", "content": "\n\n".join(texts)}]))
    parts = [part for part in re.split(r"\n\s*\n", answer) if part.strip()]
    if len(parts) != len(texts):
        if len(texts) == 1:
            parts = [" ".join(parts)]
        else:
            out = {}
            for index in indexes:
                out.update(read(paragraphs, [index], chat, task, names))
            return out
    out = {}
    for index, text, part in zip(indexes, texts, parts):
        lead = len(paragraphs[index]) - len(paragraphs[index].lstrip())
        out[index] = [Change(c.start + lead, c.end + lead, c.old, c.new) for c in suggestions(text, part, names) or ()]
    return out


def names(text):
    """Words written with a capital in the middle of sentences, more than once: people and places, and never changed."""
    found = {}
    for word in re.findall(r"(?<=[\wåäö,] )([A-ZÅÄÖ][\wåäö]+)", text):
        found[word] = found.get(word, 0) + 1
    return frozenset(word for word, times in found.items() if times > 1)
