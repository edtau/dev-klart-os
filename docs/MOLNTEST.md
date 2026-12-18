# Prova KLART OS i webbläsaren

[Starta eller återuppta i GitHub Codespaces](https://codespaces.new/edtau/dev-klart-os?quickstart=1) · [Dina miljöer](https://github.com/codespaces) · [Tester](https://github.com/edtau/dev-klart-os/actions/workflows/cloud.yml)

## 1. Starta live

1. Logga in med GitHub-kontot som har tillgång till projektet. Välj **Create codespace** eller återuppta din befintliga miljö. Kontrollera maskin och kostnadsgräns. Tillåt läsning av projektets Actions-byggen om GitHub frågar.
2. Vänta tills terminalen är klar. Saknas den, välj **Terminal → New Terminal**. I en gammal miljö, spara ditt arbete och kör `git pull --ff-only` på main. Om containerreceptet har ändrats behöver du även välja **Codespaces: Rebuild Container** i kommandopaletten.
3. Kör `make cloud-start` i Codespaces-terminalen. Första gången hämtas båda delarna från projektets privata [Releases](https://github.com/edtau/dev-klart-os/releases). De sätts ihop i molnet (ha minst 5 GB ledigt för den nya avbildningen) och SHA-256 samt byggets git-revision kontrolleras. Vid nästa start jämförs den sparade revisionen med aktuell `main` via GitHub. Vid ny revision hämtas rätt ISO automatiskt. Om den saknas, vänta på bygget. Den gamla kopian sparas.
4. Öppna länken som skrivs ut eller välj **Ports → 6080 → Open in Browser**. Kontrollera att synligheten är **Private**. Dela aldrig porten offentligt. Sidan har ingen separat inloggning.
5. Vid startmenyn, välj **Live system (amd64)** med Enter. Har nedräkningen gått ut kan Linux redan vara på väg att starta. Vänta tills skrivbordet visas. På telefonen kan du använda liggande läge och svepa längs knappraden.

Gästen har 3 GiB RAM, två virtuella processorer och standard-VGA. Utan tillgänglig KVM används mjukvaruemulering. Räkna då med längre starttid. Använd miljön för att bedöma arbetsflöden. Mät hastighet, batteri och drivrutiner på fysisk hårdvara senare.

**Live är tillfälligt.** Ingen virtuell hårddisk är ansluten. Gästens nätverk är avstängt i alla tre lägen. Du kan öppna webbläsaren i KLART OS och prova lokala sidor. Internet, hämtning av nya paket och inloggning på webbtjänster i gästen ingår inte i provet.

## 2. Ett första arbetspass

I version 0.5 väljer du **Två mappar + terminal** i knappraden eller trycker **Super + 4**. Prova **Fokus** två gånger. Klicka i en mapp, välj **Ny flik** och öppna sedan **Inställningar**. Prova mörkt läge. Tryck **Minimera** och klicka på fönstret på skrivbordet. På en smal skärm kan du behöva svepa i knappraden.

Stäng av **Visa fönstertitlar** under **Inställningar → Skrivbord**. Minimera igen och kontrollera att knappen nu visar ett nummer.

Välj **Inställningar → Program** och öppna Writer. Skriv en rad med ÅÄÖ och spara till en tillfällig fil i hemkatalogen. Stäng Writer, byt färgläge och öppna filen igen. Prova sedan Calc med `21` i A1 och `=A1*2` i B1. Resultatet ska bli 42. Använd bara testdata i live-läget.

![Bygge 14 i Chrome efter återställning av arbetslayouten](prov/14/moln.png)

[Bilden från Chrome-provet](https://github.com/edtau/dev-klart-os/actions/runs/50236960547) visar den faktiska livesessionen efter växling till och från fokusläget. Knappraden längst ned hör till molnverktyget.

Har du en befintlig Codespace med det gamla skrivbordet? Spara och stäng gästen, kontrollera att du arbetar på main och kör följande i Codespaces-terminalen.

```sh
git pull --ff-only
make cloud-status
```

När gästen är stoppad och `dist/` inte innehåller en egen ISO kan du hämta det nya bygget.

```sh
make cloud-start
```

Öppna privat port 6080 på nytt och ladda om webbsidan. Välj Live. Inställningar ska visas i en flik. Om du ser det gamla Thunar-fönstret på **Super + E**, kontrollera Git-revisionen i `build/cloud/image/build.txt` samt eventuellt eget bygge i `dist/`. Kommandot `make cloud-boot` startar fortfarande din tidigare installation.

### Jämförelse med version 0.1 och manuellt fönsterprov

![Två Thunar-fönster och Foot i webbläsaren](prov/7/moln.png)

Skärmbild från [Chrome-provet den 17 december 2026](https://github.com/edtau/dev-klart-os/actions/runs/50056997044). QEMU startade [ISO-bygge 7](prov/7/README.md). Provet öppnade två Thunar-fönster i 412 pixlars webbläsarbredd, placerade dem på varsin skärmhalva och öppnade Foot ovanpå. Bilden togs efter växling till 1280 × 800. Knappraden hör till webbläsaren.

- [ ] Tryck **Utforskaren** och **Vänster halva**. Öppna en mapp.
- [ ] Tryck **Utforskaren** igen och **Höger halva**. Öppna en annan mapp.
- [ ] Tryck **Terminal**, skriv `pwd` och tryck **Enter**. På telefon använder du **Tangentbord**.
- [ ] Växla med **Byt fönster**. Kontrollera att båda mapparna är öppna.
- [ ] Tryck **Sök** och sedan **Esc**. Kontrollera att du kommer tillbaka till samma fönster.
- [ ] Tryck **Anteckna**, skriv en rad med ÅÄÖ, stäng med **Esc** och öppna igen. Anteckna om mobilens tangentbord ger fel tecken.
- [ ] Rapportera fel med byggets nummer, webbläsare, enhet, vilka knappar du tryckte på och vad som hände.

## 3. Prova installation utan att röra datorns disk

Kör kommandona i terminalen **utanför** KLART OS, i Codespaces. Kör dem ett i taget.

| När | Kommando | Resultat |
|---|---|---|
| Du är klar med live | `make cloud-stop` | Live stängs direkt och osparade data försvinner. |
| Du vill installera | `make cloud-install` | Skapar en ny virtuell disk på upp till 32 GiB. Finns disken redan avbryts försöket. |
| Du vill kontrollera läget | `make cloud-status` | Visar live, install, disk eller Stoppad. |
| Installationen är klar och gästen har stannat | `make cloud-boot` | Startar från den virtuella disken utan ISO. |
| Du vill börja om med tom disk | `make cloud-reset` | Flyttar den stoppade disken till en unik säkerhetskopia. Kör sedan `make cloud-install`. |

Öppna porten igen direkt när du kör `make cloud-install`. Välj **Start installer** med pilar och Enter. Om tiden går ut och live startar, stäng av gästen, arkivera den oanvända testdisken och börja om. Använd endast testuppgifter. Kontrollera att installationsmålet är den enda virtuella disken på 32 GiB. Om en nätverksspegel efterfrågas, avstå från den. Kontrollera ledigt utrymme med `df -h .` i Codespaces innan du installerar. Diskfilen växer när du skriver till den.

Vid omstart avslutas QEMU. Vänta på **Stoppad** och kör `make cloud-boot`. Öppna porten igen, logga in och spara en fil. Stäng av via gästens meny, starta från disk igen och kontrollera att filen finns kvar. Avbryt aldrig pågående installation eller diskskrivning.

Testdisken ligger i `build/cloud/installation.qcow2`. Den är lokal för din Codespace och följer inte med till GitHub. För att återställa en arkiverad disk, stäng av gästen och arkivera först eventuell aktuell disk. Byt sedan namn på den valda `backup-….qcow2` till `installation.qcow2` i samma katalog. Raderar du miljön försvinner även lokala kopior.

## 4. Stoppa och uppdatera

1. Spara arbetet. Stäng av installerat system via menyn. För live, kör `make cloud-stop`. Bekräfta med `make cloud-status`.
2. Öppna [GitHub Codespaces](https://github.com/codespaces) och välj **… → Stop codespace**. Att bara stänga fliken kan lämna miljön igång. Även en stoppad miljö räknas mot lagringsutrymmet.
3. Vid nästa prov kan du hämta ändringar med `git pull --ff-only` på main. Kör `make cloud-refresh` om du vill hämta ISO:n på nytt även vid samma revision. Föregående ISO sparas under `build/cloud/image-…`. Kontrollera ledigt utrymme. Kör `make cloud-start`. En ny ISO ändrar inte innehållet på en installerad disk.

För system på disk finns en [separat uppdateringsguide](UPPDATERING.md).

## 5. Om något fastnar

- **Behörighetsfel**. Kontrollera att rätt konto används med `gh auth status`. Dela aldrig åtkomsttoken. Ett lokalt bygge i `dist/` har företräde. I Codespaces måste även dess `build.txt` matcha aktuell `main`. Flytta ett äldre eget bygge till en annan katalog för att använda automatisk hämtning.
- **Ingen ISO tillgänglig**. Kontrollera först om ett bygge pågår. Om det saknas, kör [Debian Live](https://github.com/edtau/dev-klart-os/actions/workflows/live.yml) med **Run workflow** på main. Vänta på grönt bygge. Prova igen.
- **Frånkopplad**. Kör `make cloud-status`, öppna den privata porten i en egen flik och välj **Återanslut**. Vid fel, läs `build/cloud/console.log`. Om porten saknas, vidarebefordra 6080 som privat port i Ports.
- **Starten är långsam**. Vänta några minuter med mjukvaruemulering. Om skrivbordet sedan är tomt, prova **Terminal**. KLART OS har en avskalad bakgrund.

GitHubs anvisningar för [snabbstart](https://docs.github.com/en/codespaces/setting-up-your-project-for-codespaces/setting-up-your-repository/facilitating-quick-creation-and-resumption-of-codespaces), [privata portar](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace) och [stopp och lagring](https://docs.github.com/en/codespaces/about-codespaces/understanding-the-codespace-lifecycle).
