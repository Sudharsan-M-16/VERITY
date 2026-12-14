"""Refresh public advisory metadata for the pinned monitoring fixture."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from urllib.request import urlopen


def assess(cna, github):
    if cna != [{"defaultStatus": "unaffected", "product": "Grafana", "vendor": "Grafana",
                "versions": [{"status": "affected", "version": "10.4.0"}]}]:
        raise ValueError("Grafana vendor scope changed")
    if len(github) != 1 or github[0]["package"]["name"] != "github.com/grafana/grafana" or (
            github[0]["vulnerable_version_range"] != "<= 10.4.0"):
        raise ValueError("reviewed Grafana scope changed")
    return "VERSION_EXCLUDED_12.4.17"


def refresh():
    sources = {}

    def fetch(url):
        with urlopen(url, timeout=20) as response:
            data = response.read()
        sources[url] = hashlib.sha256(data).hexdigest()
        return json.loads(data)

    cna = fetch("https://cveawg.mitre.org/api/cve/CVE-2024-10452")["containers"]["cna"]["affected"]
    gh = fetch("https://api.github.com/advisories/GHSA-66c4-2g2v-54qw")
    if gh["type"] != "reviewed" or gh["cve_id"] != "CVE-2024-10452" or gh["withdrawn_at"]:
        raise ValueError("review changed")
    osv = fetch("https://api.osv.dev/v1/vulns/GO-2024-3240")
    latest = fetch("https://api.github.com/repos/prometheus/prometheus/releases/latest")
    prior = json.loads(Path("docs/evidence/monitoring-advisory-disposition.json").read_bytes())
    matches = {}
    for key in prior["prometheus_go_1_27_4"]:
        record = fetch("https://api.osv.dev/v1/vulns/" + key)
        if record.get("withdrawn") or record["id"] != key:
            raise ValueError("reassess Go advisory")
        matches[key] = dict(summary=record["summary"], aliases=record["aliases"],
                            packages=[dict(package=a["package"], ranges=a["ranges"],
                                           imports=[v["path"] for v in a.get("ecosystem_specific", {}).get("imports", [])])
                                      for a in record["affected"]])
    return dict(checked=datetime.now(timezone.utc).isoformat(), sources=sources,
                grafana=dict(cna=cna, reviewed=gh["vulnerabilities"],
                             go_ranges=[a["ranges"] for a in osv["affected"]],
                             result=assess(cna, gh["vulnerabilities"])),
                prometheus=dict(upstream_latest=latest["tag_name"], matches=matches))


if __name__ == "__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(refresh(), indent=2) + "\n").encode())
