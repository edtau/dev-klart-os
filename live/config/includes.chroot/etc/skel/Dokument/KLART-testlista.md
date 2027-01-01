# Testlista för KLART OS 0.5 · Alfa 20

Det här är provet på riktig hårdvara: det som inte går att prova i en virtuell maskin.

**Datorn kan göra det mesta själv.** Sök efter **Prova datorn**. KLART öppnar fönster, mäter, tar
bilder och ber dig sedan trycka på några tangenter. Det tar omkring fem minuter. Rapporten och en
ifylld kopia av den här listan hamnar i Dokument, i mappen **KLART prov**.

Resten provar du för hand.
Bocka av med `[x]`, skriv vad som hände efter `→` och lägg till det som stör under
**Fynd** längst ned. Filen sparas i Dokument och finns kvar efter installationen om du
kopierar den till USB-minnet eller en molnmapp innan du startar om.

Skicka gärna rapporten eller filen till Claude efteråt, så blir fynden nästa steg.

## Datorn

- Dator och modell:
- Processor:
- Grafik:
- Minne:
- Skärm (storlek, upplösning):
- Wi-Fi-kort:
- Datum:
- ISO (tagg och SHA-256 från Releases):

## 1. Hämta och starta

- [ ] SHA-256 för ISO:n stämmer med `SHA256SUMS` (`sha256sum klart-os-trixie-amd64.iso`) →
- [ ] USB-minnet startar (Secure Boot avstängt) →
- [ ] Skrivbordet syns. Tid från startmenyn till skrivbord: →
- [ ] Wayfire, inte Labwc: `echo $XDG_CURRENT_DESKTOP` i terminalen (Super + T) säger `wayfire` →
- [ ] Välkomstbladet visas en gång. Öppna Sök stänger det, och första bokstaven du skriver hamnar i sökningen →

## 2. Skärm, ljud och nät

- [ ] Texten är skarp och lagom stor utan att ändra något →
- [ ] Skalning i Inställningar → Bildskärm ändrar storleken direkt →
- [ ] Wi-Fi ansluter i Inställningar → Nätverk →
- [ ] Ljud spelas, och volymtangenterna fungerar →
- [ ] Ljusstyrkan går att ändra med tangenterna (bärbar dator) →

## 3. Frostat glas (kan inte provas i CI)

- [ ] Fönstren är en aning genomskinliga, med suddig bakgrund bakom →
- [ ] Texten är lika lätt att läsa som utan glas →
- [ ] Inställningar → Fönster → Frostat glas av och på byter direkt →
- [ ] Det känns lika snabbt med glas som utan →

## 4. Fönster och tangenter

- [ ] Rubriken: dra flyttar fönstret, dubbelklick fyller skärmen, högerklick visar fönstermenyn i KLART:s fönster →
- [ ] Högerklick på skrivbordet visar menyn med Sök, Program och Inställningar. Byt bakgrund öppnar rätt ställe i Inställningar →
- [ ] Minimera, Maximera och Stäng till höger i rubriken →
- [ ] Stor skärm: Maximera ger ett ark i mitten med dis runt om, dubbelklick på diset går tillbaka →
- [ ] Stor skärm: Maximera en gång till fyller hela skärmen, en tredje gång går tillbaka. Super + F fyller direkt →
- [ ] Alt + Tab visar fönstren som bilder, Alt + Shift + Tab baklänges →
- [ ] Super + 1 … 9 hoppar till fönster 1–9 →
- [ ] Super + ↑ ↓ ← → och Super + M →
- [ ] Super + F ger helskärm, och Ctrl + L skriver en sökväg även där →
- [ ] Super + F1 visar kortkommandon ett avsnitt i taget, och `flik` hittar i alla →
- [ ] Ström …: panelen ser ut som Sök, och frågan har Avbryt överst →
- [ ] Super + Mellanslag öppnar Sök direkt, och hittar program, filer, mappar och inställningar →
- [ ] Sök: `skärm`, `ström` och `byt bakgrund` leder dit du menar →
- [ ] Sök: ett skrivfel (bugdet), utan prickar (arsredov) och Ctrl + Enter visar filen i sin mapp →

## 5. Utforskaren (Super + E)

- [ ] Hem öppnas snabbt, och mapparna ser lika ut →
- [ ] Skriv i en mapp för att söka, Ctrl + F och Ctrl + L →
- [ ] Mellanslag visar en bild eller PDF, ← → bläddrar →
- [ ] Flikar: Ctrl + T, Ctrl + W, och de står i rubrikraden. Dra en flik till en annan plats →
- [ ] Flikar i ett smalt fönster: platsen går att läsa, och siffran visar de andra →
- [ ] Dra en fil till en mapp, till sidopanelen och till en flik. Ctrl + Z tar tillbaka den →
- [ ] Dra en fil till Firefox eller ett annat program, och en därifrån till en mapp →
- [ ] Sidopanelerna är lika breda i Utforskaren, Inställningar och Program →
- [ ] Papperskorgen: Återställ och Radera för alltid står isär, och Radera frågar först →
- [ ] Ett USB-minne syns i sidopanelen och går att mata ut →

## 6. Inställningar (Super + I)

- [ ] Skriv för att söka bland inställningarna →
- [ ] Färgtema: listan till vänster och förhandsbilden till höger. Flytta fönstret och prova några teman: det står kvar →
- [ ] Ljust och mörkt efter klockan, och mörkt läge direkt →
- [ ] Bakgrund: välj En plats. Bilden byts till kväll och natt av sig själv, och Följer färgtemat byter bild med temat →
- [ ] Genomskinlig terminal på och av →
- [ ] AI → Bild: beskriv en bild. Tog den ungefär så lång tid som det stod? →
- [ ] AI → Bild med ett grafikkort: gick det fortare än på processorn? Inställningar → AI visar vilket som används →
- [ ] Boken (sök efter Boken): låt den läsa ett kapitel. Stämde tiden, och är förslagen bra? →
- [ ] Boken över natten: starta om datorn mitt i. Fortsätter den av sig själv? →
- [ ] AI → Musik: 30 sekunder gitarr. Låter det bra? →
- [ ] AI → Musik → Som MIDI: beskriv en låt och tryck Spela. Hörs den? →
- [ ] AI → Musik → Bifoga MIDI: en egen låt. Passar trummorna? →
- [ ] Språk: English på välkomstbladet, och tillbaka i Settings → System → Language →
- [ ] Datorns hälsa under System visar rimliga värden →

## 7. Program och terminal

- [ ] Program öppnas med sökningen dold. Att skriva söker direkt →
- [ ] Installera ett program (till exempel Zathura) och ta bort det igen →
- [ ] Terminalen (Super + T): flikar, Ctrl + Shift + F och genomskinlig bakgrund →
- [ ] VSCodium öppnar en mapp, i KLART:s färger →

## 8. Anteckningar, AI och spel

- [ ] Anteckningar (Super + N): ny sida, bockrutor med Ctrl + L, rubriker med Ctrl + 1/2/3 →
- [ ] AI (Super + A): modellen hämtas, och ett svar kommer. Svarstid: →
- [ ] AI: Skriva, Kod och Bild i rubriken (Ctrl + 1/2/3), bifoga ett dokument →
- [ ] AI → Datorn (Ctrl + 4): fråga något om KLART OS, till exempel "hur uppdaterar jag?" →
- [ ] Inställningar → AI → Mät: processor eller grafik? →
- [ ] Spel: ett retrospel startar från Spel-mappen →
- [ ] KLART Flow (Program → Hämta fler): Spela ger ljud, paus är tyst, Finjustera visar reglagen →
- [ ] Anteckningar och AI öppnas lika snabbt som Utforskaren →

## 9. Flutter och Android

- [ ] Program → Programmera → Flutter installeras →
- [ ] Flutter startar `klart-flutter installera` i terminalen, och licenserna visas →
- [ ] `flutter doctor` utan röda kryss för Flutter, Android och Linux →
- [ ] `klart-flutter ny min_app` skapar appen och öppnar VSCodium →
- [ ] `flutter run -d linux` visar appen på datorn →
- [ ] Telefonen via USB syns i `flutter devices` (USB-felsökning på) →
- [ ] `flutter run` startar appen på telefonen →
- [ ] `klart-flutter nyckel`, sedan `klart-flutter släpp --höj` ger en .aab och en .apk →
- [ ] .apk-filen installeras på telefonen →

## 10. Installera på disk

- [ ] Sök "Installera KLART OS" och installera på en disk som får raderas →
- [ ] Med Kryptera disken ikryssat: frågan om lösenordet kommer vid start, å ä ö går att skriva, och fel lösenord går att rätta →
- [ ] Datorn startar från disken utan USB-minnet →
- [ ] Lösenord vid inloggning och Super + L låser →
- [ ] Installera ett program: KLART:s eget lösenordsfönster frågar, och ett fel lösenord går att rätta →
- [ ] Startmenyn på USB-minnet säger KLART OS, och Ctrl + Alt + F2 likaså →
- [ ] Viloläge: locket stängs och öppnas, eller Ström … → Vänteläge. Låsskärmen syns först, aldrig skrivbordet →
- [ ] Släckning: lämna datorn i tio minuter. Skärmen släcks, en tangent tänder den och låsskärmen frågar efter lösenordet →
- [ ] Batteri (bärbar dator): sök `batteri` med och utan laddare. Nivån och tiden stämmer →
- [ ] Lågt batteri: ett besked vid 15 % och ett vid 5 %, som försvinner när laddaren sätts i →
- [ ] Volym- och ljustangenterna: en smal rad visar nivån och försvinner av sig själv →
- [ ] Glömd på batteri: lämna datorn utan laddare i drygt 20 minuter. Den har somnat, och allt är öppet när den väcks →
- [ ] Stäng av, Starta om och Logga ut fungerar, och Logga ut stannar vid ett osparat dokument →
- [ ] Minne efter start (`free -h` i terminalen): →

## Fynd

Det som var fel, störde eller saknades. En rad per fynd: var, vad hände, vad du väntade dig.

-
