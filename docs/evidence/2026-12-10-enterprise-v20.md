# V20 browser and regression evidence

Enterprise work began at `3d6fe5f90b57007c5a191fad5a9be4b2ab14bf5b`. The upstream OMEGA workflow succeeded at that commit. [Historical OMEGA hosted run](https://github.com/Sudharsan-M-16/VERITY/actions/runs/48003072438)

Local browser environment was Windows, Node.js 24.15.0, Playwright Core 1.65.2, Edge 158.0.4370.61, Fedora WSL, and disposable PostgreSQL 18.7. The tested source is the commit containing this evidence.

```powershell
npm install --prefix .local/v20-browser --no-audit --no-fund playwright-core@1.65.2
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.55.0/24 -HttpPort 58167
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.56.0/24 -DbPort 55493
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json
```

The extended Edge run passed. It exercised invalid credentials, synthetic intake, filtered payment lookup, source evidence, note rendering, analyst proposal, separate reviewer approval, inbox removal after approval, historical review completion, a foreign-tenant lookup, policy inspection, receipt audit, posted journals, and actual CSV download. A 390-pixel viewport fit the page and retained keyboard-focusable scroll regions for wide tables.

The hand-calculated fixture used an order for 100 INR minor units and a capture of 90. It produced a discrepancy of 10 and exactly one journal of 90. Approval recorded a classification and left the 90-minor-unit receivable and revenue intact. The analyst's direct review returned 403, and the second tenant's payment lookup returned 404. The report CSV showed one completed record per source and a receivable of 90. All eight SQL invariant counts were zero. Raw evidence, CSV, and desktop and mobile screenshots are in `.local/verity-console-e084a3f180/`. Browser output is in `.local/enterprise-v20-browser-extended.log`.

Earlier runs exposed a browser assertion that read before the journal rendered and a CSV assertion that expected unquoted fields. The checks now wait for the table and assert values in the actual quoted CSV. The corresponding logs remain under `.local/enterprise-v20-browser.log` and `.local/enterprise-v20-browser-retry.log`.

The final Maven regression passed 6 unit and 43 PostgreSQL integration tests with zero failures, errors, or skips. The Python oracle suite passed 16 tests. OpenAPI JSON and both JavaScript entry points passed syntax checks. The final Maven console output is `.local/enterprise-v20-regression-extended.log`.

The earlier V20 durability run used `verify-local.ps1 -NetworkSubnet 10.93.49.0/24 -DbPort 55491 -HttpPort 58166 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify`. It observed the API return 503 during the PostgreSQL outage, stable receipts and financial effects after restart, one accepted scoped run completing after restart, and 20 independently verified payment projections. Raw evidence is `.local/enterprise-v20-regression.log`.

V20 remains open for workflow breadth and its full release gate. Current coverage and remaining checks are in [Enterprise traceability](../ENTERPRISE-TRACEABILITY.md). Production-oriented identity flows and independently led exercises remain pending.
