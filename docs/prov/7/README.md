# KLART OS · provresultat för bygge 7

**17 december 2026 · Debian 13 trixie · amd64 · privat alfa**

[ISO-källkod](https://github.com/edtau/dev-klart-os/tree/89e264e51431d8e2f29cd3aa63fd3e3da1337229) · [Bygglogg](https://github.com/edtau/dev-klart-os/actions/runs/50030605906) · [Testkod](https://github.com/edtau/dev-klart-os/tree/981279f56ec7e092f5bced334737e2d487ebdd2d) · [Installationsprov](https://github.com/edtau/dev-klart-os/actions/runs/50033181285/job/154235937528) · [Slutliga grafiska prov](https://github.com/edtau/dev-klart-os/actions/runs/50035944052)

[Ladda ned bygge 7 som zip](https://github.com/edtau/dev-klart-os/actions/runs/50030605906/artifacts/17104893030) · [SHA256SUMS](SHA256SUMS) · [Logg från kontroll av hämtad fil](https://github.com/edtau/dev-klart-os/actions/runs/50036599495/job/154247718641)

SHA-256 för den uppackade ISO-filen

```
369add5762201547da39783de299486c2c2f7a1d4ad5d015d528d21d94e6dc8c
```

Byggartefakten kräver inloggning och löper enligt GitHub ut den 31 december 2026 kl. 10.36 UTC. Kontrollsumman för den hämtade filen var korrekt. Det efterföljande försöket att skapa en privat förhandsutgåva i Releases nekades av GitHub med HTTP 403. Ingen sådan utgåva har bekräftats. Den tillfälliga publiceringsrutinen används inte längre.

## 1. Bedömning

Den här filen kan provas i en virtuell maskin. Välj standard-VGA. Ingen fysisk dator, UEFI-installation, Secure Boot, användarinloggning efter installation eller prestanda har verifierats. Använd inte en arbetsdator med viktiga filer som testmiljö.

| Prov | Resultat | Belägg och begränsningar |
|---|---|---|
| Källkod | Godkänt | 26 enhetstester och 42 statiska kontroller i utökad testsvit. |
| ISO | Godkänt | Byggd med live-build. Kontrollerad SHA-256, BIOS och UEFI, Debian 13, installationskärna, initrd och systemfiler. |
| BIOS Live | Godkänt i QEMU | Standard-VGA, inget nätkort eller skrivbar disk. |
| UEFI Live | Godkänt i QEMU | OVMF, standard-VGA, ingen Secure Boot-verifiering. |
| VirtIO-grafik | Fel | [Tidigare försök](https://github.com/edtau/dev-klart-os/actions/runs/50034053216) visade ofullständig bakgrund med VirtIO. |
| BIOS-installation | Godkänt med testsvar | Separat installationskärna och initrd från ISO, tillfällig svarsfil, tom virtuell disk på 32 GiB. Installeraren hittade labwc, startprogram, konfiguration och testkonto på målpartitionen. |
| Start från installerad disk | Godkänt till inloggningsprompt | Ny VM-start utan ISO och utan extra initrd. Ingen inloggning med lösenord provades. |
| Interaktiv installation i båda lägen | Återstår | Svarsfiler i VM-testet gör att installationsguidens alla steg inte har provats manuellt. |

Det första testet utgick felaktigt från att hela skärmen hade exakt samma färg. Den reviderade kontrollen tar en referensbild och kräver en synlig förändring samt återgång vid två olika tangentsekvenser. I båda slutproven ändrades cirka 29 procent av de jämförda färgvärdena för terminalen och 13 procent för sökrutan. Efter stängning var skillnaden mot referensen noll vid testets tolerans. Skärmbilderna visar även att rätt fönster öppnats.

## 2. Bilder från de virtuella maskinerna

Bilderna kommer från testsessionerna. De är nedskalade för granskning. Designskisserna i whitepapret visar även funktioner som fortfarande utvecklas.

### Startmenyer

| BIOS | UEFI |
|---|---|
| ![BIOS](bios.png) | ![UEFI](uefi.png) |

### Skrivbord

![Skrivbord](skrivbord.png)

### Super + T

![Terminal](terminal.png)

### Super + Space

![Sök](sok.png)

## 3. Återstående prov

Följ [protokollet](../../TESTPROTOKOLL.md). Dokumentera särskilt fysisk grafik, Wi-Fi, viloläge, batteri, låsning, beständig lagring och hur tangentbordslayouten fungerar på riktig hårdvara. En signerad slututgåva kräver separat granskning.
