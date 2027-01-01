# KLART OS · checklista för varje version

En bock för källkod betyder att filen finns i förvaret. Ett godkänt startprov kräver separat dokumentation i [testprotokollet](docs/TESTPROTOKOLL.md). Ange alltid revision och SHA-256 för den ISO som testats.

## 1. Utvecklingsunderlag

- [x] Dokumentera produkt, arbetsflöden, gränser och mätmål i whitepaper.
- [x] Välj Debian 13 trixie, amd64, Wayland och labwc.
- [x] Lägg in paketlista, startprofil och installationsval i live-build.
- [x] Lägg in lokal sökning, snabbanteckning och menyer.
- [x] Skriv automatiska tester och kommandon för isolerade VM-prov.
- [x] Kontrollera sammanhanget mellan paket, kortkommandon och byggflaggor med Node-kompatibel kontrollkod.
- [x] Kör första make test på Linux. [Körning 7](https://github.com/edtau/dev-klart-os/actions/runs/50030605906) godkände 19 enhetstester, 42 statiska kontroller, skalsyntax och dokument. [Utökad svit](https://github.com/edtau/dev-klart-os/actions/runs/50035944052) godkände 26 enhetstester och 42 statiska kontroller.
- [x] Bekräfta att körning på huvudgrenen startar.
- [x] Bekräfta verifiering vid pull requests. Debian Live körde verify på pull request #1.

## 2. Byggkandidat

- [x] Kör make iso från tom dist/ på en ren, isolerad amd64-maskin.
- [x] Kontrollera att kärna, initrd, installerare och SquashFS finns.
- [x] Kontrollera att systemets VERSION_CODENAME är trixie.
- [x] Kontrollera BIOS- och UEFI-poster i ISO:n.
- [x] Hämta artefakten på nytt. Kontrollera SHA256SUMS och spara build.txt.
- [x] Dokumentera aktuella paket och bedöm kända fel före installation. Varje Release har `packages.status` och licensförteckning. Kända fel står i [kända begränsningar](docs/BEGRANSNINGAR.md).

## 3. Start och installation

[Bygge 12](docs/prov/12/README.md) · [Bygge 7](docs/prov/7/README.md)

- [x] Installera automatiskt i BIOS-gäst och nå inloggningsprompt efter omstart utan ISO.
- [x] Verifiera terminal och sökruta med Super + T och Super + Space i BIOS och UEFI med standard-VGA.
- [ ] Åtgärda ofullständig bild med virtuell VirtIO-grafik och lägg till regressionstest.

- [x] Starta Live i BIOS utan nät och utan skrivbar hårddisk.
- [x] Starta samma ISO i UEFI utan nät. Dokumentera Secure Boot separat.
- [ ] Kontrollera automatisk liveinloggning, grafisk session, svenskt tangentbord och fungerande avslut.
- [ ] Testa startmenyns installationsval med tom virtuell disk i båda lägen. Installeraren är provad i BIOS och UEFI i CI med automatiska svar. Själva menyvalet och manuell partitionering återstår.
- [ ] Säkerställ att partitionering kräver val av användaren.
- [x] Starta om utan ISO. Bekräfta att installationen använder det skapade kontot och att ingen liveinloggning finns kvar. QEMU Live: BIOS och UEFI startar från disken, loggar in på VT1 med testkontot och startar två gånger.
- [x] Spara en fil. Starta om en andra gång. Läs filen och jämför kontrollsumman.
- [ ] Kontrollera låsning, upplåsning, nätverk och uppdateringar efter installation. Signerad uppdatering och grafisk omstart på disk är provad i CI. Låsning och nätverk återstår.

## 4. Fokus, filer och vardagsarbete

- [x] Öppna två utforskare och en terminal. Byt fokus utan mus. Provat i Wayland desktop och på installerad disk i QEMU.
- [ ] Kontrollera att sökningen avbryts med Escape och att specialtecken i filnamn inte tolkas som kommandon.
- [ ] Prova 50/50 och 70/30, anslut extern skärm och återgå till en skärm.
- [ ] Skriv ÅÄÖ i en snabbanteckning, stäng direkt och kontrollera texten efter omstart på disk. CI kontrollerar en anteckning efter två diskstarter, men utan ÅÄÖ.
- [x] Simulera skrivfel i en isolerad hemkatalog. Fönstret får inte tappa osparad text.
- [ ] Prova ljud, Wi-Fi, viloläge, batterilarm och återgång på vald laptop.
- [ ] Dokumentera P50, P95 och tomgång enligt whitepapret. Installationsprovet kör `klart matning` i den installerade gästen vid varje bygge. `scripts/metrics-trend` visar trenden. Referensdatorn återstår.

## 5. Fortsatt utveckling

- [x] Sök lokalt utan att vänta på långsamma kataloger. Lägg till exkludering och indexkontroll. Filnamnsindex med valbara mappar, händelsestyrd uppdatering och borttagning när sökningen stängs av.
- [ ] Mät Super + Mellanslag med index enligt kapitel 8 på referensdatorn. Jämför med 0.5 Alfa 1.
- [x] Prova reversibelt fokusläge och Super + 4 med två mappar och en terminal. Ersatt i 0.5 Alfa 8 av fokusläget som enda läge.
- [x] Prova miniatyrer med integritetsskydd och frigöring vid låsning. Enhetstester och Wayland-provet i CI, se avsnitt 19.
- [ ] Lägg till diagnostik, dynamiska snabbval och kontroll över notiser.
- [ ] Utvärdera egen utforskare med inställningsflikar mot Thunar på samma data.
- [ ] Lägg optimeringsförslag i separat gren med testlogg, referensmätning och återställningsplan.

## 6. Utgåva

- [ ] Stäng alla fel som kan förstöra data eller förhindra start.
- [ ] Granska firmware, licenser, källkodstillgång och omfördelningsvillkor. Varje Release har nu `licenses.md`. Kvar: välj licens för KLART:s egen kod och dokumentera ursprunget för bakgrunden Gryning.
- [ ] Publicera validerad ISO, signerad kontrollsumma, kända begränsningar och installationstext i privat GitHub Release. [Installationsguide](docs/INSTALLERA.md) och [kända begränsningar](docs/BEGRANSNINGAR.md) finns och länkas från varje Release. Signaturen kommer när nyckeln är inlagd.
- [ ] Verifiera hämtning och omstart från just den publicerade filen.

## 7. Molnprov och uppdateringar

- [x] [Hämta bygge 7 och prova live i Chrome](https://github.com/edtau/dev-klart-os/actions/runs/50056002388), inklusive terminal, sök, Utforskaren i mobilbredd och avstängning.
- [x] [Testa kontrollsummor, skydd mot överskrivning, arkivering och misslyckad ISO-uppdatering](https://github.com/edtau/dev-klart-os/actions/runs/50056997122).
- [x] [Prova installation och versionsbyte av Debianpaket](https://github.com/edtau/dev-klart-os/actions/runs/50056756405) med lokala ändringar och sparad anteckning.
- [x] [Öppna två utforskare på varsin halva och en terminal ovanpå](https://github.com/edtau/dev-klart-os/actions/runs/50056997044). Bekräfta att föregående layout återkommer när fönster stängs. [Skärmbild](docs/prov/7/moln.png)
- [ ] Följ [molnguiden](docs/MOLNTEST.md) i en ny personlig Codespace. Kontrollera privat port samt tangentbord och pekskärm på en riktig telefon.
- [ ] Genomför installation via webbläsaren och två starter från samma virtuella disk. Bekräfta att anteckningen finns kvar.
- [ ] Följ [uppdateringsguiden](docs/UPPDATERING.md) i en installerad testmiljö. Prova ändrad programkod, grafisk inloggning efter uppgradering och återställning.
- [x] Integrera paketet i ISO:n och kontrollera att startprogrammet och skrivbordsfilerna finns i den byggda avbildningen.
- [x] Verifiera signerad distribution av skrivbordsuppdateringar. De två föregående utgåvorna uppdateras från den riktiga kanalen efter varje ny ISO, backar och uppdateras igen. `tests/apply.sh`, `apply.yml`.

## 8. KLART OS 0.2 och appteman

- [x] Öppna mappar i separata fönster och flikar. Verifiera oberoende navigering, sök och namnkollisioner.
- [x] Öppna inställningar som flik, växla färgskala och läs tillbaka sparade värden.
- [x] Minimera ett riktigt fönster och återställ det med GTK-knappen på skrivbordet.
- [x] Prova två filfönster och en terminal, följt av fokus och återställning, i Labwc.
- [x] Installera och uppgradera 0.2-paketet i en separat Debian-container.
- [ ] Följ [gränssnittets checklista](docs/GRANSSNITT.md) för hårdvara, jämförelse med Thunar och programteman.
- [x] Prova LibreOffice Writer och Calc med svenska testdata och båda färglägena i 0.4.

## 9. Startprov med bygge 9

- [x] [BIOS och UEFI](https://github.com/edtau/dev-klart-os/actions/runs/50080444134) med standard-VGA. Kontrollera sökning, terminal, Super + 4 och två växlingar av fokusläge.
- [x] [Vanligt användarkonto med virtuell mus och tangentbord](https://github.com/edtau/dev-klart-os/actions/runs/50077494999). Kontrollera återställning när pekaren ligger över minimerade fönster.
- [x] Testa att molnverktyget avvisar bygge 8 även vid återanvändning av cache.
- [x] [Testa webbläsarknappar mot rätt ISO](https://github.com/edtau/dev-klart-os/actions/runs/50080444122) och bekräfta att arbetslayouten återkommer.
- [x] Installera till tom virtuell BIOS-disk och starta utan ISO till inloggningsprompt.
- [ ] Verifiera installerad grafisk session, fysisk hårdvara, UEFI-installation och uppgraderingar på disk.

## 10. KLART OS 0.3 · Text och fönster

- [x] Kontrollera i enhetstester att programikoner saknas i fönsterramen och att dolda titlar blir numrerade knappar.
- [x] Prova filtyper, flikar, inställningar, programstart via Enter och återställning utan synlig titel i Labwc.
- [x] Granska ljus och mörk skala samt två filfönster och terminal i halvbredd.
- [x] Verifiera Debianpaket och uppgradering i testmiljö.
- [x] Starta den nya ISO:n med BIOS och UEFI, kör webbläsarprovet och installera på tom virtuell disk.
- [ ] Prova hög DPI, lång text, tangentbordsfokus och flera skärmar på fysisk dator.
- [x] Kontrollera avståndet mellan sökfältet och Mer vid två bredder.
- [x] Prova fördröjd och utebliven sökvy samt långsam växling till och från fokus i testkoden.
- [x] [Installera bygge 11, starta från disk, logga in på tty1 och öppna skrivbordet](docs/prov/11/README.md). Kontrollera sökning, terminal, två filfönster, fokus och återställning.
- [ ] Prova uppgradering från 0.2 med lokalt ändrad konfiguration och grafisk omstart.

## 11. KLART OS 0.4 · Program, sökning och installation

[Samlat provresultat för bygge 12](docs/prov/12/README.md)

- [x] Kör Writer och Calc med Sifr i ljust och mörkt läge. Läs tillbaka dokumenttext, färg, formel och beräknat värde. Öppna exporterade PDF-filer med pdfinfo.
- [x] Prova temaval i enhetstester. Visa programsidan och mät processens minne på begäran i Labwc.
- [x] Jämför filtrering i samma katalog med 2 000 namn på samma maskin. Kontrollera träffantal i båda versionerna.
- [x] Uppgradera Debianpaketet från koden i bygge 11. Bevara autostart, anteckning och användarens inställningar.
- [ ] Kontrollera svensk teckeninmatning och grafisk omstart efter en uppgradering på disk. Prova återställning.
- [ ] Prova LibreOffice på hög DPI och kontrollera små symboler i mörkt läge, PDF-layout och utskrifter.
- [ ] Kontrollera ljusstyrka, nätverk, ljud, viloläge, externa skärmar och firmware på en fysisk testmaskin.
- [x] Kontrollera ISO-innehåll, SHA-256, webbläsarprov i två bredder och live med både BIOS och UEFI.
- [x] Installera automatiskt på separata tomma virtuella diskar med BIOS och UEFI. Verifiera EFI-startprogrammet i UEFI-provet.
- [x] Logga in på tty1 efter start utan ISO. Prova sökning, terminal, arbetslayout, fokus och återställning.
- [x] Skriv en snabbanteckning med Super + S. Stäng av, starta från disk igen och kontrollera filens exakta innehåll med SHA-256 i båda fallen.
- [ ] Prova det manuella installationsvalet i startmenyn och kontrollera att användaren får bekräfta partitionering innan disken ändras.

## 12. KLART OS 0.4 Alfa 3 · Bygge 14

[Provresultat och bedömning](docs/prov/14/README.md) · [Inventering](docs/prov/14/PROGRAM.md)

- [x] Läs de installerade paketen ur den färdiga liveavbildningen och jämför med statusfilen i byggarkivet. Kontrollera startfiler, kommandon och centrala programs sökvägar.
- [x] Testa alla åtta inställningskategorier vid 380 pixlar utan sidledes rullning. Växla mellan kompakt och bred vy.
- [x] Testa inmatning vid mappuppdatering, ogiltig hemkatalog, snabb sökning, tom programlista, namnkonflikt, lång svensk text, dolda filer, länkar och filbevakning.
- [x] Avbryt en flytt till papperskorgen och bekräfta sedan en flytt. Läs fil och återställningsinformation ur testkontots papperskorg.
- [x] Öppna flik med mus, växla åt båda håll med tangentbord, kontrollera 50/50 och 70/30 med bildmätning och återgå från helskärm.
- [x] Starta Firefox ESR med en lokal testsida. Prova Mousepad, Thunar och terminalen. Kontrollera symbolerna vid Calcs formelrad och PDF-export från Calc och Writer i båda lägen.
- [x] Uppgradera till Alfa 3 från både bygge 11 och bygge 12 i separata Debianmiljöer.
- [x] Prova webbläsarkontroller i Chrome, två fönsterbredder, arbetslayout, återställning och avstängning med bygge 14.
- [x] Prova BIOS- och UEFI-start samt nyinstallation, inloggning och beständig snabbanteckning vid andra starten utan ISO.
- [x] [Verifiera Ctrl + L och Enter i den svenska livegästen](https://github.com/edtau/dev-klart-os/actions/runs/50237722751/job/154942623094). Variera flikarnas markering i testet för bildjämförelse.
- [ ] Utred skillnaden mellan returtangenten i den fristående wtype-sessionen och i QEMU. Prova på fysisk dator.
- [ ] Prova samma ISO i en fysisk testdator, inklusive drivrutiner, ljud, Wi-Fi, viloläge, batteri och skärmskalning.
- [ ] Kontrollera svensk stavning, skrivarstöd, Bluetooth och behov av egna bild- och videovisare.
- [ ] Prova uppgradering, grafisk omstart och återställning på en installerad testdisk.

## 13. KLART OS 0.5 Alfa 1

- [x] [Bygge 16](docs/prov/16/README.md) har verifierad revision, ISO-kontrollsumma, paketlista, webbläsarprov, BIOS- och UEFI-installation samt uppdatering och återställning i en virtuell maskin.
- [x] För varje nytt bygge, jämför sammanfattningen i Debian Live med `main`, `build.txt` och `/etc/klart-build` i livegästen. Kontrollera efterföljande prov för samma körning. Görs automatiskt: `check-iso` jämför revisionen och bygget stoppas vid skillnad.
- [ ] Prova manuell installation på en reservdator och dokumentera drivrutiner, nätverk, utskrift, ljud, Bluetooth och viloläge.

## 14. KLART OS 0.5 Alfa 3 · Retrospel

- [x] Lägg till fria emulatorer för Amiga, Commodore 64, NES, SNES, Game Boy, Game Boy Advance, Mega Drive, Atari 2600 och DOS. Aktivera contrib i bygget för VICE.
- [x] Välj emulator efter filändelse med `klart-spela`. Ge bara entydiga ändelser egna filtyper. `.md`, `.crt`, `.tap` och DOS-program öppnas endast via Öppna med.
- [x] Visa spel som **Spel · System · fil** i Super + Mellanslag. Dölj VICE:s extra Commodore-modeller.
- [x] Förklara saknade ROM-filer och paket i stället för att starta en tom emulator. Följ aldrig med ROM-filer eller spel.
- [x] Kör DOSBox-X och RetroArch med Nestopia utan skärm i CI.
- [ ] Prova handkontroll, ljud och helskärm i varje emulator på referensdatorn.
- [ ] Prova en Amiga-diskett med AROS och med egen Kickstart. Kontrollera att FS-UAE hittar `~/Dokument/FS-UAE/Kickstarts`.
- [ ] Ge installerade system tillgång till contrib, så att VICE får säkerhetsuppdateringar.

## 15. KLART OS 0.5 Alfa 4 · Spelfönstret emu

- [x] Ta in emu som låst kopia i `vendor/emu`, eftersom förrådet är privat. Kör emu:s egna tester mot kopian i CI.
- [x] Lägg till BlastEm och Debians kärna `bsnes_mercury_balanced` i emu.
- [x] Starta `emu gtk` som **Spel**. Peka biblioteket på `~/Spel` vid första start utan att skriva över en egen konfiguration. Följ KLART:s ljusa eller mörka läge.
- [x] Öppna fönstret i headless Labwc och starta ett NES-spel ur biblioteket i CI.
- [ ] Prova sökning, favoriter, flerdiskspel och hämtning från Aminet på referensdatorn.
- [ ] Bedöm om spelfönstret ska få KLART:s eget utseende i stället för libadwaita.

## 16. KLART OS 0.5 Alfa 5 · Uppdateringar via GitHub

- [x] Publicera signerat `klart-desktop` i releasen **uppdatering** från samma bygge som ISO:n. Signera om varje vecka.
- [x] Låt `klart-update` hämta releasen med token, eller utan token när förrådet är publikt. Skicka aldrig token vidare vid omdirigering.
- [x] Låt emulatorerna följa med uppdateringar som beroenden till `klart-desktop`.
- [x] Prova i CI: vägrad utan token, uppgradering med token, publik kanal utan token och manipulerad release.
- [ ] Skapa signeringsnyckel och token enligt [uppdateringsguiden](docs/UPPDATERING.md). Bekräfta att releasen **uppdatering** skapas.
- [ ] Prova kedjan på en installerad testmaskin: aktivera tiduret, vänta på nästa bygge och kontrollera versionen.

## 17. KLART OS 0.5 Alfa 6 · Bakgrunder

- [x] Fyra medföljande bakgrunder: Gryning, Kväll, Natt och Fjäll. De tre nya ritas av `scripts/make-wallpapers`.
- [x] Kopiera en vald bild till `~/.local/share/klart/bakgrund`, så att originalet kan flyttas. Spara bara den aktuella kopian. Flytta över val från tidigare versioner vid start.
- [x] **Använd som bakgrund** i Utforskarens meny för PNG, JPEG och WebP. Vägra trasiga bilder med ett begripligt besked.
- [ ] Prova bakgrunderna på en bred skärm och i hög upplösning på referensdatorn.

## 18. Inför 0.5 Beta

- [x] Stäm av checklistan och whitepapret mot koden och CI. Whitepaper 0.2.
- [x] Mät sök, minne och CPU med `klart matning` i installerad gäst vid varje bygge, och på riktig dator med samma kommando.
- [x] Licensförteckning ur ISO:n i varje Release.
- [x] Signera kontrollsumman när nyckeln finns.
- [x] Installationsguide och kända begränsningar.
- [ ] Kör `klart matning` på referensdatorn och för in värdena i testprotokollet.

## 19. 0.5 Alfa 8 · Fokusläget och en mindre ISO

- [x] Fokusläget som enda fönsterläge: ett program framme, andra program i kolumnen, dialoger från samma program stannar. Enhetstester i `tests/test_focus.py`.
- [x] Bilder i kolumnen: tas när fönstret kommit fram och före KLART:s egna byten, bara i arbetsminnet, raderas vid stängning och låsning, privat lista per program.
- [x] Alt + Tab och Alt + Skift + Tab byter genom kolumnen. Wayland-provet kontrollerar tillstånden med `wlrctl`.
- [x] Super + 4, Super + Skift + F, halvor och 70/30 borttagna. Installationsprovet kör fokusläget i den installerade gästen.
- [x] `ui.py` uppdelad i session, Utforskaren, mappflik, inställningar, kolumn, fokusregler och bilder.
- [x] Firmware utvald för laptops och stationära datorer. Serverfirmware, RetroArch-grafik, `fonts-noto-extra` och KDE:s behörighetsdialog stoppas i `check-iso`.
- [x] Mednafen ersätter RetroArch med fyra kärnor.
- [x] `klart matning` visar de program som använder mest minne.
- [x] Enhetstester skriver inte längre PASS- eller METRIC-rader i CI-loggen.
- [ ] Prova fokusläget, kolumnen och Alt + Tab på riktig dator, även med extern skärm.
- [ ] Jämför ISO-storlek och tomgångsminne mot Alfa 7.

## 20. 0.5 Alfa 9 · Efter första provet på riktig dator

Provet på en HP Pavilion med 13-tums skärm visade för liten text, en kolumn som knuffade undan fönstret, fönster som fyllde skärmen och fönster som tycktes stängas när fokusläget minimerade dem.

- [x] Fokusläget borttaget: fönster öppnas i egen storlek med placeringen `automatic`, och inget göms automatiskt.
- [x] Alt + Tab med bilder ovanpå allt. Ett snabbt tryck byter till förra fönstret, Alt hållen visar raden. Enhetstester i `tests/test_windows.py` och Wayland-provet.
- [x] Super + 1–9 i den ordning fönstren öppnades.
- [x] Automatisk skalning efter skärmens fysiska storlek, valbar under Bildskärm.
- [x] Inter och JetBrains Mono med fontconfig, foot och fuzzel.
- [ ] Prova skalning och typsnitt på HP Pavilion, en modern dator med Intel eller Ryzen, FX 8350 och iMac 27.
- [ ] Prova Alt + Tab med Alt hållen på riktigt tangentbord.

## 21. 0.5 Alfa 10 · Ett utseende

- [x] En palett i `desktop/palette.py` för skrivbordet, sökningen, ström- och inställningsmenyn, foot och swaylock. `tests/test_palette.py` jämför GTK 3-temat och labwc-temat med paletten.
- [x] Sökningen i KLART:s färger och Inter, utan ikoner, med platshållartext. Namnet står först, sedan mapp, system eller typ.
- [x] Tom sökning börjar med KLART:s egna program, sedan alla program i bokstavsordning, sedan inställningar och filer.
- [x] Fönsterlister, menyer och OSD i samma färger som skrivbordet.
- [x] Wayland-provet kontrollerar att fuzzel och swaylock i Debian känner till varje flagga.
- [ ] Se sökningen och låsskärmen på riktig skärm.

## 22. 0.5 Alfa 11 · Ett program per uppgift

- [x] Geany (kod och text), Zim (anteckningar), MyPaint (rita), Pencil2D (animera) och Pitivi (film) ingår. Thunar och Mousepad är borttagna och får inte finnas i ISO:n.
- [x] Super + N öppnar anteckningsboken `~/Anteckningar` i Zim. Den skapas vid första start.
- [x] Geany har KLART-färger i ljust och mörkt läge och JetBrains Mono. Pencil2D tar färger från GTK-temat.
- [x] Utforskaren har egen papperskorg enligt freedesktop-specifikationen, med återställ, radera och töm. `tests/test_trash.py`.
- [x] Utforskaren flyttar mellan diskar och visar USB-diskar i sidopanelen med Mata ut.
- [x] Mappar från andra program öppnas i Utforskaren. Textfiler öppnas i Geany, musik i mpv.
- [x] Wayland-provet startar alla nya program och återställer en fil ur papperskorgen.
- [ ] Prova USB-disk, Mata ut och papperskorg på USB-disk på riktig dator.
- [ ] Prova MyPaint med ritplatta och Pitivi med en riktig film.

## 23. 0.5 Alfa 12 · Lokal AI

- [x] `klart-ollama` byggs från Ollamas officiella utgåva, kontrollerad mot SHA256, utan CUDA, ROCm och MLX (23 MB). Lyssnar bara på 127.0.0.1.
- [x] Modellval efter arbetsminne, AVX2 och ledigt utrymme: qwen3.5 för skriva och bilder, qwen2.5-coder för kod. `tests/test_ai.py`.
- [x] AI-fönstret (Super + A) med Skriva, Kod och Bild, strömmande svar, bifoga, dra in eller klistra in bild, hämta modell med förlopp.
- [x] Inställningar → AI: datorn, nivå, val av modell, hämta och ta bort.
- [x] `klart-ai` i terminalen. Sökning på Hugging Face efter GGUF som ryms är förberedd (`klart-ai hf`).
- [x] CI hämtar qwen3.5:0.8b och qwen2.5-coder:0.5b och får svar på text, bild och kod, även i fönstret under Labwc.
- [ ] Mät svarstid på HP Pavilion, FX 8350 och iMac 27.
- [ ] Prova Vulkan (`OLLAMA_VULKAN=1`) på AMD- och Intel-grafik.

## 24. 0.5 Alfa 13 · Anteckningar

- [x] KLART Anteckningar: anteckningsböcker, avsnitt som flikar och sidor som Markdown-filer i `~/Anteckningar`. Zim är borttaget och får inte finnas i ISO:n.
- [x] Formatering syns direkt: rubriker, fet, kursiv, kod, citat, länkar och bockrutor som klickas i. Listor fortsätter med Enter, Tab drar in.
- [x] Bilder klistras in med Ctrl + V, sparas i avsnittets `.bilder` och visas i sidan.
- [x] Autosparning helt eller inte alls. Ctrl + F söker i all text, Super + Mellanslag hittar sidor och öppnar dem i Anteckningar. `tests/test_notes.py`.
- [x] Wayland-provet: Super + N, ny sida, lista som fortsätter, bockruta och sparad fil.
- [ ] Prova med många sidor och stora bilder på riktig dator.

## 25. 0.5 Alfa 14 · Ljust, mörkt och läsläge

- [x] Ljust och mörkt efter klockan (07.00 och 19.00 som standard, går att ändra), alltid ljust eller alltid mörkt. Kontrolleras varje minut. `tests/test_daylight.py`.
- [x] Fönsterlister och menyer i Labwc följer med via `~/.config/labwc/themerc-override` och `labwc --reconfigure`. Systemfilen är samma ljusa tema, genererat från paletten.
- [x] Anteckningar och AI byter färger direkt. GTK-inställningar och Geany följer med för program som startas därefter.
- [x] Läsläge med wlsunset: när det är mörkt, alltid eller av, i fyra styrkor.
- [x] Super + Mellanslag: Mörkt läge, Ljust läge, Ljust och mörkt efter klockan, Läsläge.
- [x] Wayland-provet byter till mörkt från sökningen och kontrollerar Anteckningar, GTK-inställningar och Labwc-temat.
- [ ] Prova läsläget på riktig skärm (HP Pavilion, iMac 27).

## 26. 0.5 Alfa 15 · Start och minne

- [x] Startloggen i installationsprovet visar de långsammaste tjänsterna och kedjan till skrivbordet (`BOOT`-rader).
- [x] Starten väntar inte på nätverket (NetworkManager-wait-online och ifupdown av).
- [x] avahi, CUPS, udisks2 och blueman-mechanism startar vid behov via socket eller D-Bus. cups-browsed, grub-common och e2scrub_reap startar inte. check-iso kontrollerar det.
- [x] ModemManager hålls ute ur ISO:n. Journalen är högst 48 MB i minnet och 200 MB på disk.
- [x] Skrivbordsprocessen laddar Utforskaren och inställningarna först när ett fönster öppnas.
- [x] `klart` byter till fönstrets program (exec) i stället för att vänta bredvid det: 18 MB mindre per KLART-fönster.
- [x] Startmenyn visas i 2 sekunder i stället för 5. grub-common är maskerad.
- [ ] Mål: under 25 s från kärna till skrivbord och under 400 MiB i vila, i installationsprovet och på HP Pavilion.

## 27. 0.5 Alfa 16 · Installationsprogram

- [x] Installera KLART OS: fem steg på svenska, disklista med orsak när en disk inte går att välja, förslag på användarnamn och datornamn, region med Svenska förvalt.
- [x] Tydlig varning med diskens innehåll. Knappen Radera disken och installera kräver ett kryss. Root-delen kontrollerar allt igen och kräver bekräftad disk.
- [x] Lösenordet går bara via standard in, aldrig på disk eller kommandorad. Loggen visar inte lösenordshashar.
- [x] GPT med BIOS-boot, EFI och ext4. GRUB för både BIOS och UEFI (även flyttbar EFI-sökväg). Kärnuppdateringar förnyar startmenyn.
- [x] Livepaket tas bort, initramfs görs om, seriekonsol följer med. `tests/test_installer.py`.
- [x] Fönstret provas sida för sida med falsk disk och falsk root-del (`tests/installer_probe.py`).
- [x] CI installerar med KLART:s program i QEMU, BIOS och UEFI, och startar det installerade skrivbordet.
- [ ] Installera på HP Pavilion.
- [x] KLART LUFT: Wayfire med frostat glas bakom KLART:s fönster, sök och Alt + Tab; Labwc som reserv utan grafik; `klart glas`; inställningarna Frostat glas och Låt bakgrunden färga fönstren.
- [x] GTK-fönsterlister under Wayfire: titel i mitten, minimera, maximera, stäng till höger, svartvita.
- [x] GTK 4/libadwaita (spelbiblioteket) i KLART:s färger, ljust och mörkt.
- [x] Utforskaren: rutnät med KLART:s egna mapp- och filbilder, dämpade och följer ljust/mörkt. Mer → Visa som lista byter, markeringen följer med.
- [x] Utforskaren enligt mockupen (KLART_OS_Utforskaren_Mockups.pdf): sex systemmappar som höga kort med färgad mapp och tunn symbol, Hämtade filer och Skrivbord bland egna mappar, foton som stående kort beskurna från mitten. `tests/test_icons.py` (Mockup).
- [x] Ingen Skrivbord-mapp: en tom tas bort och XDG pekas på hemmappen, en med filer lämnas orörd. Sidopanelen i Hem visar inte mappar som redan är kort. `tests/test_icons.py` (Desktop), `tests/gui_probe.py`.
- [ ] Prova mockupens Utforskare i ljust och mörkt läge på riktig dator och jämför med PDF:en.
- [x] Klockan ställs efter nätet med systemd-timesyncd (i ISO:n och som beroende till klart-desktop). Utan den gick gamla HP:ns klocka fel och Firefox vägrade HTTPS. `tests/test_desktop_deb.py`.
- [ ] Prova på HP:n att klockan blir rätt och att Firefox öppnar HTTPS-sidor.
- [x] Alt + Tab: raden stannar så länge Alt hålls nere och fönstret byts när Alt släpps, som i Windows. Esc behåller fönstret, piltangenter flyttar. Ett snabbt tryck byter direkt.
- [ ] Secure Boot (shim).
- [x] Krypterad disk som val i KLART:s installation: LUKS2, växlingsfilen med i den, frågan vid start i KLART:s färger på valt språk och tangentbord, och en kontroll att startfilen kan öppna disken innan installationen säger klart. `desktop/installer.py`, `tests/test_installer.py`, `tests/crypt_probe.py`, `scripts/install-smoke --encrypt` på BIOS och UEFI.
- [x] Textskärmen har datorns tangentbord. Före det kunde ett lösenord med å, ä, ö eller bindestreck inte skrivas vid inloggningen efter KLART:s installation, bara i låsskärmen. `console-setup` och `kbd` i ISO:n, `install-smoke --klart` skriver ett sådant lösenord.
- [ ] Prova krypterad disk på en riktig dator: frågan syns, tangentbordet fungerar, och tiden från rätt lösenord till inloggningen.

## 28. 0.5 Alfa 17 · Programbutik, VSCodium, engelska, Datorns hälsa och KLART Terminal

- [x] Program i Utforskaren: kategorier efter .desktop-filernas Categories, rubrik per kategori, sökning på svenska och engelska, Foot-hjälparna dolda. `tests/test_catalog.py`.
- [x] Butik i samma lista: 13 program från Debian 13 main, ett per uppgift. apt körs i Foot med `--no-remove` och frågar själv innan. Namnen går som argument, aldrig in i skriptet. `tests/test_catalog.py`.
- [x] VSCodium ersätter Geany: officiella paketet med fast SHA-256 i `packaging/VSCODIUM`, temat KLART Dag/Natt som inbyggt tillägg, inställningar som följer ljust och mörkt utan att röra egna val. Geany får inte finnas i ISO:n. `tests/test_programs.py`.
- [x] Engelska: `desktop/lang.py` och `desktop/en.json`, valet Språk under System (Language på engelska), flikarna byggs om i samma fönster. Alla fasta texter i Utforskaren, Program, Papperskorg och Inställningar har engelsk text. `tests/test_lang.py`, `tests/gui_probe.py`.
- [x] Finputs: AI-fönstret säger ett startfel en gång, Inställningar → Program listar inte programmen en gång till, ingen dubbel förhandsvisning av bakgrunden.
- [x] Mockups för Spel, AI och Utforskaren: emu får namngivna CSS-klasser (edtau/emu `klart-luft`), KLART:s GTK 4-stil ger listan utan kort och siffror och emulatormenyn bara på raden som används, frostat glas bakom spelbiblioteket. AI: centrerade flikar, stora kort med glyfer, fältet ”Vad vill du göra?”. Utforskaren: tunna glyfer i sidopanelen, namnen under korten. `tests/test_palette.py`, `tests/test_icons.py`.
- [x] Förfinade mockups: brödsmulor (Hem › Dokument) i stället för sökvägen, flikraden bara med två flikar, rubriken Utforskaren i sidopanelen, lugna neutrala kort; AI med kort i rad och skicka-pil; spelbiblioteket med rubrik, meny och tunna linjer; luftigare sök. Inga rundade hörn, och KLART står bara där namnet behövs. `tests/test_crumbs.py`, `tests/test_icons.py`, `tests/test_palette.py`.
- [x] Hem som i den första mockupen: systemmapparna som fyrkantiga kort i var sin diskret färg med en tunn symbol, och sidopanelen är densamma överallt, också i Hem. `tests/test_icons.py`, `tests/gui_probe.py`.
- [x] ISO:n i en fil: SciPy (och C-kompilatorn den rekommenderar), en engelsk talmodell, Samba-klienten och yt-dlp stängs ute vid bygget, 393 MiB installerat och 132 MB ISO. publish-iso delar bara en ISO som inte ryms. Programmen kan fortfarande installeras med apt. `tests/test_live.py`, `tests/test_iso_release.py`, `scripts/check-iso`.
- [x] KLART LUFT, andra varvet: spelbeskedet är ett eget fönster med rubrik, radbruten text, kommandot i en egen rad som kopieras och Installera via butikens hjälpare (också på engelska); Utforskaren använder samma ord i sidopanelen, på korten, i brödsmulorna och på fliken, Hämtade filer heter så även i Hem, mer luft över Mappar och ett lätt sökfält; Hem överst i Inställningar och Program; Program utan siffror vid kategorierna, tydlig aktiv kategori och högst två rader text; VSCodium utan egen blå och utan rutor kring å, ä och ö; raka hörn i fönsterlister och i andra GTK-program. `tests/test_retro.py`, `tests/gui_probe.py`, `tests/test_programs.py`.
- [x] KLART LUFT, nästa nivå: Lås och Stäng av längst ned i varje sidopanel; sökningen, strömmenyn, AI, filindexet och felmeddelandena på engelska (språktestet täcker nu alla moduler); AI läser bifogade dokument (text, Writer, Word, PDF); spelbiblioteket hämtar och startar spel direkt från Aminet och GitHub och packar upp zip och lha; mjukare glas (kawase 2 × 1,2, fönster 0,91/0,87, läsytor 0,97), en dämpad sjöblå accent, nästan färglösa systemmappsytor, mer luft i Utforskaren med Projekt och Spel i sidopanelen, spelbeskedet som en mening och en knapp, AI börjar med en lugn fråga. `tests/test_ai.py`, `tests/ai_session.py`, `tests/test_lang.py`, `tests/gui_probe.py`, `vendor/emu/tests/test_unpack.py`.
- [ ] Prova butiken, VSCodium och engelska på HP:n.
- [x] Automatiska säkerhetsuppdateringar: unattended-upgrades med Debians säkerhetskällor, en gång om dygnet, ingen automatisk omstart, avstängt i livesystemet. Inställningar → System visar senaste körning och om omstart behövs. `tests/test_catalog.py` (SecurityUpdates).
- [x] Program installerar och tar bort i fönstret: `klart-program` via pkexec (lösenord en gång), bara butikens nycklar, apt får aldrig ta bort något vid installation och borttagning stoppas om apt vill ta mer än programmets egna paket. Förlopp i raden. `tests/test_catalog.py` (Helper).
- [x] Systemmappskorten har en svag symbol var, Inställningar har en reglage-glyf i stället för solen.
- [ ] Prova installera och ta bort GIMP på en installerad KLART och kontrollera KLART:s lösenordsfönster.
- [ ] Kontrollera att unattended-upgrades kör på en installerad dator efter ett dygn.
- [x] Datorns hälsa: kontroll utan root och nät, förslag med säkra knappar, rapport utan namn på personer, filer eller diskar, Fråga AI i en egen tråd med egna regler, prompt för Claude. `tests/test_health.py`, `tests/gui_probe.py`, `tests/ai_session.py`.
- [x] Rund knapp på Hem när något kan bli bättre, Dölj som minns tills något nytt dyker upp. `tests/test_health.py` (RoundButton), `tests/gui_probe.py`.
- [x] Firefox och Thunderbird i KLART:s utseende (userChrome.css och user.js per profil, båda paletterna, KLART:s titelrad). `tests/test_storethemes.py`.
- [x] Qt i KLART:s palett via qt5ct och qt6ct (OBS), GTK 4 utan libadwaita, MyPaint ljust/mörkt, mpv, Ristretto med tumbler. Skärmbilder i `tests/tour.sh` och `tests/store_tour.sh`.
- [x] KLART Terminal (GTK 3 + VTE): foots flaggor, flikar bara med två, tyst prompt, alla färger WCAG AA i ljust, --hold. Används av Super + T, sökningen, Utforskaren, Inställningar och butiken. `tests/test_terminal.py`, `tests/terminal_probe.py`.
- [x] Inkscape, Blender och Audacity utan välkomstfönster vid första starten. `tests/test_storethemes.py` (QuietFirstStart).
- [ ] Prova KLART Terminal och Datorns hälsa på HP:n: hur snabbt Super + T öppnar, Fråga AI med en modell på 2b eller större.

## 29. 0.5 Alfa 18 · Kortkommandon och AI som gör något

- [x] Kortkommandon: en flik i Utforskaren från sidopanelens fot, sökningen och Super + F1 (Wayfire och Labwc). Varje tangent som skrivbordet binder står på sidan, på svenska och engelska. `tests/test_shortcuts.py`, `tests/gui_probe.py`.
- [x] ? i sökningen frågar AI i en egen tråd, när fuzzel inte hittar något som matchar. `tests/test_shortcuts.py` (Requests), `tests/ai_session.py`.
- [x] Under svaret: Kopiera, Spara som fil, Ny anteckning, Öppna i VSCodium när svaret har kod. Filer skrivs aldrig över. `tests/test_shortcuts.py` (Actions), `tests/ai_session.py`.
- [x] Utforskaren: Sammanfatta med AI och Fråga AI om filen på dokument. `tests/ai_session.py`.
- [x] AI-fönstret visar processor eller grafik (Ollamas /api/ps) och token/s på två korta rader. `tests/test_shortcuts.py` (Place).
- [x] Utforskaren ryms på skärmen: Hems kort ber om högst en rad, fönstret öppnas 900 × 720 men aldrig större än skärmen, och alla rader i sidopanelen syns på 1280 × 800 (Program, Papperskorg, Inställningar, Kortkommandon, Lås, Stäng av). `tests/gui_probe.py`.
- [x] Alt + Tab-proven i QEMU och webbläsarlabbet mäter där fönstren täcker varandra, inte hela skärmen. `tests/test_smoke.py`.
- [ ] Prova på HP:n: ? i sökningen med en modell på 2b eller större, Öppna i VSCodium och Ny anteckning.

## 30. 0.5 Alfa 19 · Grafik och NPU, KLART:s namn, snabbvisning, terminalen, sökbara inställningar, första start

- [x] Grafik och NPU i Inställningar → AI: kort med namn från pci.ids och Vulkan, NPU:er (intel_vpu, amdxdna), Mät som väljer processor eller grafik (num_gpu 0), Använd grafikkortet. `klart-ai matt` med en riktig modell i CI. `tests/test_accel.py`, `.github/workflows/ai.yml`.
- [x] KLART:s namn och mening för varje program på ISO:n, på svenska och engelska; ISO-inventeringen stoppar om ett synligt program saknar namn. `tests/test_catalog.py`, `.github/workflows/inventory.yml`.
- [x] Snabbvisning (Mellanslag), skriv för att söka och Ctrl + Alt + T i Utforskaren. `tests/test_preview.py`, `tests/gui_probe.py`.
- [x] Terminalen: Ctrl + Shift + F, prick på klar bakgrundsflik, Förklara med AI, Ctrl + klick på sökväg. `tests/test_terminal.py`, `tests/terminal_probe.py`.
- [x] Inställningar: sök i alla avsnitt, punkt och Återställ för ändrade värden. `tests/gui_probe.py`.
- [x] Första start: blad med fem tangenter och Hämta AI-modell nu; GIMP (config-version, show-welcome-dialog) och OBS (FirstRun) utan välkomstfönster. `tests/test_shortcuts.py`, `tests/test_storethemes.py`, `tests/store_tour.sh`.
- [ ] Prova Mät på riktig hårdvara: Intel-grafik på HP:n, AMD eller NVIDIA (nouveau) på FX 8350, och en dator med NPU.

## 31. 0.5 Alfa 20 · KLART LUFT 2.0, färgteman efter hur du mår, Flutter

- [x] KLART LUFT 2.0: gemensamma mått (`desktop/design.py`), samlad rubrik i KLART:s fönster (`CombinedHeader`), sök och adress dolda tills de behövs, skriv för att söka i Program och Inställningar. `tests/test_design.py`, `tests/gui_probe.py`.
- [x] Färre linjer och knappar (KLART LUGNT): inga avdelare, kantlösa knappar, verktygsrader borta. `tests/test_design.py`, skärmbildsturen.
- [x] Förfining 3: sidopaneler exakt 184 px, fem textstorlekar (`design.TYPE`), subtilare glas, AI utan kort, Papperskorgen med skild radering och fråga. `tests/test_design.py`, `tests/gui_probe.py`.
- [x] Färgteman efter hur du mår, med forskningsunderlag, och temaväljare i två kolumner. `tests/test_palette.py`, `.github/workflows/themes.yml`.
- [x] Genomskinlig terminal som val. `tests/test_design.py` (Refinement3), skärmbildsturen.
- [x] Flutter och Dart: paket i Program, `klart-flutter` hämtar Flutter och Androids verktyg mot Googles kontrollsummor, ny app, signerat släpp, iOS via GitHub. `tests/test_flutter.py`, `.github/workflows/flutter.yml`.
- [x] Volym-, mikrofon- och ljusstyrketangenter i Wayfire och Labwc. `tests/test_shortcuts.py`, `tests/test_wayfire.py`.
- [x] Testlista för hårdvaruprovet i `~/Dokument/KLART-testlista.md`. `tests/test_live.py`.
- [ ] Prova på riktig hårdvara med testlistan: frostat glas i Wayfire, rubriken i helskärm, Flutter mot en telefon via USB, volym och ljusstyrka.

## 32. 0.5 Alfa 20 · Moderna teman och UX-rundan

- [x] Fyra moderna, ögonvänliga teman: Grafit, Pastell, Skymning och Skog, aldrig rent vitt eller svart, kontrast 7–15. `tests/test_palette.py`, `docs/FARGTEMAN.md`.
- [x] Språkraden följer språket och hittas på båda orden; Sök med kortare platshållare och ? på AI-raden; test mot felstavningen Datoms. `tests/test_lang.py`, `tests/test_shortcuts.py`, `tests/lang_probe.py`.
- [x] Skrivbord i Inställningar: Utseende först, en palettlista med ljus och mörk bild, Efter hur du mår som öppet förslag, Bakgrund och Fönstrens yta med förklaring; alltid mörka teman säger det. `tests/test_design.py`, `tests/gui_probe.py`.
- [x] Modellvalet först i Inställningar → AI, inom fönstret vid 1280 × 720. `tests/gui_probe.py`.
- [x] Rubriken upprepar inte fliken eller sidans namn (Utforskaren med flikar, Anteckningar). `tests/test_design.py`, `tests/gui_probe.py`.
- [x] Tydligare aktivt fönster: djupare skugga, inaktiva fönsters rubrik i panelens ton (GTK och Labwc). `tests/test_palette.py`.
- [x] Kontrastvakt: frostat glas och genomskinlig terminal blir bara så genomskinliga som bakgrundsbilden tillåter för WCAG AA. `tests/test_palette.py`.
- [x] AI-fel med Försök igen, Öppna AI-inställningar och Visa logg; Hämta finns kvar för en saknad modell. `tests/test_design.py`.
- [x] Radera för alltid: stillsamt Avbryt till vänster, röd knapp ensam till höger, Enter betyder Avbryt. `tests/test_design.py`, skärmbilden 45-papperskorg-radera.
- [x] Tunt KLART-skal för Qt (QSS ur `palette.py` och `design.py`); Debians råa systemverktyg sist i System och märkta; Qt-färger dolt. `tests/test_storethemes.py`, `tests/test_catalog.py`.
- [x] Skärmbildsprovet kontrollerar 1280 × 720 och att mörka vyer är mörka. `scripts/check-photos`, `tests/test_check_photos.py`.
- [x] Små fönster utan egen titelrad: Välkomstbladet, spelbeskedet och Snabbvisning har bara ×, Radera för alltid och frågorna ingen knapp alls; lika i Wayfire och Labwc. `tests/test_quiet_titlebar.py`, `tests/gui_probe.py`.
- [x] Inställningar → AI: Hämta först när Ollama sagt att modellen saknas, förloppslinjen bara under hämtningen; utan Ollama ingen Hämta. `tests/gui_probe.py`.
- [x] Klockslag följer språket: 07.00 på svenska, 07:00 på engelska, i Ljust från, Mörkt från och raden under. `tests/test_daylight.py`.
- [x] Papperskorgen visar Enter Återställ · Delete Radera för alltid bara när något är markerat, inte när den är tom. `tests/gui_probe.py`.
- [x] Snabbvisning efter innehållet: korta texter och små bilder får ett mindre fönster, filmer, PDF:er och stora bilder som förut; ← → behåller storleken och passar in nästa fil. `tests/test_preview.py`, `tests/gui_probe.py`.
- [x] Provpaket utan C-kompilator: KLART Flows installerade motor används om den byggts av samma flow.c, annars byggs paketet utan Flow och butiken visar det inte. `tests/test_flow.py`.
- [x] KLART Flow i `make lint`, en sats per rad, samma ljud som förut. `tests/test_flow.py`.
- [x] KLART Flow vilar när musiken är pausad: ljudtråden väntar och klockan går bara medan den spelar; Spara WAV visar storleken och vägrar när disken inte räcker. `tests/test_flow.py`, `tests/flow_probe.py`.
- [x] Språkprovet läser KLART Flow i alla lägen och underkänner ett fönster som inte kunde öppnas; klart logg på skrivbordets språk och utan bytes från en krasch. `tests/lang_probe.py`, `tests/test_klart_logg.py`.
- [x] Ett nytt språk är en fil: `desktop/<kod>.json` med namn, locale, gettext, decimaltecken och klockslag; språkvalet, installeraren, Labwcs meny, sessionen, klart-update och språkprovet hittar den. `docs/SPRAK.md`, `tests/test_sprak.py`.
- [x] Anteckningar och AI öppnas i skrivbordets egen process, som Utforskaren; egna program bara när inget skrivbord svarar. `tests/test_workspace.py`, `tests/open_bench.py`.
- [x] Flikraden växer inte av sig själv: Inställningar, Program, Papperskorg och Kortkommandon delar en flik; Ctrl + klick ger en egen. `tests/gui_probe.py`.
- [x] KLART Flow med ett reglage i taget: läge, Spela och volym syns, musikens reglage, textrutan och Grundvärden bakom Finjustera, som minns sitt läge. `tests/flow_probe.py`.
- [x] QEMU-provet väntar tills skrivbordet står still efter inloggningen, och längre utan KVM, i stället för fasta 32 + 90 sekunder. `tests/test_install.py`.
- [x] Kom igång finns i skrivbordets meny, i Sök (även "hjälp") och i Kortkommandon; bladet räknas som sett först när det stängs. `tests/test_kom_igang.py`, `tests/gui.sh`.
- [x] Flutter: Androids plattform och byggverktyg i klart-flutter installera; Chromium kommer med Flutter (och finns i Program) och Flutter, VSCodium och sessionen vet var den är. `tests/test_flutter.py`. Prova `flutter doctor` på riktig hårdvara.
- [x] Program: Installera startar bara en gång. Knappen, ett klick på raden, Enter och en lista som byggs om gör inget förrän hjälparen eller terminalen är klar. `tests/gui_probe.py`.
- [x] Skärmar i KLART: Inställningar → Bildskärm ställer in upplösning, och med flera skärmar skala, placering och påslagen, via wlr-randr; går tillbaka efter 15 s om det inte behålls; sparas för Wayfire och Labwc. Ersätter wdisplays. `tests/test_screens.py`. Prova med en andra skärm på riktig hårdvara.
- [x] Wi-Fi i KLART: Inställningar → Nätverk visar näten med styrka, ansluter med ett klick, frågar efter lösenordet i KLARTs eget fält (till nmcli via stdin) och har Glöm. Ersätter nmtui. `tests/test_wifi.py`. Prova på riktig hårdvara med Wi-Fi.
- [x] Felisolering som lär sig: efter ett fel i skrivbordet med Anteckningar eller AI öppna i det öppnas de som egna program tills KLART uppdateras; Inställningar → Fönster → Som egna program gör det alltid. `tests/test_vakt.py`, `tests/gui.sh`.
- [x] Skrivbordet startar om sig självt efter ett fel (klart-vakt), högst tre gånger i minuten; Anteckningar och AI öppnas igen; Datorns hälsa säger det med Visa logg. `tests/test_vakt.py`, `tests/gui.sh`.
- [x] Femton bakgrundspaket som följer dygnet, ett för varje färgtema: gryning, dag, kväll och natt vid samma klockslag som ljust och mörkt, och Följ färgtemat i Inställningar → Skrivbord. `scripts/make-wallpaper-packs`, `tests/test_wallpapers.py`, `tests/test_daylight.py`, `tests/gui_probe.py`.
- [x] Fönstrens ton och kontrastvakten läser paketens färger ur en färdig lista, så inget fönster avkodar bakgrundsbilden. `tests/test_wallpapers.py`.
- [x] Maximerat på en stor skärm blir ett ark i mitten med dis runt om, större text och samlade rader; Super + F fyller skärmen och en laptop påverkas inte. `desktop/widgets.py` (Sheet, Column), `tests/big_screen_probe.py`, `tests/test_design.py`.
- [x] Maximera en gång till på en stor skärm fyller hela skärmen, en tredje gång går tillbaka; dubbelklick på rubriken likaså, och dubbelklick på knappen fyller direkt. `desktop/widgets.py` (Sheet, CombinedHeader), `tests/big_screen_probe.py`.
- [x] Ett maximerat fönster förblir maximerat, som ark eller fyllt, när färgtemat byts. `tests/big_screen_probe.py`.
- [x] Ett fönster står kvar där det är när färgtema, språk eller något annat ändras, i Labwc och Wayfire. Ett nytt färgtema behåller också rullningen, det som är markerat och Bakåt. `desktop/explorer.py` (recolour, translate), `tests/stay_probe.py`.
- [x] Ett val i Inställningar lämnar sidan där den var, med tangentbordet på samma val. `desktop/settingspage.py` (again), `tests/gui_probe.py`.
- [x] Anteckningar och AI följer ljust och mörkt medan de är öppna, och AI-fönstret stoppar inte klockan. `tests/gui_probe.py`.
- [x] Skrivbordet behåller inte bakgrundsbilden när den är ritad: 82 till 53 MiB i vila i 2560 × 1440 och 176 till 75 på 4K med 150 %. `tests/memory_probe.py`.
- [x] Stängda fönster lämnar minnet, städade i huvudtråden. GTK:s set_..._func får metoder genom `widgets.loosely`. `tests/memory_probe.py`.
- [x] Inställningar byggs en gång när sidan öppnas. `tests/memory_probe.py`.
- [x] Stora mappar: 5 000 filer stoppar rutnätet 0,35 s i stället för 1,3 och listan 0,1 i stället för 0,4. `desktop/folder.py` (Files), `tests/folder_probe.py`.
- [x] Miniatyrer tar 69 KiB i stället för 152, en flik behåller högst 400, och minnet lämnas tillbaka när fönstret stängs, också det som lästs i trådar (one_heap). `tests/folder_probe.py`.
- [x] `klart` ber skrivbordet öppna fönstret innan resten av Python laddas: KLART:s fönster kommer 18 ms tidigare. `tests/test_workspace.py`, `tests/open_bench.py`.
- [x] Bakgrundsbildens färger räknas ut en gång per bild och sparas till nästa program: Terminal startar 80 ms snabbare med en bild som inte hör till ett paket. `tests/test_wallpapers.py`, `tests/memory_probe.py`.
- [x] Inställningars avsnitt, mappsidans delar och Utforskarens tangenter har egna metoder och tabeller i stället för tre långa funktioner.
- [x] Logga ut finns i Ström, i Wayfire som i Labwc. Varje fönster ombeds stänga först, och ett som frågar om att spara stannar utloggningen. `tests/test_leave.py`, `tests/logout.sh` (en riktig session på Wayfire).
- [x] Inställningar → Fönster har Alt + Tab och Fönstrens yta, och Sök hittar KLART:s alla avsnitt, språk, Datorns hälsa, Program och Papperskorg. `tests/test_sok_installningar.py`.
- [x] Högerklicksmenyerna i Anteckningar och Terminal nås med menytangenten, i Anteckningar också med Shift + F10, och Esc går mellan texten och sidlistan. En stängd meny lämnar minnet (100 kB per högerklick). `tests/menu_probe.py`.
- [x] Kompakta rader ändrar en öppen mapp genast. `tests/menu_probe.py`.
- [x] Anteckningar sparar på alla språk (på engelska sparades ingenting), och en sida som inte kan sparas lämnas inte utan en fråga. `tests/notes_probe.py`.
- [x] Anteckningar formaterar bara raderna som ändrats: 8 % av processorn i stället för 66 när man skriver i en sida på 3 000 rader. Sidbyte 6 ms i stället för 55. `tests/notes_probe.py` (400 slumpade ändringar mot hela sidans formatering).
- [x] Sökningen i Inställningar bygger raderna en gång, inte för varje bokstav (68 ms till under 1), och Debians paketlista läses bara när den ändrats.
- [x] Ett AI-svar följs bara när slutet syns, så att det går att läsa längre upp medan det kommer. `tests/ai_probe.py`.
- [x] Regeln för frostat glas går att läsa för Wayfire: bara KLART:s fönster får glas, och runt andra program suddas inget ut. `tests/logout.sh`.
- [x] Program visar alla program på datorn på en gång, utan att rulla, i ett nytt fönster och på en stor skärm, och börjar alltid där. Anteckningar och AI är med. `tests/program_probe.py`, `tests/test_catalog.py`.
- [x] KLART frågar själv efter lösenordet (polkit): `desktop/auth.py` och `desktop/authwindow.py`. lxpolkit startas bara om det inte går. `tests/test_auth.py`, `tests/auth_probe.py` (riktig polkit och PAM).
- [x] Datorn heter KLART OS i startmenyn, vid inloggningen, i os-release och i gränssnittet; säkerhetsuppdateringarna hittar som förut. `tests/test_namn.py`, `.github/workflows/desktop.yml`.
- [ ] Den avancerade installationen har kvar Debians namn och logotyp.
- [x] En egen fönstermeny vid högerklick på rubriken under Wayfire, i KLART:s fönster. `tests/menu_probe.py`, `tests/logout.sh`.
- [x] Utforskaren: Öppna med … (en gång eller alltid, och när inget program öppnar filen), Snabbvisning och Sortera i menyerna. Ordningen gäller rutnätet och listan och kommer ihåg till nästa fönster; Sida 2 före Sida 10, och å, ä, ö sist. `tests/menu_probe.py`, `tests/test_workspace.py`.
- [x] Anteckningsböcker byter namn och tas bort från bokens namn, med mus och tangentbord. `tests/menu_probe.py`.
- [x] Inställningar har åtta avsnitt utan dubbletter: Program, Efter hur du mår, Lås, Ström och det ena Bluetooth är borta. Skrivbordets meny har Snabbanteckning och Kortkommandon.
- [x] KLART har en egen Sök i skrivbordets process: rätt svar överst för 105 av 105 sökningar i facit, mot 76 med fuzzel, och panelen syns efter omkring 20 ms i stället för 168. Hittar mappar, utan prickar, med ett skrivfel och på andra ord (word, excel). `desktop/search.py`, `desktop/searchwindow.py`, `tests/test_search.py`, `tests/search_truth.py`, `tests/sok_probe.py`. fuzzel finns i reserv, `tests/fuzzel_truth.py`.
- [x] Filindexet läser bara om mappen där ett namn ändrats: skrivbordet står stilla 0 ms i stället för 68 med 3 000 mappar. `tests/test_index.py` (Update).
- [x] Sök går till en fil som redan är öppen i stället för att öppna den igen. `desktop/windows.py` (titled), `tests/test_search.py` (OpenWindows), `tests/sok_probe.py`.
- [x] Fortsätt: `fortsätt` i Sök öppnar det senaste projektets filer igen. `desktop/projects.py`, `tests/test_projects.py`, `tests/sok_probe.py`.
- [ ] Prova på riktig hårdvara: Fortsätt med Writer och VSCodium.
- [ ] Prova på riktig hårdvara: Sök med frostat glas i Wayfire, två skärmar, och `klart matning` före och efter.
- [ ] Prova på riktig hårdvara: Logga ut med osparat arbete i LibreOffice och VSCodium.
- [ ] Prova på riktig hårdvara: en mapp med många foton och `klart matning` före och efter.
- [ ] Prova arket på den riktiga 32-tumsskärmen: diset med frostat glas i Wayfire, textens storlek, två skärmar.
- [ ] Prova bakgrundspaketen på riktig hårdvara: ett helt dygn, frostat glas mot ljusa och mörka bilder, två skärmar.
- [ ] Prova på riktig hårdvara: kontrastvakten med frostat glas i Wayfire, det aktiva fönstret, Super + Escape och spelbibliotekets knappar.
- [x] Alla fönster går att läsa i alla färgteman: varje ord mäts i 27 lägen, i vila, under pekaren och valt. `tests/readable_probe.py`, `.github/workflows/themes.yml`, `tests/test_palette.py`.
- [x] Andra program i temats färger: LibreOffice med symboler som syns i mörkt, Ljud (GTK 4), Skrivare, Pitivi, bildskärmar och VSCodium. `tests/office_probe.py`, `tests/program_themes.sh`, `tests/test_programs.py`.
- [x] Långa filnamn på två rader i rutnätet, kortkommandon i en egen spalt i menyerna, besked i KLART:s egna fönster, och rityta i Pencil2D från första start. `tests/test_icons.py`, `tests/test_quiet_titlebar.py`, `tests/test_storethemes.py`.
- [x] Datorn låses innan den somnar, och släcks och låses när ingen är där. `desktop/rest.py`, `tests/test_rest.py`, `tests/rest_probe.py` (Labwc i `gui.sh`, Wayfire i `wayfire-probe.yml`).
- [ ] Prova på en riktig laptop: stäng locket, öppna det och lås upp. Lämna datorn tio minuter och väck den med tangentbordet.
- [x] Besked när batteriet är lågt, och aldrig annars; vila vid 3 % så att arbetet finns kvar; nivån i Sök, Ström och Datorns hälsa. `desktop/battery.py`, `desktop/notice.py`, `tests/test_battery.py`, `tests/battery_probe.py`.
- [x] Volym, mikrofon och ljusstyrka syns kort när tangenterna ändrar dem, och aldrig annars. `desktop/level.py`, `desktop/notice.py`, `tests/test_level.py`, `tests/level_probe.py`.
- [x] En laptop som glöms på batteri somnar efter tio lugna minuter i mörker, och en dator som väcks av något annat än en människa släcks igen. `desktop/forgotten.py`, `tests/test_forgotten.py`, `tests/rest_probe.py`.
- [x] Minnet komprimeras (`zswap` i kärnan) innan något skrivs till växlingsfilen. Uppmätt med 4 GB och 5 GB program: på hårddisk tog vart tionde programbyte över 16 s och tar nu över 0,03 s; på SSD samma tid men inga skrivningar. `packaging/klart-minne.conf`, `tests/swap_probe.py`, `swap-probe.yml`.
- [ ] Prova på en riktig laptop: dra ur laddaren, sök `batteri`, och låt batteriet gå ned till 15 % och 5 %.
- [x] Pekplattan vilar medan man skriver (Wayfires standard är tvärtom), och två val på datorer med pekplatta. `desktop/wayfire.py`, `desktop/entries.py`, `tests/test_wayfire.py`.
- [ ] Prova på en riktig laptop: skriv med handflatan på pekplattan, och byt rullriktning i Inställningar.
- [x] Lugnare fönster: alla rader i Inställningar 40 px och från samma kant (de var 35, 40, 50 och 51), ett rutnät på Hem, varje namn en gång när det finns flikar, tangenter utan lådor, ingen tom fot under en tom papperskorg, och program med namnet folk känner. `tests/rhythm_probe.py`.
- [x] Inställningar → Skrivbord har ett val för bakgrunden (följer färgtemat, en plats, en bild eller enfärgad) och visar bara de bilder valet handlar om: 22 reglage i stället för 43. `tests/test_design.py`, `tests/gui_probe.py`.
- [x] Fönstrens tangenter går raka vägen till skrivbordet, och en terminal till öppnas av den som är igång. Uppmätt i `open.yml`. `tests/open_bench.py`, `tests/terminal_probe.py`.
- [x] Ström, dess fråga och menyn på Super + Esc kommer i Söks panel, med fuzzel i reserv. `desktop/power.py`, `tests/sok_probe.py`, `tests/logout.sh`.
- [x] Kortkommandon ett avsnitt i taget, högst 20 rader, med en sökning i alla. `desktop/keyspage.py`, `tests/gui_probe.py`.
- [x] Flikarna står i rubrikraden i Utforskaren och Terminal, även i smala fönster. `desktop/tabstrip.py`, `tests/tabs_probe.py`.
- [x] Stäng av och Starta om frågar fönstren först, som Logga ut, och säger vilket som är kvar. Vänteläge frågar inte. `desktop/power.py`, `tests/sok_probe.py`, `tests/test_leave.py`.
- [x] Inställningar → Filer och AI säger varje sak en gång och ryms utan att rulla. Mapparna syns bara när filnamn söks. `desktop/settingspage.py`, `desktop/aisettings.py`.
- [x] Program bygger sin lista först när den behövs: uppmätt 86 ms före och 55 ms efter, på samma dator. `desktop/programspage.py`.
- [x] Rubriken är 44 px i alla flikar, så att sidan inte hoppar när man byter. `tests/rhythm_probe.py`.
- [x] Papperskorgen har sina val för det markerade i ord under listan, en gång. `desktop/trashpage.py`, `tests/test_design.py`.
- [x] Menyn på Super + Esc visas hel, så att Ström syns, på skärmar från 720 px. `desktop/searchwindow.py`, `tests/sok_probe.py`.
- [x] AI-modeller: en butik för lokala modeller, flera hämtade samtidigt, sökning på Hugging Face, och ett eget val för varje läge i AI-fönstret. `desktop/models.py`, `desktop/modelspage.py`, `tests/test_models.py`, `tests/models_probe.py`.
- [x] Sök förstår vardagliga ord (skärm, ström, byt bakgrund) och sätter aldrig avstängning först av vana. `desktop/entries.py`, `tests/test_search.py`.
- [x] Första starten har en knapp, Öppna Sök, med tangentbordet i sökningen från första bokstaven. En AI-modell erbjuds först när AI används och ingen passande finns. `desktop/welcome.py`, `tests/sok_probe.py`, `tests/test_models.py`.
- [x] Sidofälten är ord från samma kant, och bara Hem har en symbol, i alla sex sidorna. Utforskaren öppnas på 30 ms i stället för 39, uppmätt på samma dator. `desktop/widgets.py`, `tests/rhythm_probe.py`.
- [x] + även med en flik, och inga avklippta bokstäver i rubriken vid 380, 400 och 900 px. `desktop/tabstrip.py`, `tests/tabs_probe.py`.
- [x] KLART på engelska: välkomstbladet byter språk med ett ord, Sök förstår engelska vardagsord, AI:n får sina instruktioner på engelska och KLART-hjälpen hittar tangenter och inställningar på engelska. Språkprovet öppnar också AI-modeller, Ström och smala fönster. `tests/lang_probe.py`, `tests/test_search.py`, `tests/test_expert.py`, `ai.yml`.
- [ ] Fem personer som inte sett KLART förut provar tre uppgifter utan ledtrådar: öppna Utforskaren, göra texten större och öppna två mappar i samma fönster med musen. Inte gjort.
- [x] Bilder och musik görs på datorn: FLUX.2 klein och ACE-Step i modellbutiken, AI-fönstret (Bild och Musik) och `klart-ai skapa`. Tid och storlek sägs före hämtningen, bilden syns medan den växer, Esc stoppar, filerna kontrolleras mot sina summor och hämtningen fortsätter där den bröts. `desktop/create.py`, `desktop/aimake.py`, `tests/test_create.py`, `tests/make_probe.py`, `skapa.yml`.
- [ ] Bilder och musik med ett riktigt grafikkort. Vägen genom Vulkan är bara provad med Mesas processordrivrutin.
- [x] Boken: en hel bok rättas av den lokala AI:n i timmar och på egen hand, med paus, omstart och förslag som besvaras från tangentbordet. Originalet rörs aldrig. `desktop/proof.py`, `manuscript.py`, `bookjob.py`, `bookapp.py`, `tests/test_book.py`, `tests/book_probe.py`. LibreOffice själv godkänner och avvisar ändringarna i `tests/tracked_trial.py`, riktiga modeller mäts i `tests/book_trial.py`.
- [ ] Boken på en riktig dator över en natt, med en riktig bok.
- [x] Ollama genom den signerade uppdateringen: hämtas bara när den är nyare, väntar medan AI:n arbetar, provas innan den tas i bruk och går tillbaka av sig själv om den inte svarar. Skrivbordets uppdateringar berörs inte. `tests/recovery.sh` (med riktiga Ollama), `tests/test_update.py`.
- [ ] Ollama uppdaterad genom kanalen på en riktig dator. Går först när `packaging/OLLAMA` får en ny version.
- [x] Prova datorn: KLART öppnar sina fönster, mäter, tar bilder, ber om riktiga tangenter och skriver en PDF och en ifylld testlista. Egen tom hemmapp, inget av användarens syns. `desktop/selftest.py`, `selftestapp.py`, `selftestpdf.py`, `tests/test_selftest.py`, `tests/selftest_probe.py`, `prov.yml` (Wayfire med frostat glas och ljud).
- [x] Prova datorn på en riktig dator, den del datorn gör själv: 33 av 33 på en AMD FX-8350 med GTX 760, 2560 × 1440, den 1 januari 2027 (bygge 356).
- [ ] Prova datorn på en riktig dator, delen med tangenter, ljud, ljustangenter och viloläge.
- [x] Dra och släpp i Utforskaren, som saknades helt: mellan mappar, till sidopanelen, sökvägen, flikar, Papperskorgen och terminalen, och till och från andra program. Flera markerade följer med, Ctrl kopierar, Ctrl + Z ångrar, och systemmapparna kopieras men flyttas aldrig. Provat med en riktig mus på Wayfire och Labwc. `desktop/dragging.py`, `desktop/pointer.py`, `tests/drag_probe.py`, `tests/test_dragging.py`.
- [ ] Dra och släpp på en riktig dator, och till Firefox.
- [x] Program: en hårlinje framför varje program skiljer dem åt. `desktop/klart.css`, `docs/DESIGN.md`.
- [x] Unity Hub från Unitys eget arkiv, med nyckeln i KLART och bara det paketet därifrån, och Unity Spark i Chromium med WebGPU. Installerat, öppnat och borttaget på Debian 13 i `unity.yml`. `packaging/unity`, `packaging/spark`, `docs/UNITY.md`.
- [ ] Unity med inloggning och ett riktigt grafikkort, och Unity Spark med inbjudan.
- [x] Låtar som MIDI: en hel låt i noter av en beskrivning, och trummor till en egen MIDI-låt, i AI-fönstret (Musik → Som MIDI, Bifoga MIDI) och `klart-ai skapa midi` och `trummor`. Ett spår per instrument i format 1, originalet rörs aldrig, och KLART spelar låten själv. Provat med egna och 20 främmande MIDI-filer, mot biblioteket mido och i LMMS 1.2.2. `desktop/tune.py`, `compose.py`, `drummer.py`, `groove.py`, `midi.py`, `midisound.py`, `tests/test_tune.py`, `tests/make_probe.py`.
- [x] LMMS i programbutiken, med ljud till MIDI-låtar och utan inställningsfönstret första gången. `desktop/catalog.py`, `desktop/storethemes.py`.
- [ ] Låtar som MIDI med en riktig språkmodell. Provet finns i `ai.yml` och körs när det kommer till `main`.
- [ ] MIDI-låtar öppnade i FL Studio och GarageBand. Formatet följer deras dokumentation, men ingen har provat.
- [x] KLART:s eget mörka läge vilar ögonen: text utan sken (11,8:1 mot 14,0 förut), rubrikrad och sidopanel som en yta, accenten bara där du är, tydligare ton för markerade filer och markerad text, och en dämpad sjö på natten. `desktop/palette.py`, `tests/test_palette.py`, `tests/test_wallpapers.py`.
- [ ] Prova det nya mörka läget på en riktig skärm en hel kväll, med frostat glas: syns raden du står på, och markerade filer, även på en äldre laptop?
- [x] GitHub visar vad KLART kan: README efter område med bilder ur koden, och historiken i `docs/HISTORIK.md`.
- [x] Varje utgåvas text börjar med vad som är nytt, ur historikens översta avsnitt. En ny Alfa utan eget avsnitt stoppar testerna. `scripts/publish-iso`, `tests/test_iso_release.py`.
- [x] Zip och tar packas upp bredvid sig själva när de öppnas, i Utforskaren, Sök och från andra program. Inget skrivs över, inget hamnar utanför mappen, och ett halvt arkiv lämnar inget efter sig. En kodredigerare som valts för arkiv får ge vika. `desktop/unpack.py`, `tests/test_unpack.py`, `tests/menu_probe.py`.
- [x] KLART:s tabell över vilket program som öppnar vad gäller också i Wayfire. Den hette bara `labwc-mimeapps.list` och lästes därför bara i reserven. `scripts/desktop-deb`, `tests/test_unpack.py`.
- [x] Alt + Tab stänger fönster: × på bilden, mittenknappen eller Delete för ett, Stäng alla eller Shift + Delete för alla. Det som har något att fråga om stannar och kommer fram. Provat med en riktig mus på Labwc. `desktop/switcher.py`, `tests/close_probe.py`.
- [ ] Packa upp och Stäng alla på en riktig dator med Wayfire, och en zip-fil ur Firefox lista över hämtade filer.
- [x] 7z, rar och äldre arkiv packas upp på samma sätt när Xarchiver är hämtad från Program, som då har med sig 7-Zip och The Unarchiver. Utan den säger KLART var den finns. `desktop/archives.py`, `tests/test_archives.py`, `tests/unpack_probe.py`.

## 33. 0.5 Alfa 21 · Visionen, version 2 till 10

- [x] Tråden: `fortsätt` öppnar ett arbete med samma fönster på samma platser och markören på samma rad. `desktop/works.py`, `resume.py`, `compositor.py`, `tests/test_works.py`, `tests/thread_probe.py`.
- [x] Undan, för den som slår på det: det du gör i mitten, grannarna i kanterna, och tillbaka till platserna när det stängs av. `desktop/aside.py`, `edges.py`, `tests/test_aside.py`, `tests/aside_probe.py`.
- [x] Klarspråk: datorn i hela meningar, där ett ord byts och kan tas tillbaka. `desktop/plain.py`, `plainpage.py`, `tests/test_plain.py`, `tests/plain_probe.py`.
- [x] Be: åtta saker att be om, visade i ord och bild innan de görs, och alla går att ta tillbaka. En modell får föreslå men aldrig lägga till ord eller göra något. `desktop/ask.py`, `askview.py`, `deeds.py`, `bookpdf.py`, `tests/test_ask.py`, `tests/ask_probe.py`, `tests/ask_trial.py`.
- [x] Arket: summor som följer sina siffror, uträkningar mitt i en mening och streck för hand, i en vanlig textfil. `desktop/sums.py`, `strokes.py`, `sketchpad.py`, `tests/test_sums.py`, `tests/sheet_probe.py`.
- [x] Årsringar och Ctrl + Z i Anteckningar. `desktop/rings.py`, `ringsview.py`, `undo.py`, `tests/test_rings.py`, `tests/rings_probe.py`.
- [x] Samma bord: två datorer som känner varandra genom en kod, möts mening för mening och går krypterat. Den som saknar nyckeln, visar ett certifikat i stället eller frågar efter något utanför Anteckningar kommer ingen vart. `desktop/meet.py`, `table.py`, `link.py`, `phone.py`, `qr.py`, `tableside.py`, `tests/test_table.py`, `tests/table_probe.py`.
- [x] Stilla och Klart: bara meningen du skriver är tydlig, kontrasten räknas på bilden, och det tomma skrivbordet går att skriva på i både Wayfire och Labwc, också efter låset. `desktop/still.py`, `stillpage.py`, `blank.py`, `tests/test_still.py`, `tests/still_probe.py`.
- [x] Minne och start är som förut: eget minne 19,3 MiB mot 19,2, Sök öppnas på 6 ms. Mätt tre gånger om vartannat i Labwc utan skärm.
- [ ] Allt ovan på en riktig dator, i ljust och mörkt och med frostat glas.
- [ ] Samma bord mellan två riktiga datorer på ett trådlöst nät, och med en riktig telefon.
