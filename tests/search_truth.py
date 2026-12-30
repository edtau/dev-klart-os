"""What a person types in Sök, and what they mean by it: the search's answer key. No GTK.

A home folder as a writer and developer has it (about 9 000 files), KLART's programs, and searches
with the one answer that should stand first. The list was written before the search it tests, in two
halves: TUNED may be looked at while the ranking is changed, HELD is only counted. tests/test_search.py
holds both to a level, and tests/fuzzel_truth.py asks the search KLART had before (fuzzel) the same.
"""
from pathlib import Path
import os
import time

DAY = 86400
# (path in home, age in days). Folders come with their files; a path ending in / is an empty folder.
NAMED = [
    ("Dokument/Ekonomi/Budget 2026.ods", 370), ("Dokument/Ekonomi/Budget 2027.ods", 3),
    ("Dokument/Ekonomi/Årsredovisning 2025.pdf", 260), ("Dokument/Ekonomi/Kvitton/Kvitto Komplett.pdf", 12),
    ("Dokument/Ekonomi/Kvitton/Kvitto Inet.pdf", 80), ("Dokument/Ekonomi/Skattedeklaration 2025.pdf", 240),
    ("Dokument/Hyreskontrakt.pdf", 900), ("Dokument/Cv Eddie.odt", 45), ("Dokument/Personligt brev.odt", 44),
    ("Dokument/Bruksanvisning tvättmaskin.pdf", 700), ("Dokument/Läkarintyg.pdf", 20),
    ("Dokument/Försäkringsbrev hem.pdf", 330), ("Dokument/Resor/Packlista fjällen.odt", 15),
    ("Dokument/Resor/Flygbiljetter Lissabon.pdf", 60), ("Dokument/Resor/Resplan Lissabon.odt", 58),
    ("Dokument/Protokoll styrelsemöte november.odt", 40), ("Dokument/Protokoll styrelsemöte december.odt", 8),
    ("Dokument/Rapport.odt", 400), ("Dokument/Rapport slutversion.odt", 2), ("Dokument/Rapport gammal.odt", 420),
    ("Dokument/Önskelista julklappar.txt", 25), ("Dokument/Ångermanland.txt", 200), ("Dokument/Lösenordstips.txt", 100),
    *[(f"Dokument/Manus/En biljett att dö för/Kapitel {n}.odt", 30 - n) for n in range(1, 25)],
    ("Dokument/Manus/En biljett att dö för/Synopsis.odt", 90), ("Dokument/Manus/En biljett att dö för/Personer.odt", 70),
    ("Dokument/Manus/En biljett att dö för/Omslag.png", 33), ("Dokument/Manus/Vinterljus/Synopsis Vinterljus.odt", 10),
    *[(f"Dokument/Manus/Vinterljus/Scen {n:02d}.odt", 20 - n) for n in range(1, 13)],
    ("Bilder/Skärmbilder/Skärmbild 2026-12-28.png", 2), ("Bilder/Skärmbilder/Skärmbild 2026-11-02.png", 58),
    ("Bilder/Semester Gotland/Raukar vid Fårö.jpg", 160), ("Bilder/Semester Gotland/Visby ringmur.jpg", 161),
    ("Bilder/Porträtt mormor.jpg", 500), ("Bilder/Logotyp KLART.svg", 30), ("Bilder/Omslag utkast.png", 35),
    ("Hämtningar/debian-13.2.0-amd64-netinst.iso", 30), ("Hämtningar/klart-os-322.iso", 1),
    ("Hämtningar/Faktura Telia december.pdf", 6), ("Hämtningar/Faktura Telia november.pdf", 36),
    ("Hämtningar/Manual RTX 5060 Ti.pdf", 5), ("Hämtningar/jetbrains-mono.zip", 90), ("Hämtningar/setup_blender-5.0.tar.xz", 17),
    ("Musik/Kent/Socker.flac", 800), ("Musik/Kent/Sverige.flac", 800), ("Musik/Demo gitarr.wav", 11),
    ("Video/Klippt film sommar.mp4", 150), ("Video/Inspelning skrivbord.mkv", 4),
    ("Spel/amiga/Turrican II.adf", 40), ("Spel/amiga/Lotus Turbo Challenge.adf", 40), ("Spel/c64/Giana Sisters.d64", 41),
    ("Spel/nes/Super Mario Bros.nes", 42), ("Spel/amiga/Sensible Soccer.adf", 43),
    ("Anteckningar/Min anteckningsbok/Allmänt/Välkommen.md", 20), ("Anteckningar/Min anteckningsbok/Allmänt/Inköp.md", 1),
    ("Anteckningar/Min anteckningsbok/Allmänt/Bokidéer.md", 14), ("Anteckningar/Min anteckningsbok/Recept/Kanelbullar.md", 50),
    ("Anteckningar/Min anteckningsbok/Recept/Ärtsoppa.md", 65), ("Anteckningar/Arbete/Möten/Möte måndag.md", 2),
    ("Anteckningar/Arbete/Möten/Att göra.md", 0),
    ("Projekt/nara/README.md", 12), ("Projekt/nara/pubspec.yaml", 12), ("Projekt/nara/lib/main.dart", 9),
    ("Projekt/nara/lib/memory_page.dart", 9), ("Projekt/weather/README.md", 47), ("Projekt/weather/pubspec.yaml", 47),
    ("Projekt/weather/lib/main.dart", 46), ("Projekt/weather/lib/forecast_card.dart", 46),
    ("Projekt/farty-mcbeans/project.godot", 52), ("Projekt/farty-mcbeans/player_controller.gd", 52),
    ("Projekt/farty-mcbeans/README.md", 60), ("Projekt/emu/README.md", 13), ("Projekt/emu/emu.py", 13),
    ("Projekt/emu/tests/test_launcher.py", 13), ("Projekt/magnatia/whitepaper.md", 95), ("Projekt/magnatia/game.py", 95),
    ("Projekt/dev-klart-os/CONTRIBUTING.md", 1), ("Projekt/dev-klart-os/docs/DESIGN.md", 1),
    ("Projekt/dev-klart-os/docs/WHITEPAPER.md", 1), ("Projekt/dev-klart-os/desktop/findex.py", 1),
    ("Projekt/dev-klart-os/desktop/klart.css", 1), ("Projekt/dev-klart-os/README.md", 1),
]


def noise():
    """The files nobody looks for by name, but that a search has to pass: camera pictures, source
    code with the same names over and over, build output, downloaded assets."""
    for n in range(3000):
        yield f"Bilder/Kamera/20{20 + n % 7}/IMG_{n:05d}.jpg", 100 + n % 1500
    words = ("widget", "model", "service", "helper", "screen", "theme", "config", "utils", "data", "state",
             "note", "file", "term", "main", "budget", "report", "chapter", "sound", "network", "index")
    for project in ("nara", "weather", "gammalt/puls", "gammalt/filegen", "gammalt/idf-brain", "gammalt/aurora"):
        for n in range(500):
            folder = ("lib", "src/core", "src/ui", "test", "packages/app/lib", "packages/api/lib")[n % 6]
            yield f"Projekt/{project}/{folder}/{words[n % 20]}_{n // 20}.dart", 50 + n % 300
        yield f"Projekt/{project}/LICENSE", 300
    for n in range(1500):
        yield f"Projekt/farty-mcbeans/assets/tiles/tile_{n:04d}.png", 60
    for n in range(1200):
        yield f"Musik/Album {n % 80}/{n % 15 + 1:02d} Spår {n % 15 + 1}.mp3", 900


# (what is typed, what should come first). A program or setting by its name before " · "; a file or
# folder by its path in home. A tuple when either is right.
TUNED = [
    ("fire", "Firefox"), ("webb", "Firefox"), ("term", "Terminal"), ("te", "Terminal"), ("inst", "Inställningar"),
    ("installningar", "Inställningar"), ("anteckn", "Anteckningar"), ("kalkyl", "Calc"), ("wri", "Writer"),
    ("word", "Writer"), ("ljud", "Ljud"), ("morkt", "Mörkt läge"), ("wifi", "Wi-Fi"), ("bluet", "Bluetooth"),
    ("vscode", "VSCodium"), ("skrivare", "Skrivare"), ("papperskorg", "Papperskorg"), ("firefxo", "Firefox"),
    ("budget 2027", "Dokument/Ekonomi/Budget 2027.ods"), ("2027 budget", "Dokument/Ekonomi/Budget 2027.ods"),
    ("budget", "Dokument/Ekonomi/Budget 2027.ods"), ("arsredov", "Dokument/Ekonomi/Årsredovisning 2025.pdf"),
    ("kapitel 1", "Dokument/Manus/En biljett att dö för/Kapitel 1.odt"),
    ("kapitel 12", "Dokument/Manus/En biljett att dö för/Kapitel 12.odt"),
    ("kap 3", "Dokument/Manus/En biljett att dö för/Kapitel 3.odt"),
    ("vinterljus synopsis", "Dokument/Manus/Vinterljus/Synopsis Vinterljus.odt"),
    ("biljett synopsis", "Dokument/Manus/En biljett att dö för/Synopsis.odt"),
    ("hyreskontrakt", "Dokument/Hyreskontrakt.pdf"), ("kontrakt", "Dokument/Hyreskontrakt.pdf"),
    ("rapport", ("Dokument/Rapport.odt", "Dokument/Rapport slutversion.odt")),
    ("rapport slut", "Dokument/Rapport slutversion.odt"), ("inköp", "Inköp"), ("inkop", "Inköp"),
    ("kanel", "Kanelbullar"), ("turrican", "Turrican II.adf"), ("mario", "Super Mario Bros.nes"),
    ("nara readme", "Projekt/nara/README.md"), ("weather main", "Projekt/weather/lib/main.dart"),
    ("pubspec nara", "Projekt/nara/pubspec.yaml"), ("faktura telia", "Hämtningar/Faktura Telia december.pdf"),
    ("telia nov", "Hämtningar/Faktura Telia november.pdf"), ("manus", "Dokument/Manus/"), ("resor", "Dokument/Resor/"),
    ("bugdet", "Dokument/Ekonomi/Budget 2027.ods"), ("skarmbild", ("Bilder/Skärmbilder/Skärmbild 2026-12-28.png", "Bilder/Skärmbilder/")),
    ("design.md", "Projekt/dev-klart-os/docs/DESIGN.md"),
]
HELD = [
    ("fil", ("Utforskaren", "Filer")), ("ai", "AI"), ("excel", "Calc"), ("powerpoint", "Impress"), ("rita", ("Pencil2D", "Draw", "MyPaint")),
    ("musik", ("Musik/", "mpv")), ("bakgrund", "Bakgrund"), ("skärm", ("Bildskärm", "Skärmar")), ("volym", "Ljud"),
    ("uppdatera", "System"), ("tema", "Färgtema"), ("språk", "Språk"), ("natverk", "Nätverk"), ("codium", "VSCodium"),
    ("impres", "Impress"), ("termnal", "Terminal"), ("instalningar", "Inställningar"), ("mypaint", "MyPaint"),
    ("my paint", "MyPaint"), ("ljust", "Ljust läge"), ("stress", "Färgtema"), ("kortk", "Kortkommandon"),
    ("deklaration", "Dokument/Ekonomi/Skattedeklaration 2025.pdf"), ("komplett kvitto", "Dokument/Ekonomi/Kvitton/Kvitto Komplett.pdf"),
    ("cv", "Dokument/Cv Eddie.odt"), ("tvattmaskin", "Dokument/Bruksanvisning tvättmaskin.pdf"),
    ("lissabon res", "Dokument/Resor/Resplan Lissabon.odt"), ("lissabon flyg", "Dokument/Resor/Flygbiljetter Lissabon.pdf"),
    ("protokoll", "Dokument/Protokoll styrelsemöte december.odt"), ("styrelse nov", "Dokument/Protokoll styrelsemöte november.odt"),
    ("önskelista", "Dokument/Önskelista julklappar.txt"), ("angerman", "Dokument/Ångermanland.txt"),
    ("scen 2", ("Dokument/Manus/Vinterljus/Scen 02.odt", "Dokument/Manus/Vinterljus/Scen 12.odt")),
    ("scen 07", "Dokument/Manus/Vinterljus/Scen 07.odt"), ("omslag png", ("Dokument/Manus/En biljett att dö för/Omslag.png", "Bilder/Omslag utkast.png")),
    ("faro", "Bilder/Semester Gotland/Raukar vid Fårö.jpg"), ("gotland", "Bilder/Semester Gotland/"),
    ("mormor", "Bilder/Porträtt mormor.jpg"), ("logotyp", "Bilder/Logotyp KLART.svg"), ("debian iso", "Hämtningar/debian-13.2.0-amd64-netinst.iso"),
    ("5060", "Hämtningar/Manual RTX 5060 Ti.pdf"), ("socker", "Musik/Kent/Socker.flac"), ("gitarr", "Musik/Demo gitarr.wav"),
    ("lotus", "Lotus Turbo Challenge.adf"), ("giana", "Giana Sisters.d64"), ("ärtsoppa", "Ärtsoppa"), ("artsoppa", "Ärtsoppa"),
    ("att gora", "Att göra"), ("bokide", "Bokidéer"), ("mote mandag", "Möte måndag"), ("player controller", "Projekt/farty-mcbeans/player_controller.gd"),
    ("emu readme", "Projekt/emu/README.md"), ("findex", "Projekt/dev-klart-os/desktop/findex.py"), ("klart.css", "Projekt/dev-klart-os/desktop/klart.css"),
    ("magnatia", "Projekt/magnatia/"), ("test launcher", "Projekt/emu/tests/test_launcher.py"), ("pakclista", "Dokument/Resor/Packlista fjällen.odt"),
    ("hyreskontakt", "Dokument/Hyreskontrakt.pdf"), ("img 00042", "Bilder/Kamera/2020/IMG_00042.jpg"),
]


def build(home, with_noise=True, now=None):
    """The files in an empty home folder, each with its age. Returns how many."""
    home, now = Path(home), now or time.time()
    made, count = set(), 0
    for name, age in [*NAMED, *(noise() if with_noise else ())]:
        path = home / name
        if path.parent not in made:
            path.parent.mkdir(parents=True, exist_ok=True)
            made.add(path.parent)
        fd = os.open(path, os.O_CREAT | os.O_WRONLY, 0o644)
        os.utime(fd, (now - age * DAY, now - age * DAY))
        os.close(fd)
        count += 1
    return count


def right(answer, wanted):
    """Whether a row (its title, its path in home or None) is the wanted one."""
    title, path = answer
    for one in wanted if isinstance(wanted, tuple) else (wanted,):
        if "/" in one:
            if path is not None and path.rstrip("/") == one.rstrip("/"):
                return True
        elif title == one:
            return True
    return False
