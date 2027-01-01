"""Real shortcuts, tiling and desktop programs on a disposable Labwc seat."""
import io
import os
from pathlib import Path
import subprocess as sp
import tempfile
import re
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


def wait_title(title, absent=False, tries=100):
    for _ in range(tries):
        if (title.lower() in windows().lower()) != absent:
            time.sleep(.4)
            return
        time.sleep(.15)
    shot().save("evidence/fel.png")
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


def programs():
    """Each program of the set starts under Labwc and closes with Alt+F4."""
    for command, title in ((["geany"], "Geany"), (["mypaint"], "MyPaint"),
                           (["pencil2d"], "Pencil2D"), (["pitivi"], "Pitivi")):
        log = open(f"evidence/{command[0]}.log", "w")
        proc = sp.Popen(command, stdout=log, stderr=sp.STDOUT)
        try:
            wait_title(title, tries=400)
            shot().save(f"evidence/{command[0]}.png")
            close(title)
        except RuntimeError:
            log.flush()
            print(Path(log.name).read_text()[-3000:], flush=True)
            raise
        finally:
            if proc.poll() is None:
                proc.terminate()
            log.close()
        print(f"PASS {title}", flush=True)


def looks():
    """Dark and light from search, applied at once to KLART's windows and Labwc's title bars."""
    config = Path.home() / ".config"
    sp.Popen(["klart", "notes"])
    wait_title("Anteckningar", tries=300)
    light = shot()
    sp.run(["klart", "appearance", "dark"], check=True, timeout=10)
    theme = config / "labwc/themerc-override"

    def menus():
        """The dark page's colour in Labwc's menus: #181c1e, which the wallpaper may move by a step or two."""
        line = next((line for line in theme.read_text().splitlines() if line.startswith("menu.items.bg.color: #")), "") if theme.exists() else ""
        colour = bytes.fromhex(line[-6:])
        return len(colour) == 3 and all(abs(one - want) <= 3 for one, want in zip(colour, bytes.fromhex("181c1e")))
    for _ in range(40):
        if menus():
            break
        time.sleep(.25)
    assert menus(), theme.read_text()
    assert "gtk-application-prefer-dark-theme=true" in (config / "gtk-3.0/settings.ini").read_text()
    time.sleep(1.5)
    dark = shot()
    dark.save("evidence/morkt.png")
    middle = (dark.width // 2, dark.height // 2)
    assert sum(dark.getpixel(middle)[:3]) < sum(light.getpixel(middle)[:3]) - 200, (light.getpixel(middle), dark.getpixel(middle))
    sp.run(["klart", "warm", "on"], check=True, timeout=10)
    time.sleep(1)
    prefs = (config / "klart/preferences.json").read_text()
    assert '"warm": "on"' in prefs, prefs
    started = sp.run(["pgrep", "-a", "wlsunset"], capture_output=True, text=True).stdout
    print("wlsunset:", started.strip() or "exited (no gamma on the headless screen)", flush=True)
    sp.run(["klart", "warm", "auto"], check=True, timeout=10)
    sp.run(["klart", "appearance", "light"], check=True, timeout=10)
    time.sleep(1.5)
    # Light again: the menus are near white (the wallpaper may tint them a little).
    menu = re.search(r"menu.items.bg.color: #(..)(..)(..)", (config / "labwc/themerc-override").read_text())
    assert menu and min(int(c, 16) for c in menu.groups()) >= 0xf0, menu
    close("Anteckningar")
    print("PASS dark and light from search reach Anteckningar, GTK settings and Labwc; reading light set", flush=True)


def exercise():
    prefs = Path.home() / ".config/klart/preferences.json"
    prefs.parent.mkdir(parents=True, exist_ok=True)
    prefs.write_text('{"appearance": "light"}')  # The test starts light, day or night.
    sp.Popen(["klart", "desktop"], env={**os.environ, "KLART_WELCOME": "0"})  # No first-start sheet here.
    time.sleep(2)
    assert not windows(), windows()
    programs()
    assert not windows(), windows()
    looks()
    assert not windows(), windows()
    sp.run(["python3", "-B", "tests/installer_probe.py"], check=True, timeout=120,
           env={**os.environ, "EVIDENCE": "evidence"})
    base = shot()
    super_key("e")
    wait_title("Utforskaren")
    # Windows keep their own size; halves are one key away.
    super_key("Left")
    region("half-left", 0, .5, base)
    super_key("Right")
    region("half-right", .5, 1, base)
    super_key("f")
    region("fullscreen", 0, 1, base)
    # One tab has no tab bar: Ctrl+T opens the second, and the bar appears with it.
    send("-M","ctrl","-s","100","-k","t","-s","100","-m","ctrl")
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
    print("PASS Ctrl+T opens a tab, Ctrl+L, tab forward/back and close", flush=True)
    super_key("f")
    region("returned", .5, 1, base)
    print("PASS halves, full screen and restored width", flush=True)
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
    wait_title("Välkommen  ·  Anteckningar", tries=300)
    section = Path.home() / "Anteckningar/Min anteckningsbok/Allmänt"
    assert (section / "Välkommen.md").is_file()
    send("-M", "ctrl", "-k", "n", "-m", "ctrl")
    wait_title("Ny sida  ·  Anteckningar")
    send("Inköp")
    send("-k", "Return")
    wait_title("Inköp  ·  Anteckningar")
    send("--", "- mjölk")
    send("-k", "Return")
    send("bröd")
    send("-M", "ctrl", "-k", "l", "-m", "ctrl")
    time.sleep(1.5)
    shot().save("evidence/anteckningar.png")
    page = section / "Inköp.md"
    assert page.read_text() == "- mjölk\n- [ ] bröd", repr(page.read_text())
    close("Anteckningar")
    print("PASS Super+N opens Anteckningar: new page, list that continues, check box, autosave", flush=True)
    # Utforskaren's own trash: something trashed shows up and comes back.
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio
    note = Path.home() / "Dokument/kasta.txt"
    note.parent.mkdir(exist_ok=True)
    note.write_text("tillbaka")
    Gio.File.new_for_path(str(note)).trash(None)
    assert not note.exists()
    sp.Popen(["klart", "trash"])
    wait_title("Papperskorg  ·  Utforskaren")
    time.sleep(1)
    shot().save("evidence/papperskorg.png")
    send("-k", "Return")
    for _ in range(40):
        if note.exists():
            break
        time.sleep(.25)
    if not note.exists():
        shot().save("evidence/papperskorg-efter.png")
        print(windows(), flush=True)
    assert note.read_text() == "tillbaka", "Restore from trash"
    close("Utforskaren")
    sp.Popen(["klart", "files", str(note.parent)])
    wait_title("Dokument  ·  Utforskaren")
    close("Utforskaren")
    print("PASS trash restore and Utforskaren opening a given folder", flush=True)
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
