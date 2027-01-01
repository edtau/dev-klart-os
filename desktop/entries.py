"""What Super + Mellanslag lists besides files: KLART's own windows, every setting, the programs on
the computer and the pages in Anteckningar, and the other words each is known by. No GTK here.

The desktop's Sök (searchwindow.py) and the launcher's simpler one in reserve (klart, fuzzel) both
take their lists from here.
"""
import os

SEP = "  ·  "  # Name first, then what it is: the eye finds the name. Same as findex.SEP.
# KLART Terminal, or foot where it is missing (both take the same options).
TERM = "klart-terminal" if os.path.exists("/usr/bin/klart-terminal") else "foot"

# KLART's own entries, in the order an empty search shows them.
CORE = {
    "Utforskaren": ("klart", "files"),
    "Terminal": ("klart", "terminal"),
    "Anteckningar": ("klart", "notes"),
    "Snabbanteckning": ("klart", "scratch"),
    "AI" + SEP + "skriva, kod och bilder · ? frågar": ("klart", "ai"),
    "Boken" + SEP + "AI rättar ett helt manus": ("klart", "ai", "bok"),
    "Writer" + SEP + "dokument": ("klart", "writer"),
    "Calc" + SEP + "kalkylblad": ("klart", "calc"),
    "Impress" + SEP + "presentation": ("klart", "impress"),
    "Ristretto" + SEP + "bilder": ("ristretto",),
    "mpv" + SEP + "film och musik": ("mpv", "--player-operation-mode=pseudo-gui", "--idle=yes"),
    "Inställningar": ("klart", "settings"),
    "Program" + SEP + "alla, och fler att hämta": ("klart", "apps"),
    "Papperskorg": ("klart", "trash"),
    "Kortkommandon": ("klart", "shortcuts"),
    "Kom igång" + SEP + "hjälp": ("klart", "welcome"),
}

SETTINGS = {
    # Every section of Inställningar (settingspage.SECTIONS), with what is in it, so that it is found
    # by that too. KLART's own come before Debian's tools: Ljud is KLART's volume first.
    "Datorn" + SEP + "inställning: hela datorn i några meningar": ("klart", "settings", "Datorn"),
    "Skrivbord" + SEP + "inställning: utseende, läsläge och animationer": ("klart", "settings", "Skrivbord"),
    "Fönster" + SEP + "inställning: Alt + Tab och frostat glas": ("klart", "settings", "Fönster"),
    "Filer" + SEP + "inställning: dolda filer och vad Sök hittar": ("klart", "settings", "Filer"),
    "AI" + SEP + "inställning: modeller och grafik": ("klart", "settings", "AI"),
    "AI-modeller" + SEP + "hämta och ta bort": ("klart", "models"),
    "Bildskärm" + SEP + "inställning: upplösning, placering och skala": ("klart", "settings", "Bildskärm"),
    "Skärmsläckare" + SEP + "inställning: släck och lås när du är borta": ("klart", "settings", "Bildskärm", "När du är borta"),
    "Ljud" + SEP + "inställning: volym": ("klart", "settings", "Ljud"),
    "Nätverk" + SEP + "inställning: Wi-Fi, VPN och skrivare": ("klart", "settings", "Nätverk"),
    "Wi-Fi" + SEP + "inställning": ("klart", "settings", "Nätverk"),
    "System" + SEP + "inställning: version och uppdateringar": ("klart", "settings", "System"),
    "Språk" + SEP + "inställning: svenska eller engelska": ("klart", "settings", "System"),
    "Datorns hälsa" + SEP + "inställning: minne, disk, värme och fel": ("klart", "settings", "System", "Datorns hälsa"),
    "Prova datorn" + SEP + "datorn testar sig själv": ("klart", "prov"),
    # Debian's raw tools say so, as in Program and Inställningar (catalog.SYSTEM_TOOLS).
    "Nätverk" + SEP + "systemverktyg": ("nm-connection-editor",),
    "Ljud" + SEP + "systemverktyg": ("pavucontrol",),
    "Bluetooth" + SEP + "systemverktyg": ("blueman-manager",),
    "Skrivare" + SEP + "systemverktyg": ("system-config-printer",),
    "Hårdvara" + SEP + "systemverktyg": (TERM, "--hold", "klart-hardware"),
    "Processer och minne" + SEP + "systemverktyg": (TERM, "top"),
    "Mörkt läge" + SEP + "utseende": ("klart", "appearance", "dark"),
    "Ljust läge" + SEP + "utseende": ("klart", "appearance", "light"),
    "Ljust och mörkt efter klockan" + SEP + "utseende": ("klart", "appearance", "auto"),
    "Läsläge" + SEP + "varmare färger, på eller av": ("klart", "warm", "toggle"),
    "Bakgrund" + SEP + "följer dygnet och färgtemat": ("klart", "settings", "Skrivbord", "Bakgrund"),
    # The themes for a feeling (docs/FARGTEMAN.md): found by what you feel, not only by name.
    "Färgtema" + SEP + "efter hur du mår: stress, oro, trött, nedstämd, fokus, sömn": ("klart", "settings", "Skrivbord", "Färgtema"),
}
def has_touchpad(udev="/run/udev/data", env=os.environ):
    """A touchpad KLART can set: udev knows of one, and Wayfire draws the desktop. Labwc, in reserve,
    has the usual choices of its own."""
    if env.get("XDG_CURRENT_DESKTOP", "").lower() != "wayfire":
        return False
    try:
        for name in os.listdir(udev):
            if name.startswith("c13:"):  # Input devices.
                with open(os.path.join(udev, name), encoding="utf-8", errors="replace") as file:
                    if "E:ID_INPUT_TOUCHPAD=1" in file.read():
                        return True
    except OSError:
        pass
    return False


TOUCHPAD = {"Pekplatta" + SEP + "inställning: rullning och klick": ("klart", "settings", "Skrivbord", "Pekplatta")}
if has_touchpad():
    SETTINGS.update(TOUCHPAD)
# Ström itself, what it has, and Lås: found by name too. Each asks once more before the computer turns off.
SESSION = {
    "Ström" + SEP + "vänteläge, logga ut, starta om och stäng av": ("klart", "power"),
    "Lås" + SEP + "datorn": ("klart", "lock"),
    "Vänteläge" + SEP + "datorn": ("klart", "power", "Vänteläge"),
    "Logga ut" + SEP + "datorn": ("klart", "logout"),
    "Starta om" + SEP + "datorn": ("klart", "power", "Starta om"),
    "Stäng av" + SEP + "datorn": ("klart", "power", "Stäng av"),
}
INSTALL = {"Installera KLART OS" + SEP + "på den här datorn": ("klart", "install")}  # Only in the live system.

# VICE installs a launcher per Commodore model. Sök keeps the C64 and VIC-20.
# Utforskaren is in the list already.
HIDDEN = frozenset({"x128.desktop", "xcbm2.desktop", "xpet.desktop", "xplus4.desktop",
                    "klart-utforskaren.desktop", "se.klart.Terminal.desktop",  # Terminal is in CORE.
                    "org.codeberg.dnkl.footclient.desktop", "org.codeberg.dnkl.foot-server.desktop"}
                   | ({"org.codeberg.dnkl.foot.desktop"} if TERM != "foot" else set()))  # foot: a reserve.

# Other words for the same thing: what it is called in Windows or on a Mac, in everyday Swedish and in
# English. By the entry's name above, or by a program's menu entry. Found, but never shown.
ALSO = {
    "Utforskaren": "filer filhanterare mappar hem explorer finder files folders",
    "Terminal": "kommando kommandotolk konsol prompt bash shell skal cmd powershell",
    "Anteckningar": "onenote evernote notes sidor böcker",
    "Snabbanteckning": "scratch lapp kladd notis post-it",
    "AI": "chatgpt claude copilot assistent fråga ollama chatt skapa bild rita bilder måla musik create picture image music",
    "Boken": "bok roman manus korrektur korrekturläsa rätta stavfel redigera redigering kapitel proofread edit book novel manuscript spelling",
    "AI-modeller": "modell llm qwen gemma mistral dolphin ollama hugging face huggingface ocensurerad uncensored",
    "Writer": "word brev text skriva docx libreoffice",
    "Calc": "excel tabell räkna miniräknare kalkylator calculator spreadsheet xlsx libreoffice",
    "Impress": "powerpoint keynote bildspel slides pptx libreoffice",
    "Ristretto": "foton bildvisare visa bilder photos",
    "mpv": "video musik spelare vlc player",
    "Inställningar": "settings kontrollpanel alternativ preferences",
    "Program": "appar butik store installera hämta avinstallera applications apps software install uninstall",
    "Papperskorg": "trash sopor raderade borttagna återställ recycle bin deleted",
    "Kortkommandon": "tangenter tangentbord genvägar shortcuts keys keyboard",
    "Kom igång": "välkommen welcome start guide",
    "Lås": "lock screen skärmen",
    "Vänteläge": "viloläge sov sömn sleep suspend",
    "Logga ut": "log out sign out byt användare switch user",
    "Starta om": "restart reboot omstart",
    "Stäng av": "shut down power off turn off avsluta",
    "Skrivbord": "desktop appearance",
    "Fönster": "windows genomskinlig transparent",
    "Bildskärm": "skärm monitor hdmi zoom storlek display screen",
    "Pekplatta": "styrplatta touchpad trackpad mouse mus rulla scrolla klicka tryck",
    "Skärmsläckare": "lås lösenord vila sömn screensaver lock idle timeout",
    "Ljud": "högtalare hörlurar mikrofon audio sound",
    "Nätverk": "internet bredband kabel network",
    "Wi-Fi": "trådlöst wlan nätverk",
    "System": "uppdatera uppdatering uppgradera om datorn version update",
    "Språk": "language english",
    "Datorns hälsa": "långsam seg varm batteri health",
    "Prova datorn": "test testa testsvit testlista checklista kontroll självtest self test check",
    "Bluetooth": "blåtand hörlurar headset",
    "Skrivare": "skriv ut skriva ut utskrift printer print",
    "Hårdvara": "processor grafikkort datorinfo hardware",
    "Processer och minne": "aktivitetshanteraren task manager ram cpu",
    "Mörkt läge": "natt svart dark mode",
    "Ljust läge": "dag vitt light mode",
    "Läsläge": "nattljus blått ljus varm night light",
    "Bakgrund": "bakgrundsbild tapet skrivbordsbild wallpaper",
    "Färgtema": "teman färger utseende theme colours colors amiga c64",
    "firefox-esr.desktop": "internet webben surfa chrome edge safari browser",
    "com.visualstudio.CodeOSS.desktop": "vscode visual studio code programmera editor codium",
    "org.pitivi.Pitivi.desktop": "klippa redigera video imovie premiere",
    "mypaint.desktop": "rita målarprogram paint photoshop",
    "org.pencil2d.Pencil2D.desktop": "rita tecknat",
    "libreoffice-draw.desktop": "rita visio diagram",
    "klart-flow.desktop": "musik fokus koncentration",
}


# What people call an entry when they mean just that one: as good as its name. Few, and whole phrases only;
# every other word is in ALSO, where it weighs less. The desktop's menu says Byt bakgrund and Ström, so those
# words lead to the same places here.
CALLED = {
    "Utforskaren": ("filer", "filhanterare", "files", "file manager"),
    "Bildskärm": ("skärm", "skärminställningar", "skärmupplösning", "upplösning", "hdmi", "display", "större text",
                  "texten större", "göra texten större", "gör texten större", "textstorlek", "förstora", "screen", "bigger text",
                  "larger text", "make text bigger", "make text larger", "text size"),
    "Bakgrund": ("byt bakgrund", "change background", "background"),
    "Färgtema": ("färger", "colours", "colors"),
    "Ström": ("strömmeny", "power"),
    "Stäng av": ("turn off",),
}
# Never first because they were used lately: what ends the session or the computer.
ENDING = frozenset(command for command in SESSION.values() if command[1] in ("power", "logout"))


def is_live():
    """Only the live system can install itself."""
    return os.path.isdir("/run/live/medium")


def battery(sysfs=None):
    """[the row for the battery, as it is now], or [] on a computer without one."""
    import battery as pack
    from lang import T
    from search import Item
    found = pack.read(sysfs) if sysfs else pack.read()
    if found is None:
        return []
    return [Item(T("Batteri"), pack.line(found), ("klart", "settings", "System", "Datorns hälsa"), "setting",
                 "batteri battery laddning laddare ström tid kvar")]


NOTES = "Anteckningar/"  # Where KLART Anteckningar keeps its books, in home (notes.root).


def page(path, home):
    """(title, notebook) of a page in KLART Anteckningar, which opens there and not in an editor;
    None for any other file."""
    base = str(home).rstrip("/") + "/" + NOTES
    if not path.startswith(base) or not path.endswith((".md", ".txt")):
        return None
    parts = path[len(base):].split("/")
    return (parts[2].rsplit(".", 1)[0], parts[0]) if len(parts) == 3 else None


def programs():
    """(desktop id, name, description, keywords, executable) for each program with a menu entry."""
    from gi.repository import Gio
    out = []
    for app in Gio.AppInfo.get_all():
        if app.should_show():
            menu = isinstance(app, Gio.DesktopAppInfo)
            text = " ".join(((app.get_generic_name() or "") if menu else "", app.get_description() or ""))
            out.append((app.get_id() or "", app.get_display_name(), text,
                        " ".join(app.get_keywords() or ()) if menu else "", app.get_executable() or ""))
    return out


def gather(index, home, language):
    """Everything there is to find: (items, files). index: the name index, or None when files are not
    searched."""
    import search
    return items(programs(), language, is_live()), search.load_files(index, home) if index else None


def items(apps, language="sv", live=False):
    """The list for search.Search. apps: (desktop id, name, description, keywords, executable) for
    each program that has a menu entry and may be shown."""
    import catalog
    import lang
    from lang import T
    from search import Item
    english = lang.texts("en")
    out, taken = [], set()

    def own(table, kind):
        for label, command in table.items():
            title, _, note = label.partition(SEP)
            shown = SEP.join(filter(None, (T(title), T(note))))
            taken.add(shown)
            # Found in Swedish and in English, whatever language KLART speaks.
            words = " ".join((title, note, english.get(title, ""), english.get(note, ""), ALSO.get(title, "")))
            if title == "Program":  # Packa upp leads to where a program for it is.
                words += " " + " ".join(name for offer in catalog.STORE for name in offer.called)
            tool = kind == "setting" and catalog.system_tool(command)
            out.append(Item(T(title), T(note), command, "tool" if tool else kind, words, called=CALLED.get(title, ())))
    if live:
        own(INSTALL, "own")
    own(CORE, "own")
    programs = {}
    for app_id, name, text, keywords, executable in apps:
        if app_id in HIDDEN | catalog.HIDDEN | catalog.OWN.keys():  # KLART's own are in CORE.
            continue
        shown = catalog.search_title(app_id, name, language, SEP)
        if not shown.isprintable():
            continue
        title, _, note = shown.partition(SEP)
        entry = catalog.NAMES.get(app_id, ())
        words = " ".join((name, text, keywords.replace(";", " "), *entry, ALSO.get(app_id, ""),
                          (executable or "").rsplit("/", 1)[-1]))
        tool = catalog.system_tool(executable or "") or "systemverktyg" in entry
        programs.setdefault(shown, Item(title, note, ("program", app_id), "tool" if tool else "program", words,
                                        called=catalog.called(executable)))
    own(SETTINGS, "setting")
    settings = [item for item in out if item.kind in ("setting", "tool")]
    del out[len(out) - len(settings):]
    # KLART's own line is the program too: Ljud  ·  systemverktyg is pavucontrol.
    out += [item for shown, item in sorted(programs.items(), key=lambda pair: pair[0].casefold()) if shown not in taken]
    out += settings
    own(SESSION, "own")
    return out
