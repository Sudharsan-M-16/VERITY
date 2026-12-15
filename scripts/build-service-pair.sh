#!/bin/sh
# Build without tagging or replacing either qualified image. Retain logs on failure.
set -eu
umask 077
cd "$(dirname "$0")/.."
mkdir -p .local
out=$(mktemp -d .local/service-pair.XXXXXXXX)
echo "$out"
git rev-parse HEAD > "$out/revision"
baseline=docs/evidence/2026-12-14-service-pair
update=docs/evidence/fa79a57-grafana-update
git diff --quiet HEAD -- infra/postgres infra/monitoring/grafana scripts/build-service-pair.sh "$baseline" "$update" || exit 1
(cd "$baseline"; sha256sum -c SHA256SUMS)
(cd "$update"; sha256sum -c SHA256SUMS)
for name in postgres grafana; do
    reference=$baseline
    context=infra/postgres
    if [ "$name" = grafana ]; then context=infra/monitoring/grafana; reference=$update; fi
    sha256sum "$context/Dockerfile" > "$out/$name.source"
    cmp "$reference/$name.source" "$out/$name.source"
    docker build --no-cache --pull --progress=plain --iidfile "$out/$name.id" "$context" > "$out/$name.build" 2>&1
    id=$(cat "$out/$name.id")
    echo "$id" | grep -Eq '^sha256:[0-9a-f]{64}$'
    test "$(docker image inspect -f '{{.Id}}' "$id")" = "$id"
    docker run --rm --pull=never --network=none --read-only --cap-drop=ALL \
        --security-opt=no-new-privileges --entrypoint dpkg-query "$id" \
        -W '-f=${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\n' > "$out/$name.tsv"
    test -s "$out/$name.tsv"
    # Compare against reviewed package bytes, independent of the new build's own manifest.
    cmp "$reference/$name.tsv" "$out/$name.tsv"
done
(cd "$out"; sha256sum revision *.source *.id *.tsv > SHA256SUMS; sha256sum -c SHA256SUMS)
