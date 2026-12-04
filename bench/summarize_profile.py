"""Summarize PostgreSQL activity and JFR JSON snapshots without inferring attribution."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import statistics


def read_lines(path):
    with path.open(encoding="utf-8-sig") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def summarize(args):
    pg = read_lines(args.run / "profile-postgres.ndjson")
    jvm = read_lines(args.run / "profile-jvm.ndjson")
    waits, active = Counter(), []
    queue = Counter()
    transaction_ages = []
    for sample in pg:
        activity = sample["activity"] or []
        active.append(sum(item["state"] == "active" for item in activity))
        for item in activity:
            waits[(item["wait_type"], item["wait"])] += 1
            if item["transaction_age_ms"] is not None:
                transaction_ages.append(item["transaction_age_ms"])
        for state, count in (sample["queue"] or {}).items():
            queue[state] = max(queue[state], count)
    first_io = pg[0]["database_io"]
    last_io = pg[-1]["database_io"]
    peaks, cpu_start, cpu_end = {}, {}, {}
    for sample in jvm:
        for process in sample["processes"]:
            pid = process["Id"]
            peaks[pid] = max(peaks.get(pid, 0), process["PeakWorkingSet64"])
            cpu_start.setdefault(pid, process["CPU"])
            cpu_end[pid] = process["CPU"]

    stats_file = args.statements or args.run / "profile-statements.csv"
    with stats_file.open(encoding="utf-8-sig", newline="") as stream:
        statements = list(csv.DictReader(stream))
    output = {
        "postgres_sample_count": len(pg), "jdbc_sessions_active_max": max(active),
        "queue_sample_max": dict(queue),
        "backend_wait_samples": [{"type": key[0], "wait": key[1], "count": count}
                                 for key, count in waits.most_common()],
        "observed_transaction_age_ms_median": statistics.median(transaction_ages) if transaction_ages else None,
        "observed_transaction_age_ms_max": max(transaction_ages, default=0),
        "database_counter_deltas": {key: last_io[key] - first_io[key] for key in
                                    ("blks_read", "blks_hit", "blk_read_time", "blk_write_time",
                                     "xact_commit", "xact_rollback", "deadlocks") if last_io.get(key) is not None},
        "jvm_cpu_delta_seconds": {pid: round(cpu_end[pid] - cpu_start[pid], 3) for pid in cpu_end},
        "jvm_observed_peak_working_set_bytes": peaks,
        "top_pg_stat_statements": statements[:12],
    }
    if args.jfr:
        events = json.loads(args.jfr.read_text(encoding="utf-8-sig"))["recording"]["events"]
        counts, pool_waits, sql_socket = Counter(), 0, 0
        for event in events:
            frames = (event["values"].get("stackTrace") or {}).get("frames", [])
            classes = {frame["method"]["type"]["name"].replace(".", "/") for frame in frames}
            if event["type"] == "jdk.ExecutionSample":
                counts["execution_samples"] += 1
                counts["bcrypt_execution_samples"] += "org/springframework/security/crypto/bcrypt/BCrypt" in classes
            if event["type"] == "jdk.ThreadPark" and "com/zaxxer/hikari/util/ConcurrentBag" in classes:
                pool_waits += 1
            if event["type"] == "jdk.SocketRead" and "org/postgresql/core/v3/QueryExecutorImpl" in classes:
                sql_socket += 1
        output["jfr"] = {**counts, "thresholded_hikari_park_events": pool_waits, "thresholded_jdbc_socket_reads": sql_socket}
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("--statements", type=Path)
    parser.add_argument("--jfr", type=Path)
    summarize(parser.parse_args())
