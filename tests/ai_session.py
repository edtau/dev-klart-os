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
    # A document goes with the question: the answer can only come from it.
    note = out / "kodord.txt"
    note.write_text("Mötesanteckning.\nKodordet för festen är BLÅBÄRSPAJ.\nVi ses klockan sju.\n")
    sp.run(["python3", "-B", "desktop/aiwindow.py", str(note)], env=env, check=True)
    send("-M", "ctrl", "-k", "1", "-m", "ctrl")
    time.sleep(1)
    sp.run(["python3", "-B", "desktop/aiwindow.py", str(note)], env=env, check=True)
    time.sleep(1)
    send("Vilket är kodordet för festen?")
    send("-k", "Return")
    wait(lambda: len(answers()) >= 3, "an answer about the document", tries=1200)
    time.sleep(.5)
    sp.run(["grim", str(out / "ai-dokument.png")], check=True)
    assert "blåbär" in answers()[2].lower(), answers()[2]
    print("PASS document mode answered:", answers()[2][:160], flush=True)
    # Datorns hälsa → Fråga AI: the report is attached, the question written and sent by itself.
    import sys
    sys.path.insert(0, "desktop")
    import health
    facts = dict(klart="0.5.0~alpha20", os="Debian GNU/Linux 13 (trixie)", kernel="6.12", cpu="Intel Core i5-3320M",
                 cores=4, avx2=True, gpus=["Intel"], ram_gb=7.6, available_gb=3.2, swap_gb=2.0, swap_used_gb=0.0,
                 home_free_gb=80.0, home_total_gb=250.0, desktop="wayfire", glass=True, index_files=True, boot_s=31.0,
                 slowest=[], temp_c=97, battery_pct=None, models_gb=3.1, ai_fits=("qwen3.5:2b", "qwen2.5-coder:1.5b"),
                 top_memory=[], failed=[], trash_mb=0, thumbnails_mb=0, reboot_needed=False, updates_days=1, live=False)
    health.save_report(health.report(facts, health.findings(facts)))
    sp.run(["python3", "-B", "desktop/aiwindow.py", "halsa"], env=env, check=True)
    wait(lambda: len(answers()) >= 4, "an answer about the health report", tries=1200)
    time.sleep(.5)
    sp.run(["grim", str(out / "ai-halsa.png")], check=True)
    said = answers()[3].lower()
    assert any(word in said for word in ("varm", "värme", "temperatur", "°c", "fläkt", "kyl", "luft")), said
    print("PASS health report answered:", answers()[3][:200], flush=True)
    # A ? in the search: its own thread, sent at once; the status line says where it ran and how fast.
    sp.run(["python3", "-B", "desktop/aiwindow.py", "?Vad heter Sveriges huvudstad? Svara med ett ord."], env=env, check=True)
    wait(lambda: len(answers()) >= 5, "an answer to a question from the search", tries=1200)
    time.sleep(2)  # Ollama's /api/ps for the status line.
    sp.run(["grim", str(out / "ai-fraga-fran-sok.png")], check=True)
    assert "stockholm" in answers()[4].lower(), answers()[4]
    print("PASS question from the search answered:", answers()[4][:160], flush=True)
    # Utforskaren → Sammanfatta med AI: the document attached, the summary asked for, the answer bar under it.
    sp.run(["python3", "-B", "desktop/aiwindow.py", "sammanfatta:" + str(note)], env=env, check=True)
    wait(lambda: len(answers()) >= 6, "a summary of the document", tries=1200)
    time.sleep(1)
    sp.run(["grim", str(out / "ai-sammanfattning.png")], check=True)
    said = answers()[5].lower()
    assert "blåbär" in said or "sju" in said or "fest" in said, said
    print("PASS summary answered:", answers()[5][:200], flush=True)
    # Kopiera: the answer bar's first button, Ctrl + Shift + C from the keyboard.
    send("-M", "ctrl", "-M", "shift", "-k", "c", "-m", "shift", "-m", "ctrl")
    time.sleep(.5)
    sp.run(["grim", str(out / "ai-kopierat.png")], check=True)
    # Datorn (Ctrl + 4), KLART-hjälpen: the answer comes from KLART's own key list, even from the smallest model.
    send("-M", "ctrl", "-k", "4", "-m", "ctrl")
    time.sleep(1)
    send("Hur låser jag skärmen?")
    send("-k", "Return")
    # KLART's own lines come at once, long before the model's answer.
    klart = Path(str(transcript) + "-klart")
    wait(lambda: klart.exists() and klart.read_text().strip(), "KLART's own lines", tries=50)
    assert len(answers()) == 6, "the lines came only with the answer"
    assert "Super + L" in klart.read_text(), klart.read_text()
    sp.run(["grim", str(out / "ai-datorn-direkt.png")], check=True)
    print("PASS Datorn shows KLART's lines before the model answers:", klart.read_text().strip()[:160], flush=True)
    wait(lambda: len(answers()) >= 7, "an answer about this computer", tries=1200)
    time.sleep(.5)
    sp.run(["grim", str(out / "ai-datorn.png")], check=True)
    assert answers()[6].startswith("datorn\t"), answers()[6]
    assert "super" in answers()[6].lower(), answers()[6]
    print("PASS Datorn answered from KLART's keys:", answers()[6][:200], flush=True)
finally:
    app.terminate()
    sp.run(["labwc", "--exit"])
