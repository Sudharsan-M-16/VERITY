"""Read a benchmark-scoped snapshot from a named disposable PostgreSQL container."""
import json
from pathlib import Path
import re
import subprocess
import time

SQL_ROOT = Path(__file__).resolve().parents[1] / "verify"


def command(container, distro, seed, tenant="demo-merchant-01"):
    if not re.fullmatch(r"verity-check-[0-9a-f]{10}-db-1", container):
        raise ValueError("Expected a disposable VERITY database container")
    return ["wsl", "-d", distro, "--", "docker", "exec", "-i", container,
            "psql", "-XAtq", "-F", ",", "-U", "verity_bootstrap", "-d", "verity",
            "-v", f"prefix=bench-{int(seed)}-", "-v", f"tenant={tenant}"]


def collect(container, distro, seed, receipts, deadline, tenant="demo-merchant-01"):
    args = command(container, distro, seed, tenant)
    progress_sql = (SQL_ROOT / "workload-progress.sql").read_text(encoding="utf-8")
    counts = {}
    while time.perf_counter_ns() < deadline:
        answer = subprocess.run(args, input=progress_sql, text=True, encoding="utf-8",
                                capture_output=True, check=True)
        counts = {state: int(count) for state, count in
                  (line.split(",") for line in answer.stdout.splitlines() if line)}
        if counts.get("QUARANTINED", 0):
            raise RuntimeError(f"Workload contains quarantined records: {counts}")
        if counts == {"DONE": len(receipts)}:
            break
        time.sleep(3)
    else:
        raise RuntimeError(f"Database did not drain to {len(receipts)} DONE receipts. Last status counts: {counts}")

    verified_receipts = set()
    payouts = {}
    journals = {}
    with (SQL_ROOT / "workload-state.sql").open("rb") as sql:
        with subprocess.Popen(args, stdin=sql, stdout=subprocess.PIPE, text=True, encoding="utf-8") as child:
            for line in child.stdout:
                row = json.loads(line)
                if row["kind"] == "receipt":
                    event_id = row["eventId"]
                    if (event_id in verified_receipts or receipts.get(event_id) != row["sourceEventId"]
                            or row["status"] != "DONE"):
                        raise RuntimeError(f"Receipt differs from acknowledged workload: {row}")
                    verified_receipts.add(event_id)
                elif row["kind"] == "payout":
                    if row["ref"] in payouts:
                        raise RuntimeError(f"Duplicate payout projection {row['ref']}")
                    payouts[row["ref"]] = row["details"]
                elif row["kind"] == "journal":
                    key = row["economicEffectKey"]
                    if key in journals or row["eventId"] not in receipts:
                        raise RuntimeError(f"Unexpected journal identity {key}")
                    journals[key] = {field: row[field] for field in ("debit", "credit", "amountMinor", "currency")}
                else:
                    raise RuntimeError(f"Unknown snapshot row {row['kind']}")
            if child.wait():
                raise RuntimeError("Database snapshot query failed")
    if len(verified_receipts) != len(receipts):
        raise RuntimeError("Database snapshot omitted acknowledged receipts")
    return payouts, journals
