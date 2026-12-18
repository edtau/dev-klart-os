# KLART OS 0.4 · Bygge 12 · 17 december 2026

[Program och paket i liveavbildningen](PROGRAM.md)

[Hämta ISO i zip-format](https://github.com/edtau/dev-klart-os/actions/runs/50160327573/artifacts/17165633654) · [SHA256SUMS](SHA256SUMS) · [Källkod för ISO](https://github.com/edtau/dev-klart-os/commit/f8373f8e0ed5055e95d7c7cad1e1b768ff76dfb1) · [Föregående prov](../11/README.md)

Debian 13 trixie, amd64, Wayland och Labwc med `klart-desktop 0.4.0~alpha1`. Packa upp i en tom katalog och kör `sha256sum -c SHA256SUMS`. Kontrollera även att summan för `klart-os-trixie-amd64.iso` matchar filen i förvaret.

## 1. Skrivbordet

![Två filfönster och terminal i Labwc](layout.jpg)

[Inställningar för program](app-settings.jpg) · [Minne på begäran](system.jpg) · [Genvägar](../../GRANSSNITT.md)

Bilden kommer från ett vanligt testkonto i Debian 13 med Labwc. [Wayland-provet](https://github.com/edtau/dev-klart-os/actions/runs/50160318716) omfattar flikar, filhantering, inställningar, minimerade fönster, fokusläge och återställning.

[Skrivfel i Snabbanteckning](https://github.com/edtau/dev-klart-os/actions/runs/50161838429) provades i en separat hemkatalog. När katalogen var skrivskyddad och användaren tryckte Escape visade programmet en varning. Fönstret stannade kvar och filen hade kvar sin tidigare text. Efter återställd skrivrättighet sparades hela den redigerade texten vid nästa försök.

## 2. LibreOffice

![Writer med mörka paneler och ljusa verktygsfält](swriter-dark.jpg)

[Writer ljust](swriter-light.jpg) · [Calc ljust](scalc-light.jpg) · [Calc mörkt](scalc-dark.jpg)

[Programprovet](https://github.com/edtau/dev-klart-os/actions/runs/50160318287) startade LibreOffice i två nya profiler med svensk lokalisering i en separat Wayland-miljö. Fyra kombinationer av program och färgläge gick igenom. Provet läste tillbaka texten och en angiven textfärg från ODT samt formeln `=A1*2` och resultatet 42 från ODS. PDF-filerna öppnades med pdfinfo. Ingen visuell jämförelse av utskrifter ingick.

Sifr var aktivt. Provet kontrollerade ljusnivå och variation i en del av det övre verktygsfältet. Det fångade ett tidigare problem med mörka symboler mot mörk bakgrund. Små symboler i nedre statusfältet och vid Calcs formelrad har fortfarande svag kontrast i mörkt läge. Färgprover visar de faktiska färgerna.

## 3. Filtrering i Utforskaren

| Version | Median för fyra filterbyten | Högsta RSS under processen |
|---|---:|---:|
| 0.3 | 103,6 ms | 52 052 KiB |
| 0.4 | 24,6 ms | 52 500 KiB |

[Mätkoden](../../../tests/gui_bench.py) kördes i separata processer på samma virtuella maskin i Wayland-provet. Efter en uppvärmning mättes fem omgångar med 2 000 syntetiska filnamn. De fyra sökningarna skulle ge 1 000, 100, 0 och 2 000 rader. GTK filtrerar nu befintliga rader när man skriver.

Tiden i detta prov sjönk med 76 procent. Processens högsta uppmätta minnesanvändning ökade med 448 KiB. Mätningen utesluter läsning från disk, inmatningsfördröjning och visning på fysisk skärm. Den mäter varken global sökning eller datorns totala minne. [Mätning av hela arbetsflödet](../../TESTPROTOKOLL.md) återstår.

En [andra körning](https://github.com/edtau/dev-klart-os/actions/runs/50161838429) gav 100,1 respektive 23,0 ms med 51 792 respektive 52 636 KiB som högsta RSS. Jämför versionerna inom varje körning. De två körningarna kan ha fått olika virtuella maskiner.

## 4. Uppgradering utan ny ISO

[Paketprovet](https://github.com/edtau/dev-klart-os/actions/runs/50160318207) installerade versionen från bygge 11 och uppgraderade med APT från `0.3.0~alpha2` till `0.4.0~alpha1`. En lokalt ändrad autostartfil, en anteckning med ÅÄÖ och egna inställningar fanns kvar. [Paket och provsteg](../../UPPDATERING.md). Provet kördes i en ren Debian-container. Grafisk omstart efter själva uppgraderingen på disk återstår.

## 5. ISO och virtuella maskiner

| Prov | Resultat |
|---|---|
| [Debian Live](https://github.com/edtau/dev-klart-os/actions/runs/50160327573) | Byggde ISO och granskade bland annat Debian-version, startfiler, installerare, skrivbord, LibreOffice, temafiler och kontrollsumma. |
| [BIOS](https://github.com/edtau/dev-klart-os/actions/runs/50162741868/job/154689800913) och [UEFI](https://github.com/edtau/dev-klart-os/actions/runs/50162741868/job/154689800865) | Båda startade live utan nät eller hårddisk. Terminal, sökning, två filfönster, fokusläge och återställd arbetslayout klarade bildproven. |
| [Webbläsare](https://github.com/edtau/dev-klart-os/actions/runs/50162741926) | Hämtade och verifierade bygge 12. Provade noVNC i Chrome, två utforskare, terminal, inställningar, fokus och avstängning. Testade 412 pixlars bredd genom att ändra storlek på webbläsaren. [Bild](moln.png) |
| Installation med [BIOS](https://github.com/edtau/dev-klart-os/actions/runs/50162741868/job/154689799994) och [UEFI](https://github.com/edtau/dev-klart-os/actions/runs/50162741868/job/154689800897) | Båda installerade till en egen tom virtuell disk på 32 GiB utan nät. UEFI-provet kontrollerade även GRUB på EFI-partitionen. |
| Första starten utan ISO | I båda fallen öppnades Labwc efter inloggning på tty1. Terminal, sökning, två filfönster, fokusläge och återställning fungerade. Testet skrev en snabbanteckning med Super + S, stängde med Escape och begärde avstängning. |
| Andra starten utan ISO | På båda diskarna lyckades inloggningen på seriell konsol. Anteckningens SHA-256 stämde med den förväntade provraden inklusive radbrytning. |

![Installerat skrivbord i UEFI efter återställt fokusläge](installed.png)

Installeraren använde engelska mappnamn i båda automatiska proven. Liveprofilen använder svenska. Provets automatiska svar är tillfälliga och finns inte i ISO:n. [Provmetod](../../TESTPROTOKOLL.md).

[Provkoden](https://github.com/edtau/dev-klart-os/commit/3dfbef46ec6afb365e785d6440df87705dcae2d1) innehöll 70 godkända enhetstester och 58 godkända statiska kontroller. Den innehåller även prov för skrivfel, andra starten och UEFI som tillkom efter att ISO-bygget startat. Samtliga VM-prov ovan använde samma ISO från f8373f8.

## 6. Beslut och historik

Alfa för isolerade prov. Innan installation på en arbetsdator återstår bland annat manuell partitionering via startmenyn, Secure Boot, grafisk uppgradering med återställning, flera skärmar, nätverk, ljud och viloläge på fysisk hårdvara. Använd inga privata filer i provmiljön.

Ändringslogg för AI-stött arbete. Uppdraget var att fortsätta implementeringen, ge programmen ett avskalat utseende, snabba upp vanliga moment och prova installation och uppdatering. Codex (GPT-6) utgick från `64495fc`. Ändringarna omfattar [skrivbordet och paketeringen](https://github.com/edtau/dev-klart-os/compare/64495fc...f8373f8), [UEFI-provet](https://github.com/edtau/dev-klart-os/commit/70a7de0d7efd7427b718b9fc44f07efcd030f045) och [omstartsprovet](https://github.com/edtau/dev-klart-os/commit/ede52fd331eddb55922deccc33ec85a97871f638). Alla provdata är syntetiska.
