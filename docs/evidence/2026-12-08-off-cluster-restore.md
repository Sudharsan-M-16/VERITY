# Separate PostgreSQL cluster restore

Application ancestry `ed81453`, restore and observability implementation `ec396b7`. The source was a quiescent retained PostgreSQL 18.7 integration database. Compose initialized a new PostgreSQL cluster with its own volume, network and independently generated credentials. The bootstrap script recreated the database owner and runtime roles. PostgreSQL restored the custom archive with ownership and object grants, and SHA-256 matched across the container transfer.

```powershell
$source = 'verity-check-0af21f299e-db-1'
wsl -d FedoraLinux-42 -- docker start $source
# Wait for the source to report healthy.
.\scripts\verify-postgres-restore.ps1 -Container $source -Database verity_it_48e7eb3d82904ca9b9baf371ebaeb963 -OffCluster -NetworkSubnet 10.93.45.0/24 -HttpPort 58159
wsl -d FedoraLinux-42 -- docker stop $source
```

The restored server was `verity-restore-b3b924a489-db-1`. All 27 table counts and SHA-256 digests agreed, including 7 receipts, 5 journals, 10 journal lines, 4 historical manual movements, 5 active automatic movements, 1 manual approval and 1 release. All eight SQL checks were zero. The runtime account authenticated through TCP and lacked temporary-table, public-schema CREATE, receipt DELETE and journal UPDATE privileges. Journal reads were permitted. API health was UP, the worker started, and an authenticated auditor retrieved the restored completed receipt with its original ID.

Dump took 0.446 s, restore and transfer 2.307 s, and verification including startup 48.101 s. Archive SHA-256 `a4cc0f25e2395a7217ce51efc06315a019a51fb09d38846789a676cbb6ba32b7`. Raw results live in `.local/omega-off-cluster.json`. The first two attempts exposed an argument-marshalling defect at the runtime login check and a missing API path prefix in the drill. The successful run exercised both corrected checks. Both clusters shared the same host. This drill covers a synthetic logical snapshot after quiescence. PITR, off-host protection, backups during active writes, and operational recovery objectives remain outside the measured scope.
