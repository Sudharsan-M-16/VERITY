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


def progress_query(probe=False):
    full = (SQL_ROOT / "workload-progress.sql").read_text(encoding="utf-8")
    if not probe:
        return full
    hint = (SQL_ROOT / "workload-probe.sql").read_text(encoding="utf-8")
    return f"{hint}\n{full}\n\\endif\n"


def collect(container, distro, seed, spool, deadline, tenant="demo-merchant-01", probe=False):
    args = command(container, distro, seed, tenant)
    progress_sql = progress_query(probe)
    counts = {}
    while time.perf_counter_ns() < deadline:
        answer = subprocess.run(args, input=progress_sql, text=True, encoding="utf-8",
                                capture_output=True, check=True)
        if probe and answer.stdout.strip() == "QUARANTINED,1":
            raise RuntimeError("Workload contains at least one quarantined record")
        counts = {state: int(count) for state, count in
                  (line.split(",") for line in answer.stdout.splitlines() if line)}
        if counts.get("QUARANTINED", 0):
            raise RuntimeError(f"Workload contains quarantined records: {counts}")
        if counts == {"DONE": spool.receipts}:
            break
        time.sleep(3)
    else:
        raise RuntimeError(f"Database did not drain to {spool.receipts} DONE receipts. Last status counts: {counts}")

    with (SQL_ROOT / "workload-state.sql").open("rb") as sql:
        with subprocess.Popen(args, stdin=sql, stdout=subprocess.PIPE, text=True, encoding="utf-8") as child:
            try:
                for line in child.stdout:
                    spool.observe(json.loads(line))
            except BaseException:
                child.terminate()
                raise
            if child.wait():
                raise RuntimeError("Database snapshot query failed")
