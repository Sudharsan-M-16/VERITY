# Paired recovery for a persistent local site

Run in Fedora WSL from the source checkout during exclusive maintenance. Close the browser and block new synthetic submissions. If using PowerShell from [the deployment guide](PERSISTENT-DEPLOYMENT.md), use `snapshot -ProductRehearsal` for an interrupted service with automatic resumption on success, then `verify` with the printed ID. Replace `verity-larch` with the installed site. Keep the same operator account, [trusted release store](operator-signing.md) and pinned local images. For the preinstalled synthetic rehearsal only, first run `export VERITY_TRUST_STORE="$HOME/.local/share/verity-product-a963029"`. Keep a WSL terminal open throughout. Confirm that no work is pending and that the worker is healthy before maintenance. Reserve space for two database copies, private archives, temporary sorts, WAL and the retained drill volumes. This is a small, quiescent synthetic-site exercise.

[Historical paired restores](evidence/persistent-site.md) ran on the earlier images. The commands below identify the commercial site. The available range can change each time. Check `docker network ls`, existing subnets and routing before choosing a block. Stop if the source identity, release or backup ID differs from the maintenance record. The restore always uses a fresh target. Monitoring history resides outside these archives.

## Create a recovery point

```bash
python3 scripts/site.py verity-larch health
python3 scripts/site.py verity-larch audit
python3 scripts/site.py verity-larch backup
```

The `backup` command stops writers, verifies the owning project, and leaves both source databases running. It records separate roles and custom-format dumps, SHA-256 table summaries, private site metadata, realm bootstrap, wrapping keys and certificates. It rechecks row summaries after dumping. Only use this method with exclusive maintenance access. It cannot provide one atomic snapshot across independently writable databases.

Copy the printed ID into the prompt. If backup fails, retain the incomplete folder, check space, container state, queue drainage and local permissions. Resolve the cause before repeating. Startup is explicit. For a maintenance window with verified automatic resumption use `snapshot` instead of `backup`. Both stop writers and retain every prior backup. A failed snapshot leaves the operator in control.

```bash
read -r -p "Backup ID " id
python3 scripts/site.py verity-larch verify "$id"
python3 scripts/site.py verity-larch start
```

Verification authenticates the manifest with the site's HMAC key, checks the site and ID and validates every required component. Keep `~/.local/share/verity-sites/verity-larch/` private with mode 0700. The archive under `backups/ID/` contains private credentials and role hashes in unencrypted files. Never publish it. Keep a separately protected copy of `backup.mac` outside the archive, under operator custody. Protect the site and copies with storage encryption. An attacker controlling the live site and MAC key could replace the manifest. The key does not attest release provenance.

## Restore into fresh isolated destinations

First record a cutoff with `audit` **before backup**. A combined verification uses the original loopback port for exact issuer and redirect continuity. Stop the entire source site and confirm there are no listeners. The combined restore checks the authenticated backup metadata and cutoff file before creating storage. After shutdown, sockets may briefly remain in TIME_WAIT. The controller retries ordinary exclusive binds on the complete port range for up to 65 seconds. An occupied port still stops the drill. Investigate the listener and leave other applications alone. Use a previously unused private /24. Check Docker networks, VPN routes, Windows memory and disk before starting the drill. The example is for Larch and assumes `id` holds the printed ID.

```bash
python3 scripts/site.py verity-larch stop
python3 scripts/site.py verity-larch restore "$id" --identity --posting-port 58940 --restore-subnet 10.111.207.0/24
python3 scripts/site.py verity-larch serve
```

In PowerShell use `.\scripts\site.ps1 verity-larch restore BACKUP_ID -Identity -PostingPort 58940 -RestoreSubnet 10.111.207.0/24 -ProductRehearsal`. Pick a **different** unused block for every attempt. Restore never reuses a volume. For database-only verification omit all three restore options. To verify a fresh financial posting without identity use one unused posting port and an unused /24, omitting `--identity`.

The controller verifies site, ID, MAC and every manifest digest first. It creates a random recovery project, two new PostgreSQL clusters with new volumes, restores roles into those empty destinations and compares sorted row hashes and counts across every application and identity table before attaching any writer. Check the enabled users and eight financial invariants. The optional posting stage verifies the pinned image and exercises five brand-new signed receipts and their replays. The expected results are two matched projections, three journals and eight additional zero counts. In combined mode the restored identity database serves production-mode Keycloak on a separate internal network. Two restored API containers share sessions. The auditor must authenticate, reproduce the original fixed-cutoff report and exact CSV hash after the new posting, and log out. New sites also check the second empty synthetic ledger.

Inspect `~/.local/share/verity-sites/verity-larch/verity-recovery-*/result.json`. The target containers stop after each drill with daemon restart disabled. Do not start them manually. Check the source using `history` with the prior mark, `audit` and `smoke`. Treat missing output, source changes or lingering writers as an incident. No procedure promotes the clone or restores over the source. Monitoring data stays in its original volumes outside the paired recovery point. A physically independent restore additionally requires independent access to the approved source and image set, trusted public enrollments, separately protected MAC key, site and identity recovery archive, operator custody and proof of writer fencing. Follow the [host recovery worksheet](EXTERNAL-REPRODUCTION.md#enterprise-recovery-and-bank-evidence-worksheet) before changing any traffic.

A failed MAC, unknown site, incomplete dump, missing image, mismatched table summary, absent realm users or failed ledger check blocks success. Preserve the failed target, inspect its state locally and use a fresh destination for the next attempt. Keep the source unchanged. Run `retention` to reverify every stored set. A malformed or partial set prevents an expiry decision. All sets are kept.

## Operator schedule and retention

Schedule a daily maintenance window in the operator's calendar or task scheduler. Confirm queue drainage, run the sequence above, record the backup ID and verify that service resumed. Repeat before upgrades or key changes. Run the isolated restore weekly and after changes to backup or database versions. No unattended task is installed.

Keep at least seven daily and four weekly verified sets plus the last verified pre-upgrade and pre-rotation sets, associated keys and pinned images. Keep more whenever age, restore evidence, copy custody, incident hold or ownership is uncertain. There is no automatic expiry or deletion. Escalate insufficient space before accepting more work. A same-host copy provides no evidence of surviving host loss.
