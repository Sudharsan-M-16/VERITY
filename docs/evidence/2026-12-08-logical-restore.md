# Disposable PostgreSQL logical restore

The source was the retained V16 smoke database `verity-check-0af21f299e-db-1`. PostgreSQL 18.7 restored its custom archive into a new database in the same disposable cluster. The source remained intact. No application processes used the source during the drill.

```powershell
$source = 'verity-check-0af21f299e-db-1'
wsl -d FedoraLinux-42 -- docker start $source
.\scripts\verify-postgres-restore.ps1 -Container $source
wsl -d FedoraLinux-42 -- docker stop $source
```

Wait for the source container's health check to report healthy before invoking the verifier. The run created `verity_restore_b0406578cb8b43b7` and returned archive SHA-256 `38cb915383161f1fd073d29b712aa9823fd7ce591bc3653a0c3baaf36c2f9757`. Dump took 0.414 seconds, restore 0.899 seconds, and verification 30.556 seconds. All 27 compared tables matched by SHA-256 and count, including 78 receipts, 52 journals, 104 journal lines, 40 active ownership rows, and 498 payout evidence rows. Database privileges still denied runtime journal updates and permitted reads.

The smoke contains no manual ownership release or reversal rows. Same-cluster logical restore does not exercise server-loss recovery, point-in-time recovery, or restoring security roles from scratch. Raw evidence is `.local/omega-v18-backup.json`. The disposable backup overlapped the separate 100,000-payment benchmark between 10:42:18 and 10:42:55 IST. Treat this as a source of potential contention in timing comparisons.

The follow-up restored integration database `verity_it_48e7eb3d82904ca9b9baf371ebaeb963` into `verity_restore_0d0e2d89db2442cb` using the same source container and the verifier's `-Database` parameter. All 27 table digests and runtime journal ACL checks matched. It preserved four historical manual movement rows, five active automatic movements, the original manual approval, one release, five journals and seven receipts. Dump, restore and verification took 0.372, 0.732 and 27.308 seconds respectively. This follow-up overlapped the scale drain from 10:47:43 to 10:48:16 IST. Its raw manifest is `.local/omega-v18-governance-backup.json`.
