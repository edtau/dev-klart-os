# Kända begränsningar

Gäller KLART OS 0.5. Uppdateras med varje utgåva. Det som provas automatiskt står i [testprotokollet](TESTPROTOKOLL.md) och i [checklistan](../CHECKLIST.md).

## Hårdvara

- **Ingen fysisk dator är provad än.** Byggen provas i virtuell maskin med BIOS och UEFI. Grafik, Wi-Fi, ljud, viloläge, batteri, skärmskalning och flera skärmar är inte bekräftade.
- **Secure Boot är inte provat.** Stäng av det om datorn inte startar.
- **Kärnan är Debians 6.12.** Nyare hårdvara kan sakna drivrutin. USB-adaptrar för Wi-Fi med RTL8812AU får stöd först i 6.14.
- **NVIDIA körs med den öppna drivrutinen nouveau.** Den proprietära drivrutinen ingår inte. Prestanda och viloläge kan bli sämre.
- Firmware för AMD, Intel, Realtek, Broadcom, MediaTek och NVIDIA ingår från Debians `non-free-firmware`.

## Installation

- **Installationsvalet raderar den disk du väljer.** Manuell partitionering och flera operativsystem på samma disk är inte provade.
- I live-läge sparas ingenting. Låsning och automatiska uppdateringar är avstängda där.
- ISO:n är 2,4 GB och publiceras i två delar.

## Uppdateringar

- **Automatiska uppdateringar kräver signeringsnyckeln**, som inte är inlagd än. Se [uppdateringsguiden](UPPDATERING.md).
- En ny ISO uppdaterar inte en installerad dator.
- VICE (Commodore 64) får inga säkerhetsuppdateringar på en installerad dator, eftersom Debians contrib saknas i dess paketkällor.

## Program och gränssnitt

- Commodore 64 kräver egna ROM-filer. Amiga startar med den fria AROS-ROM:en. Många spel kräver en riktig Kickstart.
- Spelfönstret använder libadwaita och följer inte KLART:s tema.
- Minimerade fönster visas som textknappar, utan miniatyrbilder.
- Snabbanteckningen sparas okrypterad med rättigheten 0600.
- Svarstider och minne är mätta i virtuell maskin, inte på en referensdator.

## Licenser

- **KLART:s egen källkod saknar licens.** Ägaren behöver välja en innan koden eller ISO:n sprids vidare.
- **Bakgrunden Gryning har inget dokumenterat ursprung.** Kväll, Natt och Fjäll är ritade av `scripts/make-wallpapers`.
- Licenserna för alla paket står i `licenses.md` i varje Release.
