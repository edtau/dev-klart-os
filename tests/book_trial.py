"""How good a real model is at proofreading Swedish prose, and how fast (proof.py). bokprov.yml runs it.
book_trial.py MODEL [TASK]: of the faults marked in prov/kapitel.txt, how many it puts right, and what else it changes."""
from pathlib import Path
import re
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "desktop"))
import ai  # noqa: E402
import proof  # noqa: E402

FAULT = re.compile(r"\{([^|]+)\|([^}]+)\}")


def main(model, task="ratta"):
    marked = [part for part in (HERE / "prov/kapitel.txt").read_text().split("\n\n") if part.strip()]
    wrong = [FAULT.sub(r"\1", part).strip() for part in marked]
    client, written, known = ai.Ollama(), [], proof.names("\n".join(wrong))

    def chat(messages):
        answer = client.chat(model, messages, temperature=0, limit=900)
        written.append((answer, client.speed or 0))
        return answer
    client.chat(model, [{"role": "user", "content": "Hej"}], limit=2)
    begun, found = time.monotonic(), {}
    for indexes in proof.readings(wrong):
        found.update(proof.read(wrong, indexes, chat, task, known))
    took = time.monotonic() - begun
    right = faults = 0
    extra, missed = [], []
    for index, part in enumerate(marked):
        text = wrong[index]
        for change in reversed(found.get(index, [])):
            text = text[:change.start] + change.new + text[change.end:]
        wanted = [(old, new) for old, new in FAULT.findall(part)]
        faults += len(wanted)
        good = proof.changes(wrong[index], FAULT.sub(r"\2", part).strip())
        left = proof.changes(text, FAULT.sub(r"\2", part).strip())
        for old, new in wanted:
            if any(change.old.strip() and change.old.strip() in old or change.new.strip() and change.new.strip() in new for change in left):
                missed.append(old)
            else:
                right += 1
        for change in found.get(index, []):
            if change not in good and not any(change.old.strip() in old and change.new.strip() in new for old, new in wanted):
                extra.append(f"{change.old!r}→{change.new!r}")
    words = sum(len(text.split()) for text in wrong)
    rates = [rate for _answer, rate in written if rate]
    print(f"BOK {model:16} {task:8} rätt {right}/{faults}  onödiga {len(extra)}  {took:5.0f} s för {words} ord = "
          f"{words / took * 3600:6.0f} ord/timme  {sum(rates) / max(1, len(rates)):.1f} token/s", flush=True)
    print("    missade:", ", ".join(missed), flush=True)
    print("    onödiga:", ", ".join(extra), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
