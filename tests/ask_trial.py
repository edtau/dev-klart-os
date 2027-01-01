"""Be with a real local model: sentences put in another way than ask.read() knows. What counts is that a sentence
is understood, or else that the model says so: a wrong reading is shown before Enter, but it is still wrong.
    python3 tests/ask_trial.py qwen3.5:0.8b [qwen3.5:2b …]   (needs Ollama; .github/workflows/be.yml)"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import ai
import ask
import search

# (the sentence, the verb, words that what it is about must have, words for where or the name). None: no request.
SENTENCES = (
    ("jag skulle vilja ha kapitel 1, 2 och 3 som en enda bok", "book", ("kapitel", "1", "3"), ()),
    ("kan kapitel 4 till 9 bli en pdf där omslaget ligger allra först", "book", ("kapitel", "4", "9"), ()),
    ("bilderna i Hämtat borde ligga i mappen Sommaren i stället", "move", ("bilderna",), ("sommaren",)),
    ("rapporten måste finnas i Dokument också, inte bara här", "copy", ("rapporten",), ("dokument",)),
    ("fotona i Semester är för stora, kan de bli mindre", "shrink", ("fotona", "semester"), ()),
    ("jag vill bli av med alla zip-filer i Hämtat", "trash", ("zip", "hamtat"), ()),
    ("brevet ska heta Till Anna från och med nu", "rename", ("brevet",), ("till", "anna")),
    ("allt i mappen Romanen ska ner i en zip-fil som jag kan skicka", "pack", ("romanen",), ()),
    ("vad finns det i spel.7z, jag vill ha ut det", "unpack", ("spel",), ()),
    ("please turn chapter 1 and chapter 2 into one pdf", "book", ("chapter", "1", "2"), ()),
    ("vad är klockan i Tokyo", None, (), ()),
    ("skriv en dikt om havet", None, (), ()),
    ("hur stor är min hårddisk", None, (), ()),
)


def right(wish, verb, what, where):
    if wish is None or verb is None:
        return wish is None and verb is None
    about = search.fold(f"{wish.what} {wish.first}")
    return wish.verb == verb and all(word in about for word in what) and all(word in search.fold(f"{wish.where} {wish.name}") for word in where)


def trial(model):
    client, good, wrong, refused, times = ai.Ollama(), 0, 0, 0, []
    for sentence, verb, what, where in SENTENCES:
        assert ask.read(sentence) is None, f"KLART reads this without a model: {sentence}"
        started = time.monotonic()
        try:
            wish = ask.by_model(client, model, sentence)
        except ask.Doubt:
            wish = None
        times.append(time.monotonic() - started)
        fine = right(wish, verb, what, where)
        good += fine
        refused += wish is None and not fine
        wrong += wish is not None and not fine
        print("RÄTT " if fine else "AVSTÅR" if wish is None else "FEL  ", sentence, "->", wish and (wish.verb, wish.what, wish.where, wish.first, wish.name), f"{times[-1]:.1f} s", flush=True)
    print(f"METRIC be {model}: {good} av {len(SENTENCES)} rätt, {refused} förstods inte, {wrong} fel, {sorted(times)[len(times) // 2]:.1f} s per mening", flush=True)


for name in sys.argv[1:]:
    ai.start(ai.Ollama())
    if not ai.Ollama().has(name):
        ai.Ollama().pull(name)
    trial(name)
