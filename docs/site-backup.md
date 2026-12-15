# Paired recovery for a persistent local site

Run in Fedora WSL from the source checkout. Replace `verity-lotus` with the installed site. Keep the same operator account, trusted release store and pinned local images. Confirm that no work is pending and that the worker is healthy before maintenance. Reserve space for two database copies, private archives, temporary sorts, WAL and the retained drill volumes. This is a small, quiescent synthetic-site exercise.

## Create a recovery point

```bash
python3 scripts/site.py verity-lotus health
python3 scripts/site.py verity-lotus backup
```

The command stops writers, verifies the owning project, and leaves both source databases running. It records separate roles and custom-format dumps, SHA-256 table summaries, private site metadata, realm bootstrap, wrapping keys and certificates. It rechecks row summaries after dumping. Only use this method with exclusive maintenance access. It cannot provide one atomic snapshot across independently writable databases.

Copy the printed ID into the prompt. If backup fails, retain the incomplete folder, check space, container state, queue drainage and local permissions. Resolve the cause before repeating. Startup is explicit.

```bash
read -r -p "Backup ID " id
python3 scripts/site.py verity-lotus verify "$id"
python3 scripts/site.py verity-lotus start
```

Verification authenticates the manifest with the site's HMAC key, checks the site and ID and validates every required component. Keep `~/.local/share/verity-sites/verity-lotus/` private with mode 0700. The archive under `backups/ID/` contains private credentials and role hashes in unencrypted files. Never publish it. Keep a separately protected copy of `backup.mac` outside the archive, under operator custody. Protect the site and copies with storage encryption. An attacker controlling the live site and MAC key could replace the manifest. The key does not attest release provenance.

## Restore into fresh isolated destinations

With spare memory and disk, use a free loopback port and an unused private /24. For a smaller host stop the original stack after verification before the restore drill. Source services are unnecessary for the comparison.

```bash
python3 scripts/site.py verity-lotus restore "$id" --posting-port 58679 --restore-subnet 10.111.250.0/24
```

The drill creates a random target name and new volumes. The identity target has no network. The financial database uses an internal network. The restored API alone publishes a loopback port. It checks both public table sets against the original sorted row hashes, counts enabled VERITY realm users and checks eight financial invariants. The signed posting phase uses the current verified image and the restored producer material. Expect five new receipts and their exact replays, two matched projections, three journals and eight more zero counts. Confirm the result under the printed target's `result.json` in the site directory. Both database targets and the restore services stop after the drill. Omitting the posting option only checks database recovery if the controller permits that mode.

A failed MAC, unknown site, incomplete dump, missing image, mismatched table summary, absent realm users or failed ledger check blocks success. Preserve the failed target, inspect its state locally and use a fresh destination for the next attempt. Keep the source unchanged. This drill does not attach the identity provider to a restored database or promote a replacement writer. Require separate ownership, fencing, trust and authentication checks before a host transfer. The original site's monitoring history resides in its monitoring volumes and is outside the paired database recovery point.

## Operator schedule and retention

Schedule a daily maintenance window in the operator's calendar or task scheduler. Confirm queue drainage, run the sequence above, record the backup ID and verify that service resumed. Repeat before upgrades or key changes. Run the isolated restore weekly and after changes to backup or database versions. No unattended task is installed.

Keep at least seven daily and four weekly verified sets plus the last verified pre-upgrade and pre-rotation sets, associated keys and pinned images. Keep more whenever age, restore evidence, copy custody, incident hold or ownership is uncertain. There is no automatic expiry or deletion. Escalate insufficient space before accepting more work. A same-host copy provides no evidence of surviving host loss.
