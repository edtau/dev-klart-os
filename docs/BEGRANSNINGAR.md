# Kända begränsningar

Gäller KLART OS 0.5 Alfa 21. Uppdateras med varje utgåva. Det som provas automatiskt står i [testprotokollet](TESTPROTOKOLL.md) och i [checklistan](../CHECKLIST.md).

## Hårdvara

- **En fysisk dator är provad: en AMD FX 8350, installerad med Alfa 20.** Den startar, kör skrivbordet och uppdaterar sig. Testlistan (`~/Dokument/KLART-testlista.md`) är inte ifylld än, så Wi-Fi, ljud, viloläge, batteri, skärmskalning och flera skärmar är inte bekräftade. **Prova datorn** i Sök fyller i det mesta av listan själv. Den delen gick bra på den datorn, men tangenterna, ljudet och viloläget är inte provade där än. Varje bygge provas också i virtuell maskin med BIOS och UEFI.
- **Secure Boot är inte provat.** Stäng av det om datorn inte startar.
- **Kärnan är Debians 6.12.** Nyare hårdvara kan sakna drivrutin. USB-adaptrar för Wi-Fi med RTL8812AU får stöd först i 6.14.
- **NVIDIA körs med den öppna drivrutinen nouveau.** Den proprietära drivrutinen ingår inte. Prestanda och viloläge kan bli sämre. Kort från 2012 till 2014 (GTX 600 och 700) ritar skärmen, men Ollama och Nvidias nuvarande drivrutin stöder dem inte, så lokal AI räknar på processorn.
- Firmware för AMD, Intel, Realtek, Broadcom, MediaTek, Atheros, Cirrus och NVIDIA ingår från Debians `non-free-firmware`, utvald för bärbara och stationära datorer. Firmware för servrar och nätverksutrustning ingår inte, och inte heller för äldre Broadcom-kort som kräver `b43`.
- Debian Installer har ingen egen firmware på ISO:n. Den installerade datorn får samma firmware som live-systemet.

## Installation

- **Installationsvalet raderar den disk du väljer.** Manuell partitionering och flera operativsystem på samma disk är inte provade.
- I live-läge sparas ingenting. Låsning och automatiska uppdateringar är avstängda där.
- ISO:n är omkring 2,1 GB, precis under GitHubs gräns på 2 GB per fil. Växer den över gränsen publiceras den i två delar igen.

## Uppdateringar

- **Automatiska uppdateringar av KLART slås på en gång per dator** med `sudo klart-update github …`, se [uppdateringsguiden](UPPDATERING.md). De gäller KLART:s eget paket; Debians program uppdateras av Debians säkerhetsuppdateringar.
- En ny ISO uppdaterar inte en installerad dator.
- VICE (Commodore 64) får inga säkerhetsuppdateringar på en installerad dator, eftersom Debians contrib saknas i dess paketkällor.

## Program och gränssnitt

- NES, SNES, Game Boy och Game Boy Advance körs i Mednafen. Famicom Disk System kräver BIOS-filen `disksys.rom` i `~/.mednafen/firmware`.
- PlayStation (den första) körs också i Mednafen. Den kräver konsolens BIOS (`scph5500.bin`, `scph5501.bin` eller `scph5502.bin`, samma region som skivan) i `~/.mednafen/firmware`. Skivor öppnas som `.cue`, `.ccd` eller `.toc`. CHD och PBP stöds inte än.
- Commodore 64 kräver egna ROM-filer. Amiga startar med den fria AROS-ROM:en. Många spel kräver en riktig Kickstart.
- Spelfönstret använder libadwaita. Det tar temats färger, men knapparnas form är libadwaitas egen.
- Pencil2D är ett Qt-program. Det tar färger och typsnitt från KLART-temat genom `QT_QPA_PLATFORMTHEME=gtk3`, men knappar och menyer ser inte exakt ut som i GTK-programmen.
- Synfig Studio finns inte i Debian 13 och ingår därför inte. Pencil2D används för animering.
- Lokal AI räknar på processorn, eller på grafikkortet där Vulkan finns och Mät visar att det går fortare. NPU:er används inte än. Se [Lokal AI](AI.md).
- Att göra en bild eller musik tar minuter utan grafikkort. Med ett riktigt grafikkort är det inte provat än. Motorn för bilder kan missa ord på svenska när modellen för Skriva inte är hämtad.
- En låt som MIDI är en skiss att arbeta vidare med: rätt i takt och tonart, men melodin brukar behöva en människa. Sångtext skrivs inte in i noterna. Trummor till en egen låt följer filens taktstreck, så en fri inspelning utan metronom passar sämre.
- Det frostade glaset mäts och fotograferas i CI (`prov.yml`), men där ritar processorn. Hur snabbt det är med ett grafikkort syns bara på en riktig dator.
- Unity stöder Ubuntu, inte Debian. Unity Hub och redigeraren går att installera, men är inte provade med inloggning och ett riktigt grafikkort. Unity Spark behöver WebGPU, som många grafikkort på Linux saknar ([Unity](UNITY.md)).
- **Visionens versioner 2 till 10** är provade i Wayfire och Labwc utan skärm, men inte på en riktig dator.
- Tråden lägger fönstren på sina platser bara i Wayfire, och bara filer som ett fönster säger i sin rubrik följer med. Undan finns bara i Wayfire.
- Be kan göra åtta saker med filer och mappar. Boken i PDF har text, rubriker och fristående bilder. Bilder inne i Writer- och Word-dokument följer inte med, och inte heller fet och kursiv text därifrån.
- Samma bord delar Anteckningar och inget annat. Lagren under en sida stannar på sin dator, utom det som gav vika när båda skrev. Det kräver att datorerna är på samma nät, och ett nät som skiljer sina gäster åt släpper inte fram dem. Till telefonen går texten okrypterad.
- När en fil dras märker varken Wayfire eller Labwc att Ctrl trycks ned. Håll Ctrl innan du drar för att kopiera.
- Flutter bygger Android-appar först när du har godkänt Androids licenser. CI bygger därför bara för Linux och webben. iOS-appar kan bara byggas på en Mac, till exempel hos GitHub (`klart-flutter ios`).
- De minsta AI-modellerna gör fel, särskilt på svenska.
- Boken rättar språket men skriver inte om. I provet hittades tre av fyra fel på svenska, så den ersätter ingen korrekturläsare. Fotnoter, textrutor och sidhuvuden läses inte, och ett dokument med spårade ändringar måste först godkännas eller avvisas.
- Ollama (`klart-ollama`) kommer genom kanalen när `packaging/OLLAMA` får en ny version. Ingen letar efter den av sig själv. En dator med äldre KLART får Ollama dagen efter skrivbordet.
- Utforskaren saknar massomdöpning, som Thunar hade.
- Kryptering väljs när KLART installeras. En dator som redan är installerad kan inte krypteras i efterhand. Diskens lösenord byts bara i terminalen (se [installationsguiden](INSTALLERA.md)) och följer inte med när kontots lösenord ändras.
- Kärnan och startfilen är inte krypterade. Den som har datorn i sin hand kan byta ut dem, och utan Secure Boot märks det inte.
- KLART:s installationsprogram tar alltid en hel disk. För att behålla Windows, välj Avancerad installation i startmenyn. Den har kvar Debians namn och utseende. Secure Boot måste vara avstängt.
- ModemManager ingår inte, så mobilt bredband via inbyggt modem eller USB-modem fungerar inte. Wi-Fi, kabel och delning från telefonen fungerar.
- Nätverksskrivare läggs inte till av sig själva (cups-browsed startar inte). Lägg till skrivaren under Inställningar → Skrivare.
- Ljust, mörkt och färgtema byter direkt i KLART:s egna program och i VSCodium. Firefox, LibreOffice och andra program byter först när de startas om. LibreOffice väljer ljusa eller mörka symboler när det startas från KLART; är det redan igång behåller det sina.
- På engelska är KLART:s egna fönster, installationen, dialogerna, Labwcs menyer och KLART:s kommandon i terminalen (`klart`, `klart-update`, `klart-ai`, `klart matning`, `klart prov`, `klart fråga`) översatta, och ett prov i CI läser varje fönster på båda språken. Väljer du English i installationen är KLART på engelska från första inloggningen. Program från Debian följer språket om de har en engelsk översättning; Firefox och LibreOffice kan behöva startas om. Dokumentationen, testlistan och KLART-hjälpens kunskap finns bara på svenska, så i engelskt läge visar KLART-hjälpen bara kommandon och tangenter ur den. Byts språket medan sessionen körs följer redan öppna program från Debian med först vid nästa inloggning.
- Datorn heter KLART OS överallt där namnet visas, men `ID` i `/etc/os-release` är fortfarande `debian`. Säkerhetsuppdateringarna och andra programs installationer väljer paket efter det.
- VSCodium uppdateras med nya ISO-versioner, inte av `klart-update`. Program kan bara ta bort program som installerats från butiken, inte de som följer med KLART. Utan pkexec (till exempel i en utvecklingsmiljö) installerar Program i en terminal i stället.
- Läsläget kräver att skärmen tillåter färgjustering (wlr-gamma-control). Det fungerar inte i virtuella maskiner utan riktig grafik.
- Anteckningar visar Markdown med formatering men utan fri placering som i OneNote. Bilder visas i sidan men kan inte flyttas eller skalas där. Sidor sorteras på namn.
- Papperskorgen visar filer från hemdisken och från monterade USB-diskar. Filer i papperskorgen på en disk som inte är ansluten visas inte.
- Wayfire har ingen fönstermeny. KLART:s egna fönster visar en egen vid högerklick på rubriken, utan Alltid överst. Andra program har ingen under Wayfire.
- Logga ut, Starta om och Stäng av ber varje fönster att stängas och avbryts om ett ligger kvar efter fem sekunder. Väljs samma sak igen inom två minuter sker det ändå. Trycker du på datorns strömknapp, eller kör `systemctl poweroff`, frågas inga fönster.
- Frostat glas kräver en grafikdrivrutin. Utan en startar KLART med Labwc, ogenomskinligt; `klart glas` ger glas ändå, ritat av processorn och därför långsamt. Program som ritar sina fönster med X11 får en enkel fönsterlist från Wayfire, ännu inte i KLART:s färger.
- Program med GTK 4 som redan är öppna byter till KLART:s ljusa eller mörka färger först när de startas om.
- Bilderna i Alt + Tab visar hela skärmen när fönstret var framme, eftersom Labwc 0.8 inte kan kopiera ett enskilt fönster. Byter du fönster med musen kan bilden vara några minuter gammal.
- Med skalor som 125 % och 150 % ritar GTK 3-program i dubbel storlek som sedan förminskas, vilket kan göra texten något mjukare än i Firefox och terminalen.
- Flera skärmar är inte provade med Alt + Tab och den automatiska skalningen.
- Snabbanteckningen sparas okrypterad med rättigheten 0600.
- Svarstider och minne är mätta i virtuell maskin, inte på en referensdator.

## Licenser

- **KLART:s egen källkod saknar licens.** Ägaren behöver välja en innan koden eller ISO:n sprids vidare.
- **Bakgrunden Gryning har inget dokumenterat ursprung.** Kväll, Natt och Fjäll är ritade av `scripts/make-wallpapers` och bakgrundspaketen av `scripts/make-wallpaper-packs`.
- Bakgrundspaketen följer klockslagen i Inställningar, inte solens verkliga upp- och nedgång. De gör uppdateringspaketet 4 MB större (från 3 till 7 MB).
- Licenserna för alla paket står i `licenses.md` i varje Release.
