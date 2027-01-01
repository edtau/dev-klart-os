"""A second computer for table_probe.py: a table of its own in another process, told what to do line by line.
code WORDS: the code from the desktop. write TEXT: all of the page. add TEXT: at its end. read: what is in it."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import link
import table

work, port, page = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
folder = table.Folder(work / "Anteckningar", "laptopen")
folder.base.mkdir(parents=True, exist_ok=True)
state = {"place": None, "theirs": None}


def place(theirs):
    state["theirs"] = theirs or state["theirs"]
    return state["place"]


computer = link.Table(folder, link.Known(work / "bord.json"), work / "moten", place=place, call_port=port, talk_port=0, call_to=lambda: ["127.255.255.255"])
path = folder.base / page
for line in sys.stdin:
    what, _, words = line.rstrip("\n").partition(" ")
    words = json.loads(words) if words else ""
    out = "ok"
    try:
        if what == "code":
            out = computer.write_code(words)
        elif what in ("write", "add"):
            path.write_text((path.read_text() if what == "add" else "") + words)
            state["place"] = {"open": page, "at": len(path.read_text()), "ago": 0.1}
            computer.news(.05)
        elif what == "read":
            out = path.read_text() if path.exists() else ""
        elif what == "theirs":
            out = state["theirs"]
        elif what == "apart":
            computer.stop()
        elif what == "home":
            computer = link.Table(folder, link.Known(work / "bord.json"), work / "moten", place=place, call_port=port, talk_port=0, call_to=lambda: ["127.255.255.255"])
            computer.start()
    except OSError as err:
        out = f"error: {err}"
    print(json.dumps(out), flush=True)
time.sleep(.1)
