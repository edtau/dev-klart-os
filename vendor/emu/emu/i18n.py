"""Svenska som grund, engelska när skrivbordet vill det (LANGUAGE eller LANG börjar med en).

Den svenska texten är nyckeln, precis som i KLART OS. Saknas en översättning visas svenskan,
så ingen rad blir tom. Fält skrivs som i str.format: _("{n} spel hittades", n=3).
"""

from __future__ import annotations

import os

EN = {
    "Spelbibliotek": "Game library",
    "Sök i biblioteket …": "Search the library …",
    "Sök spel …": "Search games …",
    "Sök spel": "Search games",
    "Hämta spel": "Download games",
    "Inga spel": "No games",
    "Lägg spel i ~/Games/roms/<system>/ eller hämta från fliken Hämta.":
        "Put games in ~/Games/roms/<system>/ or download them under Download.",
    "Favorit": "Favourite",
    "Starta med …": "Start with …",
    "Starta": "Start",
    "Ingen installerad emulator": "No emulator installed",
    "Textäventyr körs i terminalen – använd 'emu play'.": "Text adventures run in the terminal – use 'emu play'.",
    "Sök fritt distribuerade spel på Aminet och GitHub …": "Search freely distributable games on Aminet and GitHub …",
    "Tryck Enter för att söka. Ett klick hämtar spelet och startar det.":
        "Press Enter to search. One click downloads the game and starts it.",
    "Söker …": "Searching …",
    "Fel: {err}": "Error: {err}",
    "{n} träffar.": "{n} results.",
    "Öppna sidan": "Open the page",
    "Hämta och spela": "Download and play",
    "Hämtar {title} …": "Downloading {title} …",
    "Nedladdning misslyckades: {err}": "The download failed: {err}",
    "Inga spelfiler hittades. Se {page}": "No game files were found. See {page}",
    "{title} startar.": "{title} is starting.",
    "{title} finns nu i biblioteket": "{title} is in the library now",
    "Hämtat, men arkivet innehöll ingen spelfil som kan startas direkt. Se {page}":
        "Downloaded, but the archive had no game file that starts directly. See {page}",
    "Bibliotek": "Library",
    "Hämta": "Download",
    "Hämta spel …": "Download games …",
    "Skanna om (F5)": "Rescan (F5)",
    "Meny": "Menu",
    "Skannar biblioteket …": "Scanning the library …",
    "Fel vid skanning: {err}": "Scanning failed: {err}",
    "{n} spel hittades": "{n} games found",
    "Alla spel": "All games",
    "★ Favoriter": "★ Favourites",
    "{n} diskar": "{n} disks",
    "ingen installerad emulator": "no emulator installed",
    "Emulatorer: {names}": "Emulators: {names}",
    "Spelat {n} gånger": "Played {n} times",
    "Ingen installerad emulator för {name}. Kör 'emu emulators' för förslag.":
        "No emulator installed for {name}. Run 'emu emulators' for suggestions.",
    "{emulator} kan inte köra {title}": "{emulator} cannot run {title}",
}


def english(env=None) -> bool:
    env = os.environ if env is None else env
    value = env.get("LANGUAGE") or env.get("LC_ALL") or env.get("LC_MESSAGES") or env.get("LANG") or ""
    return value.split(":", 1)[0].lower().startswith("en")


def _(text: str, **fields) -> str:
    out = EN.get(text, text) if english() else text
    return out.format(**fields) if fields else out
