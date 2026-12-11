# V21 local identity assurance

The gate extends baseline `ae9ae98` using Java 21, Playwright with Edge, Keycloak, and PostgreSQL 18.7 on Fedora WSL Docker. The enterprise sequence and earlier OIDC evidence are retained.

```powershell
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.84.0/24 -HttpPort 58190 -OidcPort 58191 -PeerPort 58192
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.83.0/24 -DbPort 55504 -HttpPort 58194 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json > $null
node --check verify/operator-oidc-browser.cjs
git diff --check
(Get-FileHash docs/MASTER_PRD.md).Hash
```

- Both PowerShell gates exited 0. The browser fixture verified certificate trust and hostname independently of Edge's fixture certificate exception. Real Keycloak password and OTP challenges authenticated privileged users, and lower assurance failed to activate an administrator grant. Tenant isolation, reviewer independence, CSRF denial, grant revocation, session reuse on a second node, and both nodes denying the session after provider logout passed.
- Two producer ciphertexts were rewrapped in bounded batches. A request to the wrong active version returned 409, a repeated batch eventually did no work, replacement producer signing still worked, and the retired producer signing ID returned 401. PostgreSQL reported two audit rows and zero rows left on the old wrapping version. All 16 fixture checks returned zero violations.
- Maven passed 6 unit and 43 PostgreSQL integration tests with zero failures, errors, or skips. Python passed 16 tests. Packaged recovery verified retryable HTTP 503 during outage, completion of a previously accepted run, and unchanged receipt IDs and financial effects after restart. The PostgreSQL oracle verified 20 payment projections and four payouts; eight SQL checks returned zero violations.
- The first two browser executions found a 401 error redispatch on an expected 403 and a fixture OTP reuse within one TOTP window. Their local logs are `.local/v21-assurance-browser.log` and `.local/v21-assurance-browser-retry.log`. The final results are in `.local/v21-assurance-browser-final.log`, fixture `.local/verity-console-602358f4ba`, and `.local/v21-assurance-final-regression.log`, fixture `.local/verity-check-4e5e2a0830`.
- Original MASTER_PRD.md SHA-256 is `B3519CC7BB9BB69EB42DBFE6A3CE625CABE6865EEA39EC69E177C73038E94378`.

The certificate and IdP are disposable fixtures. The provider backchannel stays inside the fixture network. Provider-initiated logout, external PKI, multi-host failover, and startup with the previous KEK removed remain unverified. Keep old KEKs available for backups that depend on them. [Topology, rotation, and owner exercise](../design/enterprise-oidc.md)
