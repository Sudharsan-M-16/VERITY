#!/bin/sh
# Local cryptographic rehearsal only. Never enroll this temporary signer for deployment.
set -eu
revision=$(git rev-parse --verify "${1:-HEAD}^{commit}")
image=$(docker image inspect --format '{{.Id}}' "verity-local:$(printf '%.7s' "$revision")")
mkdir -p .local
out=$(mktemp -d .local/provenance-XXXXXXXX)
keydir=$(mktemp -d /dev/shm/verity-sign-XXXXXXXX)
trap 'rm -f "$keydir/key" "$keydir/key.pub"; rmdir "$keydir"' EXIT
ssh-keygen -q -t ed25519 -C local-fixture -N '' -f "$keydir/key"
printf 'fixture %s\n' "$(cat "$keydir/key.pub")" > "$out/allowed"
python3 verify/release_inventory.py "$revision" "$image" > "$out/bom.json"
ssh-keygen -Y sign -f "$keydir/key" -n verity-local-release "$out/bom.json"
verify() {
    ssh-keygen -Y verify -f "$out/allowed" -I "$1" -n verity-local-release -s "$out/bom.json.sig"
}
verify fixture < "$out/bom.json"
python3 verify/release_inventory.py "$revision" "$image" > "$out/rebuilt.json"
cmp "$out/bom.json" "$out/rebuilt.json"
if verify stranger < "$out/bom.json"; then exit 1; fi
if sed 's/"verity:image"/"modified"/' "$out/bom.json" | verify fixture; then exit 1; fi
sha256sum "$out/bom.json"
python3 - "$out/bom.json" <<'PY'
import json, sys
with open(sys.argv[1]) as f:
    bom = json.load(f)
print(bom['metadata'])
print("PASS", len(bom['components']), "components including",
      sum('hashes' in c for c in bom['components']), "nested jars")
PY
