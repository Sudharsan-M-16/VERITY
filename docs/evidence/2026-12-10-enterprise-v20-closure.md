# Enterprise V20 closure checks

The owner moved live user administration, source provisioning, and key rotation to V21. The V20 gate covers the verified local console, including tenant-scoped account and key inventory and revocation. The closure changed documentation. The tested application is `07cfaa18ad7fd762d8a47b6b14250fd93cdc4d9c`.

```powershell
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.68.0/24 -HttpPort 58172
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.69.0/24 -DbPort 55498 -HttpPort 58173 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json
node --check src/main/resources/static/console/console.js
node --check verify/console-browser.cjs
```

The closure browser run passed all workflows on PostgreSQL 18.7. It verified four journals, a 90-paise receivable, 90 paise in bank cash, and a 10-paise approved write-off. All eight SQL invariant counts were zero. It verified denied maker review, a foreign tenant's empty lookup, recorded review, recovery, payout policy version 2, and a CSV download. Sixteen Python tests passed. API JSON and JavaScript syntax checks passed.

Artifacts are under `.local/verity-console-9fe4609cce/`. Logs are `.local/enterprise-v20-close-browser.log` and `.local/enterprise-v20-close-regression.log`.

Maven passed 6 unit and 43 PostgreSQL integration tests with zero failures, errors, or skips. The packaged gate observed HTTP 503 during the database outage, recovered the accepted scoped run after restart, preserved receipt IDs and financial effects, and independently verified 20 payment projections. The smoke returned zero violations across all eight SQL checks. This closes V20 under the approved scope.
