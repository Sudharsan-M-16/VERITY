# Expanded V20 browser workflows

Base revision `2b221af`. Tested source is the commit containing this evidence. The run used Edge, Playwright Core 1.65.2, Fedora WSL, and PostgreSQL 18.7.

```powershell
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.65.0/24 -HttpPort 58170
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.61.0/24 -DbPort 55496 -HttpPort 58171 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json
```

The browser fixture verified an order of 100 paise against a capture of 90 and a separately submitted payout of 100 against bank settlement of 90. The payout evidence linked to the bank receipt and no automatic ownership was assigned to the mismatch. An analyst proposed a 10-paise shortfall write-off and a reviewer approved it. The four resulting journals preserved a 90-paise receivable, 90-paise bank balance and 10-paise shortfall expense. The browser downloaded the report and verified its rows. The database recorded one payout approval and one adjustment journal. All eight SQL invariant counts were zero.

Recorded review and raw-evidence window recomputation completed. Cancellation committed while the disposable worker was stopped. The test injected a PostgreSQL constraint error into a later run, observed a persisted failed outcome, removed the fixture trigger, and recovered the original scope to completion through the administrator console. Policy preview and publication produced version 2. The browser also verified operator audit, role visibility, tenant-scoped principal inventory and queue, and persisted signing-key revocation. Another tenant's configured signing key was absent from the administrator's list.

The combined regression passed 6 Java unit, 43 PostgreSQL integration and 16 Python tests. Maven reported zero failures, errors, or skips. Packaged restart, stable receipts, scoped-run recovery, and the independent 20-payment smoke with all eight zero-count checks passed.

Browser log `.local/enterprise-v20-complete-fifth.log`, browser outputs `.local/verity-console-c897621631/`, and regression log `.local/enterprise-v20-complete-regression.log`. Earlier browser logs retain the rejected allocation assertion, ambiguous select label, WSL SQL-delimiter failure, and recovery view timing failure. The final browser run exercised the corrected evidence and test harness.

The timeline follow-up passed the expanded browser workflow and checked receipt transitions for both the payment and the payout. PostgreSQL again reported all eight invariant counts at zero. The Maven rerun passed 6 unit and 43 integration tests, with zero failures, errors, or skips. The Python rerun passed 16 tests.

```powershell
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.66.0/24 -HttpPort 58170
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.67.0/24 -DbPort 55497
python -m unittest discover -s verify -p 'test_*.py'
```

Timeline outputs are in `.local/verity-console-ffffb395b2/`. Console logs are `.local/enterprise-v20-lifecycle-browser.log` and `.local/enterprise-v20-lifecycle-regression.log`.
