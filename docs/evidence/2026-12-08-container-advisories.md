# Container advisory review

Reviewed application-level upstream advisories and current pins on December 8, 2026. The PostgreSQL project lists 18.7 as the current supported minor release for branch 18. Review scope covers published upstream server and client version advisories. [PostgreSQL version policy](https://www.postgresql.org/support/versioning/) · [PostgreSQL security](https://www.postgresql.org/support/security/)

Grafana Labs documents security fixes for the 12.4 line after 12.4.0. The current release pins OSS 12.4.16 Ubuntu at manifest digest `sha256:419850d0a812d18ebfaa7e21ed01ebea852a0aec03b02a9c8784970d3fb20d08`. Docker Hub returned that digest for the image tag and Compose ran the pin. Grafana lists 12.4.16 as fixing the applicable 12.4 range for CVE-2026-107561 and CVE-2026-88943. [Grafana 12.4.16](https://grafana.com/grafana/download/12.4.16) · [Credential advisory](https://grafana.com/security/security-advisories/cve-2026-107561/) · [Snapshot authorization advisory](https://grafana.com/security/security-advisories/cve-2026-88943/)

```powershell
.\scripts\verify-observability.ps1 -NetworkSubnet 10.93.44.0/24 -ApiPort 58162 -GrafanaPort 53151
```

The smoke passed on the new Grafana pin with eight panels, one adjustment, 14 queue completions, access control on the Prometheus scrape and eight zero-count SQL checks. Evidence is `.local/omega-grafana-patch.log` and `.local/verity-observe-c479d30c75/`.

Prometheus and Temurin upstream advisory entry points were reviewed. Full matching of the selected image manifests' operating-system packages and third-party components remains open. Trivy, Grype and Docker Scout were unavailable in the execution environment. Separately, the [packaged Maven inventory](2026-12-08-packaged-advisory-check.md) covers 66 application runtime JARs. [Prometheus advisories](https://github.com/prometheus/prometheus/security/advisories) · [Temurin security](https://github.com/adoptium/temurin21-binaries/security)
