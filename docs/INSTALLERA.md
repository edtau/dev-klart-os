# Installera KLART OS

KLART OS är en förhandsversion. Prova på en dator eller disk utan data du behöver. Kända begränsningar står i [BEGRANSNINGAR.md](BEGRANSNINGAR.md).

## 1. Hämta

Öppna förrådets **Releases** och välj det senaste bygget, `iso-NN`. Ladda ner följande till en tom mapp:

- `klart-os-trixie-amd64.iso.001` och `.002`
- `SHA256SUMS`
- `SHA256SUMS.asc` och `klart.gpg`, om de finns

ISO:n ligger i två delar eftersom GitHub begränsar filstorleken.

## 2. Sätt ihop och kontrollera

Linux:

```sh
cat klart-os-trixie-amd64.iso.001 klart-os-trixie-amd64.iso.002 > klart-os-trixie-amd64.iso
sha256sum -c SHA256SUMS
gpg --no-default-keyring --keyring ./klart.gpg --verify SHA256SUMS.asc SHA256SUMS
```

Den sista raden gäller bara signerade byggen. Jämför fingeravtrycket som `gpg` visar med det i releasens beskrivning.

Windows, PowerShell:

```powershell
cmd /c copy /b klart-os-trixie-amd64.iso.001+klart-os-trixie-amd64.iso.002 klart-os-trixie-amd64.iso
Get-FileHash .\klart-os-trixie-amd64.iso -Algorithm SHA256
```

Jämför summan med raden i `SHA256SUMS`.

## 3. Skriv till USB-minne

Använd Fedora Media Writer, balenaEtcher eller Rufus i DD-läge. Allt på USB-minnet skrivs över. Minnet behöver rymma minst 4 GB.

## 4. Starta live

Starta datorn från USB-minnet. Startmenyn heter ofta F12, F11, F9 eller Esc vid start. Välj det första alternativet. Skrivbordet startar med svenskt tangentbord, och ingenting skrivs till datorns disk.

Prova grafik, skärm, nätverk, ljud och de program du behöver. Kör `klart matning` i en terminal (Super + T) för att mäta sök, minne och CPU på datorn.

Startar datorn inte från USB-minnet, stäng av Secure Boot i datorns inställningar. Secure Boot är inte provat än.

## 5. Installera

Starta om från USB-minnet och välj installationsvalet i startmenyn. Debian Installer frågar efter språk, användare och disk. **Den disk du väljer raderas.** Ta sedan ut USB-minnet och starta om.

## 6. Efter installationen

- Logga in med kontot du skapade. Skrivbordet startar direkt.
- Debian och vanliga program uppdateras med `sudo apt update && sudo apt upgrade`.
- Automatiska uppdateringar av KLART slås på enligt [uppdateringsguiden](UPPDATERING.md).
- Spel läggs i `~/Spel`. ROM-filer för Commodore 64 och Kickstart för Amiga lägger du in själv.

## Om något går fel

| Problem | Prova |
|---|---|
| Svart skärm efter startmenyn | Stäng av Secure Boot. Prova ett annat grafikuttag. Notera grafikkortets modell. |
| Inget nätverk | Använd sladd. Nyare USB-adaptrar för Wi-Fi kan sakna drivrutin i kärnan 6.12. |
| Fel tangentbord | Ändra med `localectl` eller skriv in ett ärende. |
| Något annat | Ta ett foto av skärmen och notera datorns modell, processor och grafikkort. |
