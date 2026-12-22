# emu

En snabb och testbar spelstartare för emulatorer i Python. Den har två gränssnitt: ett i terminalen (Textual) och ett skrivbordsfönster (GTK4/libadwaita). Båda bygger på samma kärna.

- **47 system och 38 emulatorer**: Amiga (Amiberry, FS-UAE), C64/VIC-20/C128 (VICE), Atari ST, ZX Spectrum, MSX, DOS (DOSBox Staging/X), ScummVM, Z-machine (Frotz/Gargoyle), Nintendo från NES till Wii U, Sega, PlayStation 1–3, arkad (MAME), RetroArch med kärnor och mer.
- **Hittar emulatorer automatiskt** via PATH, Flatpak och RetroArch-kärnor.
- **Grupperar flerdiskspel** (`Spel (Disk 1 of 3).adf`, `Side A/B`, `.m3u`), WHDLoad-`.lha`, mappbaserade DOS- och ScummVM-spel.
- **Söker medan du skriver**, med favoriter och senast spelat överst.
- **Söker på nätet** efter fritt distribuerade spel. Källorna är Aminet för Amiga och homebrew-releaser på GitHub. Spelen laddas ner direkt till rätt mapp, och källa och licens sparas bredvid filen.

## Installation

```sh
git clone https://github.com/edtau/emu && cd emu
pip install -e '.[tui]'            # terminalgränssnitt
sudo dnf install python3-gobject gtk4 libadwaita   # för GTK-fönstret (Fedora)
cp config.example.toml ~/.config/emu/config.toml
```

## Biblioteket

```
~/Games/roms/
  amiga/Lemmings.adf
  amiga/Monkey Island (Disk 1 of 4).adf  … (Disk 4 of 4).adf   → ett spel
  amiga/whdload/Turrican2.lha                                   → Amiberry autoload
  nes/Micro Mages.nes
  dos/Doom/DOOM.EXE          (eller dosbox.conf)                → en mapp = ett spel
  scummvm/Beneath a Steel Sky/
  if/zork1.z5
  samling/SWOS/emu.toml      → egen beskrivning (titel, diskar, emulator, modell, args)
```

`emu.toml` för specialfall:

```toml
title = "Sensible World of Soccer"
system = "amiga"
rom = ["swos1.adf", "swos2.adf"]
emulator = "fs-uae"
model = "A1200"
args = ["--fullscreen=1"]
```

**Amiga:** taggen `(AGA)` i filnamnet ger A1200, och annars används A500. Utan Kickstart under `[kickstarts]` i konfigurationen används den fria AROS-ROM:en.

## Användning

| Kommando | Vad |
|---|---|
| `emu` | Terminalgränssnitt (skriv för att söka, Enter för att starta, F2 för emulator, F3 för favorit, F4 för att hämta, F5 för att skanna om) |
| `emu gtk` | Skrivbordsfönster |
| `emu list lemm -s amiga` | Sök i biblioteket |
| `emu play turrican [-e fs-uae] [-n]` | Starta bästa träffen (`-n` visar bara kommandot) |
| `emu emulators` | Installerade emulatorer och förslag för det som saknas |
| `emu online shooter -s amiga [--get 3]` | Sök på Aminet och GitHub, och ladda ner |
| `emu scan` / `emu systems` | Skanna om och visa system |

## Arkitektur

```
emu/core/      ren logik: modeller, system, emulatorregister (data), detektering,
               skanner, sök, start, konfiguration, lagring – allt injicerbart
emu/online/    HTTP-protokoll, GitHub- och Aminet-leverantörer, nedladdare
emu/app.py     EmuService – enda ytan som gränssnitten använder
emu/ui/        presenter.py (testad) + tunna tui.py och gtk.py
```

Emulatorer beskrivs som data i `emu/core/emulators.py`. En ny emulator är en post i listan eller en tabell i `config.toml`. Grupper som `("-1", "{disk1}")` tas bort automatiskt när värdet saknas.

GTK-fönstret har CSS-klassen `emu`, och delarna heter `count` (siffran i sidopanelen), `games` (spellistan), `favorite`, `more` och `play`, rubriken `page-title` och menyknappen `main-menu`. Hämta spel och Skanna om ligger i menyn uppe till höger. Ett skrivbord kan då ge emu sitt eget utseende i `~/.config/gtk-4.0/gtk.css` utan att ändra koden, som KLART OS gör.

## Tester

```sh
pytest
```

Kärnan, nätlagret (med fixturer), tjänsten, kommandoraden och presentern är testade. Själva Textual- och GTK-lagren saknar automatiska tester.

## Om ROM-filer

emu laddar bara ner från källor där upphovspersonerna själva delar spelen fritt. Kommersiella spel och BIOS/Kickstart får du använda från egna original eller köpta samlingar som Amiga Forever och GOG.
