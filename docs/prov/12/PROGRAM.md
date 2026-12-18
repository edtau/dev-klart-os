# Vad finns i KLART OS 0.4, bygge 12?

[Alla 1 083 paket med version](paket.tsv) · [Alla 26 programstarter med villkor](program.tsv) · [982 kommandofiler och länkar](kommandon.tsv) · [Körning som läste ISO:n](https://github.com/edtau/dev-klart-os/actions/runs/50234427641) · [Kontrollsumma](SHA256SUMS)

Inventeringen läser filsystemet i den färdiga liveavbildningen. Den räknar bara Debianpaket med installerad status. Siffrorna överlappar. Ett paket kan leverera många kommandon, flera programstarter eller inget eget program. Extra paket som installeras senare ingår inte.

## 1. Skrivbord och vardagsprogram

| Uppgift | Program |
|---|---|
| Skrivbord | KLART, Labwc, Swaybg för bakgrunden och Swaylock för låsning i installerat läge |
| Söka, växla och starta | KLART Sök, Fuzzel, programfliken, Labwcs fönsterväxlare och minimerade fönster på skrivbordet |
| Arbeta med filer | KLART Utforskaren, Thunar, massomdöpning, Thunars inställningar och hantering av flyttbara enheter |
| Skriva | KLART Snabbanteckning, Mousepad med egen inställningsdialog, LibreOffice Writer |
| Räkna och skriva formler | LibreOffice Calc och Math samt LibreOffice-startcentret |
| Surfa | Firefox ESR |
| Terminal | Foot, Foot Server och Foot Client |
| Skärm och ljud | KLART Inställningar, wdisplays och Pavucontrol |
| Nätverk | NetworkManager, anslutningsredigeraren, nm-applet, nmtui och nmcli |
| Text och skript i terminalen | Nano, Vim Tiny via vi, Bash, Dash, Python 3 och Perl |
| System | Bland annat APT, dpkg, systemctl, journalctl, top, ps, free, lsof, rsync, tar, gzip, zstd, GnuPG och OpenSSL |

## 2. Bakgrundsfunktioner och programmenyn

[Startfilerna](program.tsv) visar även dolda poster. Där finns GCR:s åtkomstbegäran och filvisare, LibreOffices XSLT-filter, nätverksminiprogrammet, aviseringsdemonen, Xwayland, KDE:s behörighetsdialog och Python. Vim har ett villkor som kräver kommandot vim. Liveavbildningen innehåller vim-tiny och vi. En startfil garanterar varken synlighet i programmenyn eller att tjänsten körs.

Bland bakgrundskomponenterna finns PipeWire, WirePlumber, D-Bus, Polkit, UDisks, GVfs, Tumbler, wpa_supplicant, ModemManager, systemd och udev. Många program delar dessa komponenter.

## 3. Så läser du tabellerna

Öppna länkarna överst eller hämta TSV-filerna och välj tabb som avgränsare i Calc. Paketstorleken i KiB kommer från Debians Installed-Size. Den mäter varken minne i drift eller komprimerad ISO-storlek. Kommandolistan omfattar körbara filer och länkar i /usr/bin, /usr/sbin, /usr/local/bin, /usr/local/sbin och /usr/games. Privata hjälpprogram, skalkommandon som är inbyggda i Bash och användarens egna filer faller utanför denna lista. KLART-funktioner som använder samma startprogram har därför även beskrivits ovan.

## 4. Gränser i den här utgåvan

LibreOffice har svenska menyer men enbart engelsk Hunspell-ordlista. Impress, Draw, komplett Base, Git, curl, Ollama, en separat bildvisare, ett fristående videoprogram, BlueZ-tjänsten och CUPS ingår inte i standardurvalet. Firmware för Bluetooth är en separat komponent. PDF-filer kan öppnas i Firefox. Se [protokollet](README.md) för de funktioner som faktiskt har provats.
