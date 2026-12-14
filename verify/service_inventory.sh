#!/bin/sh
# Inspect only the locally qualified service images, without starting a server.
set -eu
base=docs/evidence/2026-12-14-service-pair
(cd "$base" && sha256sum -c SHA256SUMS >&2)
inspect_image() {
    id=$(cat "$base/$1.id")
    test "$(docker image inspect -f '{{.Id}}' "$id")" = "$id"
    docker run --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
        --pull never --entrypoint /bin/sh -i "$id" -es
}
inspect_image postgres <<'POSTGRES'
for exe in postgres psql pg_dump pg_restore pg_basebackup; do
    binary="/usr/lib/postgresql/18/bin/$exe"
    links=$(ldd "$binary")
    if echo "$links" | grep -q 'not found'; then exit 1; fi
    for file in $(echo "$links" | awk '$2=="=>" && $3~/^\// {print $3}'); do
        resolved=$(readlink -f "$file")
        owner=$(dpkg-query -S "$resolved")
        printf 'link\t%s\t%s\n' "$exe" "$owner"
    done
done
dpkg-query -W -f='package\t${binary:Package}\t${Version}\n'
POSTGRES
inspect_image grafana <<'GRAFANA'
for dir in /usr/share/grafana/public/app/plugins /usr/share/grafana/plugins-bundled /var/lib/grafana/plugins; do
    if [ -d "$dir" ]; then find "$dir" -name plugin.json -type f -printf 'plugin\t%p\n'; else printf 'absent\t%s\n' "$dir"; fi
done
GRAFANA
