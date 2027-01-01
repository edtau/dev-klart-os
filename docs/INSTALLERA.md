# Installera KLART OS

KLART OS är en förhandsversion. Prova på en dator eller disk utan data du behöver. Kända begränsningar står i [BEGRANSNINGAR.md](BEGRANSNINGAR.md).

## 1. Hämta

Öppna förrådets **Releases** och välj det senaste bygget, `iso-NN`. Ladda ner följande till en tom mapp:

- `klart-os-trixie-amd64.iso`
- `SHA256SUMS`
- `SHA256SUMS.asc` och `klart.gpg`, om de finns

Ett bygge som är större än 2 GB, som de äldre byggena, kommer i två delar, `.iso.001` och `.iso.002`, eftersom GitHub begränsar filstorleken. Sätt då ihop dem först, se nedan.

## 2. Kontrollera

Linux:

```sh
sha256sum -c SHA256SUMS
gpg --no-default-keyring --keyring ./klart.gpg --verify SHA256SUMS.asc SHA256SUMS
```

Den sista raden gäller bara signerade byggen. Jämför fingeravtrycket som `gpg` visar med det i releasens beskrivning.

Windows, PowerShell:

```powershell
Get-FileHash .\klart-os-trixie-amd64.iso -Algorithm SHA256
```

Jämför summan med raden i `SHA256SUMS`.

Bygge i två delar: sätt ihop dem innan kontrollen.

```sh
cat klart-os-trixie-amd64.iso.001 klart-os-trixie-amd64.iso.002 > klart-os-trixie-amd64.iso
```

```powershell
cmd /c copy /b klart-os-trixie-amd64.iso.001+klart-os-trixie-amd64.iso.002 klart-os-trixie-amd64.iso
```

## 3. Skriv till USB-minne

Använd Fedora Media Writer, balenaEtcher eller Rufus i DD-läge. Allt på USB-minnet skrivs över. Minnet behöver rymma minst 4 GB.

## 4. Starta live

Starta datorn från USB-minnet. Startmenyn heter ofta F12, F11, F9 eller Esc vid start. Välj det första alternativet. Skrivbordet startar med svenskt tangentbord, och ingenting skrivs till datorns disk.

Sök efter **Prova datorn** med Super + Mellanslag. KLART provar då fönster, skärm, nätverk, ljud och tangenter på omkring fem minuter och skriver en rapport med bilder i Dokument. I livesystemet försvinner den vid omstart, så kopiera mappen **KLART prov** till ett annat USB-minne. Kör `klart matning` i en terminal (Super + T) för att mäta sök, minne och CPU på datorn.

Startar datorn inte från USB-minnet, stäng av Secure Boot i datorns inställningar. Secure Boot är inte provat än.

## 5. Installera

I livesystemet: sök efter **Installera KLART OS** med Super + Mellanslag, eller öppna **Inställningar → System → Installera KLART OS**. Installationen har fem steg:

1. **Välkommen.** KLART OS tar en hel disk. Tar ungefär tio minuter.
2. **Välj disk.** Diskar som inte går att använda står med orsaken, till exempel USB-minnet du startade från eller en disk under 16 GB. **Kryptera disken** är förvalt om processorn kan kryptera snabbt (nästan alla från 2010 och framåt).
3. **Ditt konto.** Namn, användarnamn, lösenord två gånger och datorns namn. Lösenordet är minst 6 tecken, och minst 8 när det också öppnar disken. Användarnamn och datorns namn föreslås från ditt namn.
4. **Språk och plats.** Svenska, svenskt tangentbord och Europe/Stockholm är förvalda.
5. **Bekräfta.** Allt på disken visas, till exempel "Windows 120 GB". **Den raderas**, och knappen **Radera disken och installera** går först att trycka på när du kryssat i att du förstår det.

Sedan visar ett förlopp vad som händer. Du kan använda livesystemet under tiden. Starta om, ta ut USB-minnet och logga in med ditt konto. Är disken krypterad frågar datorn först efter lösenordet till disken. Det är samma lösenord som till kontot.

**Krypterad disk.** Utan lösenordet går disken inte att läsa, inte heller om den flyttas till en annan dator. Glömmer du det kan ingen få tillbaka filerna, så ha en säkerhetskopia. Krypteringen skyddar en avstängd dator; en som är igång eller i vänteläge skyddas av skärmlåset. Byter du lösenord på kontot ändras inte diskens. Det byter du i en terminal:

```sh
sudo cryptsetup luksChangeKey "$(sudo blkid -L KLART-DISK)"
```

En dator som redan har KLART blir inte krypterad av en uppdatering. Det kräver en ny installation.

Disken får en liten BIOS-del, en EFI-del och resten som ext4 med en växlingsfil på 2 GB. Med kryptering finns också en del på 1 GB med kärnan och startfilen, som inte är krypterad, och resten ligger i LUKS2 (AES-XTS och Argon2id), växlingsfilen också. När programmen inte får plats i arbetsminnet komprimeras det som vilat längst och ligger kvar där, och först därefter används växlingsfilen. Den startar både på äldre datorer (BIOS) och nyare (UEFI), även om disken flyttas till en annan dator. Det som händer står i `/var/log/klart-install.log` (bara root kan läsa den).

Startmenyn visas inte, eftersom disken bara har KLART OS: datorn startar efter en sekund. Tryck Esc (eller håll Shift) under den sekunden för att se menyn, till exempel för att välja en äldre kärna.

**Avancerad installation.** Vill du behålla Windows eller dela upp disken själv: starta om från USB-minnet och välj **Avancerad installation** i startmenyn. Det är installationsprogrammet från Debian, som KLART OS bygger på, och det har kvar sitt eget namn och utseende. Det frågar efter språk, användare och disk.

KLART:s installation fungerar inte med Secure Boot påslaget. Den säger till innan något händer.

## 6. Efter installationen

- Logga in med kontot du skapade. Skrivbordet startar direkt.
- Säkerhetsuppdateringar installeras automatiskt. Övriga uppdateringar görs med `sudo apt update && sudo apt upgrade`.
- ISO:n har inga paketlistor med sig. Första gången du installerar ett program i **Program** hämtas de, så det tar någon minut extra och kräver internet.
- Automatiska uppdateringar av KLART slås på enligt [uppdateringsguiden](UPPDATERING.md).
- Spel läggs i `~/Spel`. ROM-filer för Commodore 64 och Kickstart för Amiga lägger du in själv.

## Om något går fel

| Problem | Prova |
|---|---|
| Svart skärm efter startmenyn | Stäng av Secure Boot. Prova ett annat grafikuttag. Notera grafikkortets modell. |
| Inget nätverk | Använd sladd. Nyare USB-adaptrar för Wi-Fi kan sakna drivrutin i kärnan 6.12. |
| Fel tangentbord | Ändra med `localectl` eller skriv in ett ärende. |
| Disken säger fel lösenord | Kontrollera Caps Lock. Den frågar hur många gånger som helst. |
| Något annat | Ta ett foto av skärmen och notera datorns modell, processor och grafikkort. |
