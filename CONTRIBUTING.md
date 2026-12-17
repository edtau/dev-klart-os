# Utvecklingsregler

1. Börja med ett användningsfall, ett förväntat resultat och ett fel som testet kan upptäcka.
2. Separera logik från grafik, disk, nätverk och systemkommandon. Använd tillfälliga kataloger och ersätt externa kommandon i enhetstester.
3. Ändra minsta möjliga del. Lägg in regressionstest för varje rättat fel. Vid ändrade genvägar uppdateras XML, tester och README tillsammans.
4. Kör make test. Ändring av byggkedja eller session kräver också ISO-prov. Rapportera alla prov som inte kunde köras.
5. En ändring som påstås ge bättre prestanda behöver mätvärden före och efter på samma dator.
6. Granska privilegierad byggkod före sammanslagning. Pull requests ska inte få köra privilegierade ISO-byggen.
7. Testa nya systemversioner i en separat virtuell maskin. Vid fel används senast fungerande version och en återställande Git-commit. Skriv inte om delad historik.
8. I AI-stödda försök sparas rensad fråga, modell, versionsreferens, ändring och resultat. Använd syntetiska testdata. Kör aldrig modellens svar som ett skalkommando.

## Testnivåer

- `node tests/contracts.cjs` läser menyer, genvägar, paket och byggkrav.
- `python3 -B -m unittest discover -s tests -v` kontrollerar logik och VM-kommandon utan att starta om en dator.
- `make test` kör ovanstående, kontrollerar skalsyntax och att dokumenten matchar källan.
- `make iso` bygger och granskar ISO. Ingen fysisk disk skrivs.
- `make boot`, `make install-test` och `make disk-test` kräver interaktion i QEMU.
- För ändringar i GTK, labwc eller systemtjänster används även [provprotokollet](docs/TESTPROTOKOLL.md).
