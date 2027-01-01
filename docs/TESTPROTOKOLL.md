# Provprotokoll för KLART OS

[Bygge 16](prov/16/README.md) · [Bygge 14](prov/14/README.md) · [Bygge 12](prov/12/README.md) · [Bygge 11](prov/11/README.md) · [Bygge 7](prov/7/README.md)

Kopiera mallen till en fil med versionsnummer och provdatum. Ange **godkänt**, **underkänt** eller **ej kört** för varje rad. Fyll inte i godkänt enbart för att motsvarande inställning finns i koden.

## 1. Identitet

| Uppgift | Resultat |
|---|---|
| Testare och datum | |
| Git-revision och länk till bygge | |
| ISO-filnamn och SHA-256 | |
| Maskin, CPU, minne, grafik, SSD | |
| Skärm, skalning och energiläge | |
| Firmware, Secure Boot, QEMU-version | |
| Paketlista och referensversion | |

## 2. Reproducerbar start

Kör kommandona i README i ordning. Välj Live vid första provet. Vid installationsprovet väljer du installationsalternativet och bara den nya virtuella disken. Anslut ingen fysisk enhet. Spara skärmbilder på eventuella fel och kopiera feltexten.

| Prov | Förväntat | Utfall |
|---|---|---|
| BIOS Live | Skrivbord, Alt + Tab, terminal, svensk layout | Ej kört |
| BIOS installation | Slutförd installation på test.qcow2 | Ej kört |
| BIOS disk | Egna inloggningsuppgifter, ingen ISO | Ej kört |
| UEFI Live | Grafisk session från samma ISO | Ej kört |
| UEFI installation | Installerare och EFI-systempartition | Ej kört |
| UEFI disk | Start från EFI på disk, fil kvar vid nästa start | Ej kört |
| Strömmeny | Avbryt ger ingen strömåtgärd | Ej kört |
| Sökning | Fil med blanksteg och ÅÄÖ öppnas | Ej kört |
| Snabbanteckning | Text finns kvar efter Escape | Ej kört |
| Återställning | Gå till textkonsol om labwc inte startar | Ej kört |

### UEFI i QEMU

För ett separat UEFI-prov med Debianpaketet ovmf kan du använda följande från projektroten. Använd en ny katalog för varje prov och behåll samma kopia av UEFI-variablerna mellan installation och diskstart. Detta prov testar inte Secure Boot.

```bash
set -eu
(cd dist && sha256sum -c SHA256SUMS)
uefi=$(mktemp -d)
echo "$uefi"
cp /usr/share/OVMF/OVMF_VARS_4M.fd "$uefi/vars.fd"
qemu-img create -f qcow2 "$uefi/disk.qcow2" 32G
start_klart_uefi() {
  qemu-system-x86_64 -machine q35,accel=kvm:tcg -m 4096 -smp 2 \
    -vga std -nic none -no-reboot \
    -drive if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
    -drive if=pflash,format=raw,unit=1,file="$uefi/vars.fd" "$@"
}
start_klart_uefi -boot d -cdrom dist/klart-os-trixie-amd64.iso
start_klart_uefi -boot d -cdrom dist/klart-os-trixie-amd64.iso \
  -drive file="$uefi/disk.qcow2",format=qcow2,if=virtio
start_klart_uefi -drive file="$uefi/disk.qcow2",format=qcow2,if=virtio
```

Stäng den första gästen efter liveprovet. Installera i den andra. Kontrollera sedan att tredje starten fungerar utan ISO. Spara filen och upprepa den sista raden för att testa beständighet.

## 3. Mätning

Använd samma utrustning för alla jämförelser. Lagra försöken som CSV med kolumner för revision, maskin, test, kall eller varm start, försök, millisekunder och eventuellt fel. Mät från knapptryckning till första användbara bildruta. Gör 5 uppvärmningar och minst 30 giltiga försök. Sortera värdena och använd observation nummer 29 som P95 vid 30 försök. Ange fel separat, även timeouter. För tomgång används fem minuters mätning efter stabilisering.

| Arbetsmoment | Median | P95 | Fel | Godkänt |
|---|---|---|---|---|
| Sökruta | | | | |
| Programträff | | | | |
| Filträff | | | | |
| Utforskare | | | | |
| Terminal | | | | |
| Anteckningar | | | | |

## 4. Beslut

Ange kvarvarande fel, hur de återskapas, risk för dataförlust, beslut om publicering och senast fungerande version. Ta bort personliga filnamn och hemligheter ur bifogade loggar.

## 5. Automatiskt rökprov utan hårddisk

[QEMU Live](https://github.com/edtau/dev-klart-os/actions/workflows/smoke.yml) är avsett att följa en lyckad byggkörning på huvudgrenen. Ett manuellt prov kan använda valt körnings-ID och nummer. Spara alltid build.txt och SHA256SUMS med underlaget.

På en Linuxdator med QEMU och OVMF kan du köra `python3 scripts/smoke bios` och `python3 scripts/smoke uefi`. Provet använder en dator utan nätkort och hårddisk. QEMU sparar bildrutor under evidence/. Provet väljer Live, tar en referensbild och provar Super + T följt av Alt + F4. Därefter provas Super + Space följt av Escape. För båda krävs förändring när fönstret öppnas och återgång nära referensbilden när det stängs. Granska även bilderna manuellt. En specifik bakgrundsfärg krävs inte. Provet påvisar varken installation på disk eller att en fysisk GPU fungerar.

## 6. Installationstest i isolerad gäst

Kör `python3 scripts/install-smoke` för BIOS och `python3 scripts/install-smoke --uefi` för UEFI. Använd en separat Linuxmiljö med QEMU, qemu-img, OpenSSL, cpio, xorriso, OVMF och Python 3. Pillow behövs för förhandsvisningen. [Arbetsflödet](../.github/workflows/smoke.yml) visar alla steg.

Provet verifierar kontrollsumman och extraherar installationskärnan och initrd från ISO:n. En tillfällig kopia av initrd får automatiska svar för installation på den enda anslutna disken, en ny virtuell disk på 32 GiB. Gästens nät är avstängt. Varje prov får ett eget tillfälligt lösenord till testkontot. ISO:n innehåller ingen sådan svarsfil. UEFI-provet använder en egen kopia av firmwarevariablerna och kontrollerar att GRUB finns på EFI-partitionen.

1. Bekräfta att installationen har skrivbord, startprogram, konfiguration och testkonto. Kontrollera diskfilen med qemu-img.
2. Starta från disk utan ISO och logga in på tty1 med virtuellt tangentbord. Öppna terminal, sök och arbetslayout. Växla fokus två gånger och granska bilden.
3. Öppna Super + S, skriv en provrad och stäng med Escape. Begär avstängning via ACPI och kontrollera diskfilen igen.
4. Starta från samma disk en andra gång. Logga in på seriell konsol i den isolerade gästen och verifiera SHA-256 för exakt innehåll i snabbanteckningen. Tillfälliga diskar och inloggningsuppgifter tas bort efter provet.

Testet använder en särskild installationsstart. Prova även startmenyn, manuella val vid partitionering, svensk inmatning, låsning och grafisk återöppning av anteckningen. Secure Boot och fysisk hårdvara kräver egna prov.

## 7. Program och tangentbord

[Inventeringen](../.github/workflows/inventory.yml) läser paketstatus, programstarter och kommandon från SquashFS efter att kontrollsumman är verifierad. Jämför tabellerna mellan två prov. Kontrollera även att program som har egna startkommandon går att använda.

I den svenska livegästen med BIOS öppnar provet ett nytt filfönster, växlar till helskärm och öppnar ytterligare en flik. Ctrl + L, två punkter och Enter ska öppna den överordnade mappen. Ctrl + Tab följt av Ctrl + Skift + Tab ska återvända till samma vy. Granska även bilderna i evidence/bios. Vid jämförelse mellan lägena ska flikens innehåll vara olika.

[Separat programprov](../.github/workflows/apps.yml) startar Labwc på en virtuell skärm och använder muspekare och kortkommandon för att kontrollera flikar, delning, sökning, redigerare och webbläsare med en lokal testsida.

Vid fel i enbart BIOS-provet kan en ändring som redan startar QEMU Live på main använda `[test-bios]` i commit-meddelandet. Detta kör om BIOS med senaste lyckade huvudgrensbygge. Kontrollera alltid artefaktnamn, revision och kontrollsumma. `[test-iso]` kör hela matrisen. När en ny ISO blir klar körs samtliga fyra prov automatiskt.

## Datorn provar sig själv

Sök efter **Prova datorn**, eller öppna **Inställningar → System → Prova fönster, ljud och tangenter**. Först öppnar KLART sina egna fönster på egen hand, mäter dem och tar en bild av varje steg. Rör inget så länge; Esc avbryter. Sedan ber KLART om några riktiga tangenter, spelar två toner och frågar om det bara en människa kan se. Sist frågar det om datorn får somna i tjugo sekunder.

I **Dokument/KLART prov** ligger sedan:

- `KLART prov DATUM.pdf`: datorn, vad som gick bra (✓), vad som inte gick (✗), vad som inte kunde provas (–), det som är kvar att prova för hand före beta, och bilderna.
- `KLART-testlista DATUM.md`: testlistan, ikryssad där provet svarar på hela raden. Svarar det bara på en del står det "Delvis provat". Originalet rörs inte.

Provet kör i en egen tom hemmapp, så dina filer, anteckningar och webbläsare öppnas aldrig och syns inte på någon bild. Nätverkets namn, skärmens serienummer och anslutna enheter skrivs inte ut. Inget skickas från datorn. Volym och ljusstyrka ställs tillbaka.

Bara det som datorn gör själv, i en terminal:

```sh
klart prov --sjalv
```

I molnet körs samma prov på Wayfire med frostat glas och KLART:s skrivbord av [prov.yml](../.github/workflows/prov.yml).

## Mätning på riktig dator

Starta live eller installerat system. Stäng andra program, öppna en terminal med Super + T och kör:

```sh
klart matning
```

Verktyget mäter hur lång tid det tar att läsa allt som Super + Mellanslag kan hitta, fem uppvärmningar och 30 mätningar, med median och 95:e percentilen, och sedan tiden från en bokstav till svaret (`sok_bokstav_ms`). Det vilar sedan i 60 sekunder och mäter använt minne (MemTotal minus MemAvailable) och CPU över alla kärnor. Ange en annan vilotid med `klart matning 300`. Resultatet sparas i `~/.cache/klart/matning.txt`. För in värdena här tillsammans med datorns modell, processor, grafikkort och om systemet var live eller installerat.

| Dator | Läge | Sök median / P95 | Minne i tomgång | CPU i tomgång | Start |
|---|---|---|---|---|---|
| | | | | | |

