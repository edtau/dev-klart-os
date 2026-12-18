#!/bin/bash
# Only run by the synthetic user on the private offline test disk.
set -euE
trap 'echo VM_FAIL_$LINENO' ERR
test "$SUDO_USER" = testuser
test -d /sys/class/dmi/id && grep -qi qemu /sys/class/dmi/id/sys_vendor
test "$(blkid -s LABEL -o value /dev/sr0)" = KLART_PROBE
export DEBIAN_FRONTEND=noninteractive PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
test ! -e /run/live/medium
base=$(cat /mnt/version)
key=$(cat /mnt/keyid)
version() { dpkg-query -W -f='${Version}' klart-desktop; }
test "$(version)" = "$base"
note=/home/testuser/.local/share/klart/scratch.txt
sha256sum "$note" >/tmp/note.sum
/usr/bin/klart-hardware --json
test -s /usr/share/hunspell/sv_SE.dic
test -s /usr/share/hunspell/sv_SE.aff
test -x /usr/bin/ristretto
test -x /usr/bin/mpv
test -x /usr/bin/bluetoothctl
/usr/sbin/cupsd -t
echo 'VM_STAGE hardware'
klart-update configure file:///mnt/upgrade /mnt/upgrade/klart.gpg "$key"
klart-update apply
test "$(version)" = "$base+vm1"
echo 'VM_STAGE upgrade'
klart-update configure file:///mnt/failure /mnt/failure/klart.gpg "$key"
if klart-update apply; then exit 1; fi
test -f /var/lib/klart-update/attempted-vm2
test -f /var/lib/klart-update/paused
test "$(version)" = "$base+vm1"
test -z "$(dpkg --audit)"
sha256sum -c /tmp/note.sum
echo 'VM_STAGE rollback'
sync
systemctl poweroff
