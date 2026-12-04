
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

The demo verifies a 100,000 paise capture, a 2,000 paise fee, a 98,000 paise settlement, and a replay that returns the original receipt. See [STATUS](docs/STATUS.md) for the verified scope. The [master specification](docs/MASTER_PRD.md) governs VERITY. The historical ReconCore design remains in [docs/architecture](docs/architecture).

The [OpenAPI document](specs/openapi.json) and [event schema](specs/events.schema.json) describe the local endpoints and canonical input.

The [local monitoring verifier](docs/design/observability.md) checks the optional Prometheus and Grafana setup.

## Verified workloads

The largest verified local run reconciled 100,000 synthetic payments across 365,000 source events, 20,000 payouts, and 245,000 journals. The [100k evidence](docs/evidence/2026-12-03-100k.md) includes the commands, hashes, timings, and measured limits. See the [checkpoint](docs/STATUS.md) for remaining release work.
