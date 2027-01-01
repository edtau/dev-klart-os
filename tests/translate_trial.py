"""What a real model makes of Swedish descriptions (create.english), for eyes: skapa.yml runs it.
translate_trial.py bild|musik MODEL"""
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import ai  # noqa: E402
import create  # noqa: E402

TEXTS = {"bild": ("en katt i ett fönster, akvarell", "en gammal man som läser en bok vid en öppen spis", "ett rött äpple och en grön kaffekopp på ett träbord",
                  "midsommarstång på en äng, folk som dansar, oljemålning", "omslag till en deckare: en övergiven fyr i storm, mörkt", "tomte i snö"),
         "musik": ("lugn akustisk gitarr och mjukt piano", "glad svensk visa med gitarr och kvinnlig sång", "mörk och spännande filmmusik med stråkar",
                   "åttiotalssynt, snabb, till ett spel", "vaggvisa på speldosa")}
what, model = sys.argv[1:3]
kind, client = create.PICTURE if what == "bild" else create.MUSIC, ai.Ollama()
for text in TEXTS[what]:
    begun = time.monotonic()
    said = create.english(text, lambda messages: client.chat(model, messages, limit=200, temperature=0), kind)
    print(f"ORD {model:14} {time.monotonic() - begun:4.1f} s  {text} = {said if said != text else '(as it was)'}", flush=True)
