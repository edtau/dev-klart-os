#!/bin/bash
# Build test-only media from this revision. The private key never leaves tmp.
set -euo pipefail
export LC_ALL=C
export GNUPGHOME=$(mktemp -d)
trap 'gpgconf --kill all || true; rm -rf "$GNUPGHOME"' EXIT
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key 'KLART VM <vm@example.invalid>' ed25519 sign 1d
fingerprint=$(gpg --with-colons --list-keys | awk -F: '$1=="fpr"{print $10; exit}')
root=$(mktemp -d)
mkdir "$root/media"
# The version installed from the ISO: 0.5.0~alpha20+b264 from a main build, as build.txt says.
version=$(sed -n 's/^klart-desktop=//p' dist/build.txt 2>/dev/null | head -1)
version=${version:-$(cat packaging/VERSION)}
python3 scripts/desktop-deb --version "$version+vm1" --out "$root/good"
bash scripts/publish-apt "$root"/good/*.deb "$root/media/upgrade" "$fingerprint"
dpkg-deb -R "$root"/good/*.deb "$root/bad"
sed -i 's/^Version: .*+vm1$/Version: '"$version"'+vm2/' "$root/bad/DEBIAN/control"
printf '#!/bin/sh\ntouch /var/lib/klart-update/attempted-vm2\nexit 1\n' > "$root/bad/DEBIAN/postinst"
chmod 755 "$root/bad/DEBIAN/postinst"
dpkg-deb --build --root-owner-group "$root/bad" "$root/bad.deb"
bash scripts/publish-apt "$root/bad.deb" "$root/media/failure" "$fingerprint"
echo "$version" > "$root/media/version"
echo "$fingerprint" > "$root/media/keyid"
cp tests/guest-recovery.sh "$root/media/run.sh"
xorriso -as mkisofs -R -J -V KLART_PROBE -o build/recovery.iso "$root/media"
