"""Simulate a read-only note directory in the isolated Labwc integration job."""
from pathlib import Path
import os
import subprocess
import tempfile
import time


def wait_for_title(proc, text):
    for _ in range(50):
        assert proc.poll() is None, "Note window closed unexpectedly"
        windows = subprocess.check_output(["wlrctl", "toplevel", "list"], text=True)
        if text in windows:
            return
        time.sleep(.1)
    raise TimeoutError(text)


def run(home):
    note = home / ".local/share/klart/scratch.txt"
    note.parent.mkdir(parents=True)
    note.write_text("ÅÄÖ", encoding="utf-8")
    note.parent.chmod(0o500)
    proc = subprocess.Popen(["klart", "scratch"], env=dict(os.environ, HOME=str(home)))
    try:
        wait_for_title(proc, "Snabbanteckning")
        time.sleep(.3)
        subprocess.run(["wtype", "-k", "End", "-s", "100", "123", "-k", "Escape"], check=True)
        wait_for_title(proc, "Kunde inte spara")
        assert note.read_text(encoding="utf-8") == "ÅÄÖ"
        assert proc.poll() is None
        note.parent.chmod(0o700)
        subprocess.run(["wtype", "-k", "Escape"], check=True)
        assert proc.wait(timeout=5) == 0
        assert note.read_text(encoding="utf-8") == "ÅÄÖ123"
        assert list(note.parent.iterdir()) == [note]
        print("PASS read-only scratch, preserved text and successful retry")
    finally:
        note.parent.chmod(0o700)
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    assert Path.home() == Path("/home/klart") and os.geteuid() != 0
    assert os.environ.get("WLR_BACKENDS") == "headless"
    with tempfile.TemporaryDirectory() as home:
        run(Path(home))
