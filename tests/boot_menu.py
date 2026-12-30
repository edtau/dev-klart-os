"""The ISO's start menus as a person sees them, BIOS and UEFI: starts each in QEMU, waits for the menu
and prints the picture to the log (SHOT_ lines, as gui.yml). The words are checked by check-iso and
tests/test_namn.py; this is for the eye. Run in CI: python3 tests/boot_menu.py dist/x.iso"""
import base64
import io
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import textwrap
import time

from PIL import Image

OVMF = "/usr/share/OVMF/OVMF_CODE_4M.fd"


def picture(iso, uefi, folder):
    monitor, shot = folder / "monitor", folder / "shot.ppm"
    args = ["qemu-system-x86_64", "-m", "1024", "-display", "none", "-vga", "std", "-net", "none", "-cdrom", str(iso),
            "-boot", "d", "-monitor", f"unix:{monitor},server,nowait"]
    if os.access("/dev/kvm", os.W_OK):
        args += ["-enable-kvm"]
    if uefi:
        args += ["-machine", "q35", "-drive", f"if=pflash,format=raw,readonly=on,file={OVMF}"]
    guest = subprocess.Popen(args)
    try:
        time.sleep(25 if uefi else 12)
        with socket.socket(socket.AF_UNIX) as line:
            line.connect(str(monitor))
            line.sendall(f"screendump {shot}\n".encode())
            time.sleep(2)
        assert guest.poll() is None, "QEMU stopped"
        return Image.open(shot).convert("RGB").copy()
    finally:
        guest.terminate()
        guest.wait(20)


for name, uefi in (("startmeny-bios", False), ("startmeny-uefi", True)):
    with tempfile.TemporaryDirectory() as tmp:
        frame = picture(Path(sys.argv[1]).resolve(), uefi, Path(tmp))
    assert len(frame.getcolors(1 << 24)) > 2, f"{name}: an empty screen"
    data = io.BytesIO()
    frame.save(data, format="JPEG", quality=90)
    for line in textwrap.wrap(base64.b64encode(data.getvalue()).decode(), width=2048, break_on_hyphens=False):
        print(f"SHOT_{name}.png", line)
    print(f"PASS {name}: a menu on {frame.width} x {frame.height}")
