#!/bin/sh
# Signed index refresh and read-only package comparison on a disposable local image.
set -eu
cd "$(dirname "$0")/.."
case "$#" in
    0) image=$(cat docs/evidence/2026-12-14-service-pair/postgres.id);;
    1) test "$1" = --v21 || exit 2; image=$(cat docs/v21/postgres/postgres.id);;
    *) exit 2;;
esac
test "$(docker image inspect --format '{{.Id}}' "$image")" = "$image"
ca=$(readlink -f /etc/ssl/certs/ca-certificates.crt || true)
if ! test -s "$ca"; then ca=$(readlink -f /etc/pki/tls/certs/ca-bundle.crt); fi
test -s "$ca"
docker run -i --rm --pull=never --read-only --security-opt=no-new-privileges \
    --tmpfs /var/lib/apt/lists:rw,nosuid,nodev,size=96m \
    --tmpfs /var/cache/apt:rw,nosuid,nodev,size=128m \
    --tmpfs /tmp:rw,nosuid,nodev,size=64m \
    -v "$ca:/tmp-ca.crt:ro" --entrypoint sh "$image" -es <<'END'
export LC_ALL=C
for suite in debian/trixie debian/trixie-updates debian-security/trixie-security; do
    echo "deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://deb.debian.org/${suite%/*} ${suite#*/} main"
done >/tmp/review.list
aptcmd() {
    cmd=$1
    shift
    "$cmd" -o Acquire::https::CaInfo=/tmp-ca.crt -o Acquire::Languages=none \
        -o Dir::Etc::sourcelist=/tmp/review.list -o Dir::Etc::sourceparts=- "$@"
}
aptcmd apt-get update --error-on=any >&2
sha256sum /var/lib/apt/lists/*InRelease >&2
dpkg-query -W -f='${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\n' >/tmp/installed
awk '!/pgdg/{print $1}' /tmp/installed >/tmp/names
aptcmd apt-cache policy $(cat /tmp/names) >/tmp/policy
awk '/^[^ ]+:$/ {name=$1;sub(/:$/,"",name)} /Candidate:/ {print name,$2}' /tmp/policy >/tmp/candidates
arch=$(dpkg --print-architecture)
while read -r pkg installed src ver; do
    case "$ver" in *pgdg*) continue;; esac
    candidate=$(awk -v p="$pkg" -v native="${pkg%:$arch}" '$1==p || $1==native {print $2}' /tmp/candidates)
    test -n "$candidate" || { echo "Missing candidate for $pkg" >&2; exit 1; }
    if dpkg --compare-versions "$candidate" gt "$installed"; then state=NEWER
    elif dpkg --compare-versions "$candidate" eq "$installed"; then state=SAME
    else exit 1; fi
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$pkg" "$installed" "$src" "$ver" "$candidate" "$state"
done </tmp/installed
END
