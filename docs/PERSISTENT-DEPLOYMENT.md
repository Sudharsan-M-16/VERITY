# Persistent VERITY on Windows and Fedora WSL

## V2.1 on the qualified host

For a read-only tour, [open the offline replay](EXTERNAL-REPRODUCTION.md#v21-local-checkout) and leave all services stopped. For real synthetic operations use **Maple**. It is already installed with the [V2.1 application and service images](v21/qualification.json). Do not reinstall, reseed or rotate credentials to inspect it. Use the same Windows and FedoraLinux-42 accounts, PowerShell 7 and the existing private Fedora Docker daemon. Keep all other sites stopped. Maple and the older Willow use the same port block.

In the first terminal check memory, disk, active workloads, routes and ports 59040–59043. Stop on a failed check, wrong site or unexpected listener. The switch selects the enrolled local V2 rehearsal store. No production trust follows from it.

```powershell
Set-Location "$HOME\VERITY-v21"
$site = 'verity-maple21'
.\scripts\site.ps1 $site preflight
.\scripts\site.ps1 $site status
.\scripts\site.ps1 $site validate -V2Rehearsal
.\scripts\site.ps1 $site serve -V2Rehearsal
```

Keep that terminal open for supervision. After `Ready`, in a second terminal run the following.

```powershell
Set-Location "$HOME\VERITY-v21"
$site = 'verity-maple21'
.\scripts\site.ps1 $site health -V2Rehearsal
.\scripts\site.ps1 $site queue 'tenant=demo-merchant-01' -V2Rehearsal
.\scripts\site.ps1 $site links
```

First visit only, run `.\scripts\site.ps1 $site browser-setup`. Verify the public CA fingerprint with the operator, import that CA under Authorities in the dedicated Firefox profile and close it. Never bypass a browser warning. Then run `.\scripts\site.ps1 $site open` to open both `https://127.0.0.1:59040/console/index.html` and `https://127.0.0.1:59043/d/verity-operations`. Follow [browser trust and login](#browser-trust-and-login) using `verity-maple21` in place of `verity-larch`. Use `operator-auditor` and its enrolled time-based second factor. Read only the needed enrollment file on a private Fedora terminal. Keep credentials out of screen shares, tickets and logs.

In Transactions inspect `TXN-80405`, follow a receipt through the ledger, then inspect the settlement evidence and a fixed-cutoff report. In Grafana check target availability and queue age. On failure inspect `status`, `logs` and `evidence` before acting. A failed write with HTTP 503 has an uncertain outcome. Wait at least the advertised two seconds, reconcile the original receipt and preserve its exact identity and payload. Only a confirmed `QUEUE_PRESSURE` refusal qualifies for the bounded automatic signed retry.

Use the second terminal for a planned stop. Run the first block again to resume. An in-place restart uses `.\scripts\site.ps1 $site restart -V2Rehearsal` followed by `health`.

```powershell
.\scripts\site.ps1 $site stop
.\scripts\site.ps1 $site status
```

### V2.1 maintenance and new sites

- In a separate maintenance window with the site running, `.\scripts\site.ps1 $site snapshot -V2Rehearsal` pauses writers, takes a paired backup and resumes on success. For the quiescent path exercised on Maple use `backup` instead. Check `status` before resuming. Verify the returned identifier with `.\scripts\site.ps1 $site verify BACKUP_ID -V2Rehearsal`. Replace `BACKUP_ID` with the printed ID. Retain the pair and all recovery keys.
- For a [paired restore rehearsal](site-backup.md), stop the source, confirm the original port block is free and supply a **new, unused** /24 in place of `NEW_CIDR`. Use `.\scripts\site.ps1 $site restore BACKUP_ID -Identity -PostingPort 59040 -RestoreSubnet NEW_CIDR -V2Rehearsal`. Verify both manifests, fresh posting, replay and source backup again. Never target the source. The [146-table comparison](v21/operations.json) excludes monitoring history and uses one host.
- For change control use `.\scripts\site.ps1 $site plan` and a verified paired backup. Only use the full adjacent target printed by `plan` with `upgrade` or `rollback`, the correct trust selector and verified images. The V2.1 to V2 application rollback keeps the updated database and identity service pins. An earlier commercial writer cannot run on this migrated schema. **Cedar** (`verity-cedar21`, ports 59060–59063) holds the completed `PAY-105` dispute and transition evidence. Leave it stopped during Maple use. Inspect history only, without rerunning earlier stages.
- For a new site follow [host preparation](#install-another-local-site) and [signer enrollment](operator-signing.md) with the [V2.1 pins](../scripts/site_config.py). The default install now selects `d08752a3392787b9a8990030877f551ee0927957`. On a prepared rehearsal host, choose an unused site name in `$newSite`, four unused ports starting at `$port` and four free /24s starting at `$subnet`. Run `.\scripts\site.ps1 $newSite preflight` then `.\scripts\site.ps1 $newSite install -Port $port -Subnet $subnet -V2Rehearsal`. Use the new name in both terminal blocks. Only on a fresh synthetic fixture, `.\scripts\site.ps1 $newSite smoke -V2Rehearsal` writes the five-event example. An independent operator must enroll and verify their own trusted artifacts and omit the rehearsal switch.
- Fresh V2 and V2.1 bootstraps set stop/resume thresholds of **256/128 globally and 64/32 for each initial tenant**. With the [review controller](review-closure/RESULTS.md), start installs a [managed database trigger](../infra/managed-tenant-admission.sql) before writers. New tenants then receive 64/32 in the creation transaction. Restart and upgrade leave earlier missing, disabled, paused and custom policies untouched. Use the scripts from the review checkout for this behavior. The original Maple checkout above predates it. `queue` reports READY and RETRY separately from evidence waiting for prerequisites. For **isolated unbounded benchmarks only**, record current settings first. Use `queue-limit 'global:0:0'` and `queue-limit 'tenant=demo-merchant-01:0:0'` for each relevant tenant with the site command and appropriate trust selector. Restore original values with the same command, inspect `queue` and verify again after restart. Review [the measured trade-off](v21/PERFORMANCE.md) before changing limits.
- Check warnings on `start`, `health`, `queue` and `queue-limit`. An unbounded tenant has neither a shared nor a tenant limit. Shared-only coverage allows one tenant to fill the queue. Tenant-only coverage lacks an aggregate ceiling. Inspect each scope and choose limits explicitly before bulk ingestion. Raw source migrations warn about unbounded tenants without installing the site trigger. Earlier signed application images retain their original migrations.
- The signed site client retries only a verified HTTP 429 `QUEUE_PRESSURE` with `Retry-After: 2`. It waits two seconds plus 1–500 ms of jitter, sends the same payload and source identity with a fresh nonce and signature, and stops after five retries per event or 60 per batch. On HTTP 503 or an uncertain transport outcome, reconcile the receipt before considering an exact replay. A delay alone never establishes the outcome.

## V2 rehearsal

For the read-only review, simply [open the offline demo](v2/engineering.md#try-the-offline-review). The instructions here apply only to the two retained V2 installations in the owner's FedoraLinux-42 environment. No fresh install, reseed, upgrade or trust change is needed. **Ash** (`verity-ashv2`) holds the smoke and product batches. **Willow** (`verity-willowv2`) holds the completed dispute and recovery history. Operate one at a time. Keep Spruce, Orchid and the commercial sites separate.

Use the original Windows and Fedora accounts. Start a PowerShell terminal with Fedora Docker available and keep it open until a planned stop. Check the preflight output and the target before running `serve`. The V2 flag selects the enrolled **local rehearsal** store. Never replace it with an unverified identity.

```powershell
Set-Location "$HOME\VERITY-v2"
$site = 'verity-ashv2'
.\scripts\site.ps1 $site preflight
.\scripts\site.ps1 $site status
.\scripts\site.ps1 $site validate -V2Rehearsal
.\scripts\site.ps1 $site serve -V2Rehearsal
```

Wait for `Ready`. In a second PowerShell terminal inspect readiness and the site addresses.

```powershell
Set-Location "$HOME\VERITY-v2"
$site = 'verity-ashv2'
.\scripts\site.ps1 $site health -V2Rehearsal
.\scripts\site.ps1 $site queue 'tenant=demo-merchant-01' -V2Rehearsal
.\scripts\site.ps1 $site links
```

For the first visit only, run `.\scripts\site.ps1 $site browser-setup`. Verify the site's public CA fingerprint with the owner, import the printed CA only into the dedicated Firefox profile and close that window. Then run `.\scripts\site.ps1 $site open`. The launcher opens both VERITY and Grafana. Ash uses HTTPS on loopback ports 59052 and 59055. For Willow, set `$site = 'verity-willowv2'` in **both** terminals and use its separate CA and ports 59040 and 59043.

Use the [browser trust and login](#browser-trust-and-login) procedure with the selected site's directory in place of `verity-larch`. On the private Fedora terminal the auditor enrollment file for Ash is `~/.local/share/verity-sites/verity-ashv2/secrets/enrollment/operator-auditor`. Use its time-based second factor. Keep passwords, setup keys and recovery data off screen shares and out of Git. In Transactions inspect `TXN-80405`, then follow its receipt to the ledger. To review the resolved case on Willow, search for `PAY-105` and inspect decision history. Do not replay earlier dispute stages against a later state.

For a planned stop use the second terminal. Start again with the first block. The stop command preserves volumes.

```powershell
.\scripts\site.ps1 $site stop
.\scripts\site.ps1 $site status
```

For a backup during a separate maintenance window, `.\scripts\site.ps1 $site snapshot -V2Rehearsal` pauses writers and resumes after success. Run `.\scripts\site.ps1 $site verify BACKUP_ID` with the returned identifier. Follow [the recovery procedure](site-backup.md) in an isolated destination with the V2 rehearsal selector and source stopped for dual restore. Retain the pre-upgrade pair. The commercial binary cannot be rolled back in place after migration to V2. Never restore over either source database. See [the verified pair of restores](v2/engineering.md#financial-regression-and-upgrade).

The signed V2 application is explicitly selected by its [full source revision](RELEASE-CANDIDATE.md#v2-local-evaluation). At the V2 checkpoint the controller defaulted to the commercial version. Use the V2.1 section above for the current default. The following Larch instructions concern the older installation.

This profile keeps synthetic INR, identity and monitoring data on one host. Use it for local qualification and operator training. The [commercial run](product/verification.md) covers the transition between `3630245` and `a963029`. The [original deployment evidence](evidence/persistent-site.md) describes the previous pair and infrastructure. The commercial checkout is separate. Do not use it to modify Spruce or Orchid. [Release approval](RESIDUAL-WORK.md) remains open. The [disposable staging harness](design/enterprise-staging.md) has a separate lifecycle and does not own any of these volumes.

## On the qualified host

Use this section only for the existing local **Larch** rehearsal. For a fresh host start with [installation](#install-another-local-site). The source checkout alone does not include the approved images, enrolment records, private state or identities.

The branch `codex/commercial-product` has its own worktree. Use the same Windows account and FedoraLinux-42 user. `verity-larch` is already installed. It holds the worked financial examples. Keep the existing volumes. Leave other projects stopped. Check the site name, disk space and running containers before starting. No install, rotation or data generation is needed for ordinary use. The explicit `-ProductRehearsal` option selects the existing operator-enrolled **test** public identity. It cannot approve a release. Without that flag, provide the separate [operator trust store](operator-signing.md). No command enrolls a signer implicitly.

In a PowerShell terminal run the following. Installation is also a repeatable check of an existing matching site.

```powershell
Set-Location "$HOME\VERITY-product"
.\scripts\site.ps1 verity-larch preflight
.\scripts\site.ps1 verity-larch status
.\scripts\site.ps1 verity-larch validate -ProductRehearsal
.\scripts\site.ps1 verity-larch serve -ProductRehearsal
```

Keep that terminal open until you stop the site. Wait for `Ready`. Initial database setup, realm import, removal of the bootstrap mounts and the first Prometheus scrapes take time. A stopped migration container with exit code zero is normal. A running container alone is insufficient evidence of readiness.

In another PowerShell terminal use the same directory.

```powershell
Set-Location "$HOME\VERITY-product"
.\scripts\site.ps1 verity-larch health -ProductRehearsal
.\scripts\site.ps1 verity-larch links
.\scripts\site.ps1 verity-larch browser-setup
```

### Browser trust and login

`links` prints two loopback addresses and writes **only the public CA** under the per-user VERITY directory. The directory name is the SHA-256 of the DER certificate. Confirm the fingerprint against the operator's original CA before import. `browser-setup` opens a dedicated Firefox profile for that site and CA. In Privacy & Security, open Certificates, View Certificates, Authorities and Import. Select the printed `site-ca.crt`, allow it to identify websites and close that Firefox window. Do this once per local root. Keep that profile exclusively for this site. Neither the script nor the test modifies Windows trust. Never continue past a certificate warning.

```powershell
.\scripts\site.ps1 verity-larch open
```

The console at `https://127.0.0.1:58940/console/index.html` and operations dashboard at `https://127.0.0.1:58943/d/verity-operations` open in the dedicated profile. If that profile is already open, follow the links there. The launcher expects Firefox in Program Files. Other browser installations require the equivalent isolated profile and certificate import. Use the primary API for login. The peer on 58941 shares a session after login. The identity issuer uses 58942. The URLs are specific to this site.

Open Fedora with `wsl.exe -d FedoraLinux-42`. On a private terminal outside transcription or screen sharing, inspect just the needed local enrollment file. Do not paste its contents into chat, tickets or evidence.

```bash
cd "$HOME/.local/share/verity-sites/verity-larch/secrets"
less enrollment/operator-auditor
```

Use the named synthetic user and initial password. Enter the setup key in a local authenticator configured for time-based SHA-1, six digits and 30 seconds. Sign in with the current code. Wait for a fresh code if the same fixture account just ran an automated check. Use `operator-analyst` to propose, `operator-reviewer` to decide, `operator-auditor` for reports and `operator-admin` for local grants and ingestion keys. Each has its own file. `second-auditor` belongs to the second, empty synthetic ledger. Sign out before switching roles. For Grafana use `admin` and the value in `grafana`. The separate initial Keycloak administration account is `siteadmin` with its secret in `idp/admin`. It is outside the VERITY operator workflow.

Both fixture factors are recoverable by the Linux site owner to support automated checks. They demonstrate the flow only. Never use these identities, the local CA or the rehearsal signer for real staff or funds. Before any separately authorized organizational operation, replace bootstrap administration with named administrators, enroll factors with their holders, control recovery custody and reassess the trust boundaries. The local regression uses the synthetic credentials in the original site directory.

### First financial walkthrough

Larch already contains synthetic records. Start with the [guided demonstration](DEMO.md). For a new site run these in order, substituting its name and trust option. On the retained Larch fixture these commands check existing receipt identities.

```powershell
.\scripts\site.ps1 verity-larch smoke -ProductRehearsal
.\scripts\site.ps1 verity-larch audit -ProductRehearsal
.\scripts\site.ps1 verity-larch product-demo -ProductRehearsal
```

The sample batch covers 36 transactions and 36 settlements. Look for 186 completed events, 186 verified replays and eight zero results. A repeat does not remove operator decisions. Use the separate governance drill only if you want new cases.

## Daily operation

Run each PowerShell command in the worktree. The plain `start` action returns after readiness. Use `serve` for WSL to prevent inactivity from ending the Linux session. Control the site through the wrapper, including shutdown. Use one foreground terminal per site. Never stop an individual member behind the supervisor during planned maintenance. Closing a window alone does not perform a database shutdown.

```powershell
.\scripts\site.ps1 verity-larch status
.\scripts\site.ps1 verity-larch logs
.\scripts\site.ps1 verity-larch smoke -ProductRehearsal
.\scripts\site.ps1 verity-larch audit -ProductRehearsal
.\scripts\site.ps1 verity-larch snapshot -ProductRehearsal
.\scripts\site.ps1 verity-larch retention
.\scripts\site.ps1 verity-larch verify BACKUP_ID
.\scripts\site.ps1 verity-larch stop
```

Run the backup lines individually in a maintenance window. Substitute the 32-character ID printed by `snapshot`. A snapshot interrupts admission, stops all writers, verifies both dumps and resumes only after success. If it fails, inspect `status` before deciding to restart. Do not run a snapshot concurrently with a foreground login or posting. For a quiescent backup without automatic resumption use `backup`. Next day run `serve -ProductRehearsal` again. For a planned in-place restart while the first terminal is open run `.\scripts\site.ps1 verity-larch restart -ProductRehearsal`. No command prunes or expires stored data.

`smoke` uses five stable synthetic inputs. Expect two matched decisions, three journals, INR 980 in bank cash, INR 20 in fees and zero processor receivable. It replays each receipt immediately. A repeat on this host reports `new=0`. In the console inspect `site-smoke-pay` and `site-smoke-batch`, their evidence and ledger entries. The auditor can view and export the integrity report. `audit` stores the first report and compares subsequent JSON and CSV at that exact cutoff. Run the smoke before creating this reference.

For an additional worked scenario run `.\scripts\site.ps1 verity-larch governance -ProductRehearsal`. **Each invocation adds nine synthetic receipts.** It uses signed admission, separate analyst and reviewer decisions, late evidence, split allocation and release, a ten-paise shortfall and a linked reversal. Inspect the printed payout references. `qualify` also writes durable administrative evidence, using a fresh synthetic grant and a temporary pair of managed producer keys. Both are retired when the check succeeds. These are deliberate drills, never part of ordinary startup.

### Optional browser qualification

This separate regression uses Fedora Firefox, Node 22 with WebSocket support, a checked site with the standard synthetic accounts and a **dedicated** Firefox trust database. Run it after `smoke`, when the smoke examples are present. Do not use a personal profile. Close the dedicated profile after importing the verified public CA. Use the full Linux path of that profile's `cert9.db`. For an isolated Linux profile with a graphical session, run `profile=$(mktemp -d)` then `firefox -no-remote -profile "$profile" about:preferences#privacy`. Import only this site's CA under Authorities as above.

```bash
export VERITY_TRUST_STORE="$HOME/.local/share/verity-product-a963029"
node verify/site-browser.cjs verity-larch "$profile/cert9.db"
```

The test copies only the trust database to a new private profile, runs the real auditor and dashboard flow, and reported 15 observations on the product site. It never accepts an invalid certificate. Reserve the site for this run, avoid concurrent actor logins and keep the entire generated profile private. The result contains step names only. An independently managed install uses its own enrollment directory and site name. See [Mozilla's local automation boundary](https://firefox-source-docs.mozilla.org/remote/Security.html).

## Install another local site

The Larch installation used `.\scripts\site.ps1 verity-larch install -Port 58940 -Subnet 120 -ProductRehearsal`. Repeating this with identical coordinates checked the retained site. Never assign these coordinates to a second deployment. The earlier `-Rehearsal` flag selects a different trust store. Do not mix the flags.

Use an isolated checkout and a trusted local Unix Docker socket inside Fedora. On this host the verified tools were Windows PowerShell 5.1, FedoraLinux-42, Python 3.13, Docker 29.5.3, Compose 5.1.4, Git and OpenSSH. Java, OpenSSL and keytool for the service runtime and certificate helper come from the image. No proxy, extra database engine, host port for PostgreSQL or public listener is needed. The test uses linux/amd64. Windows PowerShell 7, Java 21 and the existing Maven cache are needed for the separate [developer regression](EXTERNAL-REPRODUCTION.md).

1. Use a **full** Git checkout containing the source commits. The controller verifies the build archive from Git each time. Confirm Docker, available disk and WSL memory, Windows headroom and existing services with `preflight`. Verify the four consecutive loopback ports and four private /24 networks are available, including Windows and VPN routes. The `-Subnet` number N selects `10.111.N.0/24` through N+3. Use one heavy stack at a time. At first install Spruce had about 5.5 GiB Windows memory available, 142.5 GiB free on C and 14,752 MiB available inside WSL. These are observations. Reserve separate headroom for database growth, WAL, archives and restore volumes. The long-running service ceilings total 6 GiB. Migration, WSL and Docker need additional overhead.
2. Check the exact [application and service pins](../scripts/site_config.py) and [operator signing guide](operator-signing.md). On a replacement host securely transfer the approved image set with authorized offline Docker save/load and validate the images before use. Keep the image IDs, archive and signer records. Do not distribute private site files with source or image archives. If a rebuilt image differs, qualify and sign it separately before changing the allowlist. Neither a mutable tag nor a freshly generated key is an installation credential. The local rehearsal store and images are outside Git.
3. Run `install` once with a new name, base port and network block. Repeat the same coordinates to validate. For an independent installation omit `-ProductRehearsal` and enroll trusted public keys separately. In Fedora from the repository root the equivalent commands are as follows.

```bash
python3 scripts/site.py verity-office preflight
python3 scripts/site.py verity-office install --port 58820 --subnet 90
python3 scripts/site.py verity-office serve
```

4. Use a different terminal for `status`, `health`, `links` on Windows and the ordinary actions. In Fedora use `python3 scripts/site.py verity-office ACTION`. This procedure assumes you checked the example addresses for conflicts. Do not use a remote Docker context, network storage, a synced folder or a Windows mount for private state.

### What persists

The [controller](../scripts/site.py) owns a per-site advisory file lock, `site.json`, material fingerprints, a rendered Compose configuration, the operation journal, private credential directory, rotations and backup sets under `~/.local/share/verity-sites/SITE`. The root and private parent are operator-owned mode 0700. Individual bind-mounted files must be readable by the service UID inside its container. Keep the enclosing directory private. The Linux account, Docker operator and host administrator are trusted. The site must never be copied into Git.

- Separate internal networks carry the financial and identity PostgreSQL clusters. Independent bootstrap passwords are used. Migrations use the owner role. The two APIs and worker use the runtime role. Keycloak uses its own database and login. The one-shot migration must exit successfully.
- The production-mode `kc.sh start` server imports the synthetic realm on first setup. The controller installs the grants, removes bootstrap mounts and requires issuer discovery. Both APIs use PKCE, HTTPS, shared JDBC sessions, role checks and signed ingestion. There is one identity instance and no automatic failover. The peer is a separate endpoint, not a load balancer.
- The financial, identity, Grafana and Prometheus named volumes survive recreation. [Runtime checks](../scripts/site_runtime.py) validate resource limits, the database probes, the worker connection, loopback bindings, application isolation and actual API, dashboard and monitoring data. Each application process uses UID/GID 10001, a read-only root, no capabilities, no privilege escalation and a 64 MiB restricted temporary filesystem. The log policy uses three 8 MiB files per service. Docker restart is disabled for every member, including isolated restores. This prevents partial sites on WSL resume. Only the foreground `serve` supervisor may retry a failed non-storage service. It checks the last ready container IDs, the signed revision, private material, named volumes and both healthy databases first. At most three retries per container per supervisor session are allowed. A deliberate stop, failed migration, clean exit, out-of-memory exit, or unavailable database calls for inspection. Detached `start` has no supervisor. After host interruption run `serve` explicitly.
- `validate` checks the signed revision, inventory binding, image IDs, secret fingerprints and Compose syntax. `health` checks the running services. `logs` summarizes recent log levels without returning application text. `evidence` prints runtime identities and a resource sample. `operations.jsonl` records actions, outcomes and times. Do not export private dumps, raw logs or configuration with the evidence.

### Monitor and recover

The dashboard shows per-instance series. Avoid summing repeated database-wide totals across the two API scrapes. The [site-only Prometheus configuration](../infra/monitoring/site-prometheus.yml) reads both APIs and the internal [Keycloak management endpoint](https://www.keycloak.org/server/management-interface) over verified HTTPS. It retains only selected identity runtime metrics plus scrape telemetry. The [Grafana data source API](https://grafana.com/docs/grafana/latest/developers/http_api/data_source/) serves instant queries. Prometheus retention is bounded by two days and 512 MB. Grafana provisioning and Prometheus history use separate volumes.

Use `mark` before planned maintenance and `history TIMESTAMP` afterward while still within retention. The comparison covers raw scrape times, volume creation metadata, private file fingerprints, users and selected financial and operator tables. Stop new activity between the calls. A legitimate later posting or rotation requires a new comparison point. `recreate` replaces containers while keeping named volumes. Take a verified backup first. `alert-drill` interrupts identity on this named synthetic site for at least one rule interval, checks both API targets, then restarts the same identity service and checks recovery. Reserve a maintenance window. See [incident procedures](OPERATIONS-RUNBOOK.md#persistent-site-incidents) and [paired backup and isolated restore](site-backup.md). No notification service or unattended cleanup is installed.

## Change control

Schedule maintenance, verify an isolated restore and record the existing revision and historical report before any change. Keep prior key sets offline under operator custody. Local rotation material is retained in private `rotation-*` directories. Do not delete old material because a more recent backup exists.

| Action | Procedure and success condition |
|---|---|
| Monitor credential | `rotate-monitor` generates a new file, coordinates API and scraper restart, then confirms the new credential works on both APIs and the retired one is rejected. |
| Producer keys | Use separate scoped signing keys. Provision a successor from the administrator console, move the synthetic producer during overlap, verify replay identity, then revoke the old ID. `qualify` exercises this sequence with temporary managed bank keys. Do not retire the bootstrap keys used by the worked example if you intend to repeat it. |
| Wrapping key | Run `rotate-wrap` followed by `rewrap`, then `audit`. The previous material remains readable during the transition. Run `rewrap` again and require zero changes. A further rotation refuses an unfinished transition. Protect the private backups with storage encryption and retain the key set for each generation. The local archives are not encrypted by the controller. |
| TLS | `rotate-tls` generates a new local CA and server certificate. Re-run `links` and `browser-setup` and verify the new CA before using the new profile. Keep earlier profiles separate. For a supplied certificate use `install --certificates /private/directory` in Fedora, or `rotate-tls /private/directory`. Use an absolute Linux path owned by the site operator outside the repository. Set the directory to mode 0700 and the server key to 0600. Provide a single PEM authority in `ca.crt`, its issued certificate in `server.crt` and the matching unencrypted server key in `server.key` in a private Linux folder. Do not supply an external CA signing key. The local contract requires IP SAN `127.0.0.1` and DNS SANs `api`, `peer` and `idp`. Check the service names, chain, server purpose and dates before rollout. A repeat install with identical certificate bytes is accepted. Replacement requires an explicit rotation. Local leaves last 180 days, the local CA 730. Review expiry monthly and rotate at least 30 days early. |
| Application | `plan` shows the allowlist. Explicitly target the entire revision. `rollback 3630245de3f773c0ed251a48c5421bb66f04a205` and `upgrade a963029569ceab2876c5d3e03f8fcd8d977dca9e` select the adjacent commercial pair. Verify both signed claims before starting. The older `fa79a57` pin exists only for its separate adjacent transition on a suitable site. Verify `history`, `audit` and `smoke` before reopening. These operations never downgrade a schema. A different release needs separate compatibility evidence, signing, review and authorization. |

Use `.\scripts\site.ps1 verity-larch ACTION -ProductRehearsal` for these local actions. Do not change one side of a service credential pair by hand. The monitor, producer and wrapping-key procedures have distinct consumers. Database roles and permanent staff identities require their administrators' coordinated owner-controlled process. No organization-wide key manager, automatic staff enrollment, independent production signer, external certificate authority or protected deployment approval is implied. For production CA integration have the organization's PKI owner issue and approve certificates for the actual service names, define renewal and revocation custody and requalify the changed hostname, issuer, redirect and trust configuration. Do not republish these loopback endpoints.
