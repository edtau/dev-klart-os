"""The search KLART had before (its list in fuzzel), asked the answer key in search_truth.py: what
Enter opens for each thing typed. Runs in headless Labwc with an ephemeral home (tests/open.sh).
Usage: python3 tests/fuzzel_truth.py [ROWS]   also counts an answer on one of the first ROWS rows.
"""
from pathlib import Path
import os
import runpy
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "desktop"), str(ROOT / "tests")]
import catalog  # noqa: E402
import findex  # noqa: E402
import search_truth as truth  # noqa: E402

HOME = Path.home()
assert HOME == Path("/home/klart") and os.getuid() != 0 and os.environ.get("WLR_BACKENDS") == "headless"
K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))


def programs():
    """A menu entry for every program on the ISO, so the list is as long as on a real computer."""
    folder = HOME / ".local/share/applications"
    folder.mkdir(parents=True, exist_ok=True)
    for app_id, entry in catalog.NAMES.items():
        if not app_id.startswith("klart-"):
            (folder / app_id).write_text(f"[Desktop Entry]\nType=Application\nName={entry[0]}\nExec=true\n")


def answer(entries, text, down):
    proc = subprocess.Popen(["fuzzel", "--dmenu", *K["look"]("Sök")], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    proc.stdin.write("\n".join(entries) + "\n")
    proc.stdin.close()
    proc.stdin = None  # communicate() would write to it again.
    time.sleep(.45)
    keys = [part for _ in range(down) for part in ("-k", "Down")]
    subprocess.run(["wtype", "-s", "20", text, "-s", "120", *keys, "-s", "30", "-k", "Return"], check=True)
    try:
        return proc.communicate(timeout=4)[0].rstrip("\n")
    except subprocess.TimeoutExpired:
        proc.kill()
        return ""


def main(rows=1):
    programs()
    print("files", truth.build(HOME))
    files, _dirs = findex.scan(findex.roots([], HOME))[:2]
    findex.write(findex.index_path(HOME), files)
    entries, apps = K["search_entries"]()

    def told(label):
        command = entries.get(label)
        path = command[-1] if isinstance(command, tuple) and str(command[-1]).startswith(str(HOME)) else None
        return label.split(K["SEP"])[0], path and path[len(str(HOME)) + 1:]
    print("rows in the list", len(entries))
    for name in ("TUNED", "HELD"):
        asked = getattr(truth, name)
        hits = [0] * rows
        for text, wanted in asked:
            for down in range(rows):
                label = answer(entries, text, down)
                if truth.right(told(label), wanted):
                    for n in range(down, rows):
                        hits[n] += 1
                    break
                if down == 0:
                    print(f"  {text!r} gave {label!r}")
        print(f"TRUTH fuzzel {name} first {hits[0]}/{len(asked)}" +
              (f", among {rows} {hits[-1]}/{len(asked)}" if rows > 1 else ""), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
