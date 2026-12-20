"""The AI window on a disposable Labwc seat, answering with a real model through Ollama."""
import os
from pathlib import Path
import subprocess as sp
import time

assert os.environ["WLR_BACKENDS"] == "headless"
out = Path(os.environ["EVIDENCE"])
transcript = out / "transcript.tsv"


def send(*args):
    sp.run(["wtype", *args], check=True)
    time.sleep(.4)


def windows():
    return sp.check_output(["wlrctl", "toplevel", "list"], text=True)


def wait(check, what, tries=600, pause=.25):
    for _ in range(tries):
        if check():
            return
        time.sleep(pause)
    sp.run(["grim", str(out / "ai-timeout.png")])
    raise RuntimeError(f"Timed out waiting for {what}: {windows()}")


def answers():
    return transcript.read_text().splitlines() if transcript.exists() else []


env = {**os.environ, "KLART_AI_TRANSCRIPT": str(transcript)}
app = sp.Popen(["python3", "-B", "desktop/aiwindow.py"], env=env)
try:
    wait(lambda: "AI" in windows(), "the AI window")
    time.sleep(3)  # Ollama answers and the model check finishes.
    sp.run(["grim", str(out / "ai-tom.png")], check=True)
    send("Skriv en mening om hösten.")
    send("-k", "Return")
    wait(lambda: len(answers()) >= 1, "a written answer", tries=1200)
    time.sleep(.5)
    sp.run(["grim", str(out / "ai-skriva.png")], check=True)
    print("PASS AI window answered:", answers()[0][:160], flush=True)
    send("-M", "ctrl", "-k", "2", "-m", "ctrl")
    time.sleep(1)
    send("Skriv en Python-funktion som adderar två tal.")
    send("-k", "Return")
    wait(lambda: len(answers()) >= 2, "a code answer", tries=1200)
    time.sleep(.5)
    sp.run(["grim", str(out / "ai-kod.png")], check=True)
    assert answers()[1].startswith("kod\t"), answers()
    print("PASS code mode answered:", answers()[1][:160], flush=True)
finally:
    app.terminate()
    sp.run(["labwc", "--exit"])
