# KLART OS

Ett lugnt Linuxskrivbord för koncentrerat arbete. Tangentbordet först, ingen panel, inget som blinkar, och en AI som körs på din egen dator.

**Debian 13 (trixie) · amd64 · Wayland · Wayfire (Labwc som reserv) · svenska och engelska**

**[Hämta ISO](https://github.com/edtau/dev-klart-os/releases)** · [Installera](docs/INSTALLERA.md) · [Vad som är nytt](docs/HISTORIK.md) · [Kända begränsningar](docs/BEGRANSNINGAR.md) · [Checklista](CHECKLIST.md) · [Whitepaper](docs/WHITEPAPER.md)

![Sök öppen på skrivbordet, över en sjö i gryningen](docs/bilder/sok.jpg)

> **Status: 0.5 · Alfa 21.** En utvecklingsversion för den som vill prova. Den är installerad och i bruk på en riktig dator, men ljud, viloläge och bärbara datorer är inte färdigprovade. Installationen raderar hela disken du väljer, så prova först på en dator eller en disk utan något du behöver.

*KLART OS is a calm, keyboard-first Linux desktop on Debian 13, with its own search, notes and local AI. Everything is available in English: choose* English *on the first sheet, or under Inställningar → System → Språk.*

## Visionen

KLART växer genom att ta bort det som står mellan dig och arbetet. Nio steg i den riktningen finns nu:

- **Skriv vad du vill ha gjort** i Sök, som `gör en bok av kapitel 1 till 3, med kartan först`. Du ser det innan det händer, och `ångra` tar tillbaka det.
- **Börja skriva på det tomma skrivbordet.** Det blir ett brev, en lista eller en sida av hur det börjar.
- **Datorn i hela meningar** i stället för inställningar. **Siffror som räknar sig själva** i texten. **Det du strukit ligger kvar** under sidan.
- **Två datorer hemma delar Anteckningar** direkt med varandra, utan konto.

Allt om versionerna, hur de används och vad som fattas: [Visionen](docs/VISION.md).

<table>
<tr>
<td width="50%"><img src="docs/bilder/vision-be.jpg" alt="En begäran i Sök, med vad den kommer att ge i ord och bild"><br>Be</td>
<td width="50%"><img src="docs/bilder/vision-stilla.jpg" alt="Text rakt på ett landskap, där bara sista meningen är tydlig"><br>Stilla</td>
</tr>
</table>

## Vad KLART kan

### Hitta

- **Sök** (Super + Mellanslag) hittar program, filer, anteckningar, inställningar och öppna fönster. Den tål skrivfel och förstår vanliga ord: `word` ger Writer, `byt bakgrund` leder till bakgrunden.
- `fortsätt` öppnar projektet du arbetade med senast, och `?` ställer en fråga till AI:n.
- Bara filnamn indexeras, aldrig innehåll, och allt stannar på datorn. [Så fungerar Sök](docs/GRANSSNITT.md#2-anpassa-arbetsytan).

### Filer

- **Utforskaren** med flikar i rubrikraden, snabbvisning med Mellanslag, sökning när du börjar skriva och USB-minnen med Mata ut.
- **Dra och släpp** till mappar, flikar, sidopanelen, terminalen och andra program. Ctrl + Z tar tillbaka.
- **Packa upp** zip och tar genom att öppna dem, och 7z och rar när Xarchiver är hämtad från butiken.
- **Papperskorg** som frågar innan något raderas för alltid. [Utforskaren och tangenterna](docs/GRANSSNITT.md).

### Skriva

- **Anteckningar** i böcker, avsnitt och sidor, sparade som vanliga Markdown-filer. Allt sparas medan du skriver. [Anteckningar](docs/ANTECKNINGAR.md).
- **Boken** låter den lokala AI:n läsa ett helt manus över natten och föreslår rättelser, en i taget. Originalet ändras aldrig. [En hel bok](docs/AI.md#en-hel-bok).
- **LibreOffice** Writer, Calc och Impress med svensk stavning och KLART:s utseende.

### Lokal AI

- **Super + A** för att skriva, programmera, diskutera, fråga om bilder eller få hjälp med KLART och Debian. Frågor och svar lämnar aldrig datorn.
- **Bilder och musik av egna ord**, och **hela låtar som MIDI** att ändra i LMMS eller ett annat musikprogram.
- **En butik för modeller** som säger vad som ryms i din dator, med ett eget val för varje uppgift. [Lokal AI](docs/AI.md).

### Program och utveckling

- Ett program för varje uppgift från början: Firefox, LibreOffice, VSCodium, MyPaint, Pencil2D, Pitivi och mpv.
- **En butik** med tjugo till, bland dem GIMP, Krita, Blender, Inkscape, Audacity, LMMS, OBS Studio och Thunderbird.
- **För utvecklare**: KLART Terminal, VSCodium, [Flutter och Dart](docs/FLUTTER.md), Godot, [Unity och Unity Spark](docs/UNITY.md), Git och Chromium.

### Spela och lyssna

- **Retrospel** från Amiga, Commodore 64, NES, SNES, Game Boy, Mega Drive, Atari 2600, PlayStation och DOS, i ett eget bibliotek. Spel och ROM-filer har du själv, och fria spel kan hämtas.
- **KLART Flow** spelar lugn musik för fokus eller vila, utan internet.

### Utseendet

- **Frostat glas**, få linjer, få knappar och ingen klocka. Designen står i [KLART LUFT](docs/DESIGN.md).
- **Ljust på dagen och mörkt på kvällen**, med ett mörkt läge som vilar ögonen och ett läsläge som värmer skärmen.
- **Femton färgteman**, sju av dem efter hur du mår, och **femton bakgrunder** som följer dygnet. [Färgteman](docs/FARGTEMAN.md).
- Samma färger i Firefox, LibreOffice, VSCodium och de andra programmen.

### Tryggt

- **Kryptera disken** vid installationen. Datorn låses innan den somnar och när den stått orörd.
- **Signerade uppdateringar** som installeras av sig själva och backar om något går fel. [Uppdatera](docs/UPPDATERING.md).
- **Datorns hälsa** säger vad som kan bli bättre, och **Prova datorn** testar sig själv och skriver en rapport med bilder.

<table>
<tr>
<td width="50%"><img src="docs/bilder/utforskaren.jpg" alt="Utforskaren med systemmappar"><br>Utforskaren</td>
<td width="50%"><img src="docs/bilder/program.jpg" alt="Alla program i kolumner efter kategori"><br>Program</td>
</tr>
<tr>
<td width="50%"><img src="docs/bilder/anteckningar.jpg" alt="En sida i Anteckningar"><br>Anteckningar</td>
<td width="50%"><img src="docs/bilder/morkt.jpg" alt="Utforskaren i mörkt läge"><br>Mörkt läge</td>
</tr>
<tr>
<td width="50%"><img src="docs/bilder/boken.jpg" alt="Ett förslag i Boken, med ordet överstruket och rättat"><br>Boken</td>
<td width="50%"><img src="docs/bakgrunder.jpg" alt="De femton bakgrundspaketen från gryning till natt"><br>Bakgrunderna</td>
</tr>
</table>

Skärmbilderna är tagna automatiskt ur koden, med påhittade filer.

## Hämta och prova

1. Hämta `klart-os-trixie-amd64.iso` och `SHA256SUMS` från det senaste bygget under **[Releases](https://github.com/edtau/dev-klart-os/releases)**, `iso-NN`.
2. Kontrollera filen med `sha256sum -c SHA256SUMS`. För Windows, och för signaturen, se [Installera](docs/INSTALLERA.md#2-kontrollera).
3. Skriv den till ett USB-minne och starta datorn från det. Inget på datorn ändras, och inget sparas heller.
4. Vill du behålla KLART: sök efter **Installera KLART OS**. Det tar omkring tio minuter och **raderar hela disken du väljer**.

**Datorn** behöver en 64-bitars processor från Intel eller AMD och 16 GB disk. Secure Boot måste vara av för installationen. Den lokala AI:n väljer modell efter minnet, och med 12 GB eller mer blir svaren bättre. Ett grafikkort med öppen drivrutin behövs för det frostade glaset. Annars startar KLART utan glas.

**Utan egen dator**: [öppna KLART OS i webbläsaren med Codespaces](https://codespaces.new/edtau/dev-klart-os?quickstart=1) och följ [steg för steg](docs/MOLNTEST.md).

## Tangenterna

Super är tangenten med Windows-symbolen. **Super + F1** visar alla.

| Tangenter | Gör |
|---|---|
| Super + Mellanslag | Sök. Börja med `?` för att fråga AI |
| Super + E / N / T | Utforskaren / Anteckningar / Terminal |
| Super + A | Lokal AI |
| Super + S | Snabbanteckning. Esc sparar och stänger |
| Super + I | Inställningar |
| Super + Esc | Skrivbordets meny, med Ström |
| Alt + Tab | Byt fönster, med bilder när Alt hålls nere. Delete stänger det markerade, Shift + Delete alla |
| Super + 1–9 | Gå till fönster 1–9, i den ordning de öppnades |
| Super + ← / → | Vänster eller höger halva |
| Super + ↑ / ↓ | Maximera eller återställ |
| Super + F / M | Helskärm / minimera |
| Alt + F4 | Stäng fönstret |
| Super + L | Lås datorn |

## Så provas KLART

Varje ändring på `main` kör enhetstester, skrivbordet i en riktig Wayland-session och bilder av fönstren i ljust och mörkt. En ny ISO byggs när en utgåva startas för hand. Den startas och installeras sedan i virtuella maskiner, med BIOS och UEFI, med och utan krypterad disk, och uppdateringens väg tillbaka prövas. Till sist hämtar de två föregående utgåvorna den nya från den riktiga kanalen.

[ISO-byggen](https://github.com/edtau/dev-klart-os/actions/workflows/live.yml) · [Installationer](https://github.com/edtau/dev-klart-os/actions/workflows/smoke.yml) · [Återställning](https://github.com/edtau/dev-klart-os/actions/workflows/recovery-vm.yml) · [Uppdateringen](https://github.com/edtau/dev-klart-os/actions/workflows/apply.yml) · [Skrivbordet](https://github.com/edtau/dev-klart-os/actions/workflows/gui.yml) · [Paketen i ISO:n](https://github.com/edtau/dev-klart-os/actions/workflows/inventory.yml) · [Provprotokoll](docs/TESTPROTOKOLL.md) · [Testlista för din dator](live/config/includes.chroot/etc/skel/Dokument/KLART-testlista.md)

Det som bara en riktig dator kan visa står i [begränsningarna](docs/BEGRANSNINGAR.md) tills det är provat.

## Bygg själv

Du behöver en Linuxdator för amd64 med Git, Make, Python 3.11, Node.js 20 och Docker. På Debian 13:

```sh
sudo apt update
sudo apt install git make python3 nodejs docker.io qemu-system-x86 qemu-utils ovmf
git clone https://github.com/edtau/dev-klart-os.git
cd dev-klart-os
make test
make iso
```

`make iso` kör ett privilegierat steg i Docker, så bygg bara kod du litar på. Resultatet hamnar i `dist/`, som måste vara tom innan. Programmen kommer från Debian main och firmware från non-free-firmware. Två byggen blir inte identiska byte för byte.

| Kommando | Gör |
|---|---|
| `make boot` | Startar ISO:n i QEMU, utan hårddisk och nätverk |
| `make install-test` | Installerar på en ny virtuell disk på 32 GiB |
| `make disk-test` | Startar från den disken, utan ISO |

Testdisken är `build/test.qcow2`. Kör aldrig två prov mot den samtidigt.

## Hitta i förvaret

| Plats | Innehåll |
|---|---|
| [desktop/](desktop) | Skrivbordet: [sessionen](desktop/ui.py), [Sök](desktop/search.py), [Utforskaren](desktop/explorer.py), [Anteckningar](desktop/notesapp.py), [AI](desktop/aiwindow.py), [utseendet](desktop/klart.css) |
| [live/](live) | ISO:n: [paketen](live/config/package-lists/klart.list.chroot), startprofilen och [kommandot `klart`](live/config/includes.chroot/usr/local/bin/klart) |
| [packaging/](packaging) | Det som följer med `klart-desktop`: uppdatering, installation, butik, mätning |
| [scripts/](scripts) | [Bygget](scripts/build) och [kontrollerna av ISO:n](scripts/check-iso) |
| [tests/](tests) | Enhetstester, och prov som körs i molnet |
| [docs/](docs) | Handledningar, [designen](docs/DESIGN.md) och [hur ett språk läggs till](docs/SPRAK.md) |

Reglerna för ändringar står i [CONTRIBUTING.md](CONTRIBUTING.md). Någon licens för KLART:s egen kod är inte vald än. Licenserna för programmen i ISO:n följer med varje utgåva i `licenses.md`.
