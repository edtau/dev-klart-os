"""Datorns hälsa: what KLART can see about this computer, what it suggests, and a report.

No GTK here. collect() reads facts the ordinary user may read (no root, no network): memory,
disks, start-up time, services that failed, temperature, battery, caches and KLART's own choices.
findings() turns them into a few plain suggestions; the safe ones carry an action that KLART
performs itself when the person clicks (empty the trash, clear the picture cache, turn the glass
off, use the AI model that fits). report() is the same in text without names of people, files
or networks, for the local AI to explain and for a prompt to Claude that improves the ISO.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

import accel
import ai
import lang
from lang import T
import xdg

# KLART's own programs run as python3; the report says which part it is, never a file it has open.
PARTS = {"ui.py": "KLART skrivbordet", "aiwindow.py": "AI-fönstret", "notesapp.py": "Anteckningar",
         "terminal.py": "Terminal", "installerapp.py": "Installationen", "klart-index": "Filindex"}
RUNNERS = {"llama-server": "AI-modellen", "ollama": "Ollama"}  # The model leaves memory after five minutes.

# The safe actions KLART does itself, by the name on their button in Datorns hälsa.
ACTIONS = {"empty_trash": "Töm papperskorgen …", "clear_thumbnails": "Rensa", "glass_off": "Stäng av glaset",
           "ai_recommended": "Använd rekommenderad", "restart": "Starta om …", "service_log": "Visa logg",
           "desktop_log": "Visa logg"}

# What a service that did not start does, in words: "Utskrifter (cups)" instead of cups.service.
# The unit's own name stays in brackets, for a search or a question to someone who knows. An unknown
# service is shown by its unit name.
SERVICES = {"cups": "Utskrifter", "cups-browsed": "Skrivare i nätverket", "bluetooth": "Bluetooth",
            "NetworkManager": "Nätverk", "NetworkManager-wait-online": "Nätverket vid start",
            "wpa_supplicant": "Wi-Fi", "ModemManager": "Mobilt bredband", "avahi-daemon": "Enheter i nätverket",
            "pipewire": "Ljud", "pipewire-pulse": "Ljud", "wireplumber": "Ljud", "systemd-timesyncd": "Klockan",
            "ollama": "Lokal AI", "unattended-upgrades": "Säkerhetsuppdateringar",
            "apt-daily-upgrade": "Säkerhetsuppdateringar", "apt-daily": "Paketlistor", "fwupd": "Fast programvara",
            "power-profiles-daemon": "Strömläge", "upower": "Batteri", "udisks2": "Diskar och USB-minnen",
            "accounts-daemon": "Användarkonton", "colord": "Färgprofiler", "rtkit-daemon": "Ljudets prioritet"}


def service_name(unit):
    """cups.service as Utskrifter (cups), in the interface language; others as they are."""
    base = unit[:-len(".service")] if unit.endswith(".service") else unit
    return f"{T(SERVICES[base])} ({base})" if base in SERVICES else unit


def status_command(units, terminal):
    """Visa logg: what systemctl says about the services that did not start, in a terminal that
    stays open. systemctl status needs no group to read, which a journal of the system may."""
    system, user = units
    tail = ["status", "--no-pager", "--full", "--lines", "40"]
    if system:
        return [terminal, "--hold", "systemctl", *tail, *system]
    return [terminal, "--hold", "systemctl", "--user", *tail, *user]

GB = 1000 ** 3
MB = 1000 ** 2


def _n(value):
    """A number as the interface language writes it: 4,1 in Swedish, 4.1 in English."""
    if value is None:
        return "?"
    text = str(value)
    return lang.point(text)


def _mb(value):
    """Megabytes as the person reads them: 380 MB, 1,4 GB."""
    return f"{value} MB" if value < 1000 else f"{_n(round(value / 1000, 1))} GB"


@dataclass
class Finding:
    key: str
    important: bool
    text: str
    action: str = ""  # A safe action KLART can do itself, or "" when it is only advice.
    details: list = field(default_factory=list)
    units: tuple = ()  # For Visa logg: (the system's services, the person's own) that did not start.


def _meminfo(proc):
    values = {}
    try:
        for line in (proc / "meminfo").read_text().splitlines():
            key, _, rest = line.partition(":")
            parts = rest.split()
            if parts and parts[0].isdigit():
                values[key] = int(parts[0]) * 1024
    except OSError:
        pass
    return values


def _size(path, limit=200000):
    """Bytes under a folder, without following links. Stops counting after limit files."""
    total, seen = 0, 0
    for root, dirs, files in os.walk(path, followlinks=False):
        for name in files:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                pass
            seen += 1
            if seen >= limit:
                return total
    return total


def _run(run, argv, timeout=5):
    try:
        done = run(argv, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout if done.returncode == 0 else ""


UUID = re.compile(r"[0-9a-f]{8}(?:\\x2d|-)[0-9a-f]{4}(?:\\x2d|-)[0-9a-f]{4}(?:\\x2d|-)[0-9a-f]{4}(?:\\x2d|-)[0-9a-f]{12}", re.I)


def _plain(text):
    """Unit names without disk UUIDs: the report never identifies a disk."""
    return UUID.sub("…", text)


def _boot(text):
    """Seconds from 'Startup finished in 7.6s (kernel) + 21.1s (userspace) = 28.7s'."""
    match = re.search(r"=\s*(?:(\d+)min\s*)?([\d.]+)s", text)
    if not match:
        return None
    return round(int(match[1] or 0) * 60 + float(match[2]), 1)


def _seconds(text):
    """1min 2.5s, 2.225s, 889ms as seconds."""
    total = 0.0
    for number, unit in re.findall(r"([\d.]+)(min|ms|s|h)", text):
        total += float(number) * {"h": 3600, "min": 60, "s": 1, "ms": 0.001}[unit]
    return total


def _chain(text, count=3):
    """What really holds up the start: the units on systemd's critical chain that took longest
    themselves (+time), unlike blame, which also lists what ran beside them."""
    found = []
    for line in text.splitlines():
        line = line.strip().lstrip("└├│─ ")
        if " @" not in line or "+" not in line:
            continue
        unit, rest = line.split(" @", 1)
        took = _seconds(rest.split("+", 1)[1])
        if took >= 0.1:
            found.append((_plain(unit.strip()), round(took, 1)))
    return sorted(found, key=lambda item: -item[1])[:count]


def _who(comm, args):
    """A process as the report names it: AI-modellen (llama-server), KLART skrivbordet (python3)."""
    if comm in RUNNERS:
        return f"{T(RUNNERS[comm])} ({comm})"
    if comm.startswith("python"):
        for word in args.split()[1:4]:
            name = os.path.basename(word)
            if name in PARTS:
                return f"{T(PARTS[name])} ({comm})"
    return comm


def _installed(logs, now=None):
    """How the computer got KLART, and how many days ago: ("KLART", 0), ("Debian", 3) or None."""
    for kind, path in (("KLART", logs / "klart-install.log"), ("Debian", logs / "installer")):
        try:
            days = int(((now or time.time()) - path.stat().st_mtime) // 86400)
            return kind, max(days, 0)
        except OSError:
            continue
    return None


def collect(proc=Path("/proc"), sysfs=Path("/sys"), home=None, run=subprocess.run, prefs=None,
            env=os.environ, live=None, logs=Path("/var/log")):
    home = Path(home or Path.home())
    hw = ai.read_hardware(proc, sysfs, home)
    mem = _meminfo(proc)
    facts = {
        "cpu": hw.cpu or "?", "cores": hw.cores, "avx2": hw.avx2, "ram_gb": hw.ram_gb,
        "gpus": [accel.card_text(card) for card in accel.cards(sysfs)] or sorted({maker for maker, _, _ in hw.gpus}),
        "npus": [accel.npu_text(npu) for npu in accel.npus(sysfs)],
        "available_gb": round(mem.get("MemAvailable", 0) / GB, 1),
        "swap_gb": round(mem.get("SwapTotal", 0) / GB, 1),
        "swap_used_gb": round((mem.get("SwapTotal", 0) - mem.get("SwapFree", 0)) / GB, 1),
        "home_free_gb": hw.free_gb, "kernel": os.uname().release,
        "desktop": (env.get("XDG_CURRENT_DESKTOP") or "?").lower(),
        "live": Path("/run/live/medium").is_dir() if live is None else live,
    }
    try:
        usage = shutil.disk_usage(home)
        facts["home_total_gb"] = round(usage.total / GB, 1)
    except OSError:
        facts["home_total_gb"] = 0.0
    try:
        facts["uptime_h"] = round(float((proc / "uptime").read_text().split()[0]) / 3600, 1)
    except (OSError, ValueError, IndexError):
        facts["uptime_h"] = 0.0
    try:
        facts["os"] = next(line.split("=", 1)[1].strip('"') for line in Path("/etc/os-release").read_text().splitlines()
                           if line.startswith("PRETTY_NAME="))
    except (OSError, StopIteration):
        facts["os"] = "Linux"
    facts["klart"] = _run(run, ["dpkg-query", "-W", "-f=${Version}", "klart-desktop"]).strip() or "?"
    facts["boot_s"] = _boot(_run(run, ["systemd-analyze", "time"]))
    blame = _run(run, ["systemd-analyze", "blame", "--no-pager"]).splitlines()
    facts["slowest"] = [_plain(" ".join(line.split())) for line in blame[:5] if line.strip()]
    facts["delay"] = _chain(_run(run, ["systemd-analyze", "critical-chain", "--no-pager"]))
    facts["installed"] = None if facts["live"] else _installed(Path(logs))
    system = _run(run, ["systemctl", "--failed", "--no-legend", "--plain"]).splitlines()
    user = _run(run, ["systemctl", "--user", "--failed", "--no-legend", "--plain"]).splitlines()
    names = lambda lines: sorted({_plain(line.split()[0]) for line in lines if line.strip()})
    facts["failed_user"] = names(user)
    facts["failed"] = sorted(set(names(system)) | set(facts["failed_user"]))
    import restore  # klart-vakt's notes: the desktop's process stopped by an error and started again.
    facts["restarts"] = [(when.strftime("%H:%M"), code) for when, code in restore.restarts(xdg.state(env, home))]
    top = []
    for line in _run(run, ["ps", "-eo", "rss=,comm=,args=", "--sort=-rss"]).splitlines()[:6]:
        parts = line.split(None, 2)
        if len(parts) >= 2 and parts[0].isdigit():
            top.append(f"{_who(parts[1], parts[2] if len(parts) > 2 else '')} {int(parts[0]) // 1024} MiB")
    facts["top_memory"] = top
    temps = []
    for zone in sysfs.glob("class/thermal/thermal_zone*/temp"):
        try:
            temps.append(int(zone.read_text().strip()) / 1000)
        except (OSError, ValueError):
            pass
    facts["temp_c"] = round(max(temps), 0) if temps else None
    facts["battery_pct"] = None
    for battery in sysfs.glob("class/power_supply/BAT*"):
        for full, design in (("energy_full", "energy_full_design"), ("charge_full", "charge_full_design")):
            try:
                facts["battery_pct"] = round(100 * int((battery / full).read_text()) / int((battery / design).read_text()))
                break
            except (OSError, ValueError, ZeroDivisionError):
                continue
    cache, data = xdg.cache(env, home), xdg.data(env, home)
    facts["thumbnails_mb"] = round(_size(cache / "thumbnails") / MB)
    facts["trash_mb"] = round(_size(data / "Trash/files") / MB)
    facts["models_gb"] = round(_size(ai.models_folder(home, env)) / GB, 1)
    prefs = prefs or {}
    facts.update({"glass": bool(prefs.get("glass", True)), "index_files": bool(prefs.get("index_files", True)),
                  "ai_text": prefs.get("ai_text", ""), "ai_code": prefs.get("ai_code", ""),
                  "ai_gpu": prefs.get("ai_gpu", "auto"), "ai_measure": accel.last_summary(env, home)})
    advice = ai.recommend(hw)
    facts["ai_fits"] = (advice.text, advice.code)
    try:
        stamp = os.path.getmtime("/var/lib/apt/periodic/unattended-upgrades-stamp")
        facts["updates_days"] = int((time.time() - stamp) // 86400)
    except OSError:
        facts["updates_days"] = None
    facts["reboot_needed"] = Path("/run/reboot-required").exists()
    return facts


def _bigger(chosen, fits):
    """True when the chosen model is larger than the one that fits this computer."""
    return bool(chosen) and ai.SIZES.get(chosen, 0) > ai.SIZES.get(fits, 0)


def findings(f):
    out = []
    free, total = f.get("home_free_gb", 0), f.get("home_total_gb", 0) or 1
    if free < 5 or free / total < 0.08:
        out.append(Finding("disk", True, T("Det finns bara {free} GB ledigt på disken.", free=_n(free))))
        if f.get("trash_mb", 0) >= 100:
            out.append(Finding("trash", True, T("Papperskorgen tar {size}.", size=_mb(f["trash_mb"])), "empty_trash"))
        if f.get("models_gb", 0) >= 2:
            out.append(Finding("models", False, T("AI-modellerna tar {gb} GB. Ta bort dem du inte använder under "
                                                  "Inställningar → AI.", gb=_n(f["models_gb"]))))
    if f.get("thumbnails_mb", 0) >= 200:
        out.append(Finding("thumbnails", False, T("Bildförhandsvisningarna tar {size}. De skapas igen när de behövs.",
                                                  size=_mb(f["thumbnails_mb"])), "clear_thumbnails"))
    if f.get("ram_gb", 99) <= 4.5 and f.get("glass") and f.get("desktop") == "wayfire":
        out.append(Finding("glass", False, T("Frostat glas tar grafik och minne på en dator med {ram} GB arbetsminne. "
                                             "Utan glas går fönstren lättare.", ram=_n(f["ram_gb"])), "glass_off"))
    text_fit, code_fit = f.get("ai_fits", ("", ""))
    if _bigger(f.get("ai_text"), text_fit) or _bigger(f.get("ai_code"), code_fit):
        out.append(Finding("ai_model", False, T("En vald AI-modell är större än den som passar datorn och svarar "
                                                "långsamt."), "ai_recommended"))
    if f.get("available_gb", 99) < 0.5 or (f.get("swap_gb") and f.get("swap_used_gb", 0) / f["swap_gb"] > 0.5):
        out.append(Finding("memory", True, T("Arbetsminnet är nästan fullt. Det som tar mest just nu:"),
                           details=f.get("top_memory", [])[:4]))
    if f.get("failed"):
        user = [unit for unit in f["failed"] if unit in f.get("failed_user", [])]
        system = [unit for unit in f["failed"] if unit not in user]
        out.append(Finding("failed", True, T("Det här startade inte: {names}",
                                             names=", ".join(service_name(unit) for unit in f["failed"])),
                           "service_log", units=(system, user)))
    restarts = f.get("restarts") or []
    if len(restarts) == 1:
        hour, minute = map(int, restarts[0][0].split(":"))
        out.append(Finding("desktop_restart", True, T("Skrivbordet stannade av ett fel och startades om, klockan "
                                                      "{time}.", time=lang.clock(hour, minute)), "desktop_log"))
    elif restarts:
        out.append(Finding("desktop_restart", True, T("Skrivbordet stannade av ett fel och startades om {n} gånger "
                                                      "det senaste dygnet.", n=len(restarts)), "desktop_log"))
    if f.get("boot_s") and f["boot_s"] > 60:
        out.append(Finding("boot", False, T("Uppstarten tar {s} sekunder. Långsammast:", s=round(f["boot_s"])),
                           details=f.get("slowest", [])[:3]))
    if f.get("temp_c") and f["temp_c"] >= 85:
        out.append(Finding("heat", True, T("Datorn är {c} °C varm. Se till att luften kommer fram.", c=int(f["temp_c"]))))
    if f.get("battery_pct") is not None and f["battery_pct"] < 60:
        out.append(Finding("battery", False, T("Batteriet rymmer {p} % av vad det gjorde som nytt.", p=f["battery_pct"])))
    if f.get("reboot_needed"):
        out.append(Finding("reboot", True, T("Starta om datorn för att slutföra säkerhetsuppdateringarna."), "restart"))
    elif not f.get("live") and f.get("updates_days") is not None and f["updates_days"] > 7:
        out.append(Finding("updates", True, T("Säkerhetsuppdateringarna har inte körts på {d} dagar.", d=f["updates_days"])))
    return out


def report(f, found):
    """The facts and findings as plain text, without names of people, files, networks or the computer."""
    lines = [T("Hälsorapport från KLART OS"), "",
             f"KLART OS {f.get('klart', '?')} · {f.get('os', 'Linux')} · Linux {f.get('kernel', '?')}",
             T("Processor: {cpu}, {cores} kärnor, AVX2 {avx2}", cpu=f.get("cpu", "?"), cores=f.get("cores", "?"),
               avx2=T("ja") if f.get("avx2") else T("nej")),
             T("Grafik: {gpus}", gpus="; ".join(f.get("gpus") or ["?"])),
             T("Arbetsminne: {ram} GB, ledigt {avail} GB, växlingsutrymme {swap} GB ({used} GB använt)",
               ram=_n(f.get("ram_gb")), avail=_n(f.get("available_gb")), swap=_n(f.get("swap_gb")),
               used=_n(f.get("swap_used_gb"))),
             T("Disk: {free} av {total} GB ledigt", free=_n(f.get("home_free_gb")), total=_n(f.get("home_total_gb"))),
             T("Skrivbord: {desktop}, frostat glas {glass}, filindex {index}", desktop=f.get("desktop"),
               glass=T("på") if f.get("glass") else T("av"), index=T("på") if f.get("index_files") else T("av")),
             T("Uppstart: {s} s", s=_n(f.get("boot_s")))]
    if f.get("npus"):
        lines.insert(5, T("NPU: {npus}", npus="; ".join(f["npus"])))
    if f.get("slowest"):
        lines += ["  " + line for line in f["slowest"]]
    if f.get("delay"):
        lines.append(T("Fördröjer starten: {units}", units=", ".join(f"{unit} {_n(took)} s" for unit, took in f["delay"])))
    if f.get("installed"):
        kind, days = f["installed"]
        how = T("KLART:s installation") if kind == "KLART" else T("Debians installationsprogram")
        lines.append(T("Installerad med {how}, för {days} dagar sedan", how=how, days=days) if days else
                     T("Installerad med {how} i dag", how=how))
    if f.get("temp_c") is not None:
        lines.append(T("Temperatur: {c} °C", c=int(f["temp_c"])))
    if f.get("battery_pct") is not None:
        lines.append(T("Batteri: {p} % av ursprunglig kapacitet", p=f["battery_pct"]))
    lines.append(T("AI-modeller: {gb} GB, som passar: {writing} och {code}", gb=_n(f.get("models_gb")),
                   writing=f.get("ai_fits", ("?", "?"))[0], code=f.get("ai_fits", ("?", "?"))[1]))
    lines.append(T("AI på grafikkortet: {state}", state=T("av") if f.get("ai_gpu") == "off" else T("tillåtet")) +
                 (" · " + T("senaste Mät: {result}", result=f["ai_measure"]) if f.get("ai_measure") else ""))
    if f.get("top_memory"):
        lines.append(T("Mest minne: {list}", list=", ".join(f["top_memory"][:5])))
    if f.get("restarts"):  # When, and how: 139 is a crash (SIGSEGV).
        import restore
        lines.append(T("Skrivbordet startades om efter ett fel: {list}",
                       list=", ".join(f"{at} ({restore.why(code)})" for at, code in f["restarts"])))
    if f.get("failed"):  # The units by name, for the AI or someone who knows systemd.
        lines.append(T("Tjänster som inte startade: {names}", names=", ".join(f["failed"])))
    lines += ["", T("Förslag:") if found else T("Inget att anmärka.")]
    for item in found:
        button = (" [" + T("knapp: {name}", name=T(ACTIONS[item.action]).rstrip(" …")) + "]") if item.action else ""
        lines.append(("! " if item.important else "- ") + item.text + button)
        lines += ["    " + d for d in item.details]
    return "\n".join(lines) + "\n"


def claude_prompt(text):
    """A prompt to paste into Claude (Claude Code in edtau/dev-klart-os) that improves the ISO for
    computers like this one. The change reaches the computer through klart-update once it is on main."""
    return (T("Du arbetar i förrådet edtau/dev-klart-os, KLART OS på Debian 13. Nedan är en hälsorapport "
              "från en dator som kör KLART. Gå igenom den och gör de ändringar i ISO:n och klart-desktop som "
              "gör KLART bättre på den här sortens dator: snabbare uppstart, mindre minne, färre fel, utan att "
              "något blir sämre på andra datorer. Följ KLART LUFT: tyst, luftigt, få val. Kör make test, lägg "
              "ändringarna på en egen gren, visa vad som ändras och fråga innan något läggs på main. När det "
              "ligger på main bygger CI en ny ISO och ett nytt klart-desktop, och datorn uppdateras med "
              "klart-update.") + "\n\n<hälsorapport>\n" + text + "</hälsorapport>\n")


# ---------------------------------------------------------------------------- what KLART does itself
# Only these. Each is undone by time or by one switch: the previews are made again, the glass and
# the model choice switch back in Inställningar. Emptying the trash asks first in the window.

def report_path(env=os.environ, home=None):
    return xdg.cache(env, home) / "klart" / "halsorapport.txt"


def save_report(text, env=os.environ, home=None):
    """The report for the AI window. Only this user may read it."""
    path = report_path(env, home)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        out.write(text)
    return path


def clear_thumbnails(env=os.environ, home=None):
    """Remove the picture previews (freedesktop thumbnail cache). Returns bytes freed."""
    folder = xdg.cache(env, home) / "thumbnails"
    freed = _size(folder)
    if folder.is_dir() and not folder.is_symlink():
        for child in folder.iterdir():
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child, ignore_errors=True)
            else:
                child.unlink(missing_ok=True)
    return freed


def empty_trash(env=os.environ, home=None):
    """Empty the trash in the home folder, the one the report measured. Returns how many items."""
    import trash
    items = trash.read(trash.places(trash.home_trash(env, Path(home or Path.home())), []))
    return trash.purge(items)


# ---------------------------------------------------------------------------- the round button on Hem
# It lights when there is something KLART can do, or something that matters (a full disk, heat).
# Dölj hides what is shown now; a suggestion comes back only if it goes away and returns later.

def noteworthy(found):
    return [item for item in found if item.action or item.important]


def hidden_path(env=os.environ, home=None):
    return xdg.cache(env, home) / "klart" / "halsa-dolt.json"


def hidden(env=os.environ, home=None):
    import json
    try:
        keys = json.loads(hidden_path(env, home).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {key for key in keys if isinstance(key, str)} if isinstance(keys, list) else set()


def _keep_hidden(keys, env, home):
    import json
    from model import write_atomic
    path = hidden_path(env, home)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, json.dumps(sorted(keys)))


def to_show(found, env=os.environ, home=None):
    """What the button offers now. Hidden suggestions that went away are forgotten, so they
    light the button again if they come back."""
    present = {item.key for item in noteworthy(found)}
    before = hidden(env, home)
    still = before & present
    if still != before:
        try:
            _keep_hidden(still, env, home)
        except OSError:
            pass
    return [item for item in noteworthy(found) if item.key not in still]


def hide(found, env=os.environ, home=None):
    """Dölj: what is shown now stays dark until it has gone away and come back."""
    _keep_hidden(hidden(env, home) | {item.key for item in noteworthy(found)}, env, home)
