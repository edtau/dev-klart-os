"""The installer window, page by page, with a fake disk and a fake root side. Touches no disk."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import installerapp  # noqa: E402
from installerapp import Gtk  # noqa: E402

out = Path(os.environ.get("EVIDENCE", "evidence"))
fixture = out / "lsblk.json"
fixture.write_text(json.dumps({"blockdevices": [
    {"name": "vdz", "path": "/dev/vdz", "type": "disk", "size": 256000000000, "model": "Testdisk", "rm": False, "ro": False,
     "children": [{"name": "vdz1", "path": "/dev/vdz1", "type": "part", "size": 120000000000, "fstype": "ntfs", "label": "Windows"}]},
    {"name": "vdy", "path": "/dev/vdy", "type": "disk", "size": 4000000000, "model": "Liten", "rm": True, "ro": False}]}))
fake = out / "fake-install.py"
fake.write_text("import sys, json, time\nplan = json.loads(sys.stdin.read())\nassert plan['confirm'] == '/dev/vdz'\n"
                "assert plan['password'] == 'hemligt123'\nassert plan['encrypt'] is True\nfor n, t in enumerate(['Förbereder disken', 'Kopierar KLART OS'], 1):\n"
                "    print(f'STEG {n}/2 {t}', flush=True); print(f'PROCENT {n * 50}', flush=True); time.sleep(.3)\nprint('KLART')\n")
installerapp.LSBLK = ["cat", str(fixture)]
installerapp.BACKEND = [sys.executable, str(fake)]
installerapp.live_device = lambda: None
installerapp.installer.secure_boot = lambda: False


def pump(seconds=0.4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.02)


def shot(name):
    pump(.6)
    subprocess.run(["grim", str(out / f"installer-{name}.png")], check=True)


app = installerapp.App()
app.register(None)
app.activate()
pump(1)
win = app.get_active_window()
assert win.current == "start" and win.next.get_sensitive()
shot("start")
win.go_next()
assert [d.reason for d in win.disks] == ["", "Mindre än 16 GB"]
# One usable disk is chosen already; with more, nothing is chosen until the user picks.
assert win.current == "disk" and win.disk.path == "/dev/vdz" and win.next.get_sensitive()
win.none_choice.set_active(True)
assert win.disk is not None  # Unticking by the hidden choice does not clear a real pick...
win.disk = None
win.update()
assert not win.next.get_sensitive(), "...but without a disk there is no next step"
first = win.disk_list.get_children()[0].get_child().get_children()[0]
first.set_active(True)
assert win.disk.path == "/dev/vdz" and win.next.get_sensitive()
win.encrypt.set_active(True)  # Ticked already where the processor has AES.
shot("disk")
win.go_next()
win.fields["name"].set_text("Åsa Öberg")
assert win.fields["user"].get_text() == "asa" and win.fields["host"].get_text() == "klart-asa"
assert not win.next.get_sensitive()
win.fields["password"].set_text("hemligt123")
win.fields["again"].set_text("hemligt12")
pump()
assert "inte lika" in win.account_note.get_text()
win.fields["again"].set_text("hemligt123")
assert win.next.get_sensitive()
shot("konto")
win.go_next()
assert win.zone.get_child().get_text() == "Europe/Stockholm" and win.next.get_sensitive()
win.fields["password"].set_text("hemligå1")
win.keyboard.set_active_id("us")
pump()
assert "Tecknet å" in win.region_note.get_text() and not win.next.get_sensitive(), "å on an American keyboard"
win.fields["password"].set_text("hemligt123")
win.keyboard.set_active_id("se")
pump()
assert not win.region_note.get_text() and win.next.get_sensitive()
shot("region")
win.go_next()
assert "raderas" in win.warning.get_text() and "Windows 120 GB" in win.warning.get_text()
assert not win.next.get_sensitive(), "nothing is erased before the box is ticked"
win.understood.set_active(True)
assert win.next.get_sensitive() and win.next.get_label() == "Radera disken och installera"
shot("bekrafta")
win.go_next()
for _ in range(100):
    pump(.1)
    if win.current == "klart":
        break
assert win.current == "klart", win.current
assert win.done_title.get_text() == "KLART OS är installerat"
assert win.fields["password"].get_text() == "", "the password is not kept"
shot("klart")
print("PASS installer window: disk, account, region, warning, progress and done, without touching a disk", flush=True)
app.quit()
