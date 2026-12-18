# KLART OS 0.5 Alfa 1 · Bygge 16

Den 18 december 2026 byggdes [revision 2a4002b](https://github.com/edtau/dev-klart-os/commit/2a4002bd49aebbde06b6df2bf2410d4806d100d7) för amd64. [Hämta bygge 16](https://github.com/edtau/dev-klart-os/actions/runs/50272279801/artifacts/17217091825) före 1 januari 2027 kl. 11.19 svensk tid. [SHA-256 för uppackad ISO](SHA256SUMS) · [Senaste version](../../../README.md).

| Prov | Resultat |
|---|---|
| [Debian Live](https://github.com/edtau/dev-klart-os/actions/runs/50272279801) | 85 enhetstester godkändes. Bygget kontrollerade bootposter, obligatoriska filer, paket, Git-revision och kontrollsumma. |
| [Inventering](https://github.com/edtau/dev-klart-os/actions/runs/50274940103) | Paketstatus i SquashFS matchade byggarkivet. [Paket, program och kommandon som zip](https://github.com/edtau/dev-klart-os/actions/runs/50274940103/artifacts/17216562840). |
| [QEMU](https://github.com/edtau/dev-klart-os/actions/runs/50274939990) | Live och installation i BIOS och UEFI godkändes. Gästerna startade från disk och en anteckning fanns kvar efter omstart. |
| [Webbläsare](https://github.com/edtau/dev-klart-os/actions/runs/50274939968) | Bygge 16 och rätt kontrollsumma bekräftades. Inställningar, smal vy, layout och fokusläge provades. |
| [Återställning](https://github.com/edtau/dev-klart-os/actions/runs/50274940307) | Signerad testuppdatering, avbruten installation, återställning och ny grafisk start godkändes på virtuell disk. |

Fysisk hårdvara och manuell installation återstår. Bygge 16 sparar revisionen i arkivets `build.txt`. Märkningen i livegästens `/etc/klart-build` tillkom senare.

Uppdraget var att synkronisera källkod, nedladdning och molntest. Codex (GPT-6) granskade körningarna ovan och ändrade versionskontrollen för efterföljande byggen. Testerna använder syntetiska data.
