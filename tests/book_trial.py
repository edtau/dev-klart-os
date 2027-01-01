"""How good a real model is at proofreading prose, and how fast (proof.py). bokprov.yml runs it.
book_trial.py MODEL [WAY ...]: of the faults marked in prov/, how many it puts right, and what else it changes.
prov/rost.txt has no faults, only people who talk as they do: whatever is changed there is spoiled."""
from pathlib import Path
import re
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "desktop"))
import ai  # noqa: E402
import proof  # noqa: E402

FAULT = re.compile(r"\{([^|]+)\|([^}]+)\}")
SV = """Du är korrekturläsare för en svensk roman. Skriv av texten och rätta bara det som är fel:
- stavfel: "Han sätte sig på stollen." → "Han satte sig på stolen."
- särskrivningar: "en läder jacka och en kaffe kopp" → "en läderjacka och en kaffekopp"
- ord som står två gånger: "hon gick gick hem" → "hon gick hem"
- grammatik: "ett liten hund" → "en liten hund", "Dem gick." → "De gick.", "jag såg de" → "jag såg dem"
Allt annat står kvar precis som det är: stil, ordval, talspråk och dialekt i repliker, namn, siffror, korta och ofullständiga meningar.
Svara med hela texten i samma stycken och inget mer."""
EN = """You are the proofreader of a novel. Copy the text and correct only what is wrong:
- spelling: "He recieved a lettter." → "He received a letter."
- words wrongly split or joined: "He went in side." → "He went inside."
- words that stand twice: "she went went home" → "she went home"
- grammar: "they was late" → "they were late", "its raining" → "it's raining"
Everything else stays exactly as it is: style, choice of words, slang and dialect in dialogue, names, numbers, short and incomplete sentences.
Answer with the whole text in the same paragraphs and nothing more."""
WAYS = {  # name: (told, characters in a reading, times)
    "nu": (None, 900, 1), "exempel": ("SV", 900, 1), "korta": ("SV", 400, 1), "langa": ("SV", 1800, 1), "tva": ("SV", 900, 2),
}


def trial(model, way, name):
    told, room, times = WAYS[way]
    english = name.endswith("-en")
    tell = (EN if english else SV) if told else proof.TELL["ratta-en" if english else "ratta"]
    marked = [part for part in (HERE / f"prov/{name}.txt").read_text().split("\n\n") if part.strip()]
    wrong = [FAULT.sub(r"\1", part).strip() for part in marked]
    client, rates, known = ai.Ollama(), [], proof.names("\n".join(wrong))

    def chat(messages):
        answer = client.chat(model, messages, temperature=0, limit=1600)
        rates.append(client.speed or 0)
        return answer
    begun, texts = time.monotonic(), list(wrong)
    for _ in range(times):
        for indexes in proof.readings(texts, room):
            for index, found in proof.read(texts, indexes, chat, names=known, tell=tell).items():
                for change in reversed(found):
                    texts[index] = texts[index][:change.start] + change.new + texts[index][change.end:]
    took = time.monotonic() - begun
    right = faults = 0
    extra, missed = [], []
    for before, text, part in zip(wrong, texts, marked):
        wanted, whole = FAULT.findall(part), FAULT.sub(r"\2", part).strip()
        faults += len(wanted)
        left = proof.changes(text, whole)  # What still differs from the chapter without faults.
        lost = [old for old, new in wanted if any(c.old.strip() and c.old.strip() in old or c.new.strip() and c.new.strip() in new for c in left)]
        right, missed = right + len(wanted) - len(lost), missed + lost
        good = proof.changes(before, whole)
        extra += [f"{c.old!r}→{c.new!r}" for c in proof.changes(before, text) if c not in good
                  and not any(c.old.strip() in old and c.new.strip() in new for old, new in wanted)]
    words = sum(len(text.split()) for text in wrong)
    print(f"BOK {model:14} {way:8} {name:11} rätt {right}/{faults}  onödiga {len(extra)}  {took:4.0f} s för {words} ord = "
          f"{words / took * 3600:6.0f} ord/timme  {sum(rates) / max(1, len(rates)):.1f} token/s", flush=True)
    for title, found in (("missade", missed), ("onödiga", extra)):
        if found:
            print(f"    {title}:", ", ".join(found), flush=True)


if __name__ == "__main__":
    ai.Ollama().chat(sys.argv[1], [{"role": "user", "content": "Hej"}], limit=2)
    for way in sys.argv[2:] or WAYS:
        for name in ("kapitel", "rost", "chapter-en"):
            trial(sys.argv[1], way, name)
