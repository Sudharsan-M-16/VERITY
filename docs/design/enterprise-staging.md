# V22 local staging

For persistent operation use the [separate Windows and Fedora site profile](../PERSISTENT-DEPLOYMENT.md). The overlay below remains a disposable verification fixture. Do not reuse its temporary identities, certificates, network names or cleanup procedure on a site.

Use the staging overlay with the existing digest-pinned images. It runs the migration, API and worker as UID/GID 10001 with read-only roots, all Linux capabilities dropped and privilege elevation disabled. A 64 MiB temporary filesystem provides writable JVM scratch space. The PostgreSQL data directory stays on its existing named volume.

```powershell
.\scripts\verify-console.ps1 -Staging -NetworkSubnet 10.93.88.0/24 -HttpPort 58196
```

Choose a free loopback port and an unused Docker subnet. The gate generates disposable credentials, waits for PostgreSQL and migration, checks effective container controls, exercises the console, verifies eight SQL invariants, and stops only its uniquely named Compose project. The fixture directory includes `compose.log`, `container-controls.txt` and `sql-invariants.txt`.

The initial smoke used the local demo identity and checked three application services. The secure staging and rollback checks below extend that evidence.

The December 11 run exited 0 under Fedora WSL Docker Compose at V21 baseline `3008a33` plus the staging overlay. The three containers reported the expected controls. Edge observed four journals, 90-paise receivable and bank balances, the 10-paise write-off, denied maker and foreign-tenant actions, verified CSV totals, and recovered a cancelled run. All eight PostgreSQL checks returned zero violations. The local log is `.local/v22-hardened-staging.log` and the fixture directory is `.local/verity-console-e35f1b1778`.

For the owner exercise, find the runtime UID and capabilities in the captured controls. Explain why PostgreSQL needs a writable data volume and which application state stays durable after the temporary filesystem is discarded.

## HTTPS, OIDC and file-backed API credentials

Run `verify-console.ps1` with `-Staging`, `-HttpPort`, `-OidcPort` and `-PeerPort`. All four application containers must pass the runtime controls check. Each API receives its database, producer, audit, signing, TLS and wrapping credentials through a private Linux directory mounted read-only. The verifier checks the mount and rejects those names in the container environment. It removes its temporary credential files on exit. The database bootstrap, migrator, worker and synthetic Keycloak setup still follow the existing fixture paths.

Run from PowerShell 7.2 or later. The verifier runs `docker compose config --quiet` while its process-scoped fixture credentials are available and records progress in `phases.txt`. To inspect container status after the verifier exits, use `docker ps -a --filter label=com.docker.compose.project=<fixture-project>` in Fedora WSL. That command works without reinterpreting the Compose configuration or reloading temporary credentials.

The December 11 fixture `verity-console-27ac5dcb54` passed container and mount checks before its PostgreSQL container stopped. PostgreSQL logged a fast shutdown and Docker recorded exit 0 with no out-of-memory kill. The separately launched Compose status command reported a missing password after cleanup restored the process environment. That message does not establish the cause of the fixture shutdown. The earlier subnet-overlap failure is recorded in `.local/verity-console-407817db76/compose.log`.

The first December 12 rerun used PowerShell 7.4.13 and Fedora WSL. It exited 0. Edge verified certificate validation, OIDC with privileged MFA, shared sessions, federated logout, tenant and role enforcement, and rewrapping of two signing keys. All 16 SQL checks returned zero violations. The command was `./scripts/verify-console.ps1 -Staging -NetworkSubnet 10.94.75.0/24 -HttpPort 58240 -OidcPort 58241 -PeerPort 58242`. The log is `.local/v22-staging-phase-native.log` and the fixture directory is `.local/verity-console-1279482e5a`.

The repeat on subnet `10.94.74.0/24` with ports `58230`, `58231`, and `58232` exited 1 after seeding PostgreSQL operator grants. The API was unavailable during sign-in. The Docker daemon journal recorded a termination signal at `19:25:47Z` and PostgreSQL began a fast shutdown at the same second. Logs are in `.local/v22-staging-phase-repeat.log` and `.local/verity-console-b48cf6388a`. The shutdown is consistent with WSL idle shutdown while the Windows browser is the only client. The verifier now holds open a WSL process through browser verification and cleanup. [WSL systemd lifetime](https://learn.microsoft.com/windows/wsl/systemd)

With the lifetime process in place, the hardened browser and SQL rerun exited 0. All four container checks and both credential mount checks passed. Edge verified the full OIDC workflow and two wrapping-key changes, and all 16 SQL checks returned zero violations. The verifier stopped its Compose project successfully. Evidence is in `.local/v22-staging-wsl-lifetime.log` and `.local/verity-console-42a4369701`.

```powershell
./scripts/verify-console.ps1 -Staging -NetworkSubnet 10.94.76.0/24 -HttpPort 58250 -OidcPort 58251 -PeerPort 58252
```

The focused negative check below exited 1 with the required database password diagnostic before any service started. The independent Python suite also passed all 16 tests.

```powershell
wsl -d FedoraLinux-42 -- env -u VERITY_DB_PASSWORD VERITY_BOOTSTRAP_PASSWORD=fixture VERITY_MIGRATION_PASSWORD=fixture VERITY_AUDIT_PASSWORD=fixture docker compose -f compose.yml -f compose.staging.yml config --quiet
python -m unittest discover -s verify -p 'test_*.py'
```

The two-instance browser run verified the fixture certificate, authorization code with PKCE, privileged MFA, shared sessions, denied actions, logout, grants, revocation and rewrapping of two keys. All 16 SQL checks passed. Local evidence is in `.local/verity-console-768c012c69`. Later reruns reproduced all four runtime checks and both file-delivery checks. The final browser rerun timed out at sign-in and its identity request was unavailable. Repeatable browser qualification is still open.

## Rollback and release approval

The [release and recovery drill](../evidence/2026-12-12-recovery-drill.md) records the tested application archive, image identity, authorization checks, physical restore and current GitHub blockers.

### Certificate rotation procedure

For a deployed endpoint, provision the DNS identity and complete chain through the operator's CA. Verify hostname, expiry, private-key match and trust from the intended client network before activation. Supply the PKCS12 store and its password as separate read-only mounts, using the existing Spring SSL configuration and config tree. Restrict the private key to the API service identity. Distribute any new trust root before switching leaves. Drain and replace one API instance at a time. Check the served certificate, issuer discovery, health, shared session, privileged sign-in and logout before returning each node to traffic. Roll back to the previous valid pair on failure. Retire superseded credentials after both nodes pass and revoke compromised certificates immediately. The loopback fixture covers disposable certificates only. Production CA enrollment, internal TLS and live rotation still need verification.

Build the previous image from `3008a33` and restore from a running disposable staging database. Replace the source container, subnet and port for a new run.

```powershell
git archive --format=tar --output=.local/v22-rollback-3008a33.tar 3008a33 Dockerfile .mvn mvnw pom.xml src
wsl -d FedoraLinux-42 -e sh -c 'docker build -q -t verity-v22-rollback:3008a33 - < .local/v22-rollback-3008a33.tar'
.\scripts\verify-postgres-restore.ps1 -Container verity-console-768c012c69-db-1 -OffCluster -NetworkSubnet 10.93.101.0/24 -HttpPort 58264 -RollbackImage verity-v22-rollback:3008a33
```

The rehearsal compared 27 relations and used the previous API and worker on a separate restored cluster. The API reported healthy, read a completed receipt under the restricted auditor account, and passed eight SQL invariants. This rehearses application rollback on compatible schema without a migration downgrade. Local evidence is in `.local/v22-isolated-rollback.log`.

The release workflow checks for a configured environment, protected branches, required reviewers and prevention of self-review before it runs the regression and requests environment approval. The December 12 local check exercised the policy code with five synthetic responses and accepted one configured case while rejecting four misconfigured cases. On December 12, `gh api repos/Sudharsan-M-16/VERITY/environments/verity-release --jq '.name'` again returned HTTP 404. The owner must confirm the GitHub environment and protection settings before an authorized, zero-cost hosted rehearsal. [GitHub environment settings](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
