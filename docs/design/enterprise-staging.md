# V22 local staging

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

The two-instance browser run verified the fixture certificate, authorization code with PKCE, privileged MFA, shared sessions, denied actions, logout, grants, revocation and rewrapping of two keys. All 16 SQL checks passed. Local evidence is in `.local/verity-console-768c012c69`. Later reruns reproduced all four runtime checks and both file-delivery checks. The final browser rerun timed out at sign-in and its identity request was unavailable. Repeatable browser qualification is still open.

## Rollback and release approval

Build the previous image from `3008a33` and restore from a running disposable staging database. Replace the source container, subnet and port for a new run.

```powershell
git archive --format=tar --output=.local/v22-rollback-3008a33.tar 3008a33 Dockerfile .mvn mvnw pom.xml src
wsl -d FedoraLinux-42 -e sh -c 'docker build -q -t verity-v22-rollback:3008a33 - < .local/v22-rollback-3008a33.tar'
.\scripts\verify-postgres-restore.ps1 -Container verity-console-768c012c69-db-1 -OffCluster -NetworkSubnet 10.93.101.0/24 -HttpPort 58264 -RollbackImage verity-v22-rollback:3008a33
```

The rehearsal compared 27 relations and used the previous API and worker on a separate restored cluster. The API reported healthy, read a completed receipt under the restricted auditor account, and passed eight SQL invariants. This rehearses application rollback on compatible schema without a migration downgrade. Local evidence is in `.local/v22-isolated-rollback.log`.

The release workflow checks for a configured environment, protected branches, required reviewers and prevention of self-review before it runs the regression and requests environment approval. Synthetic policy tests accepted one configured case and rejected four misconfigured cases. GitHub returned 404 for `verity-release`. Hosted protection and an independent approval remain unverified. Configure admin bypass and reviewer settings in the repository before a hosted release rehearsal. [GitHub environment settings](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
