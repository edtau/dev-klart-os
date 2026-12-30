# Debian 13 i KLART OS

KLART OS bygger på Debian 13 (trixie) för amd64. Allt som gäller Debian 13 gäller KLART, och KLART
lägger sitt eget skrivbord ovanpå: paketet `klart-desktop`.

## Paket: installera, ta bort, söka

- Hämta paketlistorna: `sudo apt update`. Krävs före första installationen, eftersom ISO:n inte har med Debians paketlistor (för att vara mindre). Felet "Unable to locate package" eller "has no installation candidate" betyder nästan alltid att `sudo apt update` inte har körts.
- Installera: `sudo apt install PAKET`. Flera på en gång: `sudo apt install gimp inkscape`.
- Ta bort: `sudo apt remove PAKET`. Ta även bort inställningarna i /etc: `sudo apt purge PAKET`.
- Ta bort paket som inget längre behöver: `sudo apt autoremove`.
- Söka: `apt search ORD`. Visa vad ett paket är: `apt show PAKET`.
- Vilken version som finns och varifrån: `apt policy PAKET`.
- Är det installerat? `dpkg -l PAKET` (raden börjar med `ii` om det är installerat).
- Vilka filer ett paket har: `dpkg -L PAKET`. Vilket paket äger en fil: `dpkg -S /sökväg/till/fil`.
- Program till vardags installeras enklast i KLART under Utforskaren → Program, som installerar och tar bort med ett klick.

## Uppgradera systemet

- Alla uppdateringar: `sudo apt update` och sedan `sudo apt upgrade`. `sudo apt full-upgrade` får också ta bort paket när det behövs, till exempel vid byte av kärna.
- Säkerhetsuppdateringar installeras automatiskt en gång om dygnet av unattended-upgrades i KLART (`/etc/apt/apt.conf.d/52klart-auto-upgrades`), utan automatisk omstart. Inställningar → System visar när de körde senast och om en omstart behövs.
- Behövs en omstart? Finns filen `/run/reboot-required` behövs en.
- Byte av Debian-version (till exempel 13 till 14) görs aldrig automatiskt.

## Paketkällor

- Källorna står i `/etc/apt/sources.list` och i filer i `/etc/apt/sources.list.d/` (`.list` med `deb`-rader eller `.sources` i deb822-format).
- KLART använder komponenterna main, contrib och non-free-firmware. non-free (till exempel NVIDIA:s egen drivrutin) är inte påslagen från början: lägg till `non-free` på raderna och kör `sudo apt update`.
- Säkerhetskällan är `trixie-security`, och uppdateringskällan `trixie-updates`.
- Backports (nyare program för Debian 13) finns i `trixie-backports` och installeras bara när man ber om det: `sudo apt install -t trixie-backports PAKET`.
- Lägg aldrig till källor för Ubuntu eller andra Debian-versioner. Det leder till trasiga beroenden.

## Trasiga paket och avbruten installation

- Avbruten installation: `sudo dpkg --configure -a` och sedan `sudo apt --fix-broken install`.
- "Could not get lock /var/lib/dpkg/lock": en annan installation pågår, ofta de automatiska uppdateringarna. Vänta någon minut och försök igen. Ta aldrig bort låsfilerna.
- Ett paket som inte går att ta bort på grund av ett fel i dess skript: läs felet i `sudo apt remove PAKET` först, innan något forceras.
- Kontrollera att inget är halvinstallerat: `sudo dpkg --audit` (inget svar betyder att allt är i ordning).

## Tjänster och systemd

- Status för en tjänst: `systemctl status TJÄNST`. Starta om: `sudo systemctl restart TJÄNST`.
- Starta vid uppstart: `sudo systemctl enable --now TJÄNST`. Stäng av: `sudo systemctl disable --now TJÄNST`.
- Tjänster som har misslyckats: `systemctl --failed`.
- Användarens egna tjänster (till exempel Ollama i KLART): `systemctl --user status ollama`.
- Tidur: `systemctl list-timers`. KLART:s uppdateringstidur heter `klart-update.timer`.

## Loggar

- Fel sedan senaste start: `journalctl -b -p err`. Hela loggen från senaste start: `journalctl -b`.
- En tjänsts logg: `journalctl -u TJÄNST -b`. Följ loggen medan något händer: `journalctl -f`.
- Föregående start (när datorn hängde sig): `journalctl -b -1 -p warning`.
- Kärnans meddelanden (drivrutiner, USB, diskar): `sudo dmesg` eller `journalctl -k -b`.
- Systemloggen kräver gruppen adm eller systemd-journal, annars sudo: `sudo usermod -aG adm ANVÄNDARE` och logga in igen.
- KLART:s egen skrivbordslogg: `klart logg`.

## Nätverk och Wi-Fi

- KLART använder NetworkManager. Wi-Fi i en terminal: `nmtui`, eller i Inställningar → Nätverk.
- Lista nät: `nmcli device wifi list`. Anslut: `nmcli device wifi connect NÄTNAMN --ask`.
- Status: `nmcli general status` och `nmcli device status`. Adresser: `ip address`.
- Wi-Fi-kort som saknas helt behöver ofta firmware: `firmware-realtek`, `firmware-iwlwifi` (Intel), `firmware-atheros` eller `firmware-misc-nonfree`, alla från non-free-firmware. Starta om efter installationen.
- USB-kort med Realtek RTL8812AU har ingen drivrutin i kärnan. De behöver en DKMS-drivrutin och paketen `dkms` och `linux-headers-amd64`.
- DNS fungerar inte men adresser gör det: `resolvectl status` eller `cat /etc/resolv.conf`.

## Grafik och drivrutiner

- Grafikkort: `lspci -k | grep -A3 -iE "vga|3d"` visar kortet och drivrutinen som används.
- AMD och Intel fungerar med den öppna drivrutinen direkt (amdgpu, i915). Ibland behövs `firmware-amd-graphics` eller `firmware-misc-nonfree`.
- NVIDIA körs med den öppna drivrutinen nouveau. NVIDIA:s egen drivrutin finns i paketet `nvidia-driver` (kräver non-free och `linux-headers-amd64`). Den passar inte alla kort: äldre kort behöver en äldre serie, och Wayfire med NVIDIA:s egen drivrutin kan bete sig annorlunda. Prova med en säkerhetskopia av viktiga filer.
- KLART:s skrivbord är Wayfire med frostat glas. Kan Wayfire inte rita (ingen fungerande grafikdrivrutin) startar KLART Labwc i stället, utan glas. Vilket som körs: `echo $XDG_CURRENT_DESKTOP`.
- Frostat glas av eller på: Inställningar → Skrivbord → Frostat glas. Genomskinlig terminal finns bredvid.
- Glas helt utan grafikdrivrutin, ritat av processorn (långsamt): `klart glas`. Av igen: `klart glas av`.

## Diskar och filer

- Diskar och partitioner: `lsblk -f`. Ledigt diskutrymme (hur mycket plats som finns kvar): `df -h`. Vad som tar plats: `du -sh ~/* | sort -h`.
- USB-minnen monteras av sig själva och syns i Utforskaren. Mata ut: knappen i Utforskarens sidopanel, eller `udisksctl unmount -b /dev/sdX1`.
- Permanent montering: en rad i `/etc/fstab` med diskens UUID (från `lsblk -f`). Pröva med `sudo mount -a` innan omstart.
- Kontrollera ett filsystem: bara omonterat, med `sudo fsck /dev/sdX1`.
- Varning: `dd`, `mkfs`, `fdisk`, `parted` och `wipefs` kan radera allt på en disk. Kontrollera enhetsnamnet med `lsblk` två gånger först.

## Användare och rättigheter

- Lägg till en användare: `sudo adduser NAMN`. Ge administratörsrätt: `sudo usermod -aG sudo NAMN`.
- Byt lösenord: `passwd`. Vilka grupper man är med i: `groups`.
- En ny grupp gäller först efter ny inloggning.
- Äga filer: `sudo chown -R ANVÄNDARE:ANVÄNDARE MAPP`. Rättigheter: `chmod`.

## Ljud, Bluetooth och skrivare

- Ljudet går genom PipeWire. Volym och utgångar: Inställningar → Ljud (pavucontrol) eller `wpctl status` och `wpctl set-default ID`.
- Volymtangenterna och ljusstyrketangenterna fungerar i både Wayfire och Labwc.
- Bluetooth: Inställningar → Bluetooth (blueman), eller `bluetoothctl` med `power on`, `scan on`, `pair ADRESS`, `connect ADRESS`.
- Skrivare: Inställningar → Skrivare (system-config-printer). CUPS svarar på http://localhost:631.

## Uppstart, kärna och ström

- Kärnans version: `uname -r`. Kärnan kommer från paketet `linux-image-amd64`, och huvudfilerna från `linux-headers-amd64`.
- Uppstartsmenyn (GRUB): ändra i `/etc/default/grub` och kör sedan `sudo update-grub`.
- Vad som tar tid vid start: `systemd-analyze blame`.
- Stäng av, starta om och vila: Super + Escape i KLART, eller `systemctl poweroff`, `systemctl reboot` och `systemctl suspend`.

## Tid, språk och tangentbord

- Tid och tidszon: `timedatectl`. Byt tidszon: `sudo timedatectl set-timezone Europe/Stockholm`.
- Språk: KLART:s eget språk byts i Inställningar → System → Språk (Language på engelska). Systemets språk: `localectl` och `sudo dpkg-reconfigure locales`.
- Tangentbordslayout: `localectl status`. KLART använder svensk layout (se) från början.

## Processer och prestanda

- Vad som körs och använder processor och minne: `top` (Inställningar → System → Processer och minne).
- Avsluta ett program som hängt sig: `pkill PROGRAM`, eller `kill PID` (`kill -9 PID` bara om det inte hjälper).
- Minne: `free -h`. Processor: `lscpu`. Hårdvaran i sammandrag: `klart-hardware`.
- KLART:s mätning av minne, processor och starttid: `klart matning`.
