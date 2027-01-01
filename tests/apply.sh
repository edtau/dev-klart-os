#!/bin/bash
# The real update channel, taken by the package of an older ISO. Only in a throwaway Debian 13
# container (.github/workflows/apply.yml): it installs, updates, goes back and updates again.
#   /prov/installed.deb  the package as it lies on a computer installed from the older ISO
#   /prov/github/feed    the channel's files, fetched the open way, without an account
set -euo pipefail
: "${FINGERPRINT:?}" "${BUILD:?}"
export DEBIAN_FRONTEND=noninteractive
repo=edtau/dev-klart-os
copy=
say() { printf '\n== %s\n' "$*"; }
version() { dpkg-query -W -f='${Version}' klart-desktop; }

# klart-update, without a token, as on a computer. GitHub lets one address ask sixty times an hour, and
# the runners share theirs: then, and only then, the same files come from a stand-in for its API.
online() {
  local said
  if said=$(klart-update "$@" 2>&1); then echo "$said"; return 0; fi
  echo "$said"
  [[ $said == *"svarade 403"* || $said == *"Error 403"* ]] && [[ -z $copy ]] || return 1
  say "GitHub begränsar hämtningarna just nu. Samma filer läses ur en kopia."
  copy=1
  cp -r /prov/github /tmp/github
  touch /tmp/github/PUBLIC
  python3 -I /src/tests/fake_github.py /tmp/github/feed 8765 none &
  trap "kill $! 2>/dev/null || true" EXIT
  for _ in $(seq 50); do python3 -c 'import socket; socket.create_connection(("127.0.0.1", 8765), 1)' 2>/dev/null && break; sleep 0.2; done
  klart-update github "$repo" "$FINGERPRINT" http://127.0.0.1:8765
  [[ $1 == github ]] || klart-update "$@"
}

apt-get update -qq
apt-get install -y -qq --no-install-recommends /prov/installed.deb dpkg-repack ca-certificates > /dev/null
install -D -m600 /prov/installed.deb /var/lib/klart-update/installed.deb
old=$(version)
say "Installerad: $old"

online github "$repo" "$FINGERPRINT"
new=$(sed -n '/^Package: klart-desktop$/,/^$/s/^Version: //p' /var/cache/klart-update/feed/Packages)
say "I kanalen: $new"
[[ $new == *+b"$BUILD" ]]  # The ISO that was just published, and not the one before.
dpkg --compare-versions "$new" gt "$old"

say "klart-update apply"
online apply
test "$(version)" = "$new"
test -z "$(dpkg --audit)"
klart-update status
say "Igen: inget att göra"
online apply > /tmp/said  # Not through a pipe: what online notes would be lost there.
grep 'Ingen nyare version' /tmp/said
say "Tillbaka"
klart-update rollback
test "$(version)" = "$old"
if klart-update apply; then exit 1; fi  # Paused until the person says so.
say "Och fram igen"
klart-update resume
online apply
test "$(version)" = "$new"
say "GODKÄNT $old till $new${copy:+ (ur en kopia)}"
