# KLART OS 0.5 · Utforskaren och skrivbordet

Ett program i taget fyller skärmen. Det du lämnade ligger som en bild i kolumnen bredvid. Mappar och inställningar ligger i flikar i Utforskaren.

KLART visar filnamn, sidofält, flikar och program utan programikoner. I sidofältet har bara **Hem** en symbol, och resten är ord från samma kant. Fönstren i kolumnen visas som bilder med titel. Pilar, sök och flikknappar följer textfärgen. Fönsterramarna i Labwc behåller minimera, maximera och stäng. **Alt + Tab** byter direkt till senaste fönstret i kolumnen.

Bilderna av fokusläget kommer från arbetsflödet **Skärmbilder** och uppdateras vid varje ändring av skrivbordet. Knappraden i webbläsarlabbet ligger utanför skrivbordet. Externa program och systemets filväljare kan ha egna ikoner.

## 1. Hitta filer

Tryck **Super + E** för ett nytt fönster. Öppna en mapp med Enter eller dubbelklick. **Ctrl + T** öppnar samma mapp i en ny flik. Varje flik håller reda på sin historik och sitt filter. Dra i flikarna för att ändra ordning. De står i rubrikraden och tar ingen egen rad: den främsta visar mappens sökväg, de andra sitt namn. **+** efter den sista öppnar en till, också när det bara finns en. Får de inte plats säger en siffra hur många som är undan, och ett klick på den visar dem. I ett smalt fönster går platsen före: först försvinner +, sedan de första mapparna i sökvägen, som blir …, och sist slutet av ett långt namn. Håll pekaren över namnet för hela sökvägen, eller tryck **Ctrl + L**.

| Uppgift | Tangenter |
|---|---|
| Nytt fönster | Super + E eller Ctrl + N |
| Ny flik, byt flik, stäng flik | Ctrl + T, Ctrl + Tab eller Ctrl + Skift + Tab, Ctrl + W |
| Gå till en sökväg | Ctrl + L och Enter |
| Sök i aktuell mapp | Ctrl + F, Enter för första träffen, ↓ för att välja eller Esc för att rensa |
| Bakåt, framåt, upp en nivå | Alt + ←, Alt + →, Alt + ↑ |
| Skapa mapp eller byt namn | Ctrl + Skift + N eller F2 |
| Markera allt i mappen | Ctrl + A |
| Kopiera eller flytta filer och mappar | Ctrl + C eller Ctrl + X, sedan Ctrl + V |
| Flytta med musen | Dra till en mapp, en flik, sökvägen eller sidopanelen. Håll Ctrl innan du drar för att kopiera |
| Ångra senaste flytt eller kopia | Ctrl + Z |
| Flytta till papperskorgen efter bekräftelse | Delete |
| Visa eller dölj dolda filer | Ctrl + H |
| Läs om mappen | F5 |
| Menyn för det markerade, eller för mappen när inget är markerat | Shift + F10 eller menytangenten |

Mappar har fetstil och texten **Mapp**. Symboliska länkar har texten **Länk**. För vanliga filer visas storleken. **Mer** innehåller bland annat **Ny mapp**, **Sortera** och **Läs om mappen**. I smala fönster hittar du även platserna från det dolda sidofältet där. Under 440 pixlar delar sökning och adress på samma yta. **Ctrl + L** visar sökvägen, **Esc** avbryter redigering. [Exempel](prov/14/narrow-search.jpg).

Sortera efter namn, storlek eller ändrad under **Mer → Sortera**, i rutnätet som i listan. Ordningen gäller alla mappar och finns kvar nästa gång. I listan går det också att klicka på kolumnnamnen. Namn sorteras som en person gör det: Sida 2 före Sida 10, och å, ä, ö sist. Högerklicka på en fil eller mapp för det man kan göra med den: öppna, öppna med ett annat program (en gång eller alltid), titta på den i Snabbvisning, byta namn, kopiera, klippa ut eller flytta till papperskorgen. Högerklicka på en tom yta för det man gör i mappen: klistra in, ny mapp, terminal här och visning. **Program** visar alla program på en gång. Skriv ett namn och tryck Enter för att starta den första träffen. **Fler filåtgärder i Thunar** hanterar bland annat kopiering av katalogträd. Papperskorgen öppnas också i Thunar.

**Dra och släpp.** Ta tag i en fil eller mapp och dra den. Är flera markerade följer alla med. En liten lapp vid pekaren säger vad som händer, till exempel "Flytta till Bilder", och mappen under pekaren får en ram. Håll något över en flik en kort stund så kommer fliken fram. På samma disk flyttas filerna, till ett USB-minne eller en annan disk kopieras de, och det som kommer från ett annat program kopieras alltid. Dokument, Bilder och de andra systemmapparna kopieras, så att en hand som slinter aldrig flyttar dem. Det går också att dra till andra program, till exempel för att ladda upp i Firefox, och till terminalen, som får sökvägen.

Använd Ctrl eller Skift när du klickar för att välja flera objekt. Kopiering och flytt fungerar mellan KLART-fönster. Ett befintligt mål ger ett fel. Ett misslyckat försök att använda papperskorgen övergår aldrig till permanent radering. Sökningen i en mapp filtrerar filnamnen i den mappen. Använd **Super + Mellanslag** för systemets globala sökning.

## 2. Anpassa arbetsytan

![Skrivbordsinställningar i en egen flik](prov/14/light.jpg)

**Super + I** öppnar Inställningar i senast använda utforskarfönster. **Ctrl + komma** fungerar i Utforskaren. Inställningsfliken återanvänds i samma fönster. Välj **Till filer** för att gå till en mapp. I ett [smalt fönster](prov/14/smal.jpg) finns kategorierna i listan högst upp.

- **Skrivbord** har femton bakgrundspaket som följer dygnet, fyra bilder som är likadana hela dygnet (Gryning, Kväll, Natt och Fjäll), val av egen bild, enfärgat läge, ljus eller mörk färgskala, animationer och minimerade fönster.
- **Fönster** har Alt + Tab, fönstrens yta med frostat glas och om Anteckningar och AI ska köras som egna program.
- **Filer** styr radavstånd, dolda filer och filsökningen för **Super + Mellanslag**. Där kan du stänga av filnamnssökningen, begränsa den till valda mappar och välja om Sök ska minnas vad du öppnar.
- **Program** i Utforskaren öppnas alltid med alla program på datorn synliga på en gång, i kolumner efter kategori: Kontor, Internet, Skapa, Programmera, Film och musik, Spel och System. Ett klick eller Enter startar, och piltangenterna går mellan programmen. En kategori i sidopanelen visar dess program som en lista med vad de gör, och sist de som kan hämtas med **Installera**; **Hämta fler** visar bara dem. Sökningen gäller allt. Installationen sker i raden med förlopp efter att lösenordet angetts en gång, i KLART:s eget lösenordsfönster; program från butiken kan tas bort på samma sätt. Temavalet **Samma färger i andra program** finns under **Inställningar → Skrivbord**.
- **Papperskorg** öppnas i en egen flik. Enter återställer markerade filer till sin mapp och Delete raderar dem för alltid efter en fråga. Båda står också i ord under listan när något är markerat, och **Töm papperskorgen** tömmer allt.
- **Bildskärm** ställer in varje skärms upplösning, och med flera skärmar deras skala, placering och vilka som är påslagna, genom wlr-randr. En ny upplösning eller placering går tillbaka av sig själv efter 15 sekunder om den inte behålls. Valet sparas i `~/.config/klart/skarmar.json` och gäller i både Wayfire och Labwc; wdisplays öppnas bara där wlr-randr inte kan läsa skärmarna.
- **Ljud** har volym och mikrofon, och öppnar Pavucontrol för varje program för sig. **Nätverk** visar Wi-Fi-näten inom räckhåll i KLARTs eget fönster: ett klick ansluter, ett nytt skyddat nät frågar efter lösenordet i KLARTs eget fält och ett sparat har Glöm. Lösenordet går till NetworkManager via stdin, aldrig på en kommandorad. Anslutningsredigeraren finns kvar för VPN och fasta adresser, liksom Bluetooth och skrivare.
- **System** visar version och ledigt utrymme. Klicka på **Mät** för att läsa av hur mycket minne KLART-processen använder just nu och som mest sedan start. Varje klick ger en ny mätning. Andra processer som Writer och Calc ingår inte. Här finns även **Hårdvarukontroll** och **Uppdateringsstatus**.

**Super + Mellanslag** hittar program, inställningar, anteckningar, filer och mappar. Det som passar bäst står överst, och **Enter** öppnar det. **Ctrl + Enter** visar filen i sin mapp, **?** frågar AI och **Esc** eller Super + Mellanslag stänger.

- Å, ä och ö hittas också utan prickar: `arsredov` hittar Årsredovisning. Orden får komma i vilken ordning som helst och kan stå i mappens namn: `biljett synopsis`.
- Ett skrivfel i ett ord på fyra bokstäver eller fler gör ingenting: `bugdet` hittar Budget.
- Program hittas på sina vanliga namn: `word` ger Writer, `excel` ger Calc och `blåtand` ger Bluetooth. Orden står i `desktop/entries.py`.
- Dokument kommer före bilder, och bilder före källkod. Det som är nytt, och det som ligger nära hemmappen, kommer före det andra.
- Är filen redan öppen står det `öppen` och fönstrets Super + siffra, och **Enter** går dit i stället för att öppna den igen. Andra fönster hittas på sin titel. Titlarna sparas aldrig, och visas inte om **Inställningar → Fönster → Visa fönstertitlar** är av.
- `fortsätt` visar projekten du arbetade med senast och filerna som var framme. **Enter** öppnar dem igen, och `fortsätt biljett` väljer bland dem. Ett projekt är mappen med `.git`, `pubspec.yaml` eller liknande, annars mappen filen ligger i. Det bygger bara på det Sök redan minns, och syns ingen annanstans.
- Det du brukar öppna kommer först. Det gäller filer du öppnar i Sök och i Utforskaren. Namnen på de senaste 200 ligger i `~/.local/state/klart/sok.json` med rättigheten 0600. Vad du skriver sparas aldrig. Stäng av det med **Inställningar → Filer → Minns vad du öppnar**, så tas filen bort.

Svarar inte skrivbordet öppnas i stället den enklare sökningen i fuzzel, som KLART hade förut.

**Sök förstår vanliga ord.** `skärm` leder till Bildskärm, `byt bakgrund` till bakgrunden och `ström` till panelen med vänteläge, logga ut, starta om och stäng av. Omstart och avstängning kommer aldrig först för att du råkat använda dem ofta. Menyernas egna namn hittas alltid.

**Ström** och menyn på **Super + Esc** visas i samma panel, på samma plats och med samma tangenter. Bokstäver väljer bland raderna: `stä` och Enter ger frågan *Stäng av?* med **Avbryt** överst. Två Enter i rad stänger alltså aldrig av datorn. Samma tangent en gång till stänger panelen, och fuzzel finns i reserv även här.

**Kortkommandon** (**Super + F1**) visar ett avsnitt i taget. Börja skriva för att söka i alla: `flik` visar tangenterna för flikar i varje program.

Filnamnen läses från ett lokalt index som skrivbordet bygger vid start. När ett namn ändras läses bara den mappen om. Bara sökvägar och datum sparas, aldrig innehåll. Dolda mappar, symboliska länkar, `node_modules`, `__pycache__` och det ett bygge lämnar efter sig (`build` bredvid `pubspec.yaml`, `target` bredvid `Cargo.toml`) hoppar indexet över. Indexet rymmer högst 20 000 filnamn och ligger i `~/.cache/klart/filnamn.idx` med rättigheten 0600. När filsökningen stängs av tas filen bort. Innan det första indexet finns söker KLART som tidigare högst tre nivåer ned bland 2 000 poster.

Inställningarna sparas i `~/.config/klart/preferences.json` eller under `$XDG_CONFIG_HOME`. En egen bakgrund kan vara PNG, JPEG eller WebP. Välj den under **Inställningar → Skrivbord → Bakgrund → Egen bild …** eller högerklicka på bilden i Utforskaren och välj **Använd som bakgrund**. KLART kopierar bilden till `~/.local/share/klart/bakgrund`, så originalet kan flyttas eller tas bort. Bara den aktuella kopian sparas. Klicka på **Gryning** för att gå tillbaka till den ursprungliga bilden. De medföljande bakgrunderna Kväll, Natt och Fjäll är ritade av `scripts/make-wallpapers` och fria att använda. Ändringar i live-läge är tillfälliga.

### Maximera på en stor skärm

På en stor skärm, till exempel 32 tum, blir ett maximerat KLART-fönster ett ark i mitten i stället för att dras ut över hela bredden. Arket är nästan så högt som skärmen, texten är lite större och runt om ligger ett dis som döljer det bakom. Det gäller Utforskaren med Inställningar och Program, Anteckningar, AI, Terminal och KLART Flow.

- **Maximera en gång**: arket. Dubbelklick på rubriken och **Super + ↑** gör samma sak.
- **Maximera en gång till**: hela skärmen. Bra för en mapp med många filer. Dubbelklick på själva knappen går dit direkt.
- **Maximera en tredje gång**: tillbaka till fönstrets egen storlek.
- **Super + F**: hela skärmen med tangentbordet. Super + ↑ stannar vid arket.
- **Super + ↓** eller dubbelklick på diset: tillbaka direkt.

På en laptop fyller ett maximerat fönster skärmen som vanligt. Webbläsaren, LibreOffice, GIMP, VSCodium och andra program använder hela ytan direkt, som förut.

### Bakgrunder som följer dygnet

Varje paket är en och samma plats i fyra ljus: gryning, dag, kväll och natt. KLART byter bild vid samma klockslag som **Ljust och mörkt**. Natten börjar precis när det blir mörkt, gryningen är de två första ljusa timmarna och kvällen de två sista. Med standardtiderna är det gryning 07–09, dag 09–17, kväll 17–19 och natt 19–07. Tiderna gäller även när du valt alltid ljust eller alltid mörkt.

**Bakgrund** är ett enda val: **Följer färgtemat**, **En plats**, **En bild** eller **Enfärgad**. Bara de bilder valet handlar om visas. Varje färgtema har ett eget paket, och när bakgrunden följer temat byts bilden när du byter tema. Med **En plats** kan du ha vilken plats som helst till vilket tema som helst.

| Paket | Färgtema | Plats |
|---|---|---|
| Sjö | KLART | En stilla sjö i dimma, låga fjäll och tallar på en klippa |
| Skiffer | Grafit | Skivor av skiffer, ton mot ton |
| Moln | Pastell | Ovanför molnen |
| Skärgård | Skymning | Yttersta skären med en fyr, som lyser på natten |
| Skog | Skog | Granar, rad bakom rad in i dimman |
| Norrsken | Nordljus | En frusen sjö under fjällen; norrskenet kommer på kvällen |
| Dimma | Lugn | Mjuka kullar i salvia |
| Vass | Dämpat | Vass vid så stilla vatten att det går ihop med himlen |
| Äng | Ljusning | En sommaräng, en lind och mycket himmel |
| Glaciär | Pigg | Vita toppar i kall, klar luft |
| Horisont | Fokus | En horisont och en enda färg |
| Dyner | Ögonvila | Sanddyner i varma papperstoner |
| Glöd | Kvällsvila | Sista glöden över en skogstjärn, mörk hela dygnet och nästan utan blått |
| Raster | C64 | Maskinens sexton färger i breda pixlar |
| Koppar | Amiga | Kopparhimmel i Amigans 4 096 färger |

Bilderna är ritade av `scripts/make-wallpaper-packs`, 2560 × 1440, och fria att använda. Alla paket tar tillsammans 4 MB. Bara bilden som visas ligger i minnet, och fönstrens ton läses ur en färdig lista i stället för ur bilden.

**Ljust och mörkt** väljs under **Inställningar → Skrivbord**: efter klockan (standard, ljust 07.00 och mörkt 19.00), alltid ljust eller alltid mörkt. Skrivbordet, sökningen, menyerna, fönsterlisterna och KLART:s egna program byter direkt. Andra program byter när de startas om. **Läsläge** tonar skärmen varmare med wlsunset, när det är mörkt eller hela tiden, i fyra styrkor. Super + Mellanslag har **Mörkt läge**, **Ljust läge**, **Ljust och mörkt efter klockan** och **Läsläge**, som slår på eller av. Samma sak finns som `klart appearance auto|light|dark` och `klart warm on|off|auto|toggle`.

**När du är borta** låses datorn. Den låses alltid innan den somnar, till exempel när locket på en laptop stängs, så att skrivbordet inte syns när den vaknar. Har ingen rört tangentbordet eller pekaren på tio minuter släcks skärmen och datorn låses. Tiden ändras under **Inställningar → Bildskärm → När du är borta**: 5, 10 eller 30 minuter, eller aldrig. En film håller skärmen tänd, och ett fönster i helskärm (ett spel, en presentation) gör det i upp till två timmar. I livesystemet släcks skärmen men låses inte, eftersom det inte har något lösenord. Logiken finns i `desktop/rest.py`.

**En laptop som glöms på batteri** somnar när skärmen varit släckt i tio minuter och inget pågår: ingen laddare, ingen nedladdning, inget tungt arbete, ingen musik och ingen inspelning. Allt är öppet när den vaknar. Med laddaren i somnar den inte av sig själv, och med **Aldrig** gör den det inte heller på batteri. En dator utan batteri får inget av detta. (`desktop/forgotten.py`)

**Batteriet** visas inte förrän det behövs. Vid 15 % kommer ett kort besked längst ned på skärmen, och vid 5 % ett som ligger kvar tills laddaren är i. Beskeden tar aldrig tangentbordet, och ett klick tar bort dem. Vid 3 % somnar datorn efter en minut, så att det du har öppet finns kvar. Vill du veta nivån däremellan: skriv `batteri` i Sök, öppna **Ström**, eller se **Datorns hälsa**. En dator utan batteri får inget av detta. Logiken finns i `desktop/battery.py` och rutan i `desktop/notice.py`.

**Volym och ljusstyrka** syns i en smal rad när du trycker på laptopens tangenter, och är borta igen efter drygt en sekund. Raden tar aldrig tangentbordet. (`desktop/level.py`, `desktop/notice.py`)

**Pekplattan** vilar medan du skriver, så att handflatan inte flyttar pekaren mitt i en mening. På en dator med pekplatta finns två val under **Inställningar → Skrivbord → Pekplatta**: rulla som på en telefon, och tryck för att klicka. De gäller i Wayfire.

![Mörkt läge i KLART](prov/14/dark.jpg)

## 3. Byta fönster

Fönstren öppnas i sin egen storlek, där de täcker minst. Inget fönster flyttas eller göms när du byter.

**Alt + Tab** går tillbaka till förra fönstret. Håller du Alt visas en rad med bilder av alla fönster mitt på skärmen. Tab flyttar framåt, Skift + Tab bakåt, och när du släpper Alt byter KLART. Du kan också klicka på en bild, trycka Enter eller avbryta med Esc. Minimerade fönster finns med och kommer fram när du väljer dem.

**Super + 1–9** går direkt till ett fönster. Fönstren numreras i den ordning de öppnades, som i ett aktivitetsfält, och numret står under bilden i Alt + Tab. Ett fönster behåller sitt nummer tills det stängs. **Super + ← / →** lägger fönstret på en skärmhalva, **Super + F** ger helskärm och **Super + M** minimerar.

Bilden tas när ett fönster har kommit fram och igen precis innan KLART byter bort det. Ingenting spelar in skärmen löpande. Labwc 0.8 kan inte kopiera ett enskilt fönster, så bilden visar skärmen när fönstret var framme. Bilderna finns bara i arbetsminnet och raderas när sessionen låses. Under **Inställningar → Fönster** kan du stänga av bilderna och dölja titlarna. KeePassXC visar aldrig bild.

## Skala och typsnitt

KLART räknar ut skalan från skärmens fysiska storlek. En inbyggd skärm får tätare bild än en fristående: en 13-tums laptop med 1920 × 1080 får 150 %, och en 27-tums skärm med 2560 × 1440 får 100 %. Välj en egen skala under **Inställningar → Bildskärm**. Gränssnittet använder Inter och terminalen JetBrains Mono, med mjuk kantutjämning.

## 4. Skriva, räkna och presentera

![Program i Inställningar](prov/14/app-settings.jpg)

Tryck **Super + Mellanslag** och skriv **Writer**, **Calc** eller **Impress**. Välj **Skriv dokument · Writer**, **Kalkylblad · Calc** eller **Presentation · Impress**. Du kan också starta programmen under **Super + I → Program**.

**Samma färger i andra program** är på från början. Valet gäller alla GTK 3-program, hur de än startas, eftersom KLART skriver temat i `~/.config/gtk-3.0/settings.ini`. Dina egna rader i filen lämnas kvar. KLART lägger bara till GTK 3-program, så att allt följer temat. Välj ljust eller mörkt under **Skrivbord**. Spara arbetet och stäng alla LibreOffice-fönster innan du öppnar nästa dokument för att se ändringen. Ett program som redan körs kan återanvända sitt tidigare tema.

LibreOffice har det enfärgade ikontemat Sifr som standard. Du kan ändra det i LibreOffice oberoende av GTK-temat. En befintlig användarprofil kan ha egna val. I mörkt läge kombineras mörka menyer med ljusa verktygsfält, formelrad och statusfält för att symbolerna ska synas. Färgprover för text och markering visar den valda färgen.

[Writer ljust](prov/14/swriter-light.jpg) · [Writer mörkt](prov/14/swriter-dark.jpg) · [Calc ljust](prov/14/scalc-light.jpg) · [Calc mörkt](prov/14/scalc-dark.jpg)

## 5. Vad återstår?

- [ ] Kontrollera fokus och placering vid byte mellan laptopskärm och extern skärm. Kontrollera låsning med privata fönstertitlar.
- [ ] Prova stora kataloger, trasiga lagringsmedier, externa diskar, flerfilshantering och filnamn som inte är giltig UTF-8. Den första listvyn hoppar över sådana namn.
- [ ] Jämför tidsåtgång och minnesanvändning med Thunar. Kontrollera att inmatning fortsätter fungera under större filoperationer.
- [ ] Prova långa fönstertitlar och tangentbordsnavigering med flera språk och hög skärmskalning.
- [x] Prova Writer och Calc i båda lägen. Öppna sparade ODT- och ODS-filer, kontrollera text, textfärg, formel och beräknat värde och exportera till PDF.
- [x] Förbättra kontrasten vid formelrad och statusfält.
- [ ] Prova hög DPI, filväljare, tangentbordsfokus, utskrift, befintliga användarprofiler och fler dokumenttyper.

## 6. Verifiering

[Protokoll för 0.4](prov/14/README.md) · [LibreOffice-prov](https://github.com/edtau/dev-klart-os/actions/runs/50234699986)

Kör `make test` för modeller, XML, paketering och byggkontrakt. [Wayland desktop](https://github.com/edtau/dev-klart-os/actions/workflows/gui.yml) kör GTK i en isolerad Debianmiljö med Labwc och testdata. [Desktop update](https://github.com/edtau/dev-klart-os/actions/workflows/desktop.yml) installerar och uppgraderar paketet i en separat container. [QEMU Live](https://github.com/edtau/dev-klart-os/actions/workflows/smoke.yml) provar avbildningen efter bygget.

Ändringslogg för AI-stött arbete den 17 december 2026. Uppdraget var att genomföra inställningar, utforskare och fönsterhantering enligt KLART-skisserna och lägga externa appteman senare. Codex, GPT-6, arbetade från revision `9498a2f`. [Integrationen](https://github.com/edtau/dev-klart-os/commit/22ea365e3e4ff2b1199342fc1a69bf181eaa9206) ersätter den primära Thunar-genvägen och återanvänder GTK 3 och Labwc. [Filprov och återställning](https://github.com/edtau/dev-klart-os/actions/runs/50072397297) och [paketprov](https://github.com/edtau/dev-klart-os/actions/runs/50071632091) gick igenom.
