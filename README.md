# KLART OS

Ett lokalt Linuxskrivbord för koncentrerat arbete. **Debian 13 (trixie) · amd64 · Wayland · Wayfire (Labwc som reserv)**.

[Whitepaper](docs/WHITEPAPER.md) · [PDF, 12 sidor](docs/KLART_OS_Whitepaper.pdf) · [Checklista](CHECKLIST.md) · [Provprotokoll](docs/TESTPROTOKOLL.md) · [Testlista för hårdvara](live/config/includes.chroot/etc/skel/Dokument/KLART-testlista.md) · [Byggloggar](https://github.com/edtau/dev-klart-os/actions/workflows/live.yml)

## KLART OS 0.5 · Alfa 20

**[Hämta ISO från GitHub Releases](https://github.com/edtau/dev-klart-os/releases)** · [Installationstester](https://github.com/edtau/dev-klart-os/actions/workflows/smoke.yml) · [Paketinventering](https://github.com/edtau/dev-klart-os/actions/workflows/inventory.yml) · [Återställning](https://github.com/edtau/dev-klart-os/actions/workflows/recovery-vm.yml)

Logga in på GitHub och öppna körningen för den senaste ändringen på `main`. När den är grön finns förhandsversionen under **Releases**. Hämta ISO-filen och `SHA256SUMS` (är ISO:n större än 2 GiB kommer den i två delar). Sammanfattningen visar nedladdningslänk, Git-revision och ISO-filens SHA-256. Om bygget pågår, vänta på samma revision. [Bygge 16](docs/prov/16/README.md) är en separat, verifierad referens för 0.5.

### Bakgrunder som följer dygnet

![De femton bakgrundspaketen, var och en från gryning till natt](docs/bakgrunder.jpg)

Under **Inställningar → Skrivbord → Bakgrund** finns femton platser i fyra ljus: gryning, dag, kväll och natt. Bilden byts vid samma klockslag som ljust och mörkt. Varje färgtema har en egen plats, och med **Följer färgtemat** byts bilden när du byter tema. [Alla paket](docs/GRANSSNITT.md#bakgrunder-som-följer-dygnet).

### KLART Flow

Öppna **Program → Hämta fler → KLART Flow**. Efter installationen hittar du Flow under **Film och musik** och i sökningen. Installationen fungerar utan internet. Ljudmotorn och fönstret följer med skrivbordspaketet och aktiveras först när du väljer Installera.

Välj Fokus, Driv, Balans, Skapa eller Vila och tryck på **Spela**. Prova att skriva *Fokus med mörk bas i två timmar* och välj **Använd**. Lokala nyckelord fungerar utan AI. Med **Använd lokal AI** tolkar Ollama texten på datorn. Flow spelar i stereo, sparar favoriter och kan skapa en WAV-fil från början av vald mix. Ta bort i Program tar bort genvägarna och lämnar dina favoriter och ljudfiler kvar.

**Nytt i Alfa 20: en lugnare yta överallt, teman efter hur du mår, och Flutter för mobilappar.**

- **KLART LUFT 2.0**: en samlad rubrik på 44 px i stället för namnlist och verktygsrad, i Utforskaren, Inställningar, Program, Papperskorgen, Anteckningar, AI och Terminal. Sök och adressfält väntar bakom sina symboler tills de behövs, och att skriva söker direkt. Gemensamma mått i `desktop/design.py`.
- **Färre linjer och knappar**: sidopaneler som är exakt lika breda med samma rader, fem textstorlekar i hela KLART, subtilare frostat glas, och AI utan kort som upprepar lägena.
- **Färgteman efter hur du mår**: Lugn, Dämpat, Ljusning, Pigg, Fokus, Ögonvila och Kvällsvila, byggda på forskning om färg och känslor ([Färgteman](docs/FARGTEMAN.md)), bredvid KLART, de moderna Grafit, Pastell, Skymning och Skog, Nordljus, C64 och Amiga. En lista med paletten i ljust och mörkt, och ett förslag efter hur du mår, i Inställningar.
- **Flutter och Dart** i Program: bygg och släpp appar för Android och Linux, med signerade släpp för Google Play och iOS-bygge på en Mac hos GitHub ([Flutter](docs/FLUTTER.md)).
- **Genomskinlig terminal** som val, och **Papperskorgen** där Radera för alltid står isär från Återställ och frågar med ord.
- **Ljud- och ljustangenterna** på bärbara datorer: volym, ljud av, mikrofon av och ljusstyrka.
- **Dra och släpp** i Utforskaren: filer och mappar till en mapp, en flik, sökvägen, sidopanelen, Papperskorgen, terminalen och andra program. En lapp vid pekaren säger vad som händer, och Ctrl + Z tar tillbaka.
- **Unity och Unity Spark** i Program: Unity Hub från Unitys eget signerade arkiv, och Spark i ett eget fönster med WebGPU ([Unity](docs/UNITY.md)).
- **Testlista** för provet på riktig hårdvara i `~/Dokument/KLART-testlista.md`, att bocka av och skriva i. **Prova datorn** i Sök gör det mesta själv: öppnar fönster, mäter, tar bilder och skriver en rapport.

**Nytt i Alfa 19: grafikkort och NPU, svenska namn, snabbvisning och en lugnare första start.**

- **Grafik och NPU** under Inställningar → AI: varje grafikkort med Vulkan och om AI använder det, NPU:er visade ärligt (Ollama kan inte använda dem än), och **Mät**, som ställer samma fråga på processorn och grafikkortet och väljer det snabbaste. `klart-ai matt` gör detsamma i terminalen.
- **KLART:s namn på varje program**, på svenska och engelska: "Firefox · webbläsare" i sökningen, Firefox med en svensk mening i Program, Ljud i stället för Volymkontroll.
- **Utforskaren**: Mellanslag visar en bild, PDF:ens första sida, början av en text eller en film utan ljud, och ← → bläddrar. Börjar du skriva söks mappen direkt. Ctrl + Alt + T öppnar terminalen i mappen.
- **Terminalen**: Ctrl + Shift + F söker i det den har visat, en flik i bakgrunden får en liten prick när ett långt kommando blir klart, Förklara med AI på det markerade, och Ctrl + klick på en sökväg öppnar den i Utforskaren.
- **Inställningar**: ett sökfält som söker i alla avsnitt, och en diskret punkt med Återställ för värden som är ändrade från standard.
- **Första start**: ett blad med sex tangenter och Öppna Sök, en gång. **English** på bladet byter hela KLART till engelska (`klart welcome` visar det igen). GIMP och OBS öppnar utan välkomstfönster.

**Nytt i Alfa 18: Kortkommandon och en AI som gör något med svaret.**

- **Kortkommandon** längst ned i varje sidopanel, i sökningen och med Super + F1: en flik med alla tangenter KLART svarar på, grupperade som fönstren (Skrivbordet, Fönster, Sökningen, Utforskaren, Terminal, AI, Anteckningar). Ett avsnitt i taget, och en sökning i alla. Listan provas mot Wayfire och Labwc, så ingen tangent saknas.
- **Bilder och musik av egna ord**: beskriv en bild under **Bild** eller musik under **Musik** i AI-fönstret, så görs den på datorn. Tiden sägs först, och allt hamnar i Bilder eller Musik.
- **Låtar som MIDI**: välj **Som MIDI** under Musik så skrivs en hel låt i noter, ett spår för varje instrument, eller bifoga en egen MIDI-låt så görs trummor till den. Spela den i KLART, eller ändra den i LMMS, FL Studio eller GarageBand.
- **Fråga AI från sökningen**: börja med `?` i Super + Mellanslag, så besvarar den lokala AI:n frågan i en egen tråd.
- **Under svaret**: Kopiera, Spara som fil, Ny anteckning (i Anteckningar under AI → Svar) och Öppna i VSCodium när svaret har kod. Ctrl + Shift + C kopierar och Ctrl + S sparar.
- **AI i Utforskaren**: högerklicka på ett dokument och välj **AI**, sedan Sammanfatta eller Fråga om filen. Sammanfattningen kan sparas bredvid dokumentet.
- **AI-fönstret visar var modellen körs** (processor eller grafik) och hur många token/s den svarar med.

**Nytt i Alfa 17: KLART Terminal, Datorns hälsa och ett utseende i alla program.**

- **KLART Terminal** (Super + T) är KLART:s egen terminal: samma titelrad som KLART:s andra fönster, palettens färger ljust på dagen och mörkt på kvällen, frostat glas, JetBrains Mono, flikar först när det finns två och en tyst prompt (mappen, sedan ›) om du inte har en egen. foot finns kvar som reserv, dold och i samma färger.
- **Datorns hälsa** under Inställningar → System tittar på minne, disk, uppstart, värme, batteri och tjänster som inte startade. Det KLART kan göra själv har en knapp: tömma papperskorgen, rensa bildförhandsvisningar, stänga av glaset på små datorer, välja rekommenderad AI-modell, starta om efter uppdateringar. En liten rund knapp på Hem tänds när något kan bli bättre och går att dölja. **Fråga AI** låter den lokala AI:n förklara rapporten, och **Kopiera prompt för Claude** ger en prompt som förbättrar ISO:n för den sortens dator.
- **Samma utseende överallt**: Firefox och Thunderbird med raka flikar, KLART:s färger och titelrad; Qt-program (Pencil2D, KeePassXC, OBS) med KLART:s palett via qt5ct/qt6ct; GTK 4-program som Ljud; MyPaint följer ljust och mörkt; mpv med Inter och en tyst list; Ristretto med miniatyrer. Inkscape, Blender och Audacity öppnar utan välkomstfönster.
- **Programbutik, VSCodium och engelska**: Program i Utforskaren visar alla program på en gång, efter kategori, och har en butik med fler, som GIMP, Inkscape, Krita, Blender, Godot, Thunderbird och SuperTuxKart, som installeras och tas bort direkt i fönstret. VSCodium, VS Code från öppen källkod utan telemetri, ersätter Geany. Inställningar → System har **Språk** (Language på engelska). Debians säkerhetsuppdateringar installeras av sig själva på en installerad dator, och klockan ställs efter nätet.
- **KLART LUFT, vidare**: Hem som i mockupen med dämpat färgade kort, Hem och Lås och Stäng av i varje sidopanel, raka hörn överallt, brödsmulor i Utforskaren, spelbesked med Installera, dokument i AI och retrospel från Amiga och C64 som hämtas och startar direkt. ISO:n ryms i en fil.

**Nytt i Alfa 16: frostat glas.** KLART följer designsystemet [KLART LUFT](docs/DESIGN.md). Wayfire gör bakgrunden suddig bakom KLART:s egna fönster, sökrutan och Alt + Tab; text och knappar är alltid helt täckande, och ytor där du läser och skriver är mer täckande än verktygsraderna. Bakgrundsbilden färgar ytorna en aning. Fönsterlisterna hör till fönstret: titeln i mitten, svartvita knappar till höger, små rundade hörn. Saknar datorn grafikdrivrutin startar KLART med Labwc, utan glas; `klart glas` slår på glaset ändå (processorn ritar, långsamt). Inställningar → Fönster har **Frostat glas** och **Låt bakgrunden färga fönstren**. Program med GTK 4 och libadwaita, som spelbiblioteket, får KLART:s färger i stället för Adwaitas blå.

Också i Alfa 16 är KLART:s eget installationsprogram på svenska: välj disk, skriv ditt namn och lösenord, bekräfta en tydlig varning och följ förloppet. Disken startar både med BIOS och UEFI. Debians installationsprogram finns kvar i startmenyn för avancerade val. Se [Installera](docs/INSTALLERA.md). Utforskaren visar nu mappar och filer i ett rutnät med KLART:s egna, diskreta bilder; listan med kolumner finns kvar under Mer. Hem följer mockupen: Dokument, Bilder, Musik, Film, Projekt och Spel som dämpat färgade kort överst, Hämtade filer och dina egna mappar under. Sidopanelen ser likadan ut överallt, också i Hem. KLART visar inga filer på skrivbordet, så en tom Skrivbord-mapp tas bort och skapas inte igen; ligger det filer i den får den vara kvar. I en bildmapp visas bilderna som jämna, stående kort med namnet utan filändelse. Alt + Tab stannar så länge Alt hålls nere.

**Nytt i Alfa 15** är snabbare start och mindre minne. Starten väntar inte längre på nätverket, och tjänster som de flesta sällan använder (skrivare, USB-diskar, Bluetooth-hjälpen, nätverksupptäckt) startar först när något behöver dem. ModemManager är borttaget och loggen hålls liten. Skrivbordet laddar Utforskaren först när ett fönster öppnas.

**Nytt i Alfa 14** är ljust och mörkt efter klockan och ett läsläge. KLART är ljust från 07.00 och mörkt från 19.00, eller alltid ljust eller mörkt. Allt byter direkt: skrivbordet, sökningen, fönsterlisterna, menyerna, Anteckningar och AI. Läsläget gör skärmen varmare på kvällen eller hela tiden. Båda finns under Inställningar → Skrivbord och i Super + Mellanslag.

**Nytt i Alfa 13** är KLART Anteckningar i stil med OneNote: anteckningsböcker, avsnitt som flikar och sidor, sparade som vanliga Markdown-filer i `~/Anteckningar`. Formatering syns direkt, bockrutor klickas i, listor fortsätter, bilder klistras in och allt sparas medan du skriver. Ctrl + F söker i all text och Super + Mellanslag hittar sidor på namn. Zim är borttaget. Se [Anteckningar](docs/ANTECKNINGAR.md).

**Nytt i Alfa 12** är lokal AI med Ollama. **Super + A** öppnar ett fönster för att skriva, programmera och fråga om bilder. KLART väljer de minsta modeller som passar datorns minne och processor, och allt körs på datorn. Se [Lokal AI](docs/AI.md).

**Nytt i Alfa 11** är ett slimmat programurval med ett program per uppgift. Geany för kod och text, Zim för anteckningar, MyPaint för att rita, Pencil2D för att animera och Pitivi för att redigera film. Thunar och Mousepad är borta: Utforskaren har fått en egen papperskorg, flyttar mellan diskar och visar USB-diskar med Mata ut.

**Nytt i Alfa 10** är ett enhetligt utseende. Alla färger kommer från en palett (`desktop/palette.py`) som skrivbordet, sökningen, menyerna, terminalen, låsskärmen och GTK 3-programmen delar. Sökningen visar namnet först och sedan var det finns, i Inter utan ikoner.

**Nytt i Alfa 9** är ny fönsterhantering efter prov på riktig dator. Fönstren öppnas i sin egen storlek. **Alt + Tab** visar bilder av alla fönster, och **Super + 1–9** går direkt till ett fönster i den ordning de öppnades. Skalan räknas ut från skärmens storlek, och Inter och JetBrains Mono ersätter standardtypsnitten. LibreOffice Impress finns med, och KLART-temat gäller alla GTK 3-program.

**Nytt i Alfa 8** är LibreOffice Impress, KLART-temat i alla GTK 3-program och fokusläget som enda fönsterläge. Programmet du arbetar med fyller skärmen, och de du lämnade ligger som bilder i en kolumn bredvid. **Alt + Tab** tar fram det senaste. Bilderna finns bara i arbetsminnet och raderas vid låsning. ISO:n är mindre: firmware väljs för bärbara och stationära datorer, Mednafen ersätter RetroArch och en GTK-dialog ersätter KDE:s behörighetsdialog.

**Nytt i Alfa 7** är mätverktyget `klart matning`, en licensförteckning och signerad kontrollsumma i varje Release samt en [installationsguide](docs/INSTALLERA.md).

**Nytt i Alfa 6** är fyra bakgrunder att välja mellan och **Använd som bakgrund** i Utforskaren. En egen bild kopieras in i KLART och kan vara PNG, JPEG eller WebP.

**Nytt i Alfa 5** är automatiska uppdateringar. Varje grönt bygge publicerar ett signerat `klart-desktop` som installerade datorer hämtar själva, med en läsbar token medan förrådet är privat och utan när det är publikt. Se [Uppdatera installerat KLART OS](docs/UPPDATERING.md).

**Nytt i Alfa 4** är fönstret **Spel**, byggt på spelstartaren [emu](https://github.com/edtau/emu). Det visar spelen i `~/Spel` per system, söker medan du skriver, minns favoriter och senast spelat och kan hämta fritt distribuerade spel från Aminet och GitHub. Sortera spelen i undermapparna `amiga`, `c64`, `nes`, `snes`, `gb`, `gba`, `megadrive`, `atari2600` och `dos`. Tryck **Super + Mellanslag** och skriv **Spel**. I en terminal startar `emu` samma bibliotek i textläge.

**Nytt i Alfa 3** är retrospel. Amiga, Commodore 64, NES, SNES, Game Boy, Game Boy Advance, Mega Drive, Atari 2600 och DOS startas med fria emulatorer. Lägg spelfilen var som helst i hemkatalogen, tryck **Super + Mellanslag** och skriv namnet eller systemet, till exempel *amiga*. Dubbelklick i en filhanterare fungerar också. Mappen **Spel** i hemkatalogen förklarar filtyperna. KLART OS följer inte med ROM-filer eller spel. Amiga startar med den fria AROS-ROM:en. Commodore 64 kräver egna ROM-filer i `~/.local/share/vice/C64`.

**Nytt i Alfa 2** är ett lokalt filnamnsindex för **Super + Mellanslag**. Program och inställningar visas först. Filnamnen läses ur indexet i stället för att katalogerna gås igenom vid varje sökning, och indexet följer ändringar i de mappar du väljer under **Inställningar → Filer**. Inget filinnehåll indexeras.

**Nytt i 0.5** är markering och överföring av flera filer och mappar, svensk stavningskontroll, Ristretto, mpv och inställningar för Bluetooth och skrivare. Under **System** finns hårdvarukontroll och uppdateringsstatus. Prova **KLART OS** i startmenyn i en virtuell maskin med standard-VGA. Använd en separat tom virtuell disk för **Avancerad installation**.

[Bygge 14](docs/prov/14/README.md) införde inställningar för smala fönster, starkare kontrast vid Calcs formelrad och snabbare väg från sökfält till första filen. **Ctrl + F** filtrerar filerna, **Enter** öppnar första träffen och **↓** markerar den. [Jämför med bygge 12](docs/prov/12/README.md).

I 0.4 tillkom Writer och Calc med svenska menyer, enfärgade symboler och valbart KLART-tema. Tryck **Super + Mellanslag** och skriv **Writer** eller **Calc**. **Samma färger i andra program** under **Inställningar → Skrivbord** är temavalet. Starta om programmet efter ett byte. **System → Mät** visar minnesanvändningen för KLART-processen när du ber om det.

Utforskaren filtrerar befintliga rader när du skriver. [Provet med 2 000 filnamn](docs/prov/14/README.md) visar skillnaden mot [0.3](docs/prov/11/README.md).

[Gränssnitt, skärmbilder och genvägar](docs/GRANSSNITT.md) · [Wayland-prov](https://github.com/edtau/dev-klart-os/actions/workflows/gui.yml) · [Debianpaket](https://github.com/edtau/dev-klart-os/actions/workflows/desktop.yml)

Fönstren öppnas i sin egen storlek. **Alt + Tab** visar bilder av alla fönster, och **Super + 1–9** går direkt till fönster 1–9. **Super + I** öppnar inställningar i en flik.

## Prova i webbläsaren

**[Öppna KLART OS i Codespaces](https://codespaces.new/edtau/dev-klart-os?quickstart=1)** · [Steg för steg](docs/MOLNTEST.md) · [Installera](docs/INSTALLERA.md) · [Kända begränsningar](docs/BEGRANSNINGAR.md) · [Uppdatera installerat system](docs/UPPDATERING.md)

Välj **Create codespace**, kör `make cloud-start` i terminalen och öppna privat port **6080** i en egen flik. Välj **KLART OS**. Prova Utforskaren, terminalen och **Byt fönster** med knappraden. Live har ingen hårddisk och gästens nät är avstängt. När du är klar, kör `make cloud-stop` och stoppa sedan miljön på [GitHub](https://github.com/codespaces).

Har du redan en Codespace, spara arbetet och stäng gästen. Kör `git pull --ff-only` och `make cloud-start`. Starten kontrollerar att den sparade ISO:n matchar aktuell `main`. [Bygge 8 drogs tillbaka](docs/prov/8/README.md) efter ett fel vid återställning av fokusläget. [Bygge 7](docs/prov/7/README.md) använder fortfarande Thunar som standard.

> Utvecklingsversion. Ingen ISO är godkänd för installation på en arbetsdator. Testa först på en tom virtuell disk. Ett grönt bygge säger inget om huruvida installationen och omstarten har lyckats.

## 1. Vad finns här?

| Område | Nuvarande kod | Fortsatt utveckling |
|---|---|---|
| Bas | Debian live-build, Debian Installer i live-läge, svensk liveprofil | Manuell installation och fysisk dator |
| Skrivbord | Wayfire med frostat glas (Labwc utan grafikdrivrutin), valbar bakgrund, automatisk skalning, Inter och JetBrains Mono | Flera skärmar |
| Sök | KLART:s egen (`desktop/search.py`), GIO och händelsestyrt filnamnsindex med valbara mappar; Fuzzel i reserv | Svarstid på fysisk dator och flera skärmar |
| Filer och text | Egen GTK-utforskare med papperskorg och USB-diskar, Foot, VSCodium, Anteckningar, snabbanteckning | Stora överföringar och svarstid på fysisk dator |
| Program | Writer, Calc, Impress, MyPaint, Pencil2D, Pitivi, Ristretto, mpv, svenska menyer och KLART-tema | Hög DPI och kontrast i mörkt läge |
| Retrospel | FS-UAE, VICE, DOSBox-X, Mednafen, BlastEm, Stella, `klart-spela` och spelfönstret emu | Handkontroller och skalning på fysisk dator |
| Fönster | Alt + Tab med bilder, Super + 1–9, halvor, helskärm | Prov med externa skärmar |
| Kvalitet | Revisionskontroll, paketgranskning och automatiska start-, installations- och återställningsprov | Längre användning på fysisk dator |

Källkod och byggrecept ligger här. Debians egna paket hämtas från Debian under bygget. De stora binärfilerna ingår inte i Git-historiken. Programmen använder Debian main och firmware kan komma från non-free-firmware. Versionsvalet följer säkerhetsuppdateringar inom trixie. Ingen garanti om byteidentiska nybyggen ges.

## 2. Hämta eller bygg en testkandidat

Varje lyckat bygge av privata `main` får en förhandsversion med taggen `iso-<byggnummer>`. Det går även att starta **Actions → Debian Live → Run workflow → main**. Testerna av installation och återställning körs separat när nedladdningen är tillgänglig.

**Linux**. Hämta `klart-os-trixie-amd64.iso`, `SHA256SUMS` och `build.txt` från samma förhandsversion till en ny, tom katalog. Kör där.

```sh
sha256sum --check SHA256SUMS
```

**Windows**. Öppna PowerShell i motsvarande tomma nedladdningsmapp med filerna. Jämför resultatet med SHA-256 i förhandsversionen.

```powershell
Get-FileHash ./klart-os-trixie-amd64.iso -Algorithm SHA256
```

Ett bygge över 2 GB kommer i två delar, `.iso.001` och `.iso.002`, som sätts ihop först: `cat klart-os-trixie-amd64.iso.001 klart-os-trixie-amd64.iso.002 > klart-os-trixie-amd64.iso` (Windows: `cmd /c copy /b klart-os-trixie-amd64.iso.001+klart-os-trixie-amd64.iso.002 klart-os-trixie-amd64.iso`). Releasens beskrivning säger vilket.

**Codespaces**. `make cloud-start` hämtar ISO:n och sammanfogar delarna automatiskt när den kommer i två. Vid lokal QEMU-körning ska den färdiga ISO:n och kontrollfilen ligga i projektets `dist/`. Jämför raden `git=` i `build.txt` med `git rev-parse HEAD` från projektroten och med `cat /etc/klart-build` i livegästen.

Kontrollsumman upptäcker skadade nedladdningar. Den utgör inget separat bevis för avsändaren.

### Eget bygge

Använd en isolerad Linuxmaskin för amd64 med Git, GNU Make, Python 3.11 eller senare, Node.js 20 eller senare, Bash, Docker och gott om ledigt utrymme. Installera QEMU för lokala startprov. På Debian 13 kan verktygen installeras med följande kommandon.

```sh
sudo apt update
sudo apt install git make python3 nodejs docker.io qemu-system-x86 qemu-utils ovmf
git clone https://github.com/edtau/dev-klart-os.git
cd dev-klart-os
make test
make iso
```

Docker måste vara tillgängligt för den som kör bygget. `make iso` kör ett privilegierat byggsteg för de monteringar som live-build behöver. Kör bara granskad kod på en avskild byggmaskin. Ingen fysisk måldisk ska anslutas. Bygget avbryts om dist/ redan innehåller filer. Flytta tidigare resultat innan ett nytt bygge.

Efter lyckat bygge innehåller dist/ ISO, SHA256SUMS, build.txt och packages.status. Den sista filen är statusdatabasen hämtad från den färdiga SquashFS-avbilden.

## 3. Prova livesystemet och installationen

| Kommando | Utförande |
|---|---|
| `make boot` | Välj Live. Ingen skrivbar hårddisk eller nätverksanslutning kopplas till gästen. |
| `make install-test` | Välj installationsalternativet i ISO:ns startmeny. Installera endast på den nya virtuella disken på 32 GiB. |
| `make disk-test` | Efter att QEMU stängts vid omstart, starta från samma disk utan ISO. Logga in med det skapade kontot. |

Installation sker via Debian Installer från startmenyn på samma medium. Om du befinner dig i liveskrivbordet startar du om och väljer installation. Räkna inte med att ändringar och text från livesessionen sparas. Välj ett svenskt tangentbord i installationsguiden för att matcha prototypen.

Testdisken är `build/test.qcow2`. Kör aldrig två prov mot samma disk samtidigt. Kommandona förutsätter QEMU:s vanliga BIOS. För UEFI används ett separat prov enligt [protokollet](docs/TESTPROTOKOLL.md). Kör installerad gäst två gånger och kontrollera att en sparad fil ligger kvar. Inga skrivkommandon mot USB eller datorns riktiga diskar behövs.

## 4. Arbeta med tangentbordet

Super är vanligtvis tangenten med en Windows-symbol.

| Genväg | Funktion i koden |
|---|---|
| Super + Space | Sök i program, lokala filer och inställningar |
| Super + Escape | Skrivbordets meny: Sök, Utforskaren, Program, Inställningar, Byt bakgrund, Lås och Ström (Vänteläge, Logga ut, Starta om och Stäng av). Högerklick på skrivbordet visar samma meny |
| Super + E / T / N | KLART Utforskaren / Foot / KLART Anteckningar |
| Super + S | Snabbanteckning. Escape sparar och stänger. |
| Super + A | Lokal AI: skriva, kod och bilder |
| Super + I | Inställningar i Utforskaren |
| Alt + Tab / Alt + Skift + Tab | Byt fönster. Håll Alt för att se bilder av alla fönster |
| Super + 1–9 | Gå direkt till fönster 1–9, i den ordning de öppnades |
| Super + M | Minimera aktivt fönster |
| Super + F | Helskärm för aktivt fönster |
| Super + vänster / höger | Placera aktivt fönster på en skärmhalva |
| Super + upp / ned | Maximera eller återställ |
| Alt + F4 | Stäng aktivt fönster |
| Super + L | Lås installerad session. Liveprofilen ska inte låsa in användaren. Datorn låses också av sig själv innan den somnar, och när den stått orörd i tio minuter (Inställningar → Bildskärm). |

## 5. Hitta i förvaret

- [Sessionen](desktop/ui.py), [Utforskaren](desktop/explorer.py), [mappflik](desktop/folder.py), [inställningar](desktop/settingspage.py), [Alt + Tab](desktop/switcher.py), [fönsterordningen](desktop/windows.py), [skalningen](desktop/display.py), [bilderna](desktop/thumbs.py), [tema](desktop/klart.css) och [filmodell](desktop/model.py)
- [Byggrecept](scripts/build) och [ISO-kontroller](scripts/check-iso)
- [Debianpaket](live/config/package-lists/klart.list.chroot) och [startprofil](live/config/includes.chroot/etc/profile.d/klart.sh)
- [Labwc](live/config/includes.chroot/etc/xdg/labwc) och [startprogram](live/config/includes.chroot/usr/local/bin/klart)
- [Tester](tests), [virtuell maskin](scripts/vm) och [utvecklingsregler](CONTRIBUTING.md)
- [Whitepaper-källa](docs/chapters.json). Kör `node scripts/whitepaper.cjs` efter ändring och checka in PDF och Markdown samtidigt.
