#!/bin/bash
# This test deliberately breaks a package. Only run inside a fresh, disposable container.
set -euo pipefail
test "${KLART_TEST_DISPOSABLE:-}" = 1 && test -f /.dockerenv && test "$PWD" = /tmp || exit 1
export LC_ALL=C
apt-get update -qq
apt-get install -y --no-install-recommends apt-utils gnupg dpkg-repack /src/build/previous/*.deb
previous=$(dpkg-query -W -f='${Version}' klart-desktop)
test "$previous" = '0.4.0~alpha3'
# As on a system installed from the ISO: the untouched package of the installed version.
install -D -m600 /src/build/previous/*.deb /var/lib/klart-update/installed.deb
version=$(cat /src/packaging/VERSION)
check_version() {
    test "$(dpkg-query -W -f='${Version}' klart-desktop)" = "$1"
    test "$(dpkg-query -W -f='${db:Status-Status}' klart-desktop)" = installed
    grep -q 'lokalt val' /etc/xdg/labwc/autostart
    cmp /home/lab/.local/share/klart/scratch.txt /tmp/expected
}
echo '# lokalt val' >> /etc/xdg/labwc/autostart
mkdir -p /home/lab/.local/share/klart
printf 'ÅÄÖ\n' > /tmp/expected
cp /tmp/expected /home/lab/.local/share/klart/scratch.txt
export GNUPGHOME=$(mktemp -d)
trap 'gpgconf --kill all || true; rm -rf "$GNUPGHOME"' EXIT
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key 'KLART CI <ci@example.invalid>' ed25519 sign 1d
fingerprint=$(gpg --with-colons --list-keys | awk -F: '$1=="fpr"{print $10; exit}')
update() { python3 -I /src/packaging/klart-update "$@"; }
publish() { bash /src/scripts/publish-apt "$1" "$2" "$fingerprint"; }
publish "$(echo /src/build/packages/*.deb)" /tmp/feed
if update configure file:///tmp/feed /tmp/feed/klart.gpg 0000000000000000000000000000000000000000; then exit 1; fi
test ! -f /etc/klart/updates.sources
update configure file:///tmp/feed /tmp/feed/klart.gpg "$fingerprint"
cp feed/InRelease original-release
sed -i 's/Origin: KLART/Origin: Invalid/' feed/InRelease
if update apply; then exit 1; fi
check_version "$previous"
echo "PASS wrong key and modified release rejected"
mv original-release feed/InRelease
cp feed/klart-desktop.deb original-deb
printf 'corrupt' >> feed/klart-desktop.deb
if update apply; then exit 1; fi
check_version "$previous"
echo "PASS corrupt package rejected before upgrade"
mv original-deb feed/klart-desktop.deb
update apply
check_version "$version"
test -x /usr/sbin/klart-update
test -x /usr/bin/klart-hardware
/usr/bin/klart-hardware --json
/usr/sbin/klart-update status
/usr/sbin/klart-update apply
check_version "$version"
echo "PASS signed upgrade $previous to $version and no-op on repeat"
/usr/sbin/klart-update rollback
check_version "$previous"
test -f /var/lib/klart-update/paused
if update apply; then exit 1; fi
echo 'PASS explicit rollback, pause and retained note and configuration'
update resume
dpkg-deb -R /src/build/packages/*.deb /tmp/broken
printf '#!/bin/sh\nexit 1\n' > /tmp/broken/DEBIAN/postinst
chmod 755 /tmp/broken/DEBIAN/postinst
dpkg-deb --build --root-owner-group /tmp/broken /tmp/broken.deb
publish /tmp/broken.deb /tmp/other
update configure file:///tmp/other /tmp/other/klart.gpg "$fingerprint"
if update apply; then exit 1; fi
test -f /var/lib/klart-update/paused
check_version "$previous"
test -z "$(dpkg --audit)"
echo "PASS automatic rollback after failed postinst, clean package state and retained data"

# GitHub Release channel: private with a token first, then public without one.
update resume
token=ghp_KlartTest0123456789abcdefghijklmnopqrstu
mkdir /tmp/github
cp -a /tmp/feed /tmp/github/feed
python3 -I /src/tests/fake_github.py /tmp/github/feed 8765 "$token" &
server=$!
trap 'kill $server 2>/dev/null || true; gpgconf --kill all || true; rm -rf "$GNUPGHOME"' EXIT
for _ in $(seq 50); do python3 -c 'import socket; socket.create_connection(("127.0.0.1", 8765), 1)' 2>/dev/null && break; sleep 0.2; done
api=http://127.0.0.1:8765
if update github edtau/dev-klart-os "$fingerprint" "$api"; then exit 1; fi
grep -q 'file:///tmp/other' /etc/klart/updates.sources
test ! -f /etc/klart/github.json
echo "PASS private release refused without a token and old source kept"
if printf 'inte en token\n' | update token; then exit 1; fi
printf '%s\n' "$token" | update token
test "$(stat -c '%a %U' /etc/klart/github-token)" = '600 root'
if update github edtau/dev-klart-os 0000000000000000000000000000000000000000 "$api"; then exit 1; fi
update github edtau/dev-klart-os "$fingerprint" "$api"
grep -q 'URIs: file:///var/cache/klart-update/feed' /etc/klart/updates.sources
update apply
check_version "$version"
test ! -e /tmp/github/LEAKED
/usr/sbin/klart-update status | tee /tmp/status
grep -q 'Kanal GitHub edtau/dev-klart-os med token' /tmp/status
echo "PASS private GitHub release with token: signed upgrade $previous to $version, token not sent to storage"
update rollback
update resume
touch /tmp/github/PUBLIC
update token --remove
test ! -e /etc/klart/github-token
update apply
check_version "$version"
/usr/sbin/klart-update status | grep -q 'Kanal GitHub edtau/dev-klart-os publik'
echo "PASS same channel as a public release without a token"
sed -i 's/Origin: KLART/Origin: Invalid/' /tmp/github/feed/InRelease
update rollback
update resume
if update apply; then exit 1; fi
check_version "$previous"
echo "PASS tampered release from GitHub refused"
cp /tmp/feed/InRelease /tmp/github/feed/InRelease
update resume
rm /var/lib/klart-update/installed.deb
update apply
check_version "$version"
test ! -e /var/lib/klart-update/previous.pristine
test "$(dpkg-deb -f /var/lib/klart-update/previous.deb Version)" = "$previous"
cmp /var/lib/klart-update/installed.deb /tmp/github/feed/klart-desktop.deb
echo "PASS rebuilt backup when no untouched package exists, untouched package kept after upgrade"

# Ollama in the same channel: the real program, packed again as newer versions.
ollama() { dpkg-query -W -f='${Version}' klart-ollama; }
packed() {  # packed VERSION [BROKEN]: the same Ollama with another number, or one that cannot start here.
    test -d /tmp/ollama || dpkg-deb -R /src/build/ollama/klart-ollama_*.deb /tmp/ollama
    sed -i "s/^Version: .*/Version: $1/" /tmp/ollama/DEBIAN/control
    if [[ -n ${2:-} ]]; then mv /tmp/ollama/usr/lib/klart-ollama/bin/ollama /tmp/whole; printf '#!/bin/sh\nexit 127\n' > /tmp/ollama/usr/lib/klart-ollama/bin/ollama; chmod 755 /tmp/ollama/usr/lib/klart-ollama/bin/ollama; fi
    dpkg-deb --build --root-owner-group -Zzstd -z1 /tmp/ollama /tmp/klart-ollama.deb > /dev/null
    if [[ -n ${2:-} ]]; then mv /tmp/whole /tmp/ollama/usr/lib/klart-ollama/bin/ollama; fi
    rm -rf /tmp/next; bash /src/scripts/publish-apt "$(echo /src/build/packages/*.deb)" /tmp/next "$fingerprint" /tmp/klart-ollama.deb
    rm -rf /tmp/github/feed; mkdir /tmp/github/feed; cp /tmp/next/{klart-ollama.deb,klart-desktop.deb,Packages,Packages.gz,klart.gpg,InRelease} /tmp/github/feed/
}
serve() { runuser -u lab -- env HOME=/home/lab OLLAMA_HOST=127.0.0.1:11434 ollama serve > /tmp/serve.log 2>&1 & sleep 4; }
id lab > /dev/null 2>&1 || useradd -d /home/lab lab; chown -R lab /home/lab
packed 0.90.0-1klart
/usr/sbin/klart-update apply | tee /tmp/said
if grep -q Ollama /tmp/said; then exit 1; fi
test ! -e /var/cache/klart-update/feed/klart-ollama.deb
echo "PASS a computer without Ollama does not get it"
apt-get install -y -qq --no-install-recommends /src/build/ollama/klart-ollama_*.deb > /dev/null
first=$(ollama); number=${first%-*}
/usr/sbin/klart-update status | grep -qx "Ollama $first"
# The program says its own number, so a package that claims another one does not pass.
if /usr/sbin/klart-update apply; then exit 1; fi
test "$(ollama)" = "$first"; check_version "$version"; test -z "$(dpkg --audit)"
test ! -e /var/lib/klart-update/paused
/usr/sbin/klart-update apply | grep -q 'hoppas över'
echo "PASS an Ollama that is not what it says is taken back, and the desktop's updates go on"
packed "$number-8klart" broken
if /usr/sbin/klart-update apply; then exit 1; fi
test "$(ollama)" = "$first"; HOME=/root /usr/bin/ollama --version | grep -q "$number"
test ! -e /var/lib/klart-update/paused
echo "PASS an Ollama that cannot start here is taken back"
packed "$number-9klart"
serve
exec 9<> /dev/tcp/127.0.0.1/11434
/usr/sbin/klart-update apply | grep -q 'Ollama arbetar'
test "$(ollama)" = "$first"
exec 9>&-; sleep 1
echo "PASS an Ollama at work is left alone"
SECONDS=0
/usr/sbin/klart-update apply | tee /tmp/said
echo "METRIC ollama_uppdatering_s $SECONDS"
grep -q 'Ollama uppdaterad till' /tmp/said
test "$(ollama)" = "$number-9klart"; check_version "$version"
if pgrep -x ollama; then ls -l /proc/$(pgrep -xo ollama)/exe; exit 1; fi
test ! -e /var/cache/klart-update/feed/klart-ollama.deb
du -h /var/lib/klart-update/ollama-previous.deb
serve; python3 -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:11434/api/version').read())" | grep -q "$number"
pkill -x ollama
echo "PASS a newer Ollama from the signed channel, and the old server is gone"
/usr/sbin/klart-update rollback ollama
test "$(ollama)" = "$first"; check_version "$version"; test ! -e /var/lib/klart-update/paused
/usr/sbin/klart-update apply | grep -q 'hoppas över'
/usr/sbin/klart-update resume
/usr/sbin/klart-update apply | grep -q 'Ollama uppdaterad till'
printf 'skadad' >> /tmp/github/feed/klart-ollama.deb
/usr/sbin/klart-update rollback ollama; /usr/sbin/klart-update resume
if /usr/sbin/klart-update apply; then exit 1; fi
test "$(ollama)" = "$first"; test ! -e /var/lib/klart-update/ollama-skipped
echo "PASS Ollama goes back by hand, stays there until resume, and a damaged package is refused"
