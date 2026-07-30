# Deployment

> **Purpose**: Where does this thing run, how is it configured, what does it need to start, and when do those answers change? This document is honest about v1's intentional simplicity and explicit about the trigger conditions for change.

---

## v1 Deployment Target

**One container. One file. One process.**

```
┌──────────────────────────────────────────────────────────────┐
│                  Docker Container                             │
│                                                              │
│  Process: uvicorn reconcore.main:app --host 0.0.0.0         │
│           --port 8000 --workers 1                            │
│                                                              │
│  Volume: /data/reconcore.db  (SQLite file)                   │
│                                                              │
│  Port: 8000 (internal) → 80/443 (external via reverse proxy) │
└──────────────────────────────────────────────────────────────┘
```

> `--workers 1` is intentional. SQLite's single-writer model requires a single process. Running multiple workers would create concurrent write contention. This is a correct, not lazy, choice for v1.

---

## Environment Variables

All secrets and configuration are supplied via environment variables. Nothing is hardcoded. Nothing is committed to version control.

| Variable | Required | Default | Description |
|---|---|---|---|
| `DATABASE_URL` | Yes | — | SQLite: `sqlite:////data/reconcore.db` |
| `LOG_LEVEL` | No | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `AMOUNT_TOLERANCE` | No | `0.01` | Decimal tolerance for amount comparison |
| `DATE_TOLERANCE_DAYS` | No | `1` | Integer tolerance for date comparison |
| `MAX_PAGE_SIZE` | No | `100` | Maximum allowed page_size in list endpoints |
| `REQUEST_TIMEOUT_SECONDS` | No | `30` | Uvicorn request timeout |

---

## Dockerfile

```dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install dependencies separately for layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY reconcore/ ./reconcore/

# Data directory for SQLite
RUN mkdir -p /data

# Run as non-root
RUN useradd --no-create-home --shell /bin/false appuser
USER appuser

EXPOSE 8000

CMD ["uvicorn", "reconcore.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "1", \
     "--access-log"]
```

---

## Startup Sequence

On container start, before the API becomes available:

```
1. Load & validate environment variables
   └── Fail loudly if DATABASE_URL is missing

2. Establish DB connection
   └── SQLite: apply PRAGMA foreign_keys=ON
   └── SQLite: apply PRAGMA journal_mode=WAL
   └── Fail loudly if DB is not reachable

3. Run schema migrations
   └── Apply any pending migration files
   └── Fail loudly if migration fails

4. Start uvicorn
   └── API begins accepting requests
```

---

## Health Check Endpoint

```
GET /health

Response 200:
{
  "status": "ok",
  "db": "connected",
  "version": "1.0.0"
}

Response 503 (if DB unreachable):
{
  "status": "degraded",
  "db": "unreachable",
  "version": "1.0.0"
}
```

Used by container orchestrators (Docker healthcheck, Railway/Render health checks) to determine if the container is ready.

---

## Local Development

```bash
# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Set env vars (copy and fill .env.example)
cp .env.example .env

# Run migrations
python -m reconcore.db.migrate

# Start development server (auto-reload)
uvicorn reconcore.main:app --reload --port 8000

# Run tests
pytest tests/ -v
```

`.env.example` (committed to repo, never the actual `.env`):
```
DATABASE_URL=sqlite:////tmp/reconcore_dev.db
LOG_LEVEL=DEBUG
AMOUNT_TOLERANCE=0.01
DATE_TOLERANCE_DAYS=1
```

---

## v2 Deployment (PostgreSQL + Redis)

> **When this applies**: defined by the trigger conditions in ADR-001. Do not migrate before those conditions are met.

```
┌──────────────────┐     ┌─────────────────┐     ┌──────────────┐
│  API Container   │────►│  PostgreSQL      │     │  Redis       │
│  (N workers)     │     │  (managed)       │     │  (managed)   │
│                  │────►│                  │     │              │
│  uvicorn with    │     │  - transactions  │     │ - idem keys  │
│  multiple workers│     │  - recon_runs    │     │ - TTL expiry │
│                  │     │  - audit_events  │     │              │
└──────────────────┘     └─────────────────┘     └──────────────┘
```

Additional env vars for v2:
```
DATABASE_URL=postgresql://user:pass@host:5432/reconcore
REDIS_URL=redis://host:6379/0
DB_POOL_MIN=2
DB_POOL_MAX=10
```

---

## What Does NOT Change Between v1 and v2

- The API contract (`api-contract.md`) — callers see no difference.
- The domain model (`domain-model.md`) — same entities, same invariants.
- The service layer interfaces — services call the same repository methods.
- The Matching Engine — pure computation, no storage dependency.
- Environment-variable-based configuration — the pattern, not the values.

What changes: only the repository implementations and the storage infrastructure they connect to.
