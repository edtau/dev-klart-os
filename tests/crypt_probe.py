"""The question for the disk's password at start, with Swedish letters typed on a Swedish keyboard.

A small Debian 13 in QEMU, not KLART's ISO, so it takes minutes: its disk is encrypted with KLART's
own commands and files (desktop/installer.py). .github/workflows/crypt-probe.yml makes it.
  python3 tests/crypt_probe.py files DIR     KLART's files for the new system
  python3 tests/crypt_probe.py start DIR     start it and type
"""
import json
import os
from pathlib import Path
import runpy
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import installer  # noqa: E402

INSTALL = runpy.run_path(str(ROOT / "scripts/install-smoke"))
SMOKE = INSTALL["SMOKE"]
PASSWORD = "Hemlig-åäö?1"


def files(root, uuid):
    for name, text, mode in ((installer.ASK, installer.ask_script(), 0o755), ("/etc/crypttab", installer.crypttab(uuid), 0o644),
                             ("/etc/default/keyboard", installer.keyboard_file("se"), 0o644),
                             ("/etc/default/console-setup", (ROOT / "live/config/includes.chroot/etc/default/console-setup").read_text(), 0o644)):
        path = Path(root) / name.lstrip("/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(mode)


def main(work):
    args = ["qemu-system-x86_64", "-enable-kvm", "-cpu", "host", "-smp", "2", "-m", "2048", "-display", "none", "-vga", "std",
            "-nic", "none", "-no-reboot", "-kernel", str(work / "vmlinuz"), "-initrd", str(work / "initrd"),
            "-append", f"root=/dev/mapper/{installer.MAPPER} console=ttyS0 console=tty0 quiet",
            "-drive", f"file={work}/disk.img,format=raw,if=virtio", "-serial", f"file:{work}/serial.log",
            "-qmp", f"unix:{work}/monitor.sock,server=on,wait=off", "-monitor", "none"]
    with subprocess.Popen(args) as guest, socket.socket(socket.AF_UNIX) as sock:
        try:
            time.sleep(2)
            sock.settimeout(30)
            sock.connect(str(work / "monitor.sock"))
            with sock.makefile("rwb") as channel:
                channel.readline()
                SMOKE["qmp"](channel, "qmp_capabilities")

                def view(name, wait):
                    time.sleep(wait)
                    SMOKE["qmp"](channel, "screendump", filename=str(work / "view.ppm"))
                    print("VIEW", name, flush=True)
                    SMOKE["print_preview"](work / "view.ppm")
                view("fraga", 14)
                INSTALL["type_line"](channel, "fel")
                view("fel", 8)
                INSTALL["type_line"](channel, PASSWORD)
                view("oppnar", 1)
                end = time.monotonic() + 60
                while b"login:" not in (work / "serial.log").read_bytes():
                    if time.monotonic() > end:
                        view("fast", 0)
                        raise SystemExit("the disk did not open with the right password")
                    time.sleep(1)
                print("PASS the disk opens with a Swedish password", flush=True)
                view("inloggning", 3)
                INSTALL["type_line"](channel, "root")
                time.sleep(2)
                INSTALL["type_line"](channel, PASSWORD)
                time.sleep(3)
                INSTALL["type_line"](channel, "echo klart")
                view("inloggad", 2)
        finally:
            print((work / "serial.log").read_text(errors="replace")[-3000:])
            guest.kill()


if __name__ == "__main__":
    if sys.argv[1] == "files":
        files(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "commands":
        for command, _stdin in installer.crypt_commands(sys.argv[2], "", 2_000_000):
            print(json.dumps(command))
    else:
        main(Path(sys.argv[2]))
        os._exit(0)
