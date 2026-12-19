# KLART OS 0.5 · Utforskaren och skrivbordet

Utgå från två fönster med olika mappar. Lägg inställningarna bredvid en mapp som en flik. Terminalen, textredigeraren och webbläsaren är egna fönster som du kan flytta fritt.

![Två filfönster över en flyttbar terminal](prov/14/layout.jpg)

KLART visar filnamn, sidofält, flikar, program och minimerade fönster utan programikoner. Pilar, sök och flikknappar följer textfärgen. Fönsterramarna i Labwc behåller minimera, maximera och stäng. **Alt + Tab** visar en textlista utan förhandsvisning.

[Arbetslayouten och programinställningarna](https://github.com/edtau/dev-klart-os/actions/runs/50234699987) visas i 0.4 Alfa 3. Bilderna av fokus och dolda titlar kommer från [0.3](https://github.com/edtau/dev-klart-os/actions/runs/50124027796). Knappraden i webbläsarlabbet ligger utanför skrivbordet. Externa program och systemets filväljare kan ha egna ikoner.

## 1. Hitta filer

Tryck **Super + E** för ett nytt fönster. Öppna en mapp med Enter eller dubbelklick. **Ctrl + T** öppnar samma mapp i en ny flik. Varje flik håller reda på sin historik och sitt filter. Dra i flikarna för att ändra ordning.

| Uppgift | Tangenter |
|---|---|
| Nytt fönster | Super + E eller Ctrl + N |
| Ny flik, byt flik, stäng flik | Ctrl + T, Ctrl + Tab eller Ctrl + Skift + Tab, Ctrl + W |
| Gå till en sökväg | Ctrl + L och Enter |
| Sök i aktuell mapp | Ctrl + F, Enter för första träffen, ↓ för att välja eller Esc för att rensa |
| Bakåt, framåt, upp en nivå | Alt + ←, Alt + →, Alt + ↑ |
| Skapa mapp eller byt namn | Ctrl + Skift + N eller F2 |
| Markera alla objekt i fillistan | Ctrl + A |
| Kopiera eller flytta filer och mappar | Ctrl + C eller Ctrl + X, sedan Ctrl + V |
| Flytta till papperskorgen efter bekräftelse | Delete |
| Visa eller dölj dolda filer | Ctrl + H |
| Uppdatera listan | F5 |

Mappar har fetstil och texten **Mapp**. Symboliska länkar har texten **Länk**. För vanliga filer visas storleken. **Mer** innehåller bland annat **Ny mapp** och **Uppdatera**. I smala fönster hittar du även platserna från det dolda sidofältet där. Under 440 pixlar delar sökning och adress på samma yta. **Ctrl + L** visar sökvägen, **Esc** avbryter redigering. [Exempel](prov/14/narrow-search.jpg).

Klicka på kolumnnamn för att sortera. Högerklicka för att öppna en terminal i aktuell mapp. **Program** öppnar en sökbar lista. Skriv ett namn och tryck Enter för att starta den första träffen. **Fler filåtgärder i Thunar** hanterar bland annat kopiering av katalogträd. Papperskorgen öppnas också i Thunar.

Använd Ctrl eller Skift när du klickar för att välja flera objekt. Kopiering och flytt fungerar mellan KLART-fönster. Ett befintligt mål ger ett fel. Ett misslyckat försök att använda papperskorgen övergår aldrig till permanent radering. Sökningen i en mapp filtrerar filnamnen i den mappen. Använd **Super + Mellanslag** för systemets globala sökning.

## 2. Anpassa arbetsytan

![Skrivbordsinställningar i en egen flik](prov/14/light.jpg)

**Super + I** öppnar Inställningar i senast använda utforskarfönster. **Ctrl + komma** fungerar i Utforskaren. Inställningsfliken återanvänds i samma fönster. Välj **Till filer** för att gå till en mapp. I ett [smalt fönster](prov/14/smal.jpg) finns kategorierna i listan högst upp.

- **Skrivbord** har fyra medföljande bakgrunder (Gryning, Kväll, Natt och Fjäll), val av egen bild, enfärgat läge, ljus eller mörk färgskala, animationer och minimerade fönster.
- **Fönster** innehåller arbetslayouten och tangentguiden.
- **Filer** styr radavstånd, dolda filer och filsökningen för **Super + Mellanslag**. Där kan du stänga av filnamnssökningen, begränsa den till valda mappar och uppdatera indexet direkt.
- **Program** låter dig öppna Writer, Calc, Anteckningar, Snabbanteckning och Thunar med valt tema. Här finns även Firefox ESR, Ristretto för bilder och mpv för video.
- **Bildskärm** visar anslutna skärmars logiska mått och öppnar wdisplays.
- **Ljud** öppnar Pavucontrol och Bluetooth. **Nätverk** använder NetworkManager med nmtui och anslutningsredigeraren. Här finns även Bluetooth och skrivare.
- **System** visar version och ledigt utrymme. Klicka på **Mät** för att läsa av hur mycket minne KLART-processen använder just nu och som mest sedan start. Varje klick ger en ny mätning. Andra processer som Writer och Calc ingår inte. Här finns även **Hårdvarukontroll** och **Uppdateringsstatus**.

**Super + Mellanslag** visar program och inställningar först och filnamn sist. Filnamnen läses från ett lokalt index som skrivbordet bygger vid start och uppdaterar när filer skapas, tas bort eller byter namn. Bara sökvägar sparas, aldrig innehåll. Dolda mappar, symboliska länkar, `node_modules` och `__pycache__` hoppar indexet över. Indexet rymmer högst 20 000 filnamn och ligger i `~/.cache/klart/filnamn.idx` med rättigheten 0600. När filsökningen stängs av tas filen bort. Innan det första indexet finns söker KLART som tidigare högst tre nivåer ned bland 2 000 poster.

Inställningarna sparas i `~/.config/klart/preferences.json` eller under `$XDG_CONFIG_HOME`. En egen bakgrund kan vara PNG, JPEG eller WebP. Välj den under **Inställningar → Skrivbord → Välj bild …** eller högerklicka på bilden i Utforskaren och välj **Använd som bakgrund**. KLART kopierar bilden till `~/.local/share/klart/bakgrund`, så originalet kan flyttas eller tas bort. Bara den aktuella kopian sparas. Välj **Återställ** för att gå tillbaka till Gryning. De medföljande bakgrunderna Kväll, Natt och Fjäll är ritade av `scripts/make-wallpapers` och fria att använda. Ändringar i live-läge är tillfälliga.

![Mörkt läge i KLART](prov/14/dark.jpg)

## 3. Ordna fönster

**Super + 4** öppnar två särskilda utforskarfönster över en terminal. De övre fönstren får halva bredden var och terminalen får 70 procent av bredden. Fönstren förblir flyttbara. Upprepa för att återanvända öppna layoutfönster. Kommandot flyttar inte om andra program som redan är öppna.

**Super + M** minimerar. Klicka på titeln på skrivbordet för att få tillbaka fönstret. Under **Inställningar → Skrivbord** kan du välja sida och stänga av **Visa fönstertitlar**. Då får varje knapp ett namn som **Fönster 1**. Numreringen följer den aktuella ordningen. Detta val gäller bara minimerade fönster på skrivbordet. Listan fyller en kolumn uppifrån och ned och fortsätter sedan i nästa. Den lagrar inga skärmbilder av dokumenten.

**Super + Skift + F** minimerar övriga synliga program. Tryck igen för att hämta tillbaka dem. Ett fönster du själv redan hade minimerat ska ligga kvar på skrivbordet. Helskärm finns kvar på **Super + F**.

![Fokusläge med två minimerade fönster](prov/11/focus.jpg)

![Minimerat fönster med dold titel](prov/11/private.jpg)

## 4. Skriva och räkna

![Program i Inställningar](prov/14/app-settings.jpg)

Tryck **Super + Mellanslag** och skriv **Writer** eller **Calc**. Välj **Skriv dokument · Writer** eller **Kalkylblad · Calc**. Du kan också starta programmen under **Super + I → Program**.

**Använd KLART-temat i program** är på från början. Valet gäller utvalda GTK 3-program som startas från KLART. Välj ljust eller mörkt under **Skrivbord**. Spara arbetet och stäng alla LibreOffice-fönster innan du öppnar nästa dokument för att se ändringen. Ett program som redan körs kan återanvända sitt tidigare tema.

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
