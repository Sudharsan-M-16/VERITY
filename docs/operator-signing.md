# Local operator signatures

Use Fedora WSL at the repository root. The operator controls the Linux account and its private trust directory. A party with write access to the trust store can change the trust decision. Preserve the public enrollment and revocation records independently of deployment backups. Treat the rehearsal store as synthetic only. It confers no production authority or release approval.

## Start with an empty trust directory

Use a normal Linux Git clone with the target images loaded. Keep the private key outside the repository, deployment, backups and trust directory. The following example creates a new key interactively. Choose a passphrase and authenticate its public fingerprint out of band before enrollment. For a separate signing machine, repeat public enrollment with the verified key at each destination. Transfer only the revision-image directory with the signed BOM, signature and principal to the corresponding trust directory.

```bash
set -eu
umask 077
export VERITY_TRUST_STORE="$HOME/.local/share/verity-signers"
key="$HOME/.ssh/verity-release-01"
mkdir -p "$HOME/.ssh"
test ! -e "$key"
ssh-keygen -t ed25519 -f "$key"
ssh-keygen -lf "$key.pub"
python3 scripts/operator_sign.py enroll operator-01 "$key.pub"
```

The default store is the path above. Keep the same environment when calling the deployment tool. Signing requires the full revision, an immutable local Docker image with that revision label and the actual inventory. Recompute the inventory in a Linux checkout using the existing release generator. Its two read-only container invocations extract the JAR and package database. Review the BOM and the build inputs before signing.

```bash
rev=3630245de3f773c0ed251a48c5421bb66f04a205
image=$(docker image inspect --format '{{.Id}}' "verity-local:${rev:0:7}")
bom=$(mktemp)
python3 verify/release_inventory.py "$rev" "$image" > "$bom"
sha256sum "$bom"
```

After review, issue the attestation and verify independently.

```bash
python3 scripts/operator_sign.py sign operator-01 "$key" "$bom" "$rev" "$image"
python3 scripts/operator_sign.py verify "$rev" "$image"
```

Repeat the inventory and signature steps for rollback revision `fa79a57903805060b926f9da59424b091baf7d2f`. Verification rechecks the Docker ID, image revision label, Git build archive digest, stored BOM checksum, signer and signature. The signer attests to the inventory accuracy and origin. Verification does not rebuild an image or establish source-to-binary equivalence.

## Rotate and revoke

Enroll a new key under a fresh name such as `operator-02`. Review and sign every active and rollback artifact with the replacement, then verify each. Archive prior public statements for audit before replacement. Run `python3 scripts/operator_sign.py revoke operator-01` in each trust store. Revocation permanently blocks that principal in that directory. If compromise is suspected, revoke immediately and suspend deployment until replacement artifacts pass. Never restore a stale trust store over newer revocations.

## Local observations

The separate store `$HOME/.local/share/verity-rehearsal-9535cbb` explicitly enrolled a disposable Ed25519 test public key. No default enrollment occurred. Signing and verification succeeded for both local images. The current BOM was `docs/evidence/3630245-bom.json` and the compatible previous inventory came from retained `provenance-VEK4bX7J/bom.json`. Its SHA-256 was `d1106c1854dca5ec5368d2c4150d903bdbf317e5481e0ef99a4f14a5ce533cb0`. A separate temporary copy rejected a missing enrollment, appended newline in the stored inventory, revoked principal and incorrect image. Use `python -B -m unittest verify.test_operator_sign` for the two offline tests.
