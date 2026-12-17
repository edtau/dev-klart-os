# KLART OS 0.3 · Bygge 11 · 17 december 2026

[Hämta privat zip-fil](https://github.com/edtau/dev-klart-os/actions/runs/50124027736/artifacts/17151056079) · [ISO-källkod](https://github.com/edtau/dev-klart-os/commit/27bca4f39cd7eb5044e16f86d00d69be122cb355) · [SHA256SUMS](SHA256SUMS)

Debian 13 trixie amd64 med `klart-desktop 0.3.0~alpha2`. Packa upp filen i en tom katalog och kör `sha256sum -c SHA256SUMS` där. Jämför med kontrollsumman i förvaret.

## 1. Efter installationen

![Installerat skrivbord efter inloggning och återställning](installed.png)

Bilden visar testkontot på den virtuella disken. Installationsprovet använde engelska mappnamn. Liveprofilen använder svenska. [Arbetslayout](layout.jpg) · [Ljust läge](light.jpg) · [Mörkt läge](dark.jpg) · [Fokus](focus.jpg) · [Dold titel](private.jpg)

## 2. Genomförda prov

| Prov | Resultat |
|---|---|
| [Debian Live](https://github.com/edtau/dev-klart-os/actions/runs/50124027736) | Kontrollerade startfiler, installerare, skrivbordsfiler, paket och SHA-256. |
| [Wayland](https://github.com/edtau/dev-klart-os/actions/runs/50124027796) | Testade två bredder, filrader, flikar, kopiering, namnkonflikt, sökning, mörkt läge, dolda titlar, återställning och fokus. Programval med Enter använder simulerade program. |
| [Paketprov](https://github.com/edtau/dev-klart-os/actions/runs/50124027919) | Installerade och uppgraderade till ett testpaket med samma kod i en ren container. Lokala ändringar och en anteckning bevarades. |
| [BIOS och UEFI](https://github.com/edtau/dev-klart-os/actions/runs/50135941275) | Startade live utan nät och disk. Terminal, sökning, arbetslayout, fokus och återställning klarade provet. |
| [Chrome](https://github.com/edtau/dev-klart-os/actions/runs/50127475045) | Provade bygge 11 via noVNC i bred och smal vy. Två filfönster, terminal, inställningar, fokus och avstängning fungerade. |
| [Installation](https://github.com/edtau/dev-klart-os/actions/runs/50135941275/job/154595374460) | Installerade i BIOS-läge på tom virtuell disk, startade utan ISO och loggade in på tty1. Labwc öppnades. Terminal, sökning, arbetslayout, fokus och återställning fungerade. |

## 3. Testhistorik och kvarvarande prov

I bygge 10 fick sökprovet timeout. [Första installationsprovet på bygge 11](https://github.com/edtau/dev-klart-os/actions/runs/50127475802) klarade sökningen men missade växlingen av fokus. Vid långsam emulering kunde testet skicka nästa kommando innan skärmen hade ändrats. [Teständringen](https://github.com/edtau/dev-klart-os/commit/b17f774921f5b8330c59a93b8ab164a7f7dd5ba1) väntar in båda växlingarna med en tidsgräns och behåller samma krav på skärmskillnad. [Omkörningen](https://github.com/edtau/dev-klart-os/actions/runs/50135941275) godkändes med samma ISO, 60 enhetstester och 58 statiska kontroller.

Vid ändring av testkoden kan en commit på main som redan utlöser QEMU Live ange `[test-iso]` i meddelandet för att prova senaste lyckade Debian Live-bygge från en push på main. Kontrollera alltid körningsnummer och artefaktnamn i loggarna. Välj manuell körning om ett visst byggnummer krävs.

Fysisk dator, UEFI-installation, uppgradering av ett äldre installerat skrivbord, flera skärmar och appteman återstår. Den här versionen är avsedd för test.

Codex (GPT-6) utgick från `bd0995e` för att minska antalet ikoner, ge kvarvarande symboler samma färg som texten och prova ändringarna i en isolerad testmiljö.
