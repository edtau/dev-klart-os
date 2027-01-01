# Regler för Claude i KLART OS

KLART OS är Eddies eget skrivbord på Debian 13: Wayland, Wayfire (Labwc som reserv), GTK 3 och Python.
Svara på svenska och kort. Utvecklingsreglerna i [CONTRIBUTING.md](CONTRIBUTING.md) gäller alltid.

## Var är du?

```sh
cat /etc/klart-build; dpkg-query -W klart-desktop   # svarar båda: en dator med KLART
grep -c boot=live /proc/cmdline                     # 1: live-USB, inget sparas vid omstart
```

Saknas KLART arbetar du bara i koden. Säg då att inget är provat på riktig hårdvara.

## Datorn är på riktigt

- Undersök fritt, men ändra ingenting på datorn utan att fråga först.
- Kör inte `sudo`. Skriv kommandot, säg vad det gör och hur det ångras, och låt Eddie köra det.
- Starta aldrig `klart-install` och skriv aldrig till en disk. Installationen raderar hela disken.
- Kör inte `tests/*.sh` här. De är gjorda för CI och tar över sessionen.
- Starta inte om, logga inte ut och byt inte fönsterhanterare utan att fråga.
- Läs inte `~/klart-signeringsnyckel.asc`, `~/.ssh`, lösenord eller webbläsarens profil.
- Förrådet är publikt. Loggar och skärmbilder kan visa namn, filer och nätverk. Spara dem i
  `evidence/`, som git hoppar över, och rensa det du citerar.

## Arbetsgång

1. **Undersök** utan att ändra. Mät utgångsläget.
2. **Föreslå** högst fem förbättringar, viktigast först: vad du såg, vad som blir bättre, vad som kan
   gå sönder. Vänta på Eddies val.
3. **Ändra en sak i taget** på en egen gren från `main`, med ett test som hade upptäckt felet.
4. **Prova**: `make test`, `make lint` om ruff finns, och sedan på datorn (se nedan).
5. **Mät igen** på samma dator och på samma sätt. Blev det inte bättre, säg det och ta bort ändringen.
6. **Visa** skillnaden och fråga innan något läggs på `main`. `main` är en utgåva: den bygger en ny ISO
   och ett nytt `klart-desktop` som installerade datorer hämtar själva.

## Undersöka och mäta

```sh
klart matning              # sökning, minne, processor och start. En minut, rör inget
klart prov --sjalv         # öppnar fönster i en egen hemmapp och skriver en rapport med bilder. Fråga först, tar över skärmen
klart logg                 # skrivbordets logg, fel från Wayfire och krascher
systemd-analyze blame | head -20; systemd-analyze critical-chain
systemctl --failed; systemctl --user --failed
journalctl -b -p warning --no-pager | tail -80
```

Datorns hälsa som text, utan namn på personer, filer eller nätverk:

```sh
cd /usr/share/klart && python3 -B -c 'import health; f = health.collect(); print(health.report(f, health.findings(f)))'
```

Mät minst tre gånger när skillnaden är liten. Claude Code använder själv minne och processor, så jämför
bara mätningar som gjorts på samma sätt. Provet för hårdvaran är
[KLART-testlista.md](live/config/includes.chroot/etc/skel/Dokument/KLART-testlista.md). Bocka bara av det
du själv har sett fungera, och lämna ljud, viloläge och känsla till Eddie.

## Se och styra skärmen

`grim` ingår. `wtype` och `wlrctl` installeras med `sudo apt install wtype wlrctl`.

```sh
mkdir -p evidence
setsid -f klart files >/dev/null 2>&1; sleep 2      # även: settings, notes, ai, shortcuts, terminal
wlrctl toplevel list
grim evidence/utforskaren.png                       # läs sedan bilden
```

- Säg till innan du tar bilder eller trycker tangenter, så att privata fönster kan stängas.
- `wtype` skriver i fönstret som är framme, och det kan vara din egen terminal. Ta fram rätt fönster
  med `wlrctl toplevel focus`, bekräfta med en bild och skriv sedan.
- Returtangenten från `wtype` har betett sig olika i olika sessioner. Kontrollera med en ny bild.
- Skriv aldrig i ett fönster med Eddies osparade arbete.
- Frostat glas, skalning och skärpa syns bara på riktig hårdvara. Fotografera både ljust och mörkt.

## Prova en ändring på datorn

Anteckningar och AI startar direkt ur koden, till exempel `python3 -B desktop/notesapp.py`. Be Eddie
stänga det installerade fönstret först, annars svarar det i stället. Stäng aldrig KLART Terminal: du kör
troligen i den. Terminalen och resten provas som paket:

```sh
v=$(dpkg-query -W -f='${Version}' klart-desktop)
case $v in *+b*) ;; *) v="$v+b0" ;; esac            # utan byggnummer skulle uppdateringar stoppas
python3 scripts/desktop-deb --version "$v+prov1"
```

Eddie installerar det med `sudo apt install ./build/packages/klart-desktop_….deb` och loggar ut och in.
Är `klart-update` påslaget ersätter nästa bygge på `main` det av sig självt. Hämta vägen tillbaka innan
du ber om installationen:

```sh
gh release download uppdatering -R edtau/dev-klart-os -p klart-desktop.deb -D build/tillbaka
# ångra: sudo apt install --allow-downgrades ./build/tillbaka/klart-desktop.deb
```

## Utseendet

Läs [docs/DESIGN.md](docs/DESIGN.md) före varje ändring i gränssnittet. Det viktigaste:

- Så få knappar och linjer som möjligt. Många linjer stör Eddies ögon. Skilj åt med luft och yta.
- Mått hämtas från `desktop/design.py` och färger från `desktop/palette.py`, aldrig egna värden.
- Allt ska gå att göra med tangentbordet. Ingen fast panel och ingen filyta på skrivbordet.
- Text i gränssnittet är svensk, med engelska i `desktop/en.json`. "LUFT" syns aldrig för användaren.
- Det ska kännas lätt på en gammal dator. Inga nya beroenden, tjänster eller nätanrop utan att fråga.

## Var saker finns

| Plats | Innehåll |
|---|---|
| `desktop/` | Skrivbordet. Logik i egna moduler, GTK i `ui.py`, `explorer.py`, `*app.py` och `*page.py` |
| `live/config/` | ISO:n: paketlistor, hookar, `klart` och `klart-session` |
| `packaging/` | Kommandon i `klart-desktop`: uppdatering, mätning, installation, spel |
| `tests/` | `test_*.py` är enhetstester. `*.sh` och `*_probe.py` hör till CI |
| `docs/BEGRANSNINGAR.md`, `CHECKLIST.md` | Vad som inte fungerar än och vad som är gjort. Håll dem sanna |
| `docs/WHITEPAPER.md` | Skapas ur `docs/chapters.json`. Ändra aldrig filen för hand |

## När du är klar

Skriv vad du ändrade, mätvärden före och efter, vad som inte kunde provas och hur det ångras.
