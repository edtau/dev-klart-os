# Provbilder från utvecklingsversionen

Bilderna i katalogen togs i [en separat Wayland-session](https://github.com/edtau/dev-klart-os/actions/runs/50072721032) med ett vanligt lokalt konto och syntetiska filer. De visar GTK-gränssnittet på Debian 13.

**Använd inte ISO-bygge 8.** [BIOS- och UEFI-proven](https://github.com/edtau/dev-klart-os/actions/runs/50076033150) och [webbläsarprovet](https://github.com/edtau/dev-klart-os/actions/runs/50076185186) visade att utforskarna försvann vid återställning från fokusläget. Det tidigare Wayland-provet upptäckte inte felet.

Version 0.2.0~alpha2 tar bort popuptexten från skrivbordsknappar och återför tangentbordsfokus. [Det utökade Wayland-provet](https://github.com/edtau/dev-klart-os/actions/runs/50077494999) använder virtuell mus och tangentbord. Se [senaste status](../../../README.md) för ISO-prov.

Kör `git pull --ff-only`, stoppa gästen och kör `make cloud-refresh` för att avlägsna bygge 8 ur aktiv cache. Eventuell installation på virtuell disk ligger kvar och uppdateras separat.
