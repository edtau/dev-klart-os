# Provprotokoll för KLART OS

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
    -vga virtio -nic none -no-reboot \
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

[QEMU Live](https://github.com/edtau/dev-klart-os/actions/workflows/smoke.yml) är avsett att följa en lyckad byggkörning från och med bygge 7 på huvudgrenen. Äldre parallella byggförsök saknar den aktuella testprofilen. Ett manuellt prov kan använda valt körnings-ID och nummer. Spara alltid build.txt och SHA256SUMS med underlaget.

På en Linuxdator med QEMU och OVMF kan du köra `python3 scripts/smoke bios` och `python3 scripts/smoke uefi`. Provet använder en dator utan nätkort och hårddisk. QEMU sparar bildrutor under evidence/. Provet väntar på enfärgad bakgrund, skickar Super + T, letar efter en stor förändring och använder Alt + F4 för att kontrollera återgången.

Detta är en bildbaserad indikator. Granska skärmbilderna manuellt. En ändrad bakgrundsfärg kräver att testet uppdateras. Ett godkänt prov visar inte att filer har installerats på disk, att terminalen tar emot kommandon eller att datorns verkliga grafik fungerar.

## 6. Installationstest i isolerad gäst

`python3 scripts/install-smoke` använder QEMU, qemu-img, cpio och xorriso. Testet extraherar installationskärnan och initrd från den kontrollerade ISO-filen. En extra svarskatalog läggs till i en tillfällig kopia av initrd. Den används enbart i en virtuell BIOS-maskin utan nätkort med en ny, tom virtuell disk på 32 GiB. Installeraren får partitionera just den virtuella disken automatiskt. Inga svarsfiler läggs in i distributionsavbilden. Testkontot har inget användbart lösenord.

Provet kräver att labwc, startprogrammet, konfigurationen och testkontot finns på målet. Därefter körs en separat start utan ISO, installationskärna eller extra initrd. Testet letar efter en inloggningsprompt på seriell konsol. Detta är inte ett manuellt test av installationsmenyn, den grafiska inloggningen eller ett bevis för att alla datorer stöds. Den tillfälliga gästen tas bort efter provet.
