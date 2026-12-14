"""Observe the isolated business fixture via the provisioned Grafana datasource."""
import argparse
import base64
import json
import os
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from scripts.demo import request

RECEIPTS = 291


def observe(port, phase):
    base = f"http://127.0.0.1:{port}/api/"
    auth = base64.b64encode(("admin:" + os.environ["VERITY_GRAFANA_PASSWORD"]).encode()).decode()

    def read(path):
        with urlopen(Request(base + path, headers={"Authorization": "Basic " + auth}), timeout=5) as response:
            return json.load(response)

    def query(expr):
        reply = read("datasources/proxy/uid/verity-prometheus/api/v1/query?" + urlencode({"query": expr}))
        if reply["status"] != "success":
            raise RuntimeError("Prometheus query failed")
        return reply["data"]["result"]

    panels = read("dashboards/uid/verity-operations")["dashboard"]["panels"]
    if len(panels) != 8 or any(p["datasource"]["uid"] != "verity-prometheus" for p in panels):
        raise RuntimeError("Expected eight provisioned Prometheus panels")
    started = time.monotonic()
    offline = phase == "interrupted"
    while time.monotonic() - started < 180:
        series = query('{job="verity",__name__=~"up|verity_queue_snapshot_up|verity_payout_adjustment_records|verity_queue_items"}')
        values = {(s["metric"]["__name__"], s["metric"].get("state")): s["value"][1] for s in series}
        alarms = query('ALERTS{job="verity",alertname="VerityQueueSnapshotUnavailable",alertstate="firing"}')
        last = {"phase": phase, "panels": len(panels), "scrape": values.get(("up", None)),
                "snapshot": values.get(("verity_queue_snapshot_up", None)),
                "done": values.get(("verity_queue_items", "DONE")),
                "adjustments": values.get(("verity_payout_adjustment_records", None)),
                "firing": len(alarms), "observed_after_seconds": round(time.monotonic() - started, 3)}
        counts = {state: value for (name, state), value in values.items() if name == "verity_queue_items"}
        expected = {state: "NaN" if offline else (str(RECEIPTS) if state == "DONE" else "0")
                    for state in ("DONE", "READY", "WAITING", "RETRY", "QUARANTINED")}
        if (last["scrape"] == "1" and last["snapshot"] == ("0" if offline else "1")
                and last["adjustments"] == ("NaN" if offline else "1") and counts == expected
                and last["firing"] == int(offline)):
            if not offline:
                for panel in panels:
                    for target in panel["targets"]:
                        if not query(target["expr"]):
                            raise RuntimeError(f"No result for {panel['title']}")
            return last
        time.sleep(3)
    raise RuntimeError(f"Queue observation did not converge: {last}")


def compare_report(port, previous=None):
    resource = "reports/integrity"
    if previous is not None:
        resource += "?" + urlencode({"asOf": previous["cutoff"]})
    _, report = request(f"http://127.0.0.1:{port}", resource, "auditor")
    if sum(row["completed"] for row in report["sources"]) != RECEIPTS:
        raise RuntimeError("Completed receipts do not agree with the business workload")
    current = {"cutoff": report["asOf"], "csv_sha256": report["csvSha256"]}
    if previous is not None and current != previous:
        raise RuntimeError("The historical financial report changed across the idle restart")
    return current


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", type=int)
    parser.add_argument("phase", choices=["healthy", "interrupted", "restored"])
    parser.add_argument("--api-port", type=int, required=True)
    parser.add_argument("--prior", type=Path)
    args = parser.parse_args()
    if bool(args.prior) != (args.phase == "restored"):
        parser.error("Only restored observations require --prior with the healthy record")
    result = observe(args.port, args.phase)
    if args.phase != "interrupted":
        earlier = json.loads(args.prior.read_text(encoding="utf-8-sig"))["report"] if args.prior else None
        result["report"] = compare_report(args.api_port, earlier)
    print(json.dumps(result))
