"""Photograph every KLART window view for review. Only for the headless Labwc in screenshots.yml."""
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import icons  # noqa: E402
import ui  # noqa: E402
from ui import Gtk, HOME  # noqa: E402

assert ui.os.environ.get("WLR_BACKENDS") == "headless" and ui.os.getuid() != 0
OUT = Path(sys.argv[1])
app = ui.Session()
app.set_application_id("se.klart.Tour")
assert app.register() and not app.get_is_remote()
app.hold()


def wait(condition, why, seconds=8):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if condition():
            return
        time.sleep(0.02)
    raise AssertionError(why)


def shot(name):
    until = time.monotonic() + 0.6
    wait(lambda: time.monotonic() > until, "settle")
    subprocess.run(["grim", str(OUT / f"{name}.png")], check=True)
    print("SHOT", name)


def slug(text):
    text = text.lower().translate(str.maketrans("åäö", "aao"))
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


# A pretend old laptop with a full disk, for the pictures of Datorns hälsa (the CI machine is healthy).
import health
import healthsettings
OLD = dict(klart="0.5.0~alpha20", os="Debian GNU/Linux 13 (trixie)", kernel="6.12", cpu="Intel Core i5-3320M",
           cores=4, avx2=True, gpus=["Intel"], ram_gb=3.8, available_gb=0.3, swap_gb=2.0, swap_used_gb=1.4,
           home_free_gb=3.2, home_total_gb=120.0, desktop="wayfire", glass=True, index_files=True,
           boot_s=74.0, slowest=["31.2s NetworkManager-wait-online.service", "9.4s apt-daily.service"],
           temp_c=88, battery_pct=52, models_gb=3.1, ai_fits=("qwen3.5:0.8b", "qwen2.5-coder:0.5b"),
           top_memory=["firefox 912 MiB", "ollama 640 MiB"], failed=["cups.service"], trash_mb=1400,
           thumbnails_mb=380, reboot_needed=False, updates_days=1, live=False, ai_text="", ai_code="")
win = app.window("files")
home = win.current()
wait(lambda: home.monitor is not None, "explorer")
win.resize(1000, 620)
shot("10-utforskaren")
app.health_seen(OLD, health.findings(OLD))
shot("10-hem-halsoknapp")
home.health_dot.clicked()
shot("10-hem-halsoknapp-oppen")
home.health_offer.popdown()
app.health_seen({}, [])
home.load(HOME / "Projekt")
wait(lambda: home.monitor is not None and len(home.store) > 0, "folder")
shot("11-utforskaren-projekt")
# A picture folder: the pictures are the content (KLART LUFT), so they show large.
pictures = HOME / "Bilder"
pictures.mkdir(exist_ok=True)
for name, title in (("gryning.png", "Gryning.png"), ("kvall.jpg", "Kväll.jpg"), ("natt.jpg", "Natt.jpg"),
                    ("fjall.jpg", "Fjäll.jpg")):
    (pictures / title).write_bytes((ui.HERE / name).read_bytes())
home.load(pictures)
wait(lambda: home.monitor is not None and len(home.store) >= 4, "picture folder")
wait(lambda: all(row[6].get_width() == icons.PREVIEW_W for row in home.listing if row[4].endswith(("png", "jpg"))),
     "previews", 15)
shot("11-utforskaren-bilder")
apps = win.page("apps")
shot("12-program")
apps.pick("store")
shot("13-program-hamta-fler")
win.close_page(win.current())
win.settings()
settings = win.current()
for number, name in enumerate(settings.links, 20):
    settings.select(name)
    if name == "System":
        settings.measure()
        settings.health_button.clicked()
        wait(lambda: settings.health_button.get_sensitive() and settings.health.get_children(), "health check", 30)
        shot(f"{number}-installningar-{slug(name)}")
        # The CI machine is healthy; an old laptop with a full disk shows what the suggestions look like.
        healthsettings.show(settings, OLD, health.findings(OLD))
        settings.sw.get_vadjustment().set_value(0)
        name = "System med förslag"
    if name == "Bildskärm":
        # One headless screen here; a pretend laptop with a second screen shows the placement, and
        # the question after a new resolution.
        shot(f"{number}-installningar-{slug(name)}")
        import display
        import screensettings
        TWO = ('eDP-1 "Chimei Innolux 0x14C9 (eDP-1)"\n  Physical size: 294x165 mm\n  Enabled: yes\n  Modes:\n'
               '    1366x768 px, 60.000000 Hz\n    1920x1080 px, 60.008999 Hz (preferred, current)\n'
               '  Position: 0,0\n  Scale: 1.500000\nHDMI-A-1 "Dell Inc. DELL U2419H (HDMI-A-1)"\n'
               '  Physical size: 527x296 mm\n  Enabled: yes\n  Modes:\n    1920x1080 px, 60.000000 Hz (preferred, current)\n'
               '    1280x720 px, 60.000000 Hz\n  Position: 1280,0\n  Scale: 1.000000\n')
        real_read = screensettings.read
        screensettings.read = lambda run=None: display.parse_wlr_randr(TWO)
        settings.select("Bildskärm")
        shot(f"{number}-installningar-bildskarm-tva")
        screensettings.ask(settings, settings.screens, lambda: None, lambda: None)
        name = "Bildskärm behåll"
        shot(f"{number}-installningar-{slug(name)}")
        screensettings.read = real_read
        settings.select("Bildskärm")
        continue
    if name == "Nätverk":
        # The CI machine has no Wi-Fi; a pretend laptop shows the list, and a new network's password.
        shot(f"{number}-installningar-{slug(name)}")
        import wifi
        wifi.available = lambda: "wifi"
        wifi.networks = lambda rescan="auto": [wifi.Network("Hemma", 82, True, active=True, known=True),
                                              wifi.Network("Grannen 5G", 61, True), wifi.Network("Kafé Blå", 38, False),
                                              wifi.Network("Biblioteket", 22, True, known=True)]
        settings.select("Nätverk")
        wait(lambda: any(getattr(c, "list", None) and len(c.list.get_children()) == 4
                         for c in settings.content.get_children()), "Wi-Fi rows")
        shot(f"{number}-installningar-wifi")
        holder = next(c for c in settings.content.get_children() if getattr(c, "list", None))
        row = holder.list.get_children()[1]
        row.get_children()[0].get_children()[0].clicked()
        name = "Wi-Fi lösenord"
    shot(f"{number}-installningar-{slug(name)}")
assert app.change(dark=True)
settings.select("Skrivbord")
shot("40-morkt-installningar")
win.tabs.set_current_page(0)
shot("41-morkt-utforskaren")
home.load(HOME)
wait(lambda: home.monitor is not None and len(home.tiles) > 0, "dark Home")
shot("41-morkt-hem")
assert app.change(dark=False)
win.resize(380, 610)
# The tabs' width: with KLART LUFT 2.0's header GTK draws the window's shadow itself, inside its size.
wait(lambda: win.tabs.get_allocated_width() <= 420, "narrow window")
win.tabs.set_current_page(win.tabs.page_num(settings))
shot("42-smalt-fonster")
win.resize(1000, 620)
assert app.change(language="en")
wait(lambda: any(w.get_title() and "Explorer" in w.get_title() for w in app.get_windows()), "English", 10)
win = next(w for w in app.get_windows() if w.get_title() and "Explorer" in w.get_title())
win.page("files", HOME)
shot("60-english-home")
win.page("apps")
shot("61-english-programs")
win.settings()
shot("62-english-settings")
english = win.current()
for section, name in (("Skrivbord", "65-english-skrivbord"), ("Filer", "66-english-filer"), ("AI", "67-english-ai")):
    english.select(section)
    shot(name)
win.page("trash")
shot("68-english-papperskorg")
win.page("keys")
shot("69-english-kortkommandon")
win.settings()
english = win.current()
english.select("System")
english.health_button.clicked()
wait(lambda: english.health_button.get_sensitive() and english.health.get_children(), "English health check", 30)
shot("64-english-halsa")
# The game message in English: a window of its own, as from search or Utforskaren.
game = subprocess.Popen(["klart-spela", str(HOME / "Spel/c64/Giana Sisters.d64")], stdin=subprocess.DEVNULL)
until = time.monotonic() + 2.5
wait(lambda: time.monotonic() > until, "game message")
shot("63-english-spel")
game.terminate()
assert app.change(language="sv")
wait(lambda: any(w.get_title() and "Utforskaren" in w.get_title() for w in app.get_windows()), "Swedish", 10)
for window in list(app.get_windows()):
    window.destroy()
print("TOUR done")
