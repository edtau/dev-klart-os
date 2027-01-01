# Vad som är nytt i KLART OS

Nyast först. Det översta avsnittet följer med som text till varje utgåva under [Releases](https://github.com/edtau/dev-klart-os/releases). Varje sak för sig, med hur den är provad, står i [checklistan](../CHECKLIST.md).

## Alfa 21

Visionen, version 2 till 10. Hur allt används, med bilder, står i [Visionen](https://github.com/edtau/dev-klart-os/blob/main/docs/VISION.md).

- **Tråden**: `fortsätt` i Sök öppnar arbetet där det låg, med samma fönster på samma platser och markören på samma rad.
- **Undan**: fönstret du arbetar i ligger i mitten och de andra i kanterna. Slås på under Inställningar → Fönster.
- **Klarspråk**: Inställningar börjar med datorn i hela meningar. Byt ett ord, så ändras det.
- **Be**: skriv i Sök vad du vill ha gjort, till exempel `gör en bok av kapitel 1 till 3, med kartan först`. Du ser det först, Enter gör det och `ångra` tar tillbaka det.
- **Arket**: siffror i Anteckningar summerar sig själva, och Ctrl + D ritar för hand på samma sida.
- **Årsringar**: Alt + ↑ visar det sidan har varit, och Enter tar tillbaka ett struket stycke. Anteckningar har också fått Ctrl + Z.
- **Samma bord**: två datorer hemma delar Anteckningar direkt med varandra, krypterat och utan konto. Telefonen kan visa sidan. Av från början, under Inställningar → Nätverk.
- **Stilla**: F11 i Anteckningar lägger texten rakt på landskapet, där bara meningen du skriver är tydlig.
- **Klart**: börja skriva på det tomma skrivbordet, så blir det ett brev, en lista eller en sida.
- **Packa upp** i Utforskarens meny klarar också 7z och rar, när Xarchiver är hämtad från Program.

## Alfa 20

**Hitta och ordna**

- **Sök** (Super + Mellanslag) hittar också öppna fönster, tål skrivfel och förstår vanliga ord: `word` ger Writer, `byt bakgrund` leder till bakgrunden. `fortsätt` öppnar det du arbetade med senast.
- **Dra och släpp** i Utforskaren: till en mapp, en flik, sökvägen, sidopanelen, Papperskorgen, terminalen och andra program. En lapp vid pekaren säger vad som händer, och Ctrl + Z tar tillbaka.
- **Zip och tar** packas upp bredvid sig själva när du öppnar dem. Ctrl + Z tar tillbaka.
- **Alt + Tab stänger också fönster**: × på en bild eller Delete för ett, Stäng alla eller Shift + Delete för alla.
- **Flikarna står i rubrikraden** i Utforskaren och Terminal, så att innehållet får mer plats.
- **Papperskorgen** skiljer Återställ från Radera för alltid, som alltid frågar först.

**Skriva och skapa**

- **Boken**: den lokala AI:n läser en hel bok över natten och föreslår rättelser, en i taget. Originalet ändras aldrig.
- **Bilder och musik av egna ord**, gjorda på datorn i AI-fönstret.
- **Låtar som MIDI**: en hel låt i noter, med ett spår för varje instrument, eller trummor till en egen låt. Ändra den i LMMS eller ett annat musikprogram.
- **AI-modeller**: en butik för lokala modeller, med ett eget val för varje läge, och sökning på Hugging Face.
- **KLART Flow**: lugn musik som datorn spelar själv, utan internet.

**Programmera**

- **Flutter och Dart** i Program: appar för Android, Linux och webben, med signerade släpp för Google Play och iOS-bygge på en Mac hos GitHub.
- **Unity och Unity Spark** i Program: Unity Hub från Unitys eget signerade arkiv, och Spark i ett eget fönster med WebGPU.

**Utseendet**

- **KLART LUFT 2.0**: en samlad rubrikrad, sidopaneler som är lika breda överallt, fem textstorlekar och färre linjer.
- **Mörkt läge som vilar ögonen**: text utan sken, och två mörka ytor i stället för tre.
- **Femton färgteman**, sju av dem efter hur du mår, och **femton bakgrunder som följer dygnet**.
- **Maximera på en stor skärm** ger ett ark i mitten i stället för ett utdraget fönster.
- **Program** visar allt på en gång, och varje program har en svag hårlinje framför sig.

**Tryggt och lätt**

- **Kryptera disken** när KLART installeras. Datorn låses innan den somnar och när den stått orörd.
- **Bärbara datorer**: ljud- och ljustangenter, besked när batteriet tar slut, och vila när den glöms.
- **Mindre minne**: det som inte används komprimeras innan något skrivs till växlingsfilen.
- **Ollama** uppdateras genom samma signerade kanal som KLART, med en egen väg tillbaka.
- **Prova datorn** i Sök: KLART öppnar sina fönster, mäter, tar bilder och skriver en rapport med en ifylld testlista.
- **Engelska** överallt, också i Sök, på välkomstbladet och i AI:n.

## Alfa 19

Grafikkort och NPU, svenska namn, snabbvisning och en lugnare första start.

- **Grafik och NPU** under Inställningar → AI: varje grafikkort med Vulkan och om AI använder det, NPU:er visade ärligt (Ollama kan inte använda dem än), och **Mät**, som ställer samma fråga på processorn och grafikkortet och väljer det snabbaste. `klart-ai matt` gör detsamma i terminalen.
- **KLART:s namn på varje program**, på svenska och engelska: "Firefox · webbläsare" i sökningen, Firefox med en svensk mening i Program, Ljud i stället för Volymkontroll.
- **Utforskaren**: Mellanslag visar en bild, PDF:ens första sida, början av en text eller en film utan ljud, och ← → bläddrar. Börjar du skriva söks mappen direkt. Ctrl + Alt + T öppnar terminalen i mappen.
- **Terminalen**: Ctrl + Shift + F söker i det den har visat, en flik i bakgrunden får en liten prick när ett långt kommando blir klart, Förklara med AI på det markerade, och Ctrl + klick på en sökväg öppnar den i Utforskaren.
- **Inställningar**: ett sökfält som söker i alla avsnitt, och en diskret punkt med Återställ för värden som är ändrade från standard.
- **Första start**: ett blad med sex tangenter och Öppna Sök, en gång. **English** på bladet byter hela KLART till engelska (`klart welcome` visar det igen). GIMP och OBS öppnar utan välkomstfönster.

## Alfa 18

Kortkommandon och en AI som gör något med svaret.

- **Kortkommandon** längst ned i varje sidopanel, i sökningen och med Super + F1: en flik med alla tangenter KLART svarar på, grupperade som fönstren (Skrivbordet, Fönster, Sökningen, Utforskaren, Terminal, AI, Anteckningar). Ett avsnitt i taget, och en sökning i alla. Listan provas mot Wayfire och Labwc, så ingen tangent saknas.
- **Fråga AI från sökningen**: börja med `?` i Super + Mellanslag, så besvarar den lokala AI:n frågan i en egen tråd.
- **Under svaret**: Kopiera, Spara som fil, Ny anteckning (i Anteckningar under AI → Svar) och Öppna i VSCodium när svaret har kod. Ctrl + Shift + C kopierar och Ctrl + S sparar.
- **AI i Utforskaren**: högerklicka på ett dokument och välj **AI**, sedan Sammanfatta eller Fråga om filen. Sammanfattningen kan sparas bredvid dokumentet.
- **AI-fönstret visar var modellen körs** (processor eller grafik) och hur många token/s den svarar med.

## Alfa 17

KLART Terminal, Datorns hälsa och ett utseende i alla program.

- **KLART Terminal** (Super + T) är KLART:s egen terminal: samma titelrad som KLART:s andra fönster, palettens färger ljust på dagen och mörkt på kvällen, frostat glas, JetBrains Mono, flikar först när det finns två och en tyst prompt (mappen, sedan ›) om du inte har en egen. foot finns kvar som reserv, dold och i samma färger.
- **Datorns hälsa** under Inställningar → System tittar på minne, disk, uppstart, värme, batteri och tjänster som inte startade. Det KLART kan göra själv har en knapp: tömma papperskorgen, rensa bildförhandsvisningar, stänga av glaset på små datorer, välja rekommenderad AI-modell, starta om efter uppdateringar. En liten rund knapp på Hem tänds när något kan bli bättre och går att dölja. **Fråga AI** låter den lokala AI:n förklara rapporten, och **Kopiera prompt för Claude** ger en prompt som förbättrar ISO:n för den sortens dator.
- **Samma utseende överallt**: Firefox och Thunderbird med raka flikar, KLART:s färger och titelrad; Qt-program (Pencil2D, KeePassXC, OBS) med KLART:s palett via qt5ct/qt6ct; GTK 4-program som Ljud; MyPaint följer ljust och mörkt; mpv med Inter och en tyst list; Ristretto med miniatyrer. Inkscape, Blender och Audacity öppnar utan välkomstfönster.
- **Programbutik, VSCodium och engelska**: Program i Utforskaren visar alla program på en gång, efter kategori, och har en butik med fler, som GIMP, Inkscape, Krita, Blender, Godot, Thunderbird och SuperTuxKart, som installeras och tas bort direkt i fönstret. VSCodium, VS Code från öppen källkod utan telemetri, ersätter Geany. Inställningar → System har **Språk** (Language på engelska). Debians säkerhetsuppdateringar installeras av sig själva på en installerad dator, och klockan ställs efter nätet.
- **KLART LUFT, vidare**: Hem som i mockupen med dämpat färgade kort, Hem och Lås och Stäng av i varje sidopanel, raka hörn överallt, brödsmulor i Utforskaren, spelbesked med Installera, dokument i AI och retrospel från Amiga och C64 som hämtas och startar direkt. ISO:n ryms i en fil.

## Alfa 16

Frostat glas. KLART följer designsystemet [KLART LUFT](DESIGN.md). Wayfire gör bakgrunden suddig bakom KLART:s egna fönster, sökrutan och Alt + Tab; text och knappar är alltid helt täckande, och ytor där du läser och skriver är mer täckande än verktygsraderna. Bakgrundsbilden färgar ytorna en aning. Fönsterlisterna hör till fönstret: titeln i mitten, svartvita knappar till höger, små rundade hörn. Saknar datorn grafikdrivrutin startar KLART med Labwc, utan glas; `klart glas` slår på glaset ändå (processorn ritar, långsamt). Inställningar → Fönster har **Frostat glas** och **Låt bakgrunden färga fönstren**. Program med GTK 4 och libadwaita, som spelbiblioteket, får KLART:s färger i stället för Adwaitas blå.

Också i Alfa 16 är KLART:s eget installationsprogram på svenska: välj disk, skriv ditt namn och lösenord, bekräfta en tydlig varning och följ förloppet. Disken startar både med BIOS och UEFI. Debians installationsprogram finns kvar i startmenyn för avancerade val. Se [Installera](INSTALLERA.md). Utforskaren visar nu mappar och filer i ett rutnät med KLART:s egna, diskreta bilder; listan med kolumner finns kvar under Mer. Hem följer mockupen: Dokument, Bilder, Musik, Film, Projekt och Spel som dämpat färgade kort överst, Hämtade filer och dina egna mappar under. Sidopanelen ser likadan ut överallt, också i Hem. KLART visar inga filer på skrivbordet, så en tom Skrivbord-mapp tas bort och skapas inte igen; ligger det filer i den får den vara kvar. I en bildmapp visas bilderna som jämna, stående kort med namnet utan filändelse. Alt + Tab stannar så länge Alt hålls nere.

## Alfa 15

Snabbare start och mindre minne. Starten väntar inte längre på nätverket, och tjänster som de flesta sällan använder (skrivare, USB-diskar, Bluetooth-hjälpen, nätverksupptäckt) startar först när något behöver dem. ModemManager är borttaget och loggen hålls liten. Skrivbordet laddar Utforskaren först när ett fönster öppnas.

## Alfa 14

Ljust och mörkt efter klockan och ett läsläge. KLART är ljust från 07.00 och mörkt från 19.00, eller alltid ljust eller mörkt. Allt byter direkt: skrivbordet, sökningen, fönsterlisterna, menyerna, Anteckningar och AI. Läsläget gör skärmen varmare på kvällen eller hela tiden. Båda finns under Inställningar → Skrivbord och i Super + Mellanslag.

## Alfa 13

KLART Anteckningar i stil med OneNote: anteckningsböcker, avsnitt som flikar och sidor, sparade som vanliga Markdown-filer i `~/Anteckningar`. Formatering syns direkt, bockrutor klickas i, listor fortsätter, bilder klistras in och allt sparas medan du skriver. Ctrl + F söker i all text och Super + Mellanslag hittar sidor på namn. Zim är borttaget. Se [Anteckningar](ANTECKNINGAR.md).

## Alfa 12

Lokal AI med Ollama. **Super + A** öppnar ett fönster för att skriva, programmera och fråga om bilder. KLART väljer de minsta modeller som passar datorns minne och processor, och allt körs på datorn. Se [Lokal AI](AI.md).

## Alfa 11

Ett slimmat programurval med ett program per uppgift. Geany för kod och text, Zim för anteckningar, MyPaint för att rita, Pencil2D för att animera och Pitivi för att redigera film. Thunar och Mousepad är borta: Utforskaren har fått en egen papperskorg, flyttar mellan diskar och visar USB-diskar med Mata ut.

## Alfa 10

Ett enhetligt utseende. Alla färger kommer från en palett (`desktop/palette.py`) som skrivbordet, sökningen, menyerna, terminalen, låsskärmen och GTK 3-programmen delar. Sökningen visar namnet först och sedan var det finns, i Inter utan ikoner.

## Alfa 9

Ny fönsterhantering efter prov på riktig dator. Fönstren öppnas i sin egen storlek. **Alt + Tab** visar bilder av alla fönster, och **Super + 1–9** går direkt till ett fönster i den ordning de öppnades. Skalan räknas ut från skärmens storlek, och Inter och JetBrains Mono ersätter standardtypsnitten. LibreOffice Impress finns med, och KLART-temat gäller alla GTK 3-program.

## Alfa 8

LibreOffice Impress, KLART-temat i alla GTK 3-program och fokusläget som enda fönsterläge. Programmet du arbetar med fyller skärmen, och de du lämnade ligger som bilder i en kolumn bredvid. **Alt + Tab** tar fram det senaste. Bilderna finns bara i arbetsminnet och raderas vid låsning. ISO:n är mindre: firmware väljs för bärbara och stationära datorer, Mednafen ersätter RetroArch och en GTK-dialog ersätter KDE:s behörighetsdialog.

## Alfa 7

Mätverktyget `klart matning`, en licensförteckning och signerad kontrollsumma i varje Release samt en [installationsguide](INSTALLERA.md).

## Alfa 6

Fyra bakgrunder att välja mellan och **Använd som bakgrund** i Utforskaren. En egen bild kopieras in i KLART och kan vara PNG, JPEG eller WebP.

## Alfa 5

Automatiska uppdateringar. Varje grönt bygge publicerar ett signerat `klart-desktop` som installerade datorer hämtar själva, med en läsbar token medan förrådet är privat och utan när det är publikt. Se [Uppdatera installerat KLART OS](UPPDATERING.md).

## Alfa 4

Fönstret **Spel**, byggt på spelstartaren [emu](https://github.com/edtau/emu). Det visar spelen i `~/Spel` per system, söker medan du skriver, minns favoriter och senast spelat och kan hämta fritt distribuerade spel från Aminet och GitHub. Sortera spelen i undermapparna `amiga`, `c64`, `nes`, `snes`, `gb`, `gba`, `megadrive`, `atari2600` och `dos`. Tryck **Super + Mellanslag** och skriv **Spel**. I en terminal startar `emu` samma bibliotek i textläge.

## Alfa 3

Retrospel. Amiga, Commodore 64, NES, SNES, Game Boy, Game Boy Advance, Mega Drive, Atari 2600 och DOS startas med fria emulatorer. Lägg spelfilen var som helst i hemkatalogen, tryck **Super + Mellanslag** och skriv namnet eller systemet, till exempel *amiga*. Dubbelklick i en filhanterare fungerar också. Mappen **Spel** i hemkatalogen förklarar filtyperna. KLART OS följer inte med ROM-filer eller spel. Amiga startar med den fria AROS-ROM:en. Commodore 64 kräver egna ROM-filer i `~/.local/share/vice/C64`.

## Alfa 2

Ett lokalt filnamnsindex för **Super + Mellanslag**. Program och inställningar visas först. Filnamnen läses ur indexet i stället för att katalogerna gås igenom vid varje sökning, och indexet följer ändringar i de mappar du väljer under **Inställningar → Filer**. Inget filinnehåll indexeras.

## 0.5

Markering och överföring av flera filer och mappar, svensk stavningskontroll, Ristretto, mpv och inställningar för Bluetooth och skrivare. Under **System** finns hårdvarukontroll och uppdateringsstatus. Prova **KLART OS** i startmenyn i en virtuell maskin med standard-VGA. Använd en separat tom virtuell disk för **Avancerad installation**.

[Bygge 14](prov/14/README.md) införde inställningar för smala fönster, starkare kontrast vid Calcs formelrad och snabbare väg från sökfält till första filen. **Ctrl + F** filtrerar filerna, **Enter** öppnar första träffen och **↓** markerar den. [Jämför med bygge 12](prov/12/README.md).

## 0.4

I 0.4 tillkom Writer och Calc med svenska menyer, enfärgade symboler och valbart KLART-tema. Tryck **Super + Mellanslag** och skriv **Writer** eller **Calc**. **Samma färger i andra program** under **Inställningar → Skrivbord** är temavalet. Starta om programmet efter ett byte. **System → Mät** visar minnesanvändningen för KLART-processen när du ber om det.

Utforskaren filtrerar befintliga rader när du skriver. [Provet med 2 000 filnamn](prov/14/README.md) visar skillnaden mot [0.3](prov/11/README.md).
