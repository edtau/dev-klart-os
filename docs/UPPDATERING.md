# Uppdatera installerat KLART OS

## Automatiska uppdateringar via GitHub

Varje grönt ISO-bygge på `main` lägger det signerade paketet `klart-desktop` i releasen **uppdatering**. Samma paket finns i ISO:n. `klart-update` hämtar det en gång om dygnet, kontrollerar signaturen, sparar den gamla versionen och backar själv om installationen misslyckas. Förrådet är publikt, så datorn behöver ingen token.

Varje bygge har ett eget nummer i versionen, till exempel `0.5.0~alpha20+b264`. Ett nytt bygge är alltid nyare än det förra och äldre än nästa Alfa. Inställningar → System visar det som **0.5 · Alfa 20 · bygge 264**.

### Snabbast: allt på KLART-datorn

Första gången, i terminalen (Super + T), ett kommando i taget. ISO:n har inte med Debians paketlistor, så `apt update` behövs först:

```sh
sudo apt update
sudo apt install gh git
gh auth login                       # GitHub.com, logga in med webbläsaren
gh repo clone edtau/dev-klart-os && cd dev-klart-os
bash scripts/setup-signing          # skriver ut fingeravtrycket och nästa kommando
```

Flytta `~/klart-signeringsnyckel.asc` till ett USB-minne och ta bort den från datorn. Starta sedan ett bygge: **Actions → Debian Live → Run workflow** på `main`. Det skapar releasen **uppdatering**. När bygget är grönt:

```sh
sudo klart-update github edtau/dev-klart-os FINGERAVTRYCK
sudo systemctl enable --now klart-update.timer
sudo klart-update apply
sudo klart-update status
```

Logga ut och in igen efter uppdateringen: Super + Esc, **Ström …**, **Logga ut**. KLART ber varje program att stänga sitt fönster först. Frågar något om att spara stannar utloggningen där. Sedan uppdaterar datorn sig själv en gång om dygnet, eller direkt med `sudo klart-update apply`.

Uppdateringen gäller KLART:s egna paket. Debians program, som Firefox och LibreOffice, uppdateras av Debians säkerhetsuppdateringar. Ett nytt Debianprogram som bara läggs till i en ny ISO kommer inte med i uppdateringen.

Debians säkerhetsuppdateringar installeras automatiskt en gång om dygnet med unattended-upgrades (`/etc/apt/apt.conf.d/52klart-auto-upgrades`), aldrig i livesystemet och utan automatisk omstart. Inställningar → System visar när de senast kördes och om en omstart behövs. Övriga uppdateringar görs som vanligt med `sudo apt update && sudo apt upgrade`. Emulatorerna följer med `klart-desktop`. VICE (C64) finns bara i ISO:n, eftersom det ligger i Debians contrib.

### Ollama och den lokala AI:n

Ollama kommer samma väg, i paketet `klart-ollama`, direkt efter skrivbordet. Arbetar AI:n just då väntar Ollama till nästa dag. Den nya provas innan den tas i bruk. Svarar den inte kommer den gamla tillbaka av sig själv, och skrivbordet berörs inte. Modellerna rörs aldrig. Tillbaka för hand: `sudo klart-update rollback ollama`.

### 1. Signeringsnyckel, en gång

En egen nyckel bara för KLART. CI signerar med den, så en läckt token räcker inte för att få in ett falskt paket.

**Enklast:** öppna en terminal där `gpg` och GitHub CLI finns och `gh` är inloggad, på din dator eller i en Codespace för förrådet (**Code → Codespaces → Create codespace on main**). Kör:

```sh
unset GITHUB_TOKEN       # bara i en Codespace: dess egen token får inte skriva hemligheter
gh auth login            # välj GitHub.com och logga in med webbläsaren
bash scripts/setup-signing
```

Skriptet skapar nyckeln, lägger den som hemligheten `KLART_SIGNING_KEY` och fingeravtrycket som variabeln `KLART_SIGNING_FINGERPRINT` i förrådet. Det sparar en säkerhetskopia i `~/klart-signeringsnyckel.asc` och skriver ut fingeravtrycket. Flytta säkerhetskopian offline. I en Codespace laddar du ner den och tar sedan bort Codespacen.

**För hand:**

```sh
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key 'KLART uppdateringar' ed25519 sign 2y
gpg --with-colons --list-keys 'KLART uppdateringar' | awk -F: '$1=="fpr"{print $10; exit}'
gpg --armor --export-secret-keys 'KLART uppdateringar'
```

Öppna förrådet på GitHub: **Settings → Secrets and variables → Actions**. Under **Secrets** skapar du `KLART_SIGNING_KEY` med hela blocket från sista raden, inklusive `BEGIN` och `END`. Under **Variables** skapar du `KLART_SIGNING_FINGERPRINT` med fingeravtrycket, 40 tecken.

**Skapa kanalen direkt:** **Actions → Debian Live → Run workflow** på `main`. Bygget publicerar ISO:n och releasen **uppdatering**. Arbetsflödet **Update channel** signerar sedan om den varje måndag, eftersom signaturen gäller i tio dagar. **Update from the channel** provar kanalen efter varje ny ISO: de två föregående utgåvorna uppdateras, backar och uppdateras igen.

### 2. Token för datorn, bara om förrådet görs privat igen

GitHub: **Settings → Developer settings → Fine-grained tokens → Generate new token**.

- **Repository access:** Only select repositories → `edtau/dev-klart-os`
- **Permissions:** Contents → Read-only. Inget annat.
- **Expiration:** till exempel ett år.

### 3. På det installerade KLART OS

Kräver ett system installerat från bygge 25 eller senare. Ett äldre system behöver först `klart-desktop` 0.5.0~alpha5 installerat för hand.

Med ett publikt förråd hoppar du över `klart-update token`.

```sh
sudo klart-update token
sudo klart-update github edtau/dev-klart-os FINGERAVTRYCK
sudo systemctl enable --now klart-update.timer
sudo klart-update status
```

Det första kommandot frågar efter token utan att visa den och sparar den så att bara root kan läsa den. Det andra hämtar kanalen, kontrollerar att nyckeln har just det fingeravtrycket och sparar källan. Avbryts något ändras ingenting.

| Behov | Kommando |
|---|---|
| Uppdatera nu | `sudo klart-update apply` |
| Backa till förra versionen | `sudo klart-update rollback` |
| Fortsätta efter ett fel eller en återställning | `sudo klart-update resume` |
| Byta token | `sudo klart-update token` |

Statusen syns också under **Inställningar → System → Uppdateringsstatus**.

### 4. När förrådet blir publikt

```sh
sudo klart-update token --remove
```

Dra sedan tillbaka token på GitHub.

## Manuell uppdatering och äldre versioner

### KLART OS 0.5 Alfa 1

[Hämta aktuell testavbildning](../README.md) för en ny virtuell maskin. En ny ISO uppdaterar inte en befintlig installation. Se **Inställningar → System → Uppdateringsstatus** och kontrollera installerad version med `dpkg-query -W klart-desktop`. Under 0.5 Alfa 1 är paketversionen `0.5.0~alpha1`, under Alfa 2 `0.5.0~alpha2` , under Alfa 3 `0.5.0~alpha3`, under Alfa 4 `0.5.0~alpha4`, under Alfa 5 `0.5.0~alpha5`, under Alfa 6 `0.5.0~alpha6`, under Alfa 7 `0.5.0~alpha7` , under Alfa 8 `0.5.0~alpha8` under Alfa 9 `0.5.0~alpha9`, under Alfa 10 `0.5.0~alpha10` under Alfa 11 `0.5.0~alpha11` under Alfa 12 `0.5.0~alpha12` under Alfa 13 `0.5.0~alpha13` under Alfa 14 `0.5.0~alpha14` under Alfa 15 `0.5.0~alpha15` under Alfa 16 `0.5.0~alpha16`, under Alfa 17 `0.5.0~alpha17`, under Alfa 18 `0.5.0~alpha18`, under Alfa 19 `0.5.0~alpha19` och under Alfa 20 `0.5.0~alpha20`.

[Återställningsprovet för bygge 16](https://github.com/edtau/dev-klart-os/actions/runs/50274940307) använde en signerad testuppdatering i en isolerad gäst. Provet omfattade avbruten installation, återställning och grafisk omstart. Det ger ingen publik uppdateringskanal. Anvisningarna nedan gäller äldre versioner.

## Från bygge 11 eller 12 till 0.4 Alfa 3

[Debianpaket 0.4 med kontrollsumma](https://github.com/edtau/dev-klart-os/actions/runs/50236077616/artifacts/17199497615) · [Uppgraderingsprov](https://github.com/edtau/dev-klart-os/actions/runs/50236077616)

Ta en kopia av den avstängda testmaskinen före provet. Starta den installerade gästen och kontrollera att `dpkg-query -W klart-desktop` visar `0.3.0~alpha2` eller `0.4.0~alpha1`. Testmaskinen ska köra Debian 13 för amd64 med åtkomst till Debians paketkällor. Vid uppgradering från bygge 11 tillkommer Writer, Calc och språkfiler. I Codespaces saknar gästen nätverk. Använd då [liveprovet](MOLNTEST.md).

Packa upp zip-filen i en tom katalog i testgästen. Kontrollera källan och kör ett kommando i taget där. Avbryt om kontrollsumman avviker, om APT rapporterar fel eller om program oväntat ska tas bort.

```sh
sha256sum -c klart-desktop_0.4.0~alpha3_amd64.deb.sha256
sudo apt update
sudo apt install ./klart-desktop_0.4.0~alpha3_amd64.deb
dpkg-query -W klart-desktop
```

- [ ] Bekräfta version `0.4.0~alpha3`. Spara arbetet och starta om testgästen.
- [ ] Logga in. Öppna den tidigare snabbanteckningen med **Super + S**. Kontrollera dina fönstertitlar och färgval.
- [ ] Öppna Writer och Calc från **Program** i Utforskaren. Prova att spara och öppna egna testfiler. Om något saknas, dokumentera felet och återgå till kopian av den avstängda maskinen.

Provet byggde de gamla paketen från källkoden till bygge 11 respektive 12 och uppgraderade dem i varsin ren Debian-container. I båda fallen kontrollerades en ändrad autostartfil, en anteckning med ÅÄÖ och egna inställningar för mörkt läge och fönstertitlar. En full uppgradering med grafisk omstart och återställning på disk återstår. En nyinstallation från ISO provas separat.

## KLART OS 0.3

[Debianpaket 0.3 med kontrollsumma](https://github.com/edtau/dev-klart-os/actions/runs/50124027919/artifacts/17149102654) · [Paketprov](https://github.com/edtau/dev-klart-os/actions/runs/50124027919)

Kontrollera versionen med `dpkg-query -W klart-desktop`. På en separat testinstallation som redan har paketet från bygge 9 kan du använda följande kommandon från katalogen med det uppackade 0.3-paketet. Kontrollera källan och säkerhetskopiera egna ändringar först. Fortsätt bara om kontrollsumman stämmer.

```sh
sha256sum -c klart-desktop_0.3.0~alpha2_amd64.deb.sha256
sudo apt install ./klart-desktop_0.3.0~alpha2_amd64.deb
```

Spara arbetet, logga ut och logga in igen. Om du har en egen Labwc-konfiguration kan den ha företräde. Jämför i så fall titelraden i din konfiguration med den levererade i `/etc/xdg/labwc/rc.xml`.

Paketprovet i en ren container gick från `0.3.0~alpha2` till en testversion med samma kod. Övergång från ett installerat 0.2-skrivbord behöver provas separat.

## KLART OS 0.2

Kontrollera först `dpkg-query -W klart-desktop`. När `0.2.0~alpha2` redan är installerat kan du hoppa över övergången från bygge 7. Nya versioner av det här paketet ska gå via APT och hantera skrivbordsinställningarna som konfigurationsfiler. Spara alltid en kopia av användarens ändringar innan du provar en ny version.

[Debianpaket 0.2 med kontrollsumma](https://github.com/edtau/dev-klart-os/actions/runs/50077495039/artifacts/17128216532) · [Test av installation och versionsbyte](https://github.com/edtau/dev-klart-os/actions/runs/50077495039)

Testet körs i en ren Debian 13-container med samma skrivbordskod i två paketversioner. Det kontrollerar att en ändrad autostartfil och en anteckning finns kvar. Verifiering från ett äldre grafiskt system med användarändringar och efter omstart återstår. För att prova 0.2 från molnet är live-läget enklast.

## 1. Vad uppdateras?

| Del | Metod | Begränsning |
|---|---|---|
| Live-system | `make cloud-refresh` följt av `make cloud-start` | Den virtuella disken lämnas orörd. |
| Debian 13 och vanliga program | APT från Debian | Kräver fungerande paketkällor och nät i det installerade systemet. |
| KLART-skrivbordet | Ett versionsmärkt `klart-desktop` för amd64 | Manuell installation av ett lokalt Debianpaket. Automatiska uppdateringar av KLART saknas. |

[Provet i Debian 13](https://github.com/edtau/dev-klart-os/actions/runs/50056756405) installerade version `0.1.0~alpha7.1` och uppgraderade till ett tillfälligt paket med högre versionsnummer och samma programkod. En lokal ändring i autostart och en anteckning i hemkatalogen fanns kvar. Det var ett paketprov i en ren container. Uppgradering i en installerad grafisk session återstår.

**Använd först en separat testinstallation med säkerhetskopia.** Molngästen saknar nätverkskort. Kommandona nedan avser installerat KLART OS med åtkomst till Debians paketkällor. Kör dem aldrig på värden för Codespaces eller på en annan Linuxdistribution. Paketet ändrar den lokala inloggningen på tty1.

## 2. Debian

Kontrollera att datorn kör Debian 13 trixie på amd64, att säkerhetskällorna för trixie finns och att en aktuell återställningskopia går att läsa. Kör kommandona stegvis med administratörsrättigheter och granska föreslagna ändringar innan du bekräftar.

```sh
cat /etc/os-release
dpkg --print-architecture
sudo apt update
apt-cache policy
apt list --upgradable
sudo apt upgrade
```

Avbryt vid fel på källor eller signaturer. Efter uppdatering av kärnan, starta om och verifiera att inloggning och skrivbord fungerar.

## 3. Första övergången från bygge 7

Hämta [testpaketet och kontrollsumman](https://github.com/edtau/dev-klart-os/actions/runs/50056756405/artifacts/17117077996) från den granskade körningen. Om filen gått ut finns byggreceptet i projektet vid revision `984cd39`. Använd 0.1-paketet i detta mellanled eftersom startprogrammet ändras i 0.2. SHA-256 upptäcker överföringsfel. Kontrollera även att källan och git-revisionen är betrodda. Packa upp i en tom katalog, använd en terminal där och kör ett kommando i taget. Fortsätt bara om kontrollsumman stämmer.

```sh
sha256sum -c klart-desktop_0.1.0~alpha7.1_amd64.deb.sha256
sudo apt install ./klart-desktop_0.1.0~alpha7.1_amd64.deb
dpkg-query -W klart-desktop
```

Bygge 7 lade startprogrammet lokalt i `/usr/local/bin/klart`. Det kan skymma det nya programmet i `/usr/bin`. Flytta bara undan en identisk fil när paketet har installerats. Om kopiorna skiljer sig eller en säkerhetskopia redan finns, stanna och granska dem manuellt.

```sh
test -x /usr/bin/klart &&
  test -f /usr/local/bin/klart &&
  test ! -L /usr/local/bin/klart &&
  test ! -e /usr/local/bin/klart.before-deb &&
  cmp /usr/local/bin/klart /usr/bin/klart &&
  sudo mv -n /usr/local/bin/klart /usr/local/bin/klart.before-deb
hash -r
command -v klart
```

Sista raden ska visa `/usr/bin/klart`. Logga ut och in igen. Testa sök, snabbanteckning, terminal och båda utforskarna. Starta om och läs anteckningen igen. Vid fel, använd säkerhetskopian från före försöket.

## 4. Nästa skrivbordsversion

Hämta det granskade paketet från [Desktop update](https://github.com/edtau/dev-klart-os/actions/workflows/desktop.yml). Använd samma kontroll och `sudo apt install ./filnamn.deb` med den nya filens exakta namn. Den lokala startfilen behöver bara hanteras en gång. Granska eventuella frågor om ändrade konfigurationsfiler. Upprepa omstartsprovet. Ingen ny ISO krävs för en vanlig paketuppgradering.

För utveckling, höj `packaging/VERSION` när skrivbordets innehåll ändras. Kör `make test desktop-deb`. Filerna skrivs till `build/packages/`. Innan bredare distribution återstår att verifiera omstart efter uppgradering, signera distributionen och prova återställning.
