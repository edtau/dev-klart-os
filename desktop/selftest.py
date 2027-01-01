"""KLART tries the computer it runs on, and fills in the list of what works. No GTK here.

CI tries every build in virtual machines. What it cannot know is this computer: whether its graphics draw the
frosted glass, whether the sound comes out, whether the keys do what they should, whether it wakes up again.
STEPS is what is tried, selftestapp.py does it in real windows and takes the pictures, selftestpdf.py makes one
file of it all. filled() ticks the same things in KLART-testlista.md, and nothing that was only half tried.

Nothing of the person's own is in it: the windows show folders made for the trial, in a home of their own, and
neither networks, devices that are plugged in, nor the computer's or the person's name are written down.
"""
from array import array
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import wave

import lang
from lang import T
import matning

YES, NO, ABSENT, SKIPPED = "ja", "nej", "saknas", "hoppad"  # What came of a step.
MARKS = {YES: "✓", NO: "✗", ABSENT: "–", SKIPPED: "–"}
OPEN = "☐"
ENOUGH_GB = 5


@dataclass(frozen=True)
class Step:
    key: str
    group: str
    title: str
    rows: tuple = ()  # The lines of KLART-testlista.md it answers, by how they begin.
    part: tuple = ()  # And those it only answers a part of: they say what was seen, and are not ticked.
    asks: str = ""  # The question to the person, when only they can tell.
    does: str = ""  # What the person is asked to do.


RESTS = 15  # Percent of the whole processor: above it, something is at work.
COMPUTER, WINDOWS, PROGRAMS, TOGETHER, REST = "Datorn", "Fönstren", "Programmen", "Tillsammans med dig", "Vila"
STEPS = (
    Step("grafik", COMPUTER, "Grafikkortet ritar skrivbordet", ("Wayfire, inte Labwc",)),
    Step("start", COMPUTER, "Datorn startar", ("Skrivbordet syns. Tid",)),
    Step("minne", COMPUTER, "Minne och processor i vila", ("Minne efter start",)),
    Step("tjanster", COMPUTER, "Inga tjänster har stannat"),
    Step("omstarter", COMPUTER, "Skrivbordet har inte kraschat det senaste dygnet"),
    Step("disk", COMPUTER, "Plats på disken"),
    Step("skarm", COMPUTER, "Skärmens egen upplösning används"),
    Step("nat", COMPUTER, "Nätverket är anslutet"),
    Step("wifi", COMPUTER, "Wi-Fi är anslutet", ("Wi-Fi ansluter",)),
    Step("batteri", COMPUTER, "Batteriet går att läsa av"),
    Step("halsa", COMPUTER, "Datorns hälsa går att läsa av", part=("Datorns hälsa under System",)),
    Step("uppdatering", COMPUTER, "KLART uppdaterar sig självt"),
    Step("glas", WINDOWS, "Fönstren är genomskinliga och bakgrunden suddig"),
    Step("oppna", WINDOWS, "Utforskaren öppnas från skrivbordet"),
    Step("hem", WINDOWS, "Utforskaren visar Hem", part=("Hem öppnas snabbt",)),
    Step("bilder", WINDOWS, "En mapp med bilder visar bilderna", part=("Mellanslag visar en bild",)),
    Step("titta", WINDOWS, "Snabbvisning visar en bild och bläddrar", part=("Mellanslag visar en bild",)),
    Step("sokmapp", WINDOWS, "Bokstäver i en mapp söker i den", part=("Skriv i en mapp",)),
    Step("flikar", WINDOWS, "Flikar, även i ett smalt fönster", part=("Flikar: Ctrl + T", "Flikar i ett smalt")),
    Step("paneler", WINDOWS, "Sidopanelerna är lika breda", ("Sidopanelerna är lika breda",)),
    Step("papperskorg", WINDOWS, "En fil slängs och kommer tillbaka", part=("Papperskorgen: Återställ",)),
    Step("installningar", WINDOWS, "Alla sidor i Inställningar öppnas"),
    Step("sok", WINDOWS, "Sök hittar rätt, även med skrivfel", ("Sök: `skärm`, `ström`", "Super + Mellanslag öppnar Sök"), part=("Sök: ett skrivfel",)),
    Step("sokpanel", WINDOWS, "Sök visar sin panel"),
    Step("strom", WINDOWS, "Ström visar sina val", part=("Ström …: panelen",)),
    Step("morkt", WINDOWS, "Mörkt läge", part=("Ljust och mörkt",)),
    Step("dra", WINDOWS, "En fil går att dra till en mapp", part=("Dra en fil till en mapp",)),
    Step("ark", WINDOWS, "Ett maximerat fönster blir ett ark på en stor skärm", part=("Stor skärm: Maximera ger",)),
    Step("rubrik", WINDOWS, "Rubriken flyttar fönstret, fyller skärmen och har en meny", ("Rubriken: dra flyttar fönstret",)),
    Step("anteckningar", PROGRAMS, "Anteckningar sparar å, ä och ö", part=("Anteckningar (Super + N)",)),
    Step("terminal", PROGRAMS, "Terminalen kör ett kommando", part=("Terminalen (Super + T)",)),
    Step("aifonster", PROGRAMS, "AI-fönstret öppnas"),
    Step("program", PROGRAMS, "Program listar det som finns", ("Program öppnas med sökningen dold",)),
    Step("writer", PROGRAMS, "Writer startar"),
    Step("firefox", PROGRAMS, "Firefox startar"),
    Step("vscodium", PROGRAMS, "VSCodium öppnar en mapp", part=("VSCodium öppnar en mapp",)),
    Step("aisvar", PROGRAMS, "Den lokala AI:n svarar", part=("AI (Super + A): modellen hämtas",)),  # Last: nothing is timed beside it.
    Step("bokstaver", TOGETHER, "Tangentbordet skriver å, ä och ö", does="Skriv å ä ö"),
    Step("super_e", TOGETHER, "Super + E öppnar Utforskaren", does="Tryck Super + E"),
    Step("super_sok", TOGETHER, "Super + Mellanslag öppnar Sök", ("Super + Mellanslag öppnar Sök",), does="Tryck Super + Mellanslag"),
    Step("halva", TOGETHER, "Super + ← lägger fönstret på halva skärmen", part=("Super + ↑ ↓ ← →",), does="Tryck Super + ←"),
    Step("hela", TOGETHER, "Super + F fyller skärmen", part=("Super + F ger helskärm",), does="Tryck Super + F"),
    Step("gomma", TOGETHER, "Super + M gömmer fönstret", part=("Super + ↑ ↓ ← →",), does="Tryck Super + M"),
    Step("alttab", TOGETHER, "Alt + Tab byter fönster", part=("Alt + Tab visar fönstren",), does="Håll Alt och tryck Tab"),
    Step("volym", TOGETHER, "Volymtangenten ändrar volymen", ("Ljud spelas",), does="Tryck på tangenten som höjer eller sänker volymen"),
    Step("ljus", TOGETHER, "Ljustangenten ändrar ljusstyrkan", ("Ljusstyrkan går att ändra",), does="Tryck på tangenten som ändrar ljusstyrkan"),
    Step("usb", TOGETHER, "Ett USB-minne syns", part=("Ett USB-minne syns",), does="Sätt i ett USB-minne"),
    Step("ljud", TOGETHER, "Ljudet hörs", ("Ljud spelas",), asks="Hörde du två toner, först till vänster och sedan till höger?"),
    Step("text", TOGETHER, "Texten är skarp och lagom stor", ("Texten är skarp",), asks="Är texten i fönstret skarp och lagom stor?"),
    Step("glaskansla", TOGETHER, "Glaset ser ut som frostat glas", ("Fönstren är en aning genomskinliga", "Texten är lika lätt"),
         asks="Ser fönstret ut som frostat glas, och är texten ändå lätt att läsa?"),
    Step("snabbt", TOGETHER, "Det kändes snabbt", part=("Det känns lika snabbt",), asks="Kändes datorn snabb när fönstren öppnades?"),
    Step("las", TOGETHER, "Super + L låser, och lösenordet låser upp", ("Lösenord vid inloggning och Super + L",), does="Tryck Super + L och lås upp igen"),
    Step("vila", REST, "Datorn somnar, vaknar och är låst", part=("Viloläge: locket",), does="Datorn somnar i tjugo sekunder och väcker sig själv. Vaknar den inte, tryck på en tangent."),
)
BY_KEY = {step.key: step for step in STEPS}
ALONE = tuple(step for step in STEPS if step.group not in (TOGETHER, REST))

# What a beta also needs, and no program can do by itself: lines of KLART-testlista.md, by how they begin.
BETA_BY_HAND = (
    "Skalning i Inställningar", "Rubriken: dra flyttar fönstret", "Inställningar → Fönster → Frostat glas",
    "Installera ett program: KLART:s eget lösenordsfönster", "Med Kryptera disken ikryssat", "Datorn startar från disken",
    "Släckning: lämna datorn i tio minuter", "Stäng av, Starta om och Logga ut", "Ett USB-minne syns", "Spel: ett retrospel",
    "Boken (sök efter Boken)")


@dataclass
class Result:
    state: str
    said: str = ""
    pictures: list = field(default_factory=list)  # [(file, caption), ...]


def number(value, digits=1):
    return lang.point(f"{value:.{digits}f}".rstrip("0").rstrip(".") if digits else f"{value:.0f}")


def ms(seconds):
    return f"{seconds * 1000:.0f} ms" if seconds < 1 else f"{number(seconds)} s"


# ---------------------------------------------------------------- the computer
def renderer(log):
    """What drew the desktop, from Wayfire's own log: "AMD Radeon RX 560 Series (radeonsi, …)". """
    found = re.findall(r"GL renderer: (.+)", log)
    return found[-1].strip().partition(" (")[0] if found else ""


def graphics(desktop, log):
    name = renderer(log)
    if desktop != "wayfire":
        return NO, T("Labwc körs i stället för Wayfire, så frostat glas saknas.")
    if re.search(r"llvmpipe|softpipe|swrast", name, re.I):
        return NO, T("Processorn ritar bilden ({name}). Grafikkortets drivrutin används inte.", name=name)
    return YES, name or "Wayfire"


def startup(text):
    """From systemd-analyze time. Firmware and start menu are the computer's own, the rest is KLART's."""
    parts = {}
    for amount, name in re.findall(r"((?:\d+min )?[\d.]+m?s) \((\w+)\)", text):
        minutes, _, rest = amount.rpartition("min ")
        seconds = float(rest[:-2]) / 1000 if rest.endswith("ms") else float(rest[:-1])
        parts[name] = seconds + 60 * int(minutes or 0)
    own = sum(parts.get(name, 0) for name in ("kernel", "initrd", "userspace"))
    if not own:
        return ABSENT, T("Starttiden gick inte att läsa.")
    other = parts.get("firmware", 0) + parts.get("loader", 0)
    said = T("{n} s från kärnan till skrivbordet", n=number(own, 0))
    if other:
        said += ", " + T("och {n} s innan dess i datorns eget program", n=number(other, 0))
    return (YES if own <= 60 else NO), said


def services(facts, run=subprocess.run):
    import health
    try:  # No answer is not the same as no failures.
        if run(["systemctl", "--failed", "--no-legend", "--plain"], capture_output=True, timeout=10).returncode:
            return ABSENT, T("Tjänsterna gick inte att läsa av.")
    except (OSError, subprocess.TimeoutExpired):
        return ABSENT, T("Tjänsterna gick inte att läsa av.")
    failed = facts.get("failed") or []
    return (NO, ", ".join(map(health.service_name, failed))) if failed else (YES, "")


def crashes(found):
    import restore
    if not found:
        return YES, ""
    return NO, T("{n} gånger. Senast: {why}", n=len(found), why=restore.why(found[-1][1]))


def room(facts):
    free, total = facts.get("home_free_gb", 0), facts.get("home_total_gb", 0)
    return (YES if free >= ENOUGH_GB else NO), T("{free} GB ledigt av {total}", free=number(free, 0), total=number(total, 0))


def screen(outputs):
    """Each screen at the resolution it prefers. Its maker and serial number are not written down."""
    said, good = [], True
    for output in (out for out in outputs if out["enabled"] and out["width"]):
        text = f"{output['width']} × {output['height']} · {round(100 * output['scale'])} %"
        best = next(((mode[0], mode[1]) for mode in output["modes"] if mode[3]), None)
        if best and best != (output["width"], output["height"]):
            good = False
            text += " · " + T("skärmen vill ha {w} × {h}", w=best[0], h=best[1])
        said.append(text)
    if not said:
        return ABSENT, T("Skärmen berättar inte vad den klarar.")
    return (YES if good else NO), ", ".join(said)


def network(run=subprocess.run):
    """(connected, Wi-Fi), each (state, said). Only the kind of connection, never its name."""
    try:
        text = run(["nmcli", "-t", "-f", "TYPE,STATE", "device"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        text = ""
    rows = [line.partition(":")[::2] for line in text.splitlines()]
    kinds = {"ethernet": T("kabel"), "wifi": "Wi-Fi"}
    on = [kinds[kind] for kind, state in rows if kind in kinds and state == "connected"]
    connected = (YES, ", ".join(dict.fromkeys(on))) if on else (NO, T("Inget nätverk är anslutet."))
    if not any(kind == "wifi" for kind, _state in rows):
        return connected, (ABSENT, T("Datorn har inget Wi-Fi."))
    return connected, ((YES, "") if "Wi-Fi" in on else (SKIPPED, T("Wi-Fi finns men är inte anslutet.")))


def battery_now(found):
    import battery
    return (YES, battery.line(found)) if found else (ABSENT, T("Datorn har inget batteri."))


def updating(run=subprocess.run):
    try:
        on = run(["systemctl", "is-enabled", "klart-update.timer"], capture_output=True, text=True, timeout=10).stdout.strip() == "enabled"
    except (OSError, subprocess.TimeoutExpired):
        on = False
    return (YES, "") if on else (SKIPPED, T("Automatisk uppdatering är inte påslagen."))


def at_rest(seconds=8, idle=matning.idle, work=matning.work):
    """Memory and processor when nothing is done. A computer that works with something else is not measured, and
    the report says with what: the times after it are then longer than they would be."""
    before = work()
    memory, cpu = idle(seconds)
    said = T("{n} MiB använt, processorn {cpu} %", n=number(memory, 0), cpu=number(cpu))
    if cpu <= RESTS:
        return YES, said
    who = matning.busiest(before, work())
    return SKIPPED, said + " · " + (T("{name} arbetade, så datorn vilade inte", name=who) if who else T("datorn vilade inte"))


# ---------------------------------------------------------------- the glass
def glassy(row):
    """Whether what lies behind shows through a window, and whether it is blurred. row is the light (0 to 255)
    along a line across an empty KLART window, in front of stripes that are black and white.
    Returns (how much light comes through, the width of the edge between two stripes in pixels)."""
    low, high = min(row), max(row)
    through = high - low
    if through < 4:
        return through, 0
    soft = [low + .15 * through < light < high - .15 * through for light in row]
    edges, width = [], 0
    for light_between in [*soft, False]:
        if light_between:
            width += 1
        elif width:
            edges.append(width)
            width = 0
    crossings = sum(1 for a, b in zip(row, row[1:]) if (a - low > through / 2) != (b - low > through / 2))
    return through, sum(edges) / max(1, crossings)


def glass_says(row, wanted, desktop):
    if desktop != "wayfire":
        return ABSENT, T("Labwc ritar inget glas.")
    if not wanted:
        return SKIPPED, T("Frostat glas är avstängt i Inställningar.")
    through, edge = glassy(row)
    if through > 160:  # The stripes themselves: the window stands somewhere else.
        return SKIPPED, T("Glaset gick inte att mäta.")
    if through < 4:
        return NO, T("Fönstret är inte genomskinligt.")
    if edge < 2:
        return NO, T("Det som ligger bakom är skarpt, inte suddigt.")
    return YES, T("{n} % av ljuset bakom kommer igenom, med mjuka kanter", n=number(100 * through / 255, 0))


# ---------------------------------------------------------------- sound
def tones(path, rate=48000):
    """One tone to the left and then another to the right, quiet and with soft ends."""
    frames = array("h")
    for channel, pitch in enumerate((440, 660)):
        length = int(.7 * rate)
        for n in range(length):
            soft = min(1, n / 2400, (length - n) / 2400)
            light = int(9000 * soft * math.sin(2 * math.pi * pitch * n / rate))
            frames.extend((light, 0) if channel == 0 else (0, light))
        frames.extend([0] * (2 * int(.15 * rate)))
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(frames.tobytes())
    return path


def loudest(path):
    """The loudest sample of a recording, 0 to 1: whether anything came as far as the sound card."""
    try:
        with wave.open(str(path), "rb") as sound:
            if sound.getsampwidth() != 2:
                return 0
            frames = array("h", sound.readframes(sound.getnframes()))
    except (OSError, EOFError, wave.Error):
        return 0
    return max(map(abs, frames), default=0) / 32768


# ---------------------------------------------------------------- Sök
WANTED = (("skärm", ("klart", "settings", "Bildskärm")), ("skarm", ("klart", "settings", "Bildskärm")), ("ström", ("klart", "power")),
          ("byt bakgrund", ("klart", "settings", "Skrivbord", "Bakgrund")), ("wifi", ("klart", "settings", "Nätverk")))
NAMES = (("arsredov", "Årsredovisning 2026.txt"), ("bugdet", "Budget 2027.txt"), ("ekonomi", "Ekonomi"), ("terminal", "Terminal"))


def searching(engine, limit=3):
    """The everyday words lead where they should, and a file is found without its dots and with a slip."""
    wrong = []
    for typed, wanted in (*WANTED, *NAMES):
        found = engine.find(typed)
        if not (found and found[0].command == wanted if isinstance(wanted, tuple) else wanted in [item.title for item in found[:limit]]):
            wrong.append(f"”{typed}” {T('gav')} {found[0].title if found else T('ingen träff')}")
    time = matning.typed(lambda text: engine.find(text))
    return (NO, ", ".join(wrong)) if wrong else (YES, T("svar på {ms} ms", ms=number(time)))


# ---------------------------------------------------------------- a home for the trial
KEPT = ("theme", "dark", "appearance", "glass", "scale", "compact", "language", "motion", "flat", "ai_text", "ai_code", "ai_see", "ai_talk", "ai_gpu")
TEXTS = {"Dokument/Ekonomi/Budget 2027.txt": "Hyra, mat, resor.\n", "Dokument/Ekonomi/Årsredovisning 2026.txt": "Ett bra år.\n",
         "Dokument/Manus/Kapitel 1.txt": "Det regnade när Maja klev av bussen.\n", "Projekt/Läs mig.txt": "Åtgärda, mät och ö.\n",
         "Projekt/Källkod/main.py": "print('hej')\n", "Hämtningar/Kvitto.txt": "49 kr\n"}


def make_home(home, preferences, pictures):
    """Folders, files and preferences for the trial's windows. Of the person's own preferences only the look and
    the models are taken along: a wallpaper of their own is not for the pictures."""
    shutil.rmtree(home, ignore_errors=True)
    for name, text in TEXTS.items():
        path = home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    (home / "Bilder").mkdir(exist_ok=True)
    for picture in pictures:
        if Path(picture).is_file():
            name = {"kvall": "Kväll", "fjall": "Fjäll"}.get(Path(picture).stem, Path(picture).stem.capitalize())
            shutil.copyfile(picture, home / "Bilder" / (name + Path(picture).suffix))
    config = home / ".config/klart"
    config.mkdir(parents=True)
    (config / "preferences.json").write_text(json.dumps({key: preferences[key] for key in KEPT if key in preferences}))
    (home / ".config/user-dirs.dirs").write_text('XDG_DOCUMENTS_DIR="$HOME/Dokument"\nXDG_PICTURES_DIR="$HOME/Bilder"\nXDG_DOWNLOAD_DIR="$HOME/Hämtningar"\n')
    (home / ".bashrc").write_text("PS1='~ $ '\n")  # Without the person's and the computer's name.
    return home


# ---------------------------------------------------------------- the list
LIST = "KLART-testlista.md"


def first_read(*paths):
    for path in paths:
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            continue
    return ""


def template(documents, here=Path(__file__).resolve().parent):
    """This KLART's list, with what the person has ticked and written in their own. Theirs came with the
    installation and is older: the lines that are new since then were missing from the report."""
    new = first_read(here / LIST, here.parent / "live/config/includes.chroot/etc/skel/Dokument" / LIST, Path("/etc/skel/Dokument") / LIST)
    return together(new, first_read(Path(documents) / LIST))


ROW = re.compile(r"^- \[[ x]\] (.*?)\s*→[^→]*$")  # The last arrow: some lines name the arrow keys.


def together(new, old):
    """The lines of new, with the ticks and answers from old, and what stands under Fynd there."""
    theirs = {row[1]: line for line in old.splitlines() for row in [ROW.match(line)] if row}
    lines = []
    for line in new.splitlines():
        row = ROW.match(line)
        kept = theirs.get(row[1]) if row else None
        lines.append(kept if kept and (kept.startswith("- [x]") or not kept.rstrip().endswith("→")) else line)
    found = [line for line in old.partition("## Fynd")[2].splitlines() if line.startswith("- ")]
    if found and "-" in lines:
        at = len(lines) - 1 - lines[::-1].index("-")
        lines[at:at] = found
    return "\n".join(lines) + "\n" if lines else old


def filled(text, results, facts=None):
    """KLART-testlista.md with what the computer found. A line is ticked when every step that answers it went
    well, and together they answer all of it. Where one did not, the line says so and stays open."""
    lines, facts = [], facts or {}
    for line in text.splitlines():
        row = ROW.match(line)
        label = re.match(r"^- ([^:\[]+):\s*$", line)
        if row:
            mine = [step for step in STEPS if any(row[1].startswith(begins) for begins in step.rows + step.part)]
            whole = all(any(row[1].startswith(begins) for begins in step.rows) for step in mine)
            got = [(step, results[step.key]) for step in mine if step.key in results]
            bad = [(step, result) for step, result in got if result.state == NO]
            said = "; ".join(filter(None, (result.said for _step, result in got)))
            if line.startswith("- [x]") and not bad:
                pass  # Ticked by a person already.
            elif bad:
                line = f"- [ ] {row[1]} → **{T('Gick inte')}:** " + "; ".join(result.said or T(step.title) for step, result in bad)
            elif got and len(got) == len(mine) and all(result.state == YES for _step, result in got):
                if whole:
                    line = f"- [x] {row[1]} → {said}"
                else:
                    seen = said or ", ".join(T(step.title) for step, _result in got)
                    line = f"- [ ] {row[1]} → {T('Delvis provat')}: {seen}"
            elif said:
                line = f"- [ ] {row[1]} → {said}"
            line = line.rstrip()
        elif label and facts.get(label[1]):
            line = f"- {label[1]}: {facts[label[1]]}"
        elif line == "-" and lines and results:
            found = [f"- {T(step.title)}: {result.said or T('Gick inte')}" for step in STEPS for result in [results.get(step.key)]
                     if result and result.state == NO]
            line = "\n".join(found) or line
        lines.append(line)
    return "\n".join(lines) + "\n"


def by_hand(text, results):
    """What is left for a person before a beta: the lines themselves, without those that were answered."""
    rows = [row[1] for row in map(ROW.match, text.splitlines()) if row]
    done = {begins for step in STEPS for begins in step.rows if step.key in results and results[step.key].state == YES}
    return [row for begins in BETA_BY_HAND for row in rows if row.startswith(begins) and not any(row.startswith(b) for b in done)]


def counted(results):
    """{state: how many}"""
    states = [result.state for result in results.values()]
    return {state: states.count(state) for state in (YES, NO, ABSENT, SKIPPED)}


def summary(results):
    count = counted(results)
    tried = count[YES] + count[NO]
    return T("{good} av {tried} gick bra", good=count[YES], tried=tried) if tried else T("Inget blev provat")


def computer(facts, sysfs=Path("/sys"), build=Path("/etc/klart-build")):
    """What the list wants to know about the computer, by the list's own words."""
    def word(path):
        try:
            return " ".join(path.read_text(errors="replace").split())
        except OSError:
            return ""
    dmi = sysfs / "class/dmi/id"
    model = " ".join(dict.fromkeys(filter(None, (word(dmi / "sys_vendor"), word(dmi / "product_name")))))
    if re.search(r"to be filled|system (?:manufacturer|product)|default string", model, re.I) or not model:  # Built at home: its main board.
        model = " ".join(filter(None, (word(dmi / "board_vendor"), word(dmi / "board_name"))))
    return {"Dator och modell": model, "Processor": f"{facts.get('cpu', '?')} · {facts.get('cores', '?')} " + T("kärnor"),
            "Grafik": ", ".join(facts.get("gpus") or ()), "Minne": f"{number(facts.get('ram_gb', 0))} GB",
            "KLART": facts.get("klart", ""), "Kärna": facts.get("kernel", ""),
            "ISO (tagg och SHA-256 från Releases)": word(build)}


def free_name(folder, name, suffix):
    """A file name not in use: KLART prov 2027-01-01.pdf, and then with a number."""
    for n in range(1, 1000):
        path = folder / f"{name}{f' {n}' if n > 1 else ''}{suffix}"
        if not path.exists():
            return path
    return folder / f"{name}{suffix}"
