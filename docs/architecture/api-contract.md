# API Contract

> **Purpose**: The complete, field-level contract for every endpoint — before a single line of FastAPI code is written. If the implementation disagrees with this document, either the implementation is wrong or this document needs a revision with the rationale recorded. Never just change the code silently.

---

## Global Conventions

### Base URL
```
/api/v1
```

### Headers (applied to all requests)

| Header | Required | Description |
|---|---|---|
| `Content-Type` | Yes (write requests) | `application/json` |
| `Accept` | No | Defaults to `application/json` |
| `X-Request-ID` | No | Client-supplied trace ID; echoed in response headers |

### Response Envelope (all responses)

All responses — success and error — use the same top-level envelope:

```json
{
  "data": { ... },      // present on success
  "error": null,        // present on error
  "meta": {             // always present
    "request_id": "...",
    "timestamp": "2024-01-15T14:30:00Z"
  }
}
```

On error, `data` is absent; `error` is populated:
```json
{
  "error": {
    "code": "MACHINE_READABLE_CODE",
    "message": "Human-readable explanation.",
    "field": "amount"    // present only for validation errors
  },
  "meta": { ... }
}
```

### Pagination (all list endpoints)

```json
{
  "data": {
    "items": [ ... ],
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total_items": 153,
      "total_pages": 8,
      "has_next": true,
      "has_prev": false
    }
  }
}
```

Query params: `?page=1&page_size=20` (defaults: page=1, page_size=20, max page_size=100)

### HTTP Status Codes Used

| Code | Meaning in this API |
|---|---|
| `200 OK` | Successful read, or duplicate transaction returned |
| `201 Created` | New resource successfully created |
| `400 Bad Request` | Input validation failed |
| `404 Not Found` | Resource ID does not exist |
| `409 Conflict` | Reserved for future use (constraint violation not covered by idempotency) |
| `422 Unprocessable Entity` | Request body structure valid, but field-level semantic error |
| `503 Service Unavailable` | Downstream dependency (DB) unavailable |

---

## Endpoint: POST /transactions

Submit a transaction for idempotent processing.

### Request

```
POST /api/v1/transactions
Content-Type: application/json
Idempotency-Key: <client-supplied key>
```

**Headers**

| Header | Required | Type | Constraints |
|---|---|---|---|
| `Idempotency-Key` | **Yes** | string | 1–255 characters. Any printable ASCII. Must be unique per intended operation. |

**Body**

```json
{
  "transaction_id": "txn_abc123",
  "amount": "100.00",
  "transaction_date": "2024-01-15",
  "description": "Payment for invoice #4421",
  "source_ledger": "LEDGER_A"
}
```

| Field | Required | Type | Constraints |
|---|---|---|---|
| `transaction_id` | Yes | string | 1–255 chars. Must be globally unique across all submissions. Externally supplied. |
| `amount` | Yes | string | Decimal string (not float). Format: `"NNN.NNNN"`. Must be `>= 0`. Max 4 decimal places. |
| `transaction_date` | Yes | string | ISO 8601 date: `YYYY-MM-DD`. Cannot be in the future by more than 1 day (clock skew allowance). |
| `description` | No | string | Max 500 chars. If omitted, stored as null. |
| `source_ledger` | Yes | string | Must be exactly `"LEDGER_A"` or `"LEDGER_B"`. |

> **Why `amount` is a string, not a number**: JSON numbers are floating-point. `"100.05"` as a JSON number may not round-trip exactly. Requiring a decimal string forces the caller to be explicit about precision and prevents silent FP corruption at the serialization boundary.

### Responses

**201 Created** — New transaction accepted and persisted.

```json
{
  "data": {
    "transaction_id": "txn_abc123",
    "amount": "100.0000",
    "transaction_date": "2024-01-15",
    "description": "Payment for invoice #4421",
    "source_ledger": "LEDGER_A",
    "received_at": "2024-01-15T14:30:00Z",
    "idempotency_key": "client-key-xyz"
  },
  "meta": {
    "request_id": "req_789",
    "timestamp": "2024-01-15T14:30:00Z"
  }
}
```

**200 OK** — Duplicate detected. Cached response returned (identical body shape to 201).

```json
{
  "data": {
    "transaction_id": "txn_abc123",
    "amount": "100.0000",
    "transaction_date": "2024-01-15",
    "description": "Payment for invoice #4421",
    "source_ledger": "LEDGER_A",
    "received_at": "2024-01-15T14:30:00Z",
    "idempotency_key": "client-key-xyz"
  },
  "meta": {
    "request_id": "req_790",
    "timestamp": "2024-01-15T14:31:00Z"
  }
}
```

> The body is identical. Only the status code and `request_id` differ. A caller that ignores the status code receives a valid, correct response either way.

**400 Bad Request** — Missing required header or field.

```json
{
  "error": {
    "code": "MISSING_IDEMPOTENCY_KEY",
    "message": "The Idempotency-Key header is required for this endpoint."
  },
  "meta": { ... }
}
```

**422 Unprocessable Entity** — Field-level validation failed.

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The value provided for 'amount' is not a valid decimal string.",
    "field": "amount"
  },
  "meta": { ... }
}
```

**Error codes for this endpoint**:

| Code | HTTP Status | Meaning |
|---|---|---|
| `MISSING_IDEMPOTENCY_KEY` | 400 | `Idempotency-Key` header absent |
| `IDEMPOTENCY_KEY_TOO_LONG` | 400 | Key exceeds 255 chars |
| `VALIDATION_ERROR` | 422 | Field value failed constraint (see `field`) |
| `DUPLICATE_TRANSACTION_ID` | 422 | `transaction_id` already exists under a *different* idempotency key |
| `INVALID_SOURCE_LEDGER` | 422 | `source_ledger` not in allowed set |
| `DB_UNAVAILABLE` | 503 | Storage layer unreachable |

---

## Endpoint: GET /transactions/{transaction_id}

Retrieve a single transaction by its ID.

### Request

```
GET /api/v1/transactions/{transaction_id}
```

| Path Param | Required | Type |
|---|---|---|
| `transaction_id` | Yes | string |

### Responses

**200 OK**

```json
{
  "data": {
    "transaction_id": "txn_abc123",
    "amount": "100.0000",
    "transaction_date": "2024-01-15",
    "description": "Payment for invoice #4421",
    "source_ledger": "LEDGER_A",
    "received_at": "2024-01-15T14:30:00Z"
  },
  "meta": { ... }
}
```

**404 Not Found**

```json
{
  "error": {
    "code": "TRANSACTION_NOT_FOUND",
    "message": "No transaction with ID 'txn_abc123' exists."
  },
  "meta": { ... }
}
```

---

## Endpoint: POST /reconciliation-runs

Initiate a new reconciliation run over a date-scoped range.

### Request

```
POST /api/v1/reconciliation-runs
Content-Type: application/json
```

**Body**

```json
{
  "scope_start_date": "2024-01-01",
  "scope_end_date": "2024-01-31"
}
```

| Field | Required | Type | Constraints |
|---|---|---|---|
| `scope_start_date` | Yes | string | ISO 8601 date `YYYY-MM-DD` |
| `scope_end_date` | Yes | string | ISO 8601 date `YYYY-MM-DD`. Must be `>= scope_start_date`. Max range 366 days. |

### Responses

**201 Created** — Run created and initiated (may still be `RUNNING` when this response returns).

```json
{
  "data": {
    "run_id": "run_d4f89a12",
    "status": "RUNNING",
    "scope_start_date": "2024-01-01",
    "scope_end_date": "2024-01-31",
    "started_at": "2024-02-01T08:00:00Z",
    "completed_at": null,
    "total_matched": null,
    "total_mismatched": null,
    "total_orphaned": null
  },
  "meta": { ... }
}
```

> v1: The run executes synchronously in the request handler. `status` will be `COMPLETED` or `FAILED` by the time the response is returned. The schema reflects the async-capable shape for future evolution.

**422 Unprocessable Entity**

```json
{
  "error": {
    "code": "INVALID_SCOPE",
    "message": "scope_end_date must be >= scope_start_date.",
    "field": "scope_end_date"
  },
  "meta": { ... }
}
```

**Error codes for this endpoint**:

| Code | HTTP Status | Meaning |
|---|---|---|
| `VALIDATION_ERROR` | 422 | Field constraint failed |
| `INVALID_SCOPE` | 422 | Date range semantically invalid |
| `SCOPE_TOO_LARGE` | 422 | Range exceeds 366 days |
| `DB_UNAVAILABLE` | 503 | Storage unavailable |
| `RECONCILIATION_FAILED` | 500 | Run started but failed mid-execution |

---

## Endpoint: GET /reconciliation-runs

List all reconciliation runs.

### Request

```
GET /api/v1/reconciliation-runs?status=COMPLETED&page=1&page_size=20
```

| Query Param | Required | Type | Default | Constraints |
|---|---|---|---|---|
| `status` | No | string | (all) | One of `SCHEDULED`, `RUNNING`, `COMPLETED`, `FAILED` |
| `page` | No | integer | 1 | >= 1 |
| `page_size` | No | integer | 20 | 1–100 |

### Responses

**200 OK**

```json
{
  "data": {
    "items": [
      {
        "run_id": "run_d4f89a12",
        "status": "COMPLETED",
        "scope_start_date": "2024-01-01",
        "scope_end_date": "2024-01-31",
        "started_at": "2024-02-01T08:00:00Z",
        "completed_at": "2024-02-01T08:00:45Z",
        "total_matched": 142,
        "total_mismatched": 3,
        "total_orphaned": 7
      }
    ],
    "pagination": { ... }
  },
  "meta": { ... }
}
```

---

## Endpoint: GET /reconciliation-runs/{run_id}

Get a single reconciliation run by ID.

### Request

```
GET /api/v1/reconciliation-runs/{run_id}
```

### Responses

**200 OK** — Same shape as single item in list above.

**404 Not Found**

```json
{
  "error": {
    "code": "RUN_NOT_FOUND",
    "message": "No reconciliation run with ID 'run_d4f89a12' exists."
  },
  "meta": { ... }
}
```

---

## Endpoint: GET /reconciliation-runs/{run_id}/results

Get the individual transaction results from a specific run, with filtering.

### Request

```
GET /api/v1/reconciliation-runs/{run_id}/results?classification=MISMATCHED&page=1&page_size=20
```

| Query Param | Required | Type | Default | Constraints |
|---|---|---|---|---|
| `classification` | No | string | (all) | One of `MATCHED`, `MISMATCHED`, `ORPHAN` |
| `page` | No | integer | 1 | >= 1 |
| `page_size` | No | integer | 20 | 1–100 |

### Responses

**200 OK**

```json
{
  "data": {
    "items": [
      {
        "result_id": "res_001",
        "run_id": "run_d4f89a12",
        "transaction_id": "txn_xyz",
        "classification": "MISMATCHED",
        "mismatch_reasons": [
          {
            "field": "amount",
            "ledger_a_value": "100.0000",
            "ledger_b_value": "100.0500",
            "delta": "0.0500",
            "tolerance": "0.0100"
          }
        ],
        "orphan_side": null
      },
      {
        "result_id": "res_002",
        "run_id": "run_d4f89a12",
        "transaction_id": "txn_zzz",
        "classification": "ORPHAN",
        "mismatch_reasons": null,
        "orphan_side": "LEDGER_A"
      }
    ],
    "pagination": { ... }
  },
  "meta": { ... }
}
```

**404 Not Found** — Run ID does not exist.

---

## Endpoint: GET /audit-events

Query the audit log by entity ID.

### Request

```
GET /api/v1/audit-events?related_entity_id=txn_abc123&page=1
```

| Query Param | Required | Type | Default |
|---|---|---|---|
| `related_entity_id` | No | string | (all) |
| `event_type` | No | string | (all) |
| `page` | No | integer | 1 |
| `page_size` | No | integer | 20 |

### Responses

**200 OK**

```json
{
  "data": {
    "items": [
      {
        "event_id": "evt_001",
        "event_type": "TRANSACTION_ACCEPTED",
        "related_entity_id": "txn_abc123",
        "occurred_at": "2024-01-15T14:30:00Z",
        "detail": {
          "idempotency_key": "client-key-xyz",
          "source_ledger": "LEDGER_A",
          "amount": "100.0000"
        }
      }
    ],
    "pagination": { ... }
  },
  "meta": { ... }
}
```

---

## Complete Error Code Registry

| Code | HTTP | Endpoint(s) | Description |
|---|---|---|---|
| `MISSING_IDEMPOTENCY_KEY` | 400 | POST /transactions | Header absent |
| `IDEMPOTENCY_KEY_TOO_LONG` | 400 | POST /transactions | Key > 255 chars |
| `VALIDATION_ERROR` | 422 | All write endpoints | Field constraint violated (see `field`) |
| `DUPLICATE_TRANSACTION_ID` | 422 | POST /transactions | ID exists under different key |
| `INVALID_SOURCE_LEDGER` | 422 | POST /transactions | Not LEDGER_A or LEDGER_B |
| `INVALID_SCOPE` | 422 | POST /recon-runs | Date range semantically invalid |
| `SCOPE_TOO_LARGE` | 422 | POST /recon-runs | Range > 366 days |
| `TRANSACTION_NOT_FOUND` | 404 | GET /transactions/:id | ID not in DB |
| `RUN_NOT_FOUND` | 404 | GET /recon-runs/:id | ID not in DB |
| `RECONCILIATION_FAILED` | 500 | POST /recon-runs | Run failed mid-execution |
| `DB_UNAVAILABLE` | 503 | All | Storage layer unreachable |
| `INTERNAL_ERROR` | 500 | All | Unclassified server error |
