"""Real shortcuts, tiling and desktop programs on a disposable Labwc seat."""
import io
import os
from pathlib import Path
import subprocess as sp
import tempfile
import time
from PIL import Image, ImageChops

assert os.geteuid() and Path.home() == Path("/home/klart")
assert os.environ["WLR_BACKENDS"] == "headless"
assert os.environ["XDG_RUNTIME_DIR"] == "/tmp/seat"


def send(*args):
    sp.run(["wtype", *args], check=True)
    time.sleep(.45)


def super_key(key):
    send("-M","logo","-k",key,"-m","logo")


def windows():
    return sp.check_output(["wlrctl","toplevel","list"], text=True).strip()


def wait_title(title, absent=False):
    for _ in range(100):
        if (title.lower() in windows().lower()) != absent:
            time.sleep(.4)
            return
        time.sleep(.15)
    raise RuntimeError(f"Window check {title}, absent={absent}, found {windows()}")


def close(title):
    send("-M","alt","-k","F4","-m","alt")
    wait_title(title, True)


def shot():
    frame = sp.check_output(["grim","-"])
    return Image.open(io.BytesIO(frame)).convert("RGB")


def region(name, left, right, base):
    current = shot()
    current.save("evidence/"+name+".png")
    diff = ImageChops.difference(current, base).convert("L").point(lambda x: 255 if x > 30 else 0)
    width, height = diff.size
    # Ignore top and bottom panels and compare horizontal coverage away from borders.
    line = diff.crop((0, height//4, width, 3*height//4)).getbbox()
    assert line, name
    edges = line[0]/width, line[2]/width
    print(name, edges, flush=True)
    assert abs(edges[0]-left) < .035 and abs(edges[1]-right) < .035, name


def exercise():
    sp.Popen(["klart","desktop"])
    time.sleep(2)
    assert not windows(), windows()
    base = shot()
    super_key("e")
    wait_title("Utforskaren")
    super_key("Left")
    region("half-left", 0, .5, base)
    super_key("Right")
    region("half-right", .5, 1, base)
    super_key("3")
    region("wide", 0, .7, base)
    send("-M","logo","-M","shift","-k","3","-m","shift","-m","logo")
    region("narrow", .7, 1, base)
    super_key("f")
    region("fullscreen", 0, 1, base)
    # With no decoration in full screen the plus button is upper right.
    for dx, dy in ((-5000, -5000), (base.width-19, 20)):
        sp.run(["wlrctl","pointer","move",str(dx),str(dy)], check=True)
    time.sleep(.25)
    sp.run(["wlrctl","pointer","click","left"], check=True)
    time.sleep(.5)
    shot().save("evidence/after-click.png")
    # Cover address cancellation and parent navigation here. The live QEMU
    # keyboard test separately requires Enter to submit a typed path.
    send("-M","ctrl","-s","100","-k","l","-s","100","-m","ctrl","-s","200",
         "/tmp","-s","250")
    shot().save("evidence/typed.png")
    send("-k","Escape")
    assert "Hem  ·  Utforskaren" in windows()
    send("-M","alt","-s","100","-k","Up","-s","100","-m","alt")
    shot().save("evidence/entered.png")
    wait_title("home  ·  Utforskaren")
    send("-M","ctrl","-s","100","-k","Tab","-s","100","-m","ctrl")
    wait_title("Hem  ·  Utforskaren")
    send("-M","ctrl","-M","shift","-s","100","-k","Tab","-s","100","-m","shift","-m","ctrl")
    wait_title("home  ·  Utforskaren")
    send("-M","ctrl","-s","100","-k","w","-s","100","-m","ctrl")
    wait_title("Hem  ·  Utforskaren")
    print("PASS pointer opens tab, Ctrl+L, tab forward/back and close", flush=True)
    super_key("f")
    region("returned", .7, 1, base)
    print("PASS 50/50, 70/30, full screen and restored width", flush=True)
    super_key("i")
    wait_title("Inställningar")
    shot().save("evidence/compact.png")
    send("-M","ctrl","-s","100","-k","w","-s","100","-m","ctrl")
    wait_title("Inställningar", True)
    close("Utforskaren")
    super_key("space")
    time.sleep(1)
    send("Terminal")
    send("-k","Return")
    wait_title("foot")
    close("foot")
    print("PASS settings tab and system search to terminal", flush=True)
    super_key("n")
    wait_title("Mousepad")
    close("Mousepad")
    sp.Popen(["thunar", str(Path.home())])
    wait_title("Thunar")
    close("Thunar")
    print("PASS Mousepad and Thunar", flush=True)
    with tempfile.TemporaryDirectory() as work:
        profile = Path(work)
        page = profile / "start.html"
        page.write_text("<title>KLART browser probe</title><p>Lokalt prov</p>")
        (profile/"user.js").write_text('user_pref("browser.shell.checkDefaultBrowser", false);\n'
                                       'user_pref("browser.startup.homepage_override.mstone", "ignore");\n'
                                       'user_pref("datareporting.policy.dataSubmissionEnabled", false);\n')
        proc = sp.Popen(["firefox-esr","--no-remote","--profile",work,page.as_uri()])
        try:
            wait_title("KLART browser probe")
            close("KLART browser probe")
            proc.wait(timeout=12)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)
        print("PASS Firefox ESR with local page", flush=True)


try:
    exercise()
    Path("evidence/probe-ok").touch()
finally:
    sp.run(["labwc","--exit"])
