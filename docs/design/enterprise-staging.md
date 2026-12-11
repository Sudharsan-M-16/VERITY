# V22 local staging

Use the staging overlay with the existing digest-pinned images. It runs the migration, API and worker as UID/GID 10001 with read-only roots, all Linux capabilities dropped and privilege elevation disabled. A 64 MiB temporary filesystem provides writable JVM scratch space. The PostgreSQL data directory stays on its existing named volume.

```powershell
.\scripts\verify-console.ps1 -Staging -NetworkSubnet 10.93.88.0/24 -HttpPort 58196
```

Choose a free loopback port and an unused Docker subnet. The gate generates disposable credentials, waits for PostgreSQL and migration, checks effective container controls, exercises the console, verifies eight SQL invariants, and stops only its uniquely named Compose project. The fixture directory includes `compose.log`, `container-controls.txt` and `sql-invariants.txt`.

The smoke uses the local demo identity. The separate V21 fixture verifies secure OIDC. The staging overlay covers the three application services. Staging credential delivery, protected release execution, and schema-compatible rollback still require end-to-end verification.

The December 11 run exited 0 under Fedora WSL Docker Compose at V21 baseline `3008a33` plus the staging overlay. The three containers reported the expected controls. Edge observed four journals, 90-paise receivable and bank balances, the 10-paise write-off, denied maker and foreign-tenant actions, verified CSV totals, and recovered a cancelled run. All eight PostgreSQL checks returned zero violations. The local log is `.local/v22-hardened-staging.log` and the fixture directory is `.local/verity-console-e35f1b1778`.

For the owner exercise, find the runtime UID and capabilities in the captured controls. Explain why PostgreSQL needs a writable data volume and which application state stays durable after the temporary filesystem is discarded.
