# Local observability verification · 2026-12-03

Command from the VERITY root:

```powershell
.\scripts\verify-observability.ps1
```

The pinned Compose stack used project `verity-observe-a8c7f0d179` on Fedora WSL, with PostgreSQL 18.7, Prometheus 3.16.0 and the Grafana 12.4.0 OSS image. The API and Grafana bound to loopback, with Prometheus on the internal network.

The synthetic HTTP golden fixture reached five durable DONE receipts and three journals. The dedicated monitor scrape succeeded. An auditor received HTTP 403 for the same API endpoint. Grafana's datasource proxy queried Prometheus and returned queue samples with exactly five DONE events. Grafana provisioned the six-panel dashboard. The disposable services were stopped when the probe finished.

[Probe output](2026-12-03-monitoring.log) · [Prometheus query result](2026-12-03-prometheus.json) · [Sample metrics](2026-12-03-metrics.txt)
