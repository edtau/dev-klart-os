# KLART OS 0.4 · Alfa 3 · Prov den 18 december 2026

[Hämta bygge 14 som zip](https://github.com/edtau/dev-klart-os/actions/runs/50234699948/artifacts/17199737351) · [SHA256SUMS](SHA256SUMS) · [Programförteckning](PROGRAM.md) · [Checklista](../../../CHECKLIST.md) · [Förra provet](../12/README.md)

## 1. Vad har ändrats?

I ett smalt fönster byts sidomenyn i Inställningar ut mot en lista över kategorier. En dold flik kunde tidigare hålla kvar fönstret på 473 pixlar. I [omprovet](https://github.com/edtau/dev-klart-os/actions/runs/50235982547) fick alla åtta kategorier plats vid 380 pixlar utan rullning i sidled. [Sökning i samma bredd](narrow-search.jpg) · [Vanlig bredd](app-settings.jpg).

![Programinställningar i 380 pixlars bredd](smal.jpg)

Utforskaren behåller nu påbörjade sökvägar vid automatisk omläsning. Ctrl + F följt av Enter öppnar första träffen i en filtrerad lista. Nedåtpil markerar första träffen så att du kan välja själv. Escape rensar filtret. Programfliken visar ett meddelande vid noll träffar. Delete och F2 för filåtgärder kräver fokus i fillistan.

[Utforskaren](explorer.jpg) · [Arbetslayout](layout.jpg) · [Ljust](light.jpg) · [Mörkt](dark.jpg)

## 2. Kontorsprogram

I föregående version var symbolerna vid Calcs formelrad och längst ned i fönstret mörka mot en mörk bakgrund. I den nya versionen använder LibreOffice en mörk menyrad med ljusa verktygsytor i mörkt läge. Denna kompromiss bevarar de mörka Sifr-symbolerna. [Före](../12/scalc-dark.jpg) · [Efter](scalc-dark.jpg).

![Calc med formel och resultat i mörkt läge](scalc-dark.jpg)

[Writer mörkt](swriter-dark.jpg) · [Writer ljust](swriter-light.jpg) · [Calc ljust](scalc-light.jpg)

[LibreOffice-provet](https://github.com/edtau/dev-klart-os/actions/runs/50234699986) öppnade Writer och Calc med svenska menyer i båda lägen. Text, textfärg, formel och resultat kontrollerades efter att ODT och ODS sparats och öppnats igen. PDF-exporterna gick att läsa med pdfinfo. Två mätområden fångar mörka symboler mot mörk bakgrund i övre verktygsfältet och Calcs formelrad. De utgör ingen fullständig tillgänglighetsgranskning.

## 3. Vad proven täcker

| Del | Provat | Kvar |
|---|---|---|
| [Filer och flikar](https://github.com/edtau/dev-klart-os/actions/runs/50235982547) | Navigering, kopiering, konflikt, namnbyte, ny mapp, filbevakning, symbolisk länk, dolda filer, lång svensk text, bekräftad och avbruten flytt till papperskorgen | Återställning ur papperskorgen, externa diskar, stora kopieringar och flerfilsval |
| [Inställningar](https://github.com/edtau/dev-klart-os/actions/runs/50235982547) | Temabyte, kompakt läge, sparade värden, minnesmätning, synliga och dolda fönstertitlar, minimering och återställning | Flera fysiska skärmar, skalning, ljudenheter, Wi-Fi och viloläge |
| [Anteckningar](https://github.com/edtau/dev-klart-os/actions/runs/50235982547) | Skrivskyddad katalog gav varning. Texten fanns kvar och gick att spara när skrivskyddet togs bort | Avbrott mitt i en diskskrivning |
| [Programstarter](https://github.com/edtau/dev-klart-os/actions/runs/50235982360) | Super + N öppnade Mousepad. Thunar visade hemkatalogen. Firefox ESR öppnade en lokal sida. Global sökning startade Foot. | Internet, webbsamtal och längre användning |
| [Fönster](https://github.com/edtau/dev-klart-os/actions/runs/50235982360) | Bildmätning vid 1280 × 720 gav exakt halva bredden på båda sidor, 70 och 30 procent samt helskärm och återgång till 30 procent | Flera bildskärmar |
| [Paketuppgradering](https://github.com/edtau/dev-klart-os/actions/runs/50236077616) | Från både 0.3.0~alpha2 och 0.4.0~alpha1 till 0.4.0~alpha3 i två separata Debian-containrar med bibehållen anteckning, egna inställningar och ändrad autostart | Grafisk omstart efter uppgradering på disk och återställning till tidigare version |

[Mus och tangentbord](https://github.com/edtau/dev-klart-os/actions/runs/50235982360) provades också genom att klicka på plusknappen, avbryta adressinmatning med Escape, gå upp en nivå med Alt + ↑ och byta flik i båda riktningarna.

Proven ovan kördes med syntetiska data i isolerade Debianmiljöer. Resultat från den byggda ISO:n redovisas separat.

## 4. Prestanda

[Filtreringsprovet](https://github.com/edtau/dev-klart-os/actions/runs/50234699987) mätte medianen av fem omgångar efter en uppvärmning. Varje omgång filtrerade 2 000 filnamn fyra gånger. Resultatet var 103,5 ms för 0.3 och 23,4 ms för denna version på samma maskin. Skillnaden är ungefär 77 procent. Högsta RSS under respektive process var 51 788 och 52 472 KiB. Provet omfattar varken diskläsning eller tid från knapptryckning till färdig bild. Det finns ännu ingen motsvarande mätning av hela systemets tomgångsminne eller batteritid.

## 5. Avbildning och installation

[Bygget](https://github.com/edtau/dev-klart-os/actions/runs/50234699948) levererade Debian 13 för amd64 med klart-desktop 0.4.0~alpha3 från revision d22af4e. Kontrollera SHA256SUMS efter uppackning. Zip-filen på 2,20 GB ligger i privata GitHub Actions till den 1 januari 2027 kl. 07.03 svensk tid.

- [Inventeringen](https://github.com/edtau/dev-klart-os/actions/runs/50236960517) läste paketstatus från det verifierade filsystemet. Den matchade den bifogade statusfilen. Endast klart-desktop hade ändrats i paketlistan jämfört med bygge 12.
- [Chrome-provet](https://github.com/edtau/dev-klart-os/actions/runs/50236960547) verifierade att rätt ISO laddades ned och provade webbläsarkontrollerna vid 412 respektive 1 280 pixlars bredd. [Skärmbild](moln.png).
- [UEFI Live](https://github.com/edtau/dev-klart-os/actions/runs/50236960522/job/154940143356) öppnade och stängde terminal och sökning samt återställde arbetslayouten efter fokusläge.
- [BIOS-installation](https://github.com/edtau/dev-klart-os/actions/runs/50236960522/job/154940143372) och [UEFI-installation](https://github.com/edtau/dev-klart-os/actions/runs/50236960522/job/154940143074) gjordes på separata tomma diskar med automatiska svar. Båda startade från disk utan ISO, tog emot inloggning och öppnade arbetsytan. Efter att en snabbanteckning hade sparats verifierades filens kontrollsumma vid andra starten. De engelska mappnamnen på bilden kommer från installationsprovets språkval.

![Installerat skrivbord i UEFI](installed.png)

### Hur testade vi tangentbordet?

I en [fristående Wayland-session](https://github.com/edtau/dev-klart-os/actions/runs/50235699794) fick adressfältet texten men den simulerade returtangenten aktiverade inte fältet. Direkt aktivering av GTK-fältet klarade provet. Därför testades också hela vägen med den virtuella datorns tangentbord.

[Första körningen med BIOS](https://github.com/edtau/dev-klart-os/actions/runs/50236960522/job/154940143496) öppnade rätt mapp och växlade flik. Bildjämförelsen underkändes eftersom fliknamnet och den första radens markering ändrades när fliken fick fokus. Testet jämför nu efterföljande filrader. En separat kontroll kräver att testet reagerar när rader faktiskt försvinner.

[Omprovet med samma ISO](https://github.com/edtau/dev-klart-os/actions/runs/50237722751/job/154942623094) godkändes i BIOS. Ctrl + T, Ctrl + L, två punkter och Enter öppnade den överordnade mappen. Ctrl + Tab och Ctrl + Skift + Tab gav tillbaka förväntade rader i båda flikarna. I de jämförda områdena var skillnaden mellan mapparna 0,78 procent och mellan upprepade visningar av samma mapp 0 procent. Första körningen är fortfarande markerad som misslyckad i GitHub. Det fristående testverktygets problem med simulerad Enter är inte utrett för alla virtuella tangentbord.

Byggkörningen hade 73 enhetstester. Efter de nya kontrollerna av bildjämförelsen klarade koden 75 enhetstester och 58 statiska kontroller. Ingen ändring av ISO-innehållet gjordes mellan proven.

## 6. Bedömning

**7 av 10 som arbetsmiljö för fokuserat arbete.** Det är ett sammanvägt omdöme med tonvikt på att skriva, söka, hantera filer och byta mellan arbetsuppgifter. Det är ingen jämförande mätning mot andra distributioner.

| Område | Betyg | Motivering |
|---|---:|---|
| Fokus och fönster | 9/10 | Ett kortkommando öppnar två filfönster och en terminal. Fokusläget går att återställa och färgskalan stör lite. |
| Filer och inställningar | 7/10 | Egna flikar, omedelbar filtrering av inlästa namn och fungerande smal vy. Flerfilsval och kopiering av mappar saknas i den egna vyn. Thunar behövs för större jobb. |
| Program för vardagen | 7/10 | Skrivande, kalkyl, webbläsare och terminal täcks. Svensk stavningskontroll och fristående visare för bilder och film saknas. |
| Prestanda | Delvis mätt | Filtreringen är snabb i det avgränsade provet. Det saknas jämförbara siffror för starttid, tomgång, typisk arbetslast och batteri på användarens dator. |
| Redo för en huvuddator | 5/10 | Det saknas test på fysisk hårdvara, färdig distributionskanal för signerade KLART-uppdateringar och provad återställning efter en misslyckad uppgradering. |

**Nästa prioriteringar**

1. Prova först live på en reservdator. Testa nätverk, mikrofon, ljud, skärm, låsning och vila med samma maskin före och efter ändringar. Dokumentera vilken grafikdrivrutin som används.
2. Prova uppgradering i ett installerat system med omstart och återställning. Mät minne och svarstid med två mappar, Foot, Firefox och ett riktigt dokument öppna samtidigt.
3. Komplettera svenskt språkstöd och lägg till flerfilsval innan fler appar eller dekorativa element tillkommer.

Avsikten med den AI-stödda ändringen var att prova och finslipa gränssnittet, inventera den färdiga avbildningen och bedöma användbarheten. Codex (GPT-6) utgick från [1c1dfb7](https://github.com/edtau/dev-klart-os/commit/1c1dfb77be6fb9258d149013c2cba1519312a5c7). [Ändringarna fram till ISO-bygget](https://github.com/edtau/dev-klart-os/compare/1c1dfb7...d22af4e) följdes av fler [tangentbordsprov](https://github.com/edtau/dev-klart-os/commit/501bd5a9c4cd82588e81093ecb289b2979d94697). Bygge 13 avbröts när minimibredden rättades.
