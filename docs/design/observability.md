# Local observability

Run locally from Windows with Fedora WSL and Python 3:

```powershell
.\scripts\verify-observability.ps1
```

The verifier creates a unique Compose project and temporary credentials, checks the golden fixture, and reads the Grafana datasource proxy to check the Prometheus scrape. It then stops the disposable project. For an interactive deployment, use `docker compose -f compose.yml -f compose.observability.yml up -d --build` with the usual local database and API variables plus `VERITY_MONITOR_PASSWORD`, `VERITY_MONITOR_SECRET_FILE`, and `VERITY_GRAFANA_PASSWORD`. Put the monitor password alone in the ignored local secret file mounted into Prometheus. Grafana binds to loopback, Prometheus is internal, and only the dedicated monitor role can scrape the API. Signed ingress and production identity management remain outside this local profile.

| Metric | Meaning |
| --- | --- |
| `verity_queue_items` | Durable count by queue state. |
| `verity_queue_oldest_ready_seconds` | Age of the oldest currently eligible receipt. |
| `verity_worker_retry_records` | Durable retry failure records. An abrupt worker death can leave no failure record. |
| `verity_worker_receipt_to_done_seconds` | p50 and p95 over the latest 1,000 completed work rows. Includes queue wait. |
| `verity_queue_snapshot_up` | Whether the last database snapshot succeeded. Missing snapshots publish NaN for counts and durations. |
| `hikaricp_connections_active` | Active JDBC connections in the API pool. |
| `verity_payout_decision_records` | Durable decision-history count by bounded reconciliation status. |
| `verity_payout_review_records` | Durable review records by verdict. |
| `verity_payout_adjustment_records` | Number of persisted shortfall adjustments. |

On fa79a57 the optional API poller defaults to a 15-second delay. The gauge reads the age of the last success at scrape time using elapsed monotonic time. A failed refresh invalidates the sample immediately. A sample expires at the greater of one minute and four configured intervals, measured from the start of the last successful refresh. Expect `verity_queue_snapshot_up=0` and NaN quantities until a successful refresh. Never count unknown work as an empty queue. The [local interruption](../evidence/fa79a57-financial.json) shows the alert firing and clearing while the API remained scrapeable. The four focused Java tests include a stalled poller. Queue and retry figures are shared database observations, so do not sum them across API replicas. The dashboard omits event, payment, tenant and payout IDs. Host workload reports remain the source of controlled benchmark evidence.

Metric export uses the [Spring Boot Actuator integration](https://docs.spring.io/spring-boot/4.1/reference/actuator/metrics.html). Dashboard provisioning uses the [Grafana OSS image](https://grafana.com/docs/grafana/latest/setup-grafana/installation/docker/).
