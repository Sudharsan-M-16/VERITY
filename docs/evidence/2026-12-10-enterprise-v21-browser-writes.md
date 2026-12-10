# V21 browser write protection evidence

The starting revision was V20 closure `68d3e66`. The browser environment used Edge 158, Playwright Core 1.65.2, Fedora WSL, and PostgreSQL 18.7.

```powershell
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.70.0/24 -HttpPort 58174
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.71.0/24 -DbPort 55499 -HttpPort 58175 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
python -m unittest discover -s verify -p 'test_*.py'
node --check verify/console-browser.cjs
```

Five authenticated request fixtures returned HTTP 403. They covered a different origin port, opaque origin, invalid origin path, cross-site metadata, and same-site metadata with a same-origin header. Each attempted to admit a valid synthetic event. PostgreSQL contained zero receipts for the fixture identity after the refusals.

The real same-origin Edge workflow passed its write and read checks. It produced four journals, one 10-paise write-off, and zero violations across eight SQL checks. The raw browser log is `.local/enterprise-v21-browser.log`. Browser evidence is under `.local/verity-console-b929597291/`.

Maven passed 6 unit and 43 PostgreSQL integration tests with zero failures, errors, or skips. Python passed 16 tests. The packaged restart gate preserved receipt IDs and financial effects, recovered the scoped run after database restart, and independently verified 20 payment projections. All eight smoke SQL checks were zero. The regression log is `.local/enterprise-v21-regression.log`.
