# KLART OS

**Whitepaper · 0.1 · 17 december 2026**  
Debian 13 (trixie) · amd64 · Utvecklingsversion

## 1. Ett skrivbord för koncentration

**En användare ska kunna hitta en fil, öppna en terminal och återgå till sitt arbete utan att först ordna om skrivbordet.**

### En vanlig arbetsmorgon

Dokument ligger till vänster och projektmappen till höger. Under dem står en terminal i projektets katalog. Du behöver en anteckning från i går. Med Super + Space söker du efter namnet, öppnar filen och återgår till terminalen med Alt + Tab. Fönstren ligger kvar.

### Utgångspunkten

KLART OS utgår från en bärbar dator med tangentbord. Fönstren är fristående. När alla är stängda syns bara bakgrunden. Användaren väljer när systeminformation, sökresultat och anteckningar ska visas.

| Beslut | Praktisk följd |
|---|---|
| Debian 13, amd64 | Ett gemensamt installationsmedium för x86-64. |
| Lokal användning | Filer, sökning och textarbete fungerar utan konto. |
| Lugnt skrivbord | Ingen permanent panel eller nyhetsström. |
| Mätbar snabbhet | Svarstid och fel mäts per arbetsmoment. |

### Första leveransen

En startbar live-ISO med Debian Installer är första milstolpen. Dokumentet skiljer den kod som finns i förvaret från planerade funktioner och verifierade resultat.

## 2. Sök före meny

**En enda tangentkombination ska räcka för att börja leta efter ett program, en fil eller en inställning.**

### Sökning som bevarar fokus

Super + Space öppnar listan över det aktiva fönstret. Enter väljer en träff. Escape avbryter utan att öppna något. Program startas via sina registrerade skrivbordsposter. Filnamn skickas som argument. Fritext körs aldrig som ett skalkommando.

### Ett första genomförande

Startprogrammet hämtar program från GIO och presenterar val i Fuzzel. Det söker i hemkatalogen till begränsat djup, hoppar över dolda objekt och symboliska länkar och har en budget på 2 000 räknade poster. Avlägsna filer kan därför saknas. En stor katalog kan ändå ge lång väntan.

| Exempel | Önskat resultat |
|---|---|
| ter | Terminalen blir direkt valbar. |
| wifi | Nätverksinställningarna kan öppnas. |
| rapport | En lokal fil går att välja med tangentbordet. |
| Escape | Sökningen stängs utan att starta ett program. |

### Nästa förbättring

Visa program och inställningar innan filsökningen börjar. Lägg filnamn i ett lokalt, händelsestyrt index med valbara mappar. Avbryt gamla frågor när nästa tecken skrivs. Indexera inte innehåll som standard.

## 3. Två mappar och en terminal

**En enda arbetsyta ska stödja både jämförelser och ostört arbete. Fönster som göms ska kunna återställas med sin tidigare placering.**

### Filer och arbetsverktyg

Mappar och inställningssidor är tänkta att ligga i flikar i Utforskaren. Terminal, webbläsare och textredigerare ska kunna flyttas var för sig. Första versionen använder Thunar och Mousepad medan den egna utforskaren utvärderas.

### Placering i första versionen

Super + vänster eller höger placerar ett fönster på en skärmhalva. Super + 3 väljer den breda ytan och Super + Skift + 3 den smala. Fördelningen görs per fönster. Super + F växlar helskärm för det aktiva programmet.

*Målbild för två kataloger och en terminal på samma skärm. Se designskissen i PDF-versionen.*

### Det som återstår

Super + 4 ska ordna två utforskare och en terminal tillsammans. Ett fullständigt fokusläge behöver bevara fokus, tidigare placering och skärm även när en extern bildskärm kopplas bort. Helskärm är bara första steget.

## 4. Det som syns på begäran

**Högerklick öppnar systemmenyn. Super + Escape ger åtkomst när en app täcker hela bakgrunden.**

### Systemmenyn

Sök ligger först. Nätverk och ljud är genvägar. CPU, minne och temperatur hör till diagnostik. Första versionen öppnar top för processer och minne. Temperatur och dynamiska värden för batteri, ljus och ljud kräver ytterligare integration.

### Minimering

Målet är en stillbild med titel för varje minimerat fönster. Placera dem uppifrån och ned i kolumner. Ett klick återställer fönstret. Vid återställning eller stängning försvinner bilden. Grundläget i prototypen använder Alt + Tab.

*Systemmeny och sök med diagnostik utanför huvudmenyn. Se designskissen i PDF-versionen.*

### Skyddade fönster

En miniatyr kan röja innehåll. Erbjud enbart ikon för valda appar, rensa bilder vid låsning och håll dem i arbetsminnet. Testa först om kompositören kan leverera en bild vid rätt tidpunkt utan kontinuerlig skärminspelning.

## 5. Skriv utan att tappa tråden

**En anteckning ska gå att fånga utan filnamn, dialogruta eller ett nytt projekt.**

### Snabbanteckning

Super + S öppnar en liten GTK-yta. Efter 350 ms skrivpaus sparas texten lokalt genom att ersätta filen med en temporär fil i samma katalog. Escape begär sparning och stänger. Om skrivningen misslyckas ska texten ligga kvar i fönstret.

### Skillnaden mellan live och installerat

Anteckningen ligger i ~/.local/share/klart/scratch.txt med filrättigheten 0600. Den är inte krypterad av programmet. I en vanlig livesession försvinner ändringar vid omstart. Kopiera viktiga filer till beständig lagring innan du stänger av.

| Kommando | Första versionens beteende |
|---|---|
| Super + T | Öppna Foot. |
| Super + N | Öppna Mousepad för ett vanligt dokument. |
| Super + S | Öppna eller återvänd till snabbanteckningen. |
| Super + I | Öppna den separata inställningsmenyn. |

### Avbrott och notiser

Systemet ska kunna tysta vanliga notiser. Kritisk batterinivå och misslyckade skrivningar behöver en tydlig signal. Återkomst efter vila, full disk och två samtidiga snabbkommandon ingår i provningen.

## 6. En avgränsad Debianbas

**Bygget väljer Debian 13 med kodnamnet trixie. Målplattformen är amd64. En eventuell ARM-utgåva kräver ett eget bygge och egna startprov.**

### Varför denna bas

Debian hanterar paketen, kärnan och säkerhetsuppdateringarna. Labwc sköter fristående Wayland-fönster. Fuzzel, Foot och Thunar ger tidigt en användbar testmiljö. En egen kärna är motiverad först om mätningar på målmaskinen visar en vinst.

### Start och inloggning

Vid lokal inloggning på första textkonsolen startar profilen labwc för en vanlig användare. Live-konfigurationen ansvarar för livekontot. Installerad disk ska kräva egen inloggning. Andra textkonsoler ska finnas kvar för felsökning.

| Del | Val och avgränsning |
|---|---|
| Grafik | Wayland, labwc, Xwayland för äldre program. |
| Nät och ljud | NetworkManager, PipeWire och WirePlumber. |
| Språk | Svenskt tangentbord och svensk livesession. |
| Programvara | Debian main och non-free-firmware för hårdvara. |

### Testa den egna utforskaren separat

En framtida implementation i Rust och GTK4 ska kunna provas mot samma filsamling som Thunar. Mät första synliga filrad, tangentrespons vid pågående läsning och avbrott av nätverksanrop innan ett byte.

## 7. Från källkod till installerad disk

**Ett fungerande skrivbord från USB är bara halva provet. Den installerade datorn måste starta utan USB och utan nätverk.**

### Byggkedja

make test kontrollerar källor och konfiguration. make iso bygger i en tillfällig Debian-miljö med live-build. En hybridavbild ska innehålla både BIOS- och UEFI-startposter, Linuxkärna, initrd, SquashFS samt Debians installerare.

### Installationsväg

Starta installationsvalet i samma ISO:s startmeny. Debian Installer i live-läge kopierar den förberedda rotavbilden, skapar användare och installerar starthanteraren. Ingen automatisk partitionering är förvald av KLART. En installationsknapp inne i skrivbordet är en separat möjlig funktion.

| Prov | Vad som ska observeras |
|---|---|
| make boot | Starta ISO utan skrivbar virtuell disk. |
| make install-test | Installera på en ny virtuell disk på 32 GiB. |
| make disk-test | Starta samma disk utan ISO och nätverk. |
| Fysisk dator | Kontrollera UEFI, grafik, radio, vila och ljud. |

### Krav för nedladdning

En byggartefakt är en testkandidat. Bifoga SHA-256, Git-revision, paketlista och provprotokoll. Lägg ut en beständig version i GitHub Releases först när installationsprov, återstart och kända begränsningar har granskats.

## 8. Snabbhet som går att mäta

**Värdena nedan är designmål. De är inte uppmätta egenskaper hos ett färdigt system.**

### Mät samma arbetsmoment

Använd samma maskin, skärmskalning, strömläge, filuppsättning och programversioner. Mät från tangenttryck till första användbara bildruta. Separera kallstart från varmstart och live-USB från installerad SSD.

### Representativa försök

Gör fem uppvärmningar och minst 30 mätningar per varm arbetsuppgift. Redovisa median och 95:e percentilen. Mät även vid pågående filkopiering. Testa både en liten projektkatalog och en katalog med 10 000 filer.

| Preliminärt mål | Godkännande på referensdatorn |
|---|---|
| Sökfält | 95:e percentilen under 50 ms vid varmstart. |
| Lokala träffar | Program under 20 ms, indexerad fil under 100 ms. |
| Utforskare | Första användbara fillistan under 100 ms varm. |
| Terminal och editor | Under 50 ms vardera vid varmstart. |
| Tomgång | Under 500 MB använt RAM och 1 % CPU i snitt. |

### Så undviks missvisande resultat

Mät tomgång i fem minuter efter stabilisering. Redovisa totalminne minus MemAvailable och CPU-belastning över alla kärnor. Dokumentera fel och uteblivna svar. En snabb tom lista räknas inte som ett färdigt sökresultat.

## 9. Varje ändring ska kunna prövas

**Ett förslag ska beskriva vad som blir bättre, vad som kan gå sönder och hur den tidigare versionen återställs.**

### Automatiska och manuella kontroller

Granska menykommandon, paket, genvägar och byggflaggor tillsammans. Enhetstesta filurval, avbrott och sparande med tillfälliga mappar. Kontrollera sedan ISO-innehållet. Bekräfta slutligen verkligt beteende i virtuell maskin och på datorn.

### AI som frivilligt utvecklingsverktyg

Ollama kan användas lokalt. En extern modell som Claude får bara uttryckligen utvalt, granskat material. En agent föreslår en ändring på en gren. Testa isolerat mot en referens. Inga automatiska ingrepp i den aktiva installationen.

| Underlag | Det som sparas per försök |
|---|---|
| Spårbarhet | Ärende, Git-revision, testmiljö och ändrade filer. |
| Mätning | Råvärden, baslinje och utfall efter ändringen. |
| Fel | Minsta reproducerbara fall och rensad logg. |
| Beslut | Behåll eller återställ med motivering. |

### Fel som ska stoppa en utgåva

Förlorade filer, obehörig åtkomst, en låst livesession, utebliven diskstart eller felaktig kontrollsumma stoppar utgivningen. En tidsvinst kan aldrig väga upp ett sådant fel.

## 10. Vad som räknas som klart

**Varje etapp har ett konkret slutprov. Källkod, funktion och utgiven ISO får egna statusmarkeringar i projektet.**

### Första etappen

Förvaret innehåller recept, tangentbindningar, lokal sökning, en snabbanteckning och testkod. Den här versionen dokumenterar utvecklingsläget. För att godkänna basen behövs en grön bygglogg och start från den producerade ISO-filen.

### Andra etappen

När installationen fungerar granskas fokusläge, miniatyrbilder och sökindex var för sig. Utvärdera en egen utforskare efter att standardverktygen har gett en jämförbar baslinje. Standardinstallationen ska kunna fungera utan AI-tjänster.

| Etapp | Beslutspunkt |
|---|---|
| A · Bas | ISO byggd och provad i BIOS samt UEFI. |
| B · Installation | Omstart utan ISO och beständig användarfil. |
| C · Arbetsflöde | Fokus, sökning och tre fönster provas med tangentbord. |
| D · Hårdvara | Datorprofil, energi och svarstider dokumenterade. |
| E · Utgåva | Verifierad hämtning och installationsanvisning. |

### Underlag och fortsatt arbete

Se även projektets checklistor, testprotokoll och källförteckning i GitHub. Versionssätt dokument och kod tillsammans. Vid osäkerhet är det testprotokollet för den aktuella ISO-filens kontrollsumma som avgör vad som har verifierats.

## 11. Tekniska källor

- [Debian 13](https://www.debian.org/releases/trixie/)
- [Debian Live](https://www.debian.org/CD/live/)
- [Debian Installer](https://live-team.pages.debian.net/live-manual/html/live-manual/customizing-installer.en.html)
- [live-build](https://manpages.debian.org/trixie/live-build/lb_config.1.en.html)
- [labwc](https://manpages.debian.org/trixie/labwc/labwc-actions.5.en.html)
- [labwc-konfiguration](https://manpages.debian.org/trixie/labwc/labwc-config.5.en.html)
- [Fuzzel](https://manpages.debian.org/trixie/fuzzel/fuzzel.1.en.html)
