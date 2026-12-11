# Local OIDC and key lifecycle verification

Baseline `c8919c4`. The fixture used Edge, Playwright Core 1.65.2, Keycloak 26.8.2, PostgreSQL 18.7, Fedora WSL, and Java 21. Schema migrations 21 and 22 support this Enterprise V21 work.

```powershell
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.77.0/24 -HttpPort 58186 -OidcPort 58187
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.78.0/24 -DbPort 55502 -HttpPort 58188 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.79.0/24 -HttpPort 58189
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json
```

The browser completed OIDC authorization-code login with S256 PKCE and a PostgreSQL-backed tenant and role grant. The analyst submitted the 100-versus-90 paise case. A reviewer from the same tenant approved it. Maker and administrator review attempts returned 403. A foreign reviewer received 404 for both lookup and review. Review without the session CSRF token returned 403. An ungranted identity gained access only after the administrator granted it. Revocation invalidated that operator's open session on its next request. Local sign-out invalidated the reviewer session.

Through **Sources**, the administrator provisioned a bank key and created its replacement. Signed events using both keys were admitted during overlap. After revocation the retired key returned 401 and the replacement still processed an event. A signed cross-tenant request returned 403. PostgreSQL reported zero violations across the eight financial SQL checks and the six additional OIDC fixture checks. The latter independently verified distinct operators, the one balanced 90-paise journal, encrypted key records and lineage, persisted revocations, and absence of rejected receipts.

Raw output is in `.local/enterprise-v21-lifecycle-browser.log` and `.local/verity-console-ca280da2e1/`. The six additional SQL checks were run against that retained fixture after the browser run and are now part of the verifier's OIDC path. Intermediate logs preserve two browser redirect-observation timeouts, an ambiguous evidence locator, and a denial-message assertion failure. The final gate follows the real provider redirect and checks the authorization outcome.

The default Basic-auth console passed the expanded browser workflow with four journals and eight zero-count SQL checks. The packaged gate passed six Java unit tests, 43 PostgreSQL integration tests, database restart, and an independently checked 20-payment workload. Python passed 16 tests. There were zero Maven failures, errors, or skips. Raw logs are `.local/enterprise-v21-legacy-browser.log` and `.local/enterprise-v21-final-regression.log`.

Local validation does not establish privileged MFA, production HTTPS, provider-wide logout, wrapping-key rotation, or multi-instance session behavior.
