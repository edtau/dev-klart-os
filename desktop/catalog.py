"""The program store in Utforskaren: programs grouped by what they are for, and a small store.

No GTK here. Programs on the computer are sorted into a few categories from the Categories
line of their .desktop file. The store lists programs from Debian 13 that KLART can install
with apt in a terminal: one per task, chosen to fit KLART LUFT. Names and descriptions come
in Swedish and English.
"""
from dataclasses import dataclass
from pathlib import Path

# Order is the order in the side panel. (key, Swedish, English)
CATEGORIES = (
    ("office", "Kontor", "Office"),
    ("internet", "Internet", "Internet"),
    ("create", "Skapa", "Create"),
    ("code", "Programmera", "Code"),
    ("media", "Film och musik", "Film and music"),
    ("games", "Spel", "Games"),
    ("system", "System", "System"),
    ("other", "Övrigt", "Other"),
)
KEYS = tuple(key for key, _sv, _en in CATEGORIES)

# freedesktop.org main and additional categories, checked in this order: the first match wins.
# Game before Graphics (a game can be both), Development before Utility (editors are both).
RULES = (
    ("games", {"Game", "Emulator"}),
    ("code", {"Development", "IDE", "TextEditor", "Debugger", "RevisionControl", "TerminalEmulator"}),
    ("office", {"Office", "WordProcessor", "Spreadsheet", "Presentation", "Calendar", "Finance",
                "ContactManagement", "Dictionary", "Viewer"}),
    ("internet", {"Network", "WebBrowser", "Email", "Chat", "InstantMessaging", "FileTransfer"}),
    ("create", {"Graphics", "2DGraphics", "3DGraphics", "RasterGraphics", "VectorGraphics", "Photography",
                "Publishing", "AudioVideoEditing"}),
    ("media", {"AudioVideo", "Audio", "Video", "Player", "Music", "Recorder"}),
    ("system", {"System", "Settings", "Utility", "Monitor", "FileManager", "Archiving", "Security",
                "HardwareSettings", "PackageManager", "Accessibility"}),
)
# A few programs whose own categories put them in the wrong place for a person looking for them.
FIXED = {
    "klart-ai": "create", "klart-anteckningar": "office", "org.pitivi.Pitivi": "create",
    "pitivi": "create", "ristretto": "media", "org.xfce.ristretto": "media", "codium": "code",
    "foot": "code", "org.codeberg.dnkl.foot": "code", "se.klart.Terminal": "code", "klart-terminal": "code",
    "firefox-esr": "internet",
}


# Every program on the ISO under KLART's own name, by menu entry: (Swedish name, what it is, a
# sentence, then the same in English). The search shows "Firefox  ·  webbläsare", Program shows the
# name and the sentence. Where KLART already has a line for the program, as Ljud  ·  inställning
# for pavucontrol, the name and kind are that line's, so it is listed once. tests/test_catalog.py
# checks the ISO's own list (ISO inventory) against this table.
NAMES = {
    "klart-anteckningar.desktop": ("Anteckningar", "böcker och sidor", "Skriv anteckningar i böcker, avsnitt och sidor.",
                                   "Notes", "books and pages", "Write notes in books, sections and pages."),
    "klart-ai.desktop": ("AI", "text, kod och bilder", "Fråga, skriv, koda och gör bilder på din egen dator.",
                         "AI", "text, code, pictures", "Ask, write, code and make pictures on your own computer."),
    "klart-flow.desktop": ("KLART Flow", "fokusmusik", "Skapa och spela fokusmusik utan internet.",
                           "KLART Flow", "focus music", "Create and play focus music offline."),
    "firefox-esr.desktop": ("Firefox", "webbläsare", "Webben, med KLART:s utseende.",
                            "Firefox", "web browser", "The web, in KLART's look."),
    "unityhub.desktop": ("Unity", "spelmotor", "Bygg spel i 2D och 3D.", "Unity", "game engine", "Build games in 2D and 3D."),
    "klart-spark.desktop": ("Unity Spark", "spel med AI", "Beskriv ett spel och bygg det i webbläsaren.",
                            "Unity Spark", "games with AI", "Describe a game and build it in the browser."),
    "com.visualstudio.CodeOSS.desktop": ("VSCodium", "kod", "Skriv och redigera kod, utan telemetri.",
                                         "VSCodium", "code", "Write and edit code, without telemetry."),
    "libreoffice-writer.desktop": ("Writer", "dokument", "Skriv brev, rapporter och böcker.",
                                   "Writer", "documents", "Write letters, reports and books."),
    "libreoffice-calc.desktop": ("Calc", "kalkylblad", "Räkna i tabeller och kalkylblad.",
                                 "Calc", "spreadsheets", "Calculate in tables and spreadsheets."),
    "libreoffice-impress.desktop": ("Impress", "presentation", "Gör presentationer med bilder.",
                                    "Impress", "presentations", "Make presentations with slides."),
    "libreoffice-draw.desktop": ("Draw", "figurer och PDF", "Rita figurer och redigera PDF.",
                                 "Draw", "diagrams and PDF", "Draw diagrams and edit PDFs."),
    "libreoffice-math.desktop": ("Math", "formler", "Skriv matematiska formler.",
                                 "Math", "formulas", "Write mathematical formulas."),
    "libreoffice-startcenter.desktop": ("LibreOffice", "kontor", "Startsidan för Writer, Calc och Impress.",
                                        "LibreOffice", "office", "The start page for Writer, Calc and Impress."),
    "mpv.desktop": ("mpv", "film och musik", "Spela film och musik.", "mpv", "film and music", "Play films and music."),
    "org.xfce.ristretto.desktop": ("Ristretto", "bilder", "Visa bilder och bläddra mellan dem.",
                                   "Ristretto", "pictures", "View pictures and browse between them."),
    "mypaint.desktop": ("MyPaint", "måla", "Måla digitalt med penslar.",
                        "MyPaint", "painting", "Paint digitally with brushes."),
    "org.pencil2d.Pencil2D.desktop": ("Pencil2D", "animation", "Rita animationer bild för bild.",
                                      "Pencil2D", "animation", "Draw animations frame by frame."),
    "org.pitivi.Pitivi.desktop": ("Pitivi", "film", "Klipp och redigera film.", "Pitivi", "video", "Cut and edit films."),
    "org.pulseaudio.pavucontrol.desktop": ("Ljud", "systemverktyg", "Volym, högtalare och mikrofon för varje program.",
                                           "Sound", "system tool", "Volume, speakers and microphone for each program."),
    "nm-connection-editor.desktop": ("Nätverk", "systemverktyg", "Wi-Fi, VPN och fasta adresser i detalj.",
                                     "Network", "system tool", "Wi-Fi, VPN and fixed addresses in detail."),
    "blueman-manager.desktop": ("Bluetooth", "systemverktyg", "Para ihop hörlurar, möss och tangentbord.",
                                "Bluetooth", "system tool", "Pair headphones, mice and keyboards."),
    "blueman-adapters.desktop": ("Bluetooth-adaptrar", "systemverktyg", "Datorns Bluetooth-delar.",
                                 "Bluetooth adapters", "system tool", "The computer's Bluetooth parts."),
    "system-config-printer.desktop": ("Skrivare", "systemverktyg", "Lägg till och välj skrivare.",
                                      "Printers", "system tool", "Add and choose printers."),
    "network.cycles.wdisplays.desktop": ("Skärmar", "systemverktyg", "Upplösning, placering och skala för skärmarna.",
                                         "Displays", "system tool", "Resolution, position and scale of the screens."),
    "qt5ct.desktop": ("Qt-färger", "inställning", "Färger och typsnitt för Qt-program. KLART sköter dem själv.",
                      "Qt colours", "setting", "Colours and fonts for Qt programs. KLART sets them itself."),
    "se.klart.Terminal.desktop": ("Terminal", "kommandon", "Kommandon i en terminal.",
                                  "Terminal", "commands", "Commands in a terminal."),
    "foot.desktop": ("Foot", "reservterminal", "Kommandon i en terminal.", "Foot", "spare terminal", "Commands in a terminal."),
    "vim.desktop": ("Vim", "textredigerare", "Redigera text i terminalen.", "Vim", "text editor", "Edit text in the terminal."),
    "klart-spel.desktop": ("Spel", "retrospel", "Spelbiblioteket: Amiga, C64, NES och fler.",
                           "Games", "retro games", "The game library: Amiga, C64, NES and more."),
    "klart-amiga.desktop": ("Amiga", "emulator", "Starta Amiga-emulatorn FS-UAE.",
                            "Amiga", "emulator", "Start the FS-UAE Amiga emulator."),
    "blastem.desktop": ("BlastEm", "Mega Drive", "Spela Sega Mega Drive-spel.", "BlastEm", "Mega Drive", "Play Sega Mega Drive games."),
    "com.dosbox_x.DOSBox-X.desktop": ("DOSBox-X", "DOS", "Spela gamla DOS-spel.", "DOSBox-X", "DOS", "Play old DOS games."),
    "mednaffe.desktop": ("Mednaffe", "emulator", "NES, Game Boy och PlayStation med Mednafen.",
                         "Mednaffe", "emulator", "NES, Game Boy and PlayStation with Mednafen."),
    "stella.desktop": ("Stella", "Atari 2600", "Spela Atari 2600-spel.", "Stella", "Atari 2600", "Play Atari 2600 games."),
    "x64.desktop": ("Commodore 64", "emulator", "Spela C64-spel med VICE.", "Commodore 64", "emulator", "Play C64 games with VICE."),
    "x128.desktop": ("Commodore 128", "emulator", "Spela C128-spel med VICE.", "Commodore 128", "emulator", "Play C128 games with VICE."),
    "xvic.desktop": ("VIC-20", "Commodore", "Spela VIC-20-spel med VICE.", "VIC-20", "Commodore", "Play VIC-20 games with VICE."),
    "xcbm2.desktop": ("CBM-II", "Commodore", "CBM-II med VICE.", "CBM-II", "Commodore", "CBM-II with VICE."),
    "xpet.desktop": ("PET", "Commodore", "PET med VICE.", "PET", "Commodore", "PET with VICE."),
    "xplus4.desktop": ("Plus/4", "Commodore", "Plus/4 med VICE.", "Plus/4", "Commodore", "Plus/4 with VICE."),
}


def both(lang, sv, en):
    """KLART's texts kept in Swedish and English side by side: Swedish in Swedish, English in
    English, and in another language its own line for the Swedish text, else the English."""
    if lang == "sv":
        return sv
    if lang == "en":
        return en
    import lang as language
    return language.texts(lang).get(sv) or en


def named(app_id, name, text, lang="sv"):
    """KLART's name and sentence for a program on the ISO, or what its own menu entry says."""
    entry = NAMES.get(app_id)
    if not entry:
        return name, text
    return both(lang, entry[0], entry[3]), both(lang, entry[2], entry[5])


def kind(app_id, text="", lang="sv"):
    """What a program is in a word or two, for Alla program: "webbläsare". Without a word of KLART's
    own, the program's description (shortened there with …)."""
    entry = NAMES.get(app_id)
    return both(lang, entry[1], entry[4]) if entry else text


def search_title(app_id, display, lang="sv", sep="  ·  "):
    """The line in Super + Mellanslag: "Firefox  ·  webbläsare", or the menu entry's own name."""
    entry = NAMES.get(app_id)
    if not entry:
        return display
    return both(lang, entry[0], entry[3]) + sep + both(lang, entry[1], entry[4])


# Programs on the ISO whose menu entries have no Swedish description. By command.
SWEDISH = {
    "mypaint": "Måla digitalt med penslar.",
    "pencil2d": "Rita animationer bild för bild.",
    "pitivi": "Klipp och redigera film.",
    "codium": "Skriv och redigera kod.",
    "foot": "Kommandon i en terminal.",
    "klart-terminal": "Kommandon i en terminal.",
    "chromium": "Webben med Chromes utvecklarverktyg, även för Flutter.",
}


# Helpers that come with a program but are not something a person opens: one Terminal is enough,
# and that is KLART's own. foot stays installed as a reserve, out of sight. qt5ct and qt6ct are
# what KLART writes Qt's colours into itself: a tool to undo KLART's look, not to open.
HIDDEN = {"org.codeberg.dnkl.footclient.desktop", "org.codeberg.dnkl.foot-server.desktop",
          "footclient.desktop", "foot-server.desktop", "org.codeberg.dnkl.foot.desktop", "foot.desktop",
          "qt5ct.desktop", "qt6ct.desktop"}
# KLART's own programs that have no menu entry, since the desktop opens them itself: (id, what
# Utforskaren's app.asked opens). Alla program lists them beside the others.
OWN = {"klart-anteckningar.desktop": "notes", "klart-ai.desktop": "ai"}
# The raw system tools from the base system, each with its own look and words: Program lists them last in
# System, marked as such, and Inställningar says so where a row opens one. By command.
SYSTEM_TOOLS = {"pavucontrol", "wdisplays", "system-config-printer", "nm-connection-editor",
                "blueman-manager", "blueman-adapters",
                "qt5ct", "qt6ct", "top", "htop", "klart-hardware"}


def system_tool(command):
    """Whether a command (or a terminal line ending in one) is one of Debian's raw system tools."""
    return any(part.rsplit("/", 1)[-1] in SYSTEM_TOOLS for part in (command if isinstance(command, (list, tuple)) else [command]))


def hidden(app_id, have=None):
    """foot is hidden only where KLART Terminal is there to take its place."""
    import shutil
    if app_id in ("org.codeberg.dnkl.foot.desktop", "foot.desktop"):
        return bool((have or shutil.which)("klart-terminal"))
    return app_id in HIDDEN


def category_of(categories, app_id=""):
    """The category key for a .desktop Categories value such as "Office;WordProcessor;"."""
    stem = app_id[:-8] if app_id.endswith(".desktop") else app_id
    if stem in FIXED:
        return FIXED[stem]
    found = {part.strip() for part in (categories or "").split(";") if part.strip()}
    for key, names in RULES:
        if found & names:
            return key
    return "other"


def title(key, lang="sv"):
    for k, sv, en in CATEGORIES:
        if k == key:
            return both(lang, sv, en)
    raise KeyError(key)


@dataclass(frozen=True)
class Download:
    """A program Debian 13 has no current version of: the project's own build, pinned by version
    and SHA-512 here, in a root-owned file. klart-program fetches the zip, checks it, and puts
    the one program file in /opt/klart/<key>, with a link in /usr/local/bin and its menu entry
    and icon (shipped with KLART in /usr/share/klart/<key>) in /usr/local/share."""
    version: str
    url: str
    sha512: str
    member: str  # The program file inside the zip.
    size: int  # Bytes, for the progress bar.


@dataclass(frozen=True)
class Archive:
    """A program whose maker has a signed apt archive of its own. klart-program writes the source with the key that
    KLART ships in /usr/share/klart/<key>/, never one fetched beside the program, and a pin that lets apt take this
    offer's packages from there and nothing else. Removing the program removes both files."""
    uri: str
    suite: str
    component: str
    key: str  # The file with the key.
    source: str  # The name of the file in sources.list.d: the maker's own, so that its package finds one there.


@dataclass(frozen=True)
class Offer:
    """A program the store can install. packages are Debian 13 package names; a program that
    comes from its own project instead has download set and no packages. kit: a small KLART
    program shipped in /usr/share/klart/<key> (its command, menu entry and icon) that becomes a
    program in the menu once its packages are installed, as Flutter does."""
    key: str
    name: str
    category: str
    sv: str
    en: str
    command: str
    packages: tuple
    download: Download = None
    kit: bool = False
    archive: Archive = None
    en_name: str = ""  # A name that is a Swedish word (Diskar) has its English one here.
    called: tuple = ()  # What people type when they need it. Found in Program and in Sök, but never shown.

    @property
    def local(self):
        """A bundled program whose dependencies are already part of KLART."""
        return self.kit and not self.packages

    def text(self, lang):
        return both(lang, self.sv, self.en)

    def title(self, lang):
        return self.name if lang == "sv" else both(lang, self.name, self.en_name or self.name)


# Godot 4: Debian 13 has only Godot 3.6. The official Linux build is one self-contained file.
GODOT = Download(
    "4.8",
    "https://github.com/godotengine/godot/releases/download/4.8-stable/Godot_v4.8-stable_linux.x86_64.zip",
    "3b56f9fe8f0ea24c9af9ed820d6f7897664aef4aa0fba5fa8cfc2ed6022782bba1a7a1ca69b940e680b0e942b3e154c651db1609c9eb9c96f31f2fad8352193b",
    "Godot_v4.8-stable_linux.x86_64", 66987858)


# Unity Hub, which fetches the editor into the home folder: Unity's own archive for Debian and Ubuntu, and the key
# A08C A7CD 4D00 6A41 28EC 2850 BE3E 6EA5 34E8 243F. Its package writes the same file unless there is one.
UNITY = Archive("https://hub.unity3d.com/linux/repos/deb", "stable", "main", "unityhub.asc", "unityhub.sources")


# Debian 13 main, so apt on every KLART computer finds them, Godot 4 from its own project and Unity from its maker.
# One program per task, and nothing KLART already has (LibreOffice, Firefox, VSCodium, MyPaint,
# Pencil2D, Pitivi, mpv).
STORE = (
    # Chrome's open core, for development: Flutter runs web apps only in Chrome or Chromium, and
    # its developer tools are the ones web guides assume. Firefox stays KLART's browser.
    Offer("chromium", "Chromium", "internet", "Chromes öppna kärna med utvecklarverktyg, även för Flutter på webben.",
          "Chrome's open core with developer tools, also for Flutter on the web.", "chromium",
          ("chromium", "chromium-l10n")),
    Offer("thunderbird", "Thunderbird", "internet", "E-post, kalender och kontakter.",
          "Email, calendar and contacts.", "thunderbird", ("thunderbird", "thunderbird-l10n-sv-se")),
    Offer("zathura", "Zathura", "office", "Läs PDF med tangentbordet.", "Read PDFs from the keyboard.",
          "zathura", ("zathura", "zathura-pdf-poppler")),
    Offer("keepassxc", "KeePassXC", "system", "Lösenord i en lokal, krypterad databas.",
          "Passwords in a local, encrypted database.", "keepassxc", ("keepassxc-full",)),
    Offer("gimp", "GIMP", "create", "Redigera foton och bilder i lager.", "Edit photos and images in layers.",
          "gimp", ("gimp",)),
    Offer("inkscape", "Inkscape", "create", "Rita vektorgrafik, logotyper och diagram.",
          "Draw vector graphics, logos and diagrams.", "inkscape", ("inkscape",)),
    Offer("krita", "Krita", "create", "Måla digitalt med penslar och lager.", "Paint digitally with brushes and layers.",
          "krita", ("krita",)),
    Offer("blender", "Blender", "create", "Modellera, animera och rendera i 3D.", "Model, animate and render in 3D.",
          "blender", ("blender",)),
    Offer("flow", "KLART Flow", "media", "Skapa och spela fokusmusik utan internet.",
          "Create and play focus music offline.", "klart-flow", (), kit=True),
    Offer("audacity", "Audacity", "media", "Spela in och redigera ljud.", "Record and edit sound.",
          "audacity", ("audacity",)),
    # Where the songs in notes that the AI window makes are changed. The sounds are General MIDI's, 6 MB.
    Offer("lmms", "LMMS", "media", "Gör egen musik med noter, trummor och syntar.",
          "Make your own music with notes, drums and synths.", "lmms", ("lmms", "timgm6mb-soundfont")),
    Offer("obs", "OBS Studio", "media", "Spela in skärmen och sänd direkt.", "Record the screen and stream live.",
          "obs", ("obs-studio", "qt6ct", "qt6-gtk-platformtheme")),  # Qt 6: KLART's palette through qt6ct.
    Offer("godot", "Godot", "code", "Gör spel i 2D och 3D med Godot 4.",
          "Make 2D and 3D games with Godot 4.", "godot", (), GODOT),
    Offer("unity", "Unity", "code", "Bygg spel i 2D och 3D. Redigeraren tar 9 GB, och du behöver ett konto hos Unity.",
          "Build games in 2D and 3D. The editor takes 9 GB, and you need an account with Unity.", "unityhub",
          ("unityhub",), archive=UNITY),
    # In Chromium: it needs WebGPU, which Firefox does not have on Linux.
    Offer("spark", "Unity Spark", "code", "Beskriv ett spel och bygg det med AI i webbläsaren. Kräver Unitys inbjudan.",
          "Describe a game and build it with AI in the browser. Needs Unity's invitation.", "klart-unity-spark",
          ("chromium", "chromium-l10n"), kit=True),
    Offer("git", "Git", "code", "Versionshantera dina projekt.", "Version control for your projects.",
          "git", ("git",)),
    # Flutter and Dart for apps on Android, Linux and the web: the system's part from Debian (Java,
    # Git, the C++ tools Flutter builds Linux apps with, the rules that let adb see a phone on USB,
    # Chromium, the Chrome Flutter runs web apps in, and eglinfo, which flutter doctor reads the
# graphics driver with). Flutter itself and Android's tools are
    # fetched by klart-flutter into the home folder, where Flutter updates itself, and Android's
    # licences are accepted there, by you.
    Offer("flutter", "Flutter", "code", "Bygg och släpp appar för Android, Linux och webben i Dart.",
          "Build and release apps for Android, Linux and the web in Dart.", "klart-flutter",
          ("default-jdk-headless", "git", "curl", "unzip", "zip", "xz-utils", "clang", "cmake", "ninja-build",
           "pkg-config", "libgtk-3-dev", "liblzma-dev", "libstdc++-14-dev", "android-sdk-platform-tools-common",
           "chromium", "chromium-l10n", "mesa-utils"),
          kit=True),
    Offer("supertuxkart", "SuperTuxKart", "games", "Racing med kartar, för en eller flera.",
          "Kart racing, alone or together.", "supertuxkart", ("supertuxkart",)),
    # Utforskaren unpacks zip and tar by itself. With 7-Zip and The Unarchiver it reads 7z and rar too (archives.py).
    Offer("xarchiver", "Xarchiver", "system", "Packa upp och skapa arkiv: zip, 7z, rar och tar.",
          "Unpack and create archives: zip, 7z, rar and tar.", "xarchiver",
          ("xarchiver", "unzip", "zip", "7zip", "unar"), called=("packa upp", "extrahera", "extract", "unpack", "winrar", "winzip")),
    Offer("disks", "Diskar", "system", "Se och formatera diskar och USB-minnen.",
          "View and format disks and USB sticks.", "gnome-disks", ("gnome-disk-utility",), en_name="Disks"),
)
# The emulators klart-spela needs. They come with KLART, so they are not listed in the store, but
# when one has been removed the game's message installs it again through the same helper.
EMULATORS = tuple(Offer(package, name, "games", f"Spelar {system}-spel.", f"Plays {system} games.", program,
                        (package,))
                  for package, name, system, program in (
                      ("vice", "VICE", "Commodore 64", "x64sc"), ("fs-uae", "FS-UAE", "Amiga", "fs-uae"),
                      ("mednafen", "Mednafen", "Nintendo", "mednafen"), ("blastem", "BlastEm", "Mega Drive", "blastem"),
                      ("stella", "Stella", "Atari 2600", "stella"), ("dosbox-x", "DOSBox-X", "DOS", "dosbox-x")))
BY_KEY = {offer.key: offer for offer in (*STORE, *EMULATORS)}


HELPER = "/usr/sbin/klart-program"


def download_mb(packages, run=None):
    """How much apt would fetch to install these packages with what they need, in whole MB, or
    None when apt cannot say (no package lists, no apt). apt-get --print-uris asks for no
    password and changes nothing: it lists each file it would fetch with its size."""
    import re
    import subprocess
    run = run or subprocess.run
    try:
        done = run(["apt-get", "--print-uris", "-qq", "install", *packages], capture_output=True, text=True,
                   timeout=10, env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"})
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    sizes = [int(found.group(1)) for found in re.finditer(r"^'[^']+' \S+ (\d+) ", done.stdout, re.MULTILINE)]
    return max(1, round(sum(sizes) / 1e6)) if sizes else (0 if not done.stdout.strip() else None)


def helper_command(action, key):
    """Install or remove in the window: pkexec asks for the password once, the helper takes only
    a store key and reads the package names from its own root-owned copy of this file."""
    if action not in ("install", "remove") or key not in BY_KEY:
        raise ValueError(key)
    return ["pkexec", HELPER, action, key]


def progress_line(line):
    """A line from the helper: ("progress", percent, text), ("done",) or ("failed", text)."""
    parts = line.rstrip("\n").split("\t", 1)
    if parts[0] == "klart":
        return ("done",)
    if parts[0] == "fel":
        return ("failed", parts[1] if len(parts) > 1 else "")
    try:
        return ("progress", max(0, min(100, int(float(parts[0])))), parts[1] if len(parts) > 1 else "")
    except ValueError:
        return None


# The helper's own words, which the store shows under the row. apt's lines pass through as they are.
HELPER_TEXTS = ("Hämtar paketlistor …", "Packar upp …", "Klart att starta", "Klart", "Okänt program",
                "Att ta bort programmet skulle ta bort mer än programmet självt.", "Hämtningen lämnade HTTPS",
                "Kunde inte hämta paketlistorna. Är datorn ansluten till internet?",
                "Kunde inte nå programmets eget arkiv. Inget installerades.")


def helper_text(text):
    """A line from klart-program in the desktop's language."""
    from lang import T
    import re
    got = re.fullmatch(r"Hämtar … (\d+) av (\d+) MB", text)
    if got:
        return T("Hämtar … {done} av {size} MB", done=got.group(1), size=got.group(2))
    return T(text) if text in HELPER_TEXTS else text


def install_command(offer):
    """What the terminal runs to install an offer. apt may never remove anything, and it still
    asks before it installs, so the person sees exactly what comes with the program. A program
    from its own project goes through the same checked helper as in the window."""
    if offer.download or offer.kit or offer.archive:
        return ["sudo", HELPER, "install", offer.key]
    return ["sudo", "apt-get", "--no-remove", "install", *offer.packages]


# Positional arguments only: no package name or text is ever part of the shell script itself.
SCRIPT = ('done="$1"; failed="$2"; shift 2; '
          'if sudo apt-get update && "$@"; then printf "\\n%s\\n" "$done"; '
          'else printf "\\n%s\\n" "$failed"; fi; read -r _')


def terminal_command(offer, lang="sv"):
    """The terminal running apt, then waiting for Enter so the result can be read."""
    done = both(lang, "Klart. Tryck Enter för att stänga.", "Done. Press Enter to close.")
    failed = both(lang, "Det gick inte. Tryck Enter för att stänga.", "That did not work. Press Enter to close.")
    import termopts
    script = SCRIPT.replace("sudo apt-get update && ", "") if offer.local else SCRIPT
    return [termopts.terminal(), "--title", offer.name, "bash", "-c", script, "klart-butik", done, failed,
            *install_command(offer)]


@dataclass(frozen=True)
class Entry:
    """One row: a program on the computer (installed) or an offer from the store."""
    name: str
    text: str
    category: str
    installed: bool
    key: str  # The .desktop id for installed programs, the offer key for the store.
    search: str
    offer: str = ""  # For a program the store installed: its offer key, so it can be removed again.
    tool: bool = False  # One of the raw system tools (SYSTEM_TOOLS): last in System, marked.
    kind: str = ""  # The program in a word or two, for Alla program.


HERE = Path(__file__).resolve().parent


def bundled(offer, here=None):
    """A program that comes with KLART (offer.local) is offered only where its files are: in the
    desktop package (/usr/share/klart/flow), or in the source tree. A trial package built without
    a C compiler has no Flow, so the store does not offer one that cannot start."""
    if not offer.local:
        return True
    here = here or HERE
    return any((place / offer.key / offer.command).is_file()
               for place in (here, here.parent / "packaging"))


def entries(apps, have, lang="sv"):
    """Rows for the program page. apps: (desktop id, name, description, categories, executable)
    for programs on the computer. have(command) tells whether a command exists. Offers that are
    already installed are not offered again."""
    rows, commands = [], set()
    by_command = {offer.command: offer.key for offer in STORE}
    for app_id, name, text, categories, executable in apps:
        if hidden(app_id, have):
            continue
        cat = category_of(categories, app_id)
        command = (executable or "").rsplit("/", 1)[-1]
        commands.add(command)
        if command in SWEDISH:  # The menu entry's own text is English: Swedish, or this language's own.
            text = both(lang, SWEDISH[command], text)
        own, words = name, text or ""
        name, text = named(app_id, name, text, lang)
        tool = system_tool(command)
        rows.append(Entry(name, text or "", "system" if tool else cat, True, app_id,
                          " ".join((name, text or "", own, words, *NAMES.get(app_id, ()), title(cat, "sv"),
                                    title(cat, "en"), title(cat, lang), executable or "", "systemverktyg system tool" if tool else "",
                                    *called(executable))
                                   ).casefold(),
                          by_command.get(command, ""), tool, kind(app_id, text or "", lang)))
    for offer in STORE:
        if offer.command in commands or have(offer.command) or not bundled(offer):
            continue
        rows.append(Entry(offer.title(lang), offer.text(lang), offer.category, False, offer.key,
                          " ".join((offer.name, offer.en_name, offer.sv, offer.en, title(offer.category, "sv"),
                                    title(offer.category, "en"), title(offer.category, lang), offer.text(lang),
                                    *offer.called, *offer.packages)).casefold()))
    rows.sort(key=lambda e: (KEYS.index(e.category), e.tool, not e.installed, e.name.casefold()))
    return rows


def called(executable):
    """The store's other words for a program that is installed."""
    command = (executable or "").rsplit("/", 1)[-1]
    return next((offer.called for offer in STORE if offer.command == command), ())


def matches(entry, query, category=None, store=False):
    """category None: every category. store True: only what can be installed."""
    if store and entry.installed:
        return False
    if category and entry.category != category:
        return False
    return all(word in entry.search for word in query.casefold().split())


def groups(rows):
    """Alla program: the programs on the computer, by category: [(category, [entry, ...]), ...]. What
    can be installed is under Hämta fler, so nothing stands between the programs that are here."""
    found = {}
    for row in rows:
        if row.installed:
            found.setdefault(row.category, []).append(row)
    return list(found.items())


def counts(rows, query=""):
    """For a search: installed programs per category, which categories have any row at all
    (installed or in the store), and how many offers there are."""
    installed = {key: 0 for key in KEYS}
    present, offers = set(), 0
    for row in rows:
        if matches(row, query):
            present.add(row.category)
            installed[row.category] += row.installed
            offers += not row.installed
    return installed, present, offers
