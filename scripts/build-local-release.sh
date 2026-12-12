#!/bin/sh
# Run in Fedora WSL from the repository root. Only committed build inputs enter Docker.
set -eu
revision=$(git rev-parse --verify "${1:-HEAD}^{commit}")
tag="verity-local:$(printf '%.7s' "$revision")"
mkdir -p .local
archive=$(mktemp .local/release-XXXXXXXX.tar)
git archive --format=tar --output="$archive" "$revision" Dockerfile .mvn mvnw pom.xml src
docker build --label "org.opencontainers.image.revision=$revision" -t "$tag" - < "$archive"
image=$(docker image inspect --format '{{.Id}}' "$tag")
test "$(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$image")" = "$revision"
digest=$(sha256sum "$archive" | cut -d ' ' -f 1)
printf 'revision=%s\nimage=%s\narchive_sha256=%s\n' "$revision" "$image" "$digest" | tee "$archive.manifest"
