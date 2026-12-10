
# VERITY

VERITY reconciles synthetic merchant, processor, and bank evidence. It preserves original event bytes and canonical identity, posts immutable double-entry journals, and explains differences using tenant-scoped source references.

## Local verification on Windows

Use Java 21, Fedora WSL with Docker Compose, and Python 3.12 or newer. This starts a uniquely named PostgreSQL project on Windows loopback, generates credentials, runs the Maven tests, exercises database restart, and stops the disposable database. The test volume and logs are retained.

```powershell
.\scripts\verify-local.ps1 -Distro FedoraLinux-42 -DbPort 55432 -Durability
```

If a separate disposable PostgreSQL project is already running, set `VERITY_IT_ADMIN_JDBC_URL` to its `postgres` database. Supply `VERITY_BOOTSTRAP_PASSWORD`, `VERITY_MIGRATION_PASSWORD`, and `VERITY_DB_PASSWORD` and run `sh mvnw -B -ntp verify` on Linux or `mvnw.cmd -B -ntp verify` on Windows. The integration suite reports skips when the admin URL is absent. With the URL set, the suite creates a fresh test database.

## Local Compose demo

Create a local `.env` from `.env.example` with distinct nonempty passwords for the required roles, then export the ingestion and audit passwords to the shell executing the Python demo. Compose keeps PostgreSQL on its internal network and publishes the API on host loopback. Use a fresh project for the worked example.

```sh
docker compose -p verity-demo up -d --build
python3 simulator/golden.py .local/golden
python3 scripts/demo.py .local/golden
docker compose -p verity-demo stop
```

## Enterprise operations console

The opt-in V20 console uses the existing local API. Start a disposable browser-to-PostgreSQL verification with the [console runbook](docs/design/enterprise-console.md). [Enterprise requirements](docs/ENTERPRISE_PRD.md) and [traceability](docs/ENTERPRISE-TRACEABILITY.md) show the current scope.

The demo verifies a 100,000 paise capture, a 2,000 paise fee, a 98,000 paise settlement, and a replay that returns the original receipt. See [STATUS](docs/STATUS.md) for the verified scope. The [master specification](docs/MASTER_PRD.md) governs VERITY. The historical ReconCore design remains in [docs/architecture](docs/architecture).

The [OpenAPI document](specs/openapi.json) and [event schema](specs/events.schema.json) describe the local endpoints and canonical input.

The [local monitoring verifier](docs/design/observability.md) checks the optional Prometheus and Grafana setup.

The [payout governance walkthrough](docs/design/payout-governance.md) covers rule preview, publication, historical replay and two-person review of payout cases.

The [accounting policy](docs/adr/0008-confirmed-payout-shortfall.md) explains the V11 compensating journal. The [trust-boundary diagram](docs/design/security-and-boundaries.md) shows how source identities, maker-checker roles and ledger writes relate.

V13 adds [maker-checker approval and exclusive payout movement ownership](docs/design/recommendations.md). A reviewer can approve an exact split when all scoped evidence agrees. PostgreSQL rejects competing claims, and a repeated approval returns the original result. The [technical interview guide](learning/VERITY-INTERVIEW-GUIDE.md) contains a walkthrough and 75 exercises with separate model answers.

For a short walkthrough, follow the [technical demo](docs/DEMO.md). GitHub verification uses manual dispatch. Run the local command above for CI-equivalent checks without dispatching a hosted run.

## Verified workloads

OMEGA independently verified the application at 100,000 synthetic payments across 365,000 source events, 20,000 payouts, and 245,000 journals. The later disk-backed admission and observed-state collector passed at 10,000 payments and in a separate two-tenant regression. See the [100k application benchmark](docs/evidence/2026-12-08-v17-100k.md), [collector evidence](docs/evidence/2026-12-08-bounded-collection.md), and [release manifest](docs/RELEASE-CANDIDATE.md).

The [research report](docs/RESEARCH.md) documents the backlog experiment, allocation and execution guarantees, and the limits of the measurements. [Portfolio claims](docs/CLAIMS.md) link each claim to its evidence.
