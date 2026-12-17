# KLART OS 0.2 · Bygge 9 · 17 december 2026

[Hämta den privata zip-filen](https://github.com/edtau/dev-klart-os/actions/runs/50077495031/artifacts/17130305812) · [ISO-källkod](https://github.com/edtau/dev-klart-os/commit/5e45d3904a5a0bc8aba6ebaea055a17f4bac8d98) · [SHA256SUMS för uppackad ISO](SHA256SUMS)

Debian 13 trixie amd64 med `klart-desktop 0.2.0~alpha2`. Den tillfälliga filen är 1 946 957 821 byte. GitHub anger slutdatum 31 december 2026 kl. 15.49 svensk tid. Packa upp i en tom katalog och kör `sha256sum -c SHA256SUMS` där. Jämför också mot summan i detta förvar.

## 1. Vad testades?

| Prov | Resultat |
|---|---|
| [Byggkedja](https://github.com/edtau/dev-klart-os/actions/runs/50077495031) | Skapade startbar avbildning och kontrollerade kärna, installerare, skrivbordsfiler, paket och kontrollsumma. |
| [BIOS](https://github.com/edtau/dev-klart-os/actions/runs/50080444134/job/154399433107) och [UEFI](https://github.com/edtau/dev-klart-os/actions/runs/50080444134/job/154399433651) | Live fungerade utan nät eller hårddisk. Terminal, sökning, arbetslayout, fokus och återställning klarade provet. |
| [Webbläsarprov](https://github.com/edtau/dev-klart-os/actions/runs/50080444122) | Verifierade bygge 9, privat lokal noVNC-brygga, Chrome i smal och bred vy, två filfönster, terminal, inställningar, fokus och avstängning. |
| [Installation](https://github.com/edtau/dev-klart-os/actions/runs/50080444134/job/154399433775) | Installerade i BIOS-läge på tom temporär virtuell disk. Kontrollerade program, konfiguration, testkonto och disk. Startade sedan utan ISO till inloggningsprompten. |
| [Wayland](https://github.com/edtau/dev-klart-os/actions/runs/50077494999) | Vanligt testkonto med GTK, Labwc och virtuella inmatningsenheter. Filer, flikar, namnkonflikt, färgskala, skrivbordsknapp och kortkommandon. |
| [Paketuppgradering](https://github.com/edtau/dev-klart-os/actions/runs/50077495039) | Installerade och bytte versionsnummer i separat Debian-container med bibehållen lokal inställning och anteckning. |

## 2. Återställning efter fokus

I bygge 8 syntes inte utforskarna efter återställning i QEMU. I bygge 9 tog vi bort popuptext på skrivbordsknapparna och återförde tangentbordsfokus. Samma prov i både BIOS och UEFI uppmätte 0,0 i bildskillnad för de jämförda bildpunkterna efter återställningen. Bilderna nedan kommer från BIOS-provet.

![Två minimerade utforskare och en aktiv terminal](fokus.png)

![Återställd arbetslayout efter ytterligare tryck på Super + Skift + F](aterstallt.png)

## 3. Begränsningar

Provversion för virtuella maskiner. Testerna täcker inte ett personligt Codespaces-konto, en riktig mobil, fysisk hårdvara, Secure Boot, installation i UEFI-läge eller den första grafiska inloggningen efter installation. Använd standard-VGA i QEMU. Använd en tom virtuell disk om du vill testa installeraren.

[Gränssnitt och genvägar](../../GRANSSNITT.md) · [Molnprov](../../MOLNTEST.md) · [Checklista](../../../CHECKLIST.md)
