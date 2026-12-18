# Vad finns i KLART OS 0.4, bygge 14?

[Alla 1 083 paket med version](paket.tsv) · [Alla 26 programstarter med villkor](program.tsv) · [982 kommandofiler och länkar](kommandon.tsv) · [Körning som läste ISO:n](https://github.com/edtau/dev-klart-os/actions/runs/50236960517) · [Kontrollsumma](SHA256SUMS)

**[Hämta alla tabeller i en zip-fil](https://github.com/edtau/dev-klart-os/actions/runs/50236960517/artifacts/17200128268)**. Den nya versionen av klart-desktop är den enda skillnaden i paketlistan jämfört med [bygge 12](../12/PROGRAM.md).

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

### Samtliga grafiska startposter

Flera rader hör till samma program. Villkoren nedan är hämtade ur filerna i /usr/share/applications. De gäller utöver kontroller av att startkommandot finns. KLART:s egna vyer startas av programmet klart och finns därför i avsnitt 1.

| Namn | Kommando | Villkor |
|---|---|---|
| Firefox ESR | `/usr/lib/firefox-esr/firefox-esr %u` | — |
| Foot Server | `foot --server` | — |
| Foot | `foot` | — |
| Foot Client | `footclient` | — |
| Åtkomstbegäran | `/usr/libexec/gcr-prompter` | NoDisplay=true |
| Visa fil | `/usr/bin/gcr-viewer` | NoDisplay=true |
| LibreOffice Calc | `libreoffice --calc %U` | — |
| LibreOffice Math | `libreoffice --math %U` | NotShowIn=GNOME; |
| LibreOffice | `libreoffice %U` | — |
| LibreOffice Writer | `libreoffice --writer %U` | — |
| LibreOffice XSLT based filters | `libreoffice %U` | NoDisplay=true |
| Displays | `wdisplays` | — |
| Miniprogram för nätverkshantering | `nm-applet` | NoDisplay=true NotShowIn=KDE;GNOME; |
| Avancerad nätverkskonfiguration | `nm-connection-editor` | — |
| Aviseringsdemon | `/usr/lib/notification-daemon/notification-daemon` | NoDisplay=true |
| Xwayland | `/usr/bin/Xwayland -decorate -displayfd 1` | NoDisplay=true |
| Policykit behörighetsmodul | `/usr/lib/x86_64-linux-gnu/libexec/polkit-kde-authentication-agent-1` | NoDisplay=true OnlyShowIn=KDE; |
| Volymkontroll | `pavucontrol` | — |
| Textredigerarinställningar | `mousepad --preferences` | NotShowIn=GNOME; |
| Mousepad | `mousepad %U` | — |
| Python (v3.13) | `/usr/bin/python3.13` | NoDisplay=true |
| Massomdöpning | `thunar --bulk-rename %F` | — |
| Thunar inställningar | `thunar-settings` | — |
| Flyttbara enheter och media | `thunar-volman-settings` | — |
| Filhanteraren Thunar | `thunar %U` | — |
| Vim | `vim %F` | TryExec=vim |

## 3. Så läser du tabellerna

Öppna länkarna överst eller hämta TSV-filerna och välj tabb som avgränsare i Calc. Paketstorleken i KiB kommer från Debians Installed-Size. Den mäter varken minne i drift eller komprimerad ISO-storlek. Enstaka paket saknar storleksuppgift. Kommandolistan omfattar körbara filer och länkar i /usr/bin, /usr/sbin, /usr/local/bin, /usr/local/sbin och /usr/games. Privata hjälpprogram, skalkommandon som är inbyggda i Bash och användarens egna filer faller utanför denna lista. KLART-funktioner som använder samma startprogram har därför även beskrivits ovan.

## 4. Gränser i den här utgåvan

LibreOffice har svenska menyer men enbart engelsk Hunspell-ordlista. Impress, Draw, komplett Base, Git, curl, Ollama, en separat bildvisare, ett fristående videoprogram, BlueZ-tjänsten och CUPS ingår inte i standardurvalet. Firmware för Bluetooth är en separat komponent. PDF-filer kan öppnas i Firefox. Se [protokollet](README.md) för de funktioner som faktiskt har provats.
