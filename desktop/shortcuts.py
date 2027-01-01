"""Kortkommandon: every key KLART answers to, in the words its windows use. No GTK.

The page Kortkommandon in Utforskaren (and Super + F1) shows these. The desktop's keys come from
wayfire.COMMANDS, the same list Labwc's rc.xml follows, so a key that is added there without a
line here fails tests/test_shortcuts.py.
"""
from lang import T

# How keys are written on the page: Super + T, Ctrl + Shift + C.
KEY_NAMES = {"<super>": "Super", "<alt>": "Alt", "<shift>": "Shift", "<ctrl>": "Ctrl", "KEY_SPACE": "Mellanslag",
             "KEY_TAB": "Tab", "KEY_ESC": "Esc", "KEY_F1": "F1"}

# The desktop's commands by their name in wayfire.COMMANDS, and what they do.
DESKTOP = {
    "search": "Sök program, filer och inställningar. Börja med ? för att fråga AI",
    "terminal": "Terminal",
    "files": "Utforskaren",
    "ai": "AI",
    "notes": "Anteckningar",
    "scratch": "Snabbanteckning",
    "settings": "Inställningar",
    "shortcuts": "Kortkommandon",
    "menu": "Skrivbordets meny: Sök, Program, Inställningar och mer",
    "lock": "Lås datorn",
    "switch": "Byt fönster. Håll Alt nere för att välja",
    "switch_back": "Byt fönster baklänges",
}

SECTIONS = [
    ("Skrivbordet", None),  # From wayfire.COMMANDS, in their order.
    ("Fönster", [
        ("Super + 1 … 9", "Fönster 1 till 9, i den ordning de öppnades"),
        ("Super + ↑", "Maximera"),
        ("Super + ↓", "Återställ"),
        ("Super + ← / →", "Vänster eller höger halva. Kliver fönstren åt sidan: grannen till mitten"),
        ("Super + Shift + ← / →", "Grannen bredvid, för att jämföra, när fönstren kliver åt sidan"),
        ("Super + F", "Helskärm"),
        ("Super + M", "Minimera"),
        ("Alt + F4", "Stäng fönstret"),
        ("Alt + Tab, Delete", "Stäng det markerade fönstret. Med Shift alla"),
        ("Super + dra", "Flytta fönstret"),
    ]),
    ("Sökningen", [
        ("Enter", "Öppna det markerade"),
        ("Ctrl + Enter", "Visa filen i sin mapp"),
        ("↑ ↓", "Välj en annan rad"),
        ("? fråga", "Fråga AI direkt från sökrutan"),
        ("fortsätt", "Öppna det du arbetade med senast"),
        ("gör en bok av …", "Skriv vad du vill ha gjort. Du ser det innan det händer"),
        ("ångra", "Ta tillbaka det du senast bad om"),
        ("Esc", "Stäng"),
    ]),
    ("Utforskaren", [
        ("Mellanslag", "Snabbvisning: bild, PDF, text eller film. ← → bläddrar"),
        ("Skriv", "Sök i mappen direkt: rap visar Rapport.odt"),
        ("Ctrl + Alt + T", "Terminal i mappen"),
        ("Ctrl + L", "Skriv en sökväg"),
        ("Ctrl + F", "Sök i mappen"),
        ("Alt + ← / → / ↑", "Bakåt, framåt och mappen ovanför"),
        ("Ctrl + C / X / V", "Kopiera, klipp ut, klistra in"),
        ("Dra", "Flytta till en mapp eller flik. Håll Ctrl först för att kopiera"),
        ("Ctrl + Z", "Ångra senaste flytt eller kopia"),
        ("Ctrl + A", "Markera allt"),
        ("F2", "Byt namn"),
        ("Shift + F10", "Menyn för det markerade, eller för mappen"),
        ("Delete", "Lägg i papperskorgen"),
        ("Ctrl + Shift + N", "Ny mapp"),
        ("Ctrl + H", "Visa dolda filer"),
        ("Ctrl + T / W", "Ny flik, stäng fliken"),
        ("Ctrl + Tab", "Nästa flik. Med Shift den föregående"),
        ("Ctrl + N", "Nytt fönster"),
        ("Ctrl + ,", "Inställningar"),
        ("F5", "Läs om mappen"),
    ]),
    ("Papperskorgen", [
        ("Enter", "Återställ det markerade"),
        ("Delete", "Radera för alltid"),
    ]),
    ("Terminal", [
        ("Ctrl + Shift + C / V", "Kopiera och klistra in"),
        ("Ctrl + Shift + T", "Ny flik i samma mapp"),
        ("Ctrl + Shift + W", "Stäng fliken"),
        ("Ctrl + Page Up / Down", "Byt flik"),
        ("Ctrl + Shift + N", "Nytt fönster"),
        ("Ctrl + + / − / 0", "Större, mindre, normal text"),
        ("Ctrl + Shift + F", "Sök i det terminalen har visat"),
        ("Ctrl + klick", "Öppna en länk, eller en sökväg i Utforskaren"),
        ("Menytangenten", "Samma meny som vid högerklick: kopiera, klistra in och förklara med AI"),
    ]),
    ("Inställningar", [
        ("Ctrl + ,", "Öppna Inställningar"),
        ("Ctrl + F", "Sök bland alla inställningar"),
    ]),
    ("AI", [
        ("Ctrl + 1 / 2 / 3 / 4 / 5 / 6", "Skriva, Kod, Bild, Datorn, Samtal, Musik"),
        ("Ctrl + M", "Byt modell"),
        ("Enter", "Skicka"),
        ("Shift + Enter", "Ny rad"),
        ("Ctrl + O", "Bifoga ett dokument eller en bild"),
        ("Ctrl + N", "Ny konversation"),
        ("Ctrl + Shift + C", "Kopiera svaret"),
        ("Ctrl + S", "Spara svaret som fil"),
        ("Esc", "Avbryt svaret"),
    ]),
    ("Boken", [
        ("Enter", "Ta med förslaget"),
        ("Delete", "Hoppa över förslaget"),
        ("F2", "Skriv en egen rättelse i stället"),
        ("Shift + Enter", "Ta med alla likadana"),
        ("Vänsterpil", "Förra förslaget"),
        ("Esc", "Från förslagen, som väntar"),
    ]),
    ("Anteckningar", [
        ("Ctrl + N", "Ny sida"),
        ("Ctrl + Shift + N", "Nytt avsnitt"),
        ("Ctrl + F", "Sök i alla anteckningar"),
        ("Ctrl + B / I", "Fet och kursiv"),
        ("Ctrl + 1 / 2 / 3", "Rubrik"),
        ("Ctrl + L", "Bockruta"),
        ("Ctrl + D", "Rita för hand. Esc när du är klar"),
        ("=", "Räkna ut: Tillsammans =, eller 940 / 4 ="),
        ("Tab / Shift + Tab", "Dra in och ut"),
        ("Ctrl + Z", "Ångra. Med Shift gör om"),
        ("F11", "Stilla: bara meningen du skriver lyser. Esc tillbaka"),
        ("Alt + ↑", "Det sidan har varit: bläddra och ta tillbaka det du strukit"),
        ("Esc", "Från texten till sidlistan, och tillbaka"),
        ("Shift + F10", "Menyn för det markerade: sidan, avsnittet eller anteckningsboken"),
    ]),
    ("KLART Flow", [
        ("Mellanslag", "Spela eller pausa"),
    ]),
]


WORDS = {"Mellanslag", "Skriv", "Dra", "Högerklick", "Ctrl + klick", "Menytangenten", "? fråga", "fortsätt", "gör en bok av …", "ångra", "Vänsterpil"}  # Keys written as words, in the interface language.


def key_text(binding):
    """Wayfire's '<super> KEY_T' as 'Super + T'."""
    parts = []
    for word in binding.split():
        name = KEY_NAMES.get(word)
        if name is None:
            name = word[4:].capitalize() if word.startswith("KEY_") else word
            name = name.upper() if len(name) == 1 else name
        parts.append(T(name) if name == "Mellanslag" else name)
    return " + ".join(parts)


def sections():
    """[(title, [(keys, what), …]), …] in the interface language."""
    import wayfire
    desktop = [(key_text(key), T(DESKTOP[name])) for name, key, _command in wayfire.COMMANDS if name in DESKTOP]
    desktop.append((T("Ljud- och ljustangenterna"), T("Volym, ljud av, mikrofon av och ljusstyrka")))
    desktop.append((T("Högerklick"), T("Samma meny, på skrivbordet")))
    desktop.append((T("Skriv"), T("Börja en sida, när inget fönster är öppet")))
    out = []
    for title, rows in SECTIONS:
        rows = desktop if rows is None else [(T(keys) if keys in WORDS else keys, T(what)) for keys, what in rows]
        out.append((T(title), rows))
    return out
