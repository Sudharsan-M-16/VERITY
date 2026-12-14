"""Verify scoped progress on a disposable copy of a stopped workload volume in Fedora WSL."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile

from bench.enterprise_evidence import digest, read, require, container_samples
from verify.disk_workload_oracle import digest_workload, actual_digest
from verify.compare_payments import compare_disk
from verify.workload_input import verified_rows
from bench.multitenant import pacing, partition, sustained_input


def progress(project, seed, *, pilot=False):
    require(re.fullmatch(r"verity-check-[0-9a-f]{10}", project), "not a local trial")
    node = project + "-db-1"
    meta, = json.loads(subprocess.check_output(["docker", "inspect", node]))
    require(meta["State"]["Status"] == "exited" and meta["State"]["ExitCode"] == 0,
            "stop the workload database cleanly first")
    volume, = [m["Name"] for m in meta["Mounts"] if m["Destination"] == "/var/lib/postgresql"]
    require(volume == project + "_verity-db", "unexpected volume")
    # Read the original only. No network, published ports or retained copy.
    setup = """set -eu
    cp -a /snapshot/18 /var/lib/postgresql/
    export PGDATA=/var/lib/postgresql/18/docker
    gosu postgres pg_ctl -s -w -l /tmp/postgres.log -o "-c listen_addresses='' -c default_transaction_read_only=on" start
    trap 'gosu postgres pg_ctl -s -m fast -w stop' EXIT
    psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity
    """
    query = f"""
    WITH events AS (
      SELECT e.tenant_id, e.received_at, w.completed_at, w.status,
        a.event_id IS NOT NULL AS waited, p.event_id IS NOT NULL AS linked,
        greatest(e.received_at, p.received_at) AS available
      FROM source_events e JOIN work_items w USING(tenant_id,event_id)
      LEFT JOIN audit_events a ON a.tenant_id=e.tenant_id AND a.event_id=e.event_id
        AND a.action LIKE 'WAITING:%'
      LEFT JOIN economic_facts f ON (f.tenant_id,f.source,f.source_record_id,f.event_type)
        = (e.tenant_id,e.source,e.related_record_ref,split_part(a.action,':',2))
      LEFT JOIN source_events p ON p.tenant_id=f.tenant_id AND p.event_id=f.event_id
      WHERE starts_with(e.source_event_id,'bench-{int(seed)}-')
    ), durable AS (
      SELECT e.tenant_id, count(f.event_id) AS facts, count(j.event_id) AS journals,
        count(o.event_id) AS owned,
        encode(sha256(convert_to(coalesce(string_agg(jsonb_build_array(
            e.source,e.source_event_id,o.payout_ref,o.amount_minor,o.event_type,
            o.automatic_decision_id IS NOT NULL)::text, E'\\n' ORDER BY e.source,e.source_event_id)
            FILTER (WHERE o.event_id IS NOT NULL),''),'UTF8')),'hex') AS ownership_sha256,
        count(c.event_id) AS conflicts, count(a.event_id) AS conflict_audits
      FROM source_events e
      LEFT JOIN economic_facts f USING (tenant_id,event_id)
      LEFT JOIN journals j USING (tenant_id,event_id)
      LEFT JOIN payout_movement_ownership o USING (tenant_id,event_id)
      LEFT JOIN ingest_conflicts c USING (tenant_id,event_id)
      LEFT JOIN audit_events a ON (a.tenant_id,a.event_id)=(e.tenant_id,e.event_id)
        AND a.action='IDENTITY_CONFLICT'
      WHERE starts_with(e.source_event_id,'bench-{int(seed)}-')
      GROUP BY e.tenant_id
    ), ranked AS (
      SELECT *,min(received_at) OVER () AS t0,
          lag(completed_at) OVER (PARTITION BY tenant_id ORDER BY completed_at) AS prev
      FROM events
    ), ticks AS (
      SELECT n AS second, start_at + n * interval '1 second' AS t
      FROM (SELECT min(t0) AS start_at, max(completed_at) AS end_at FROM ranked) bounds
      CROSS JOIN LATERAL generate_series(0,
        LEAST(3600,ceil(extract(epoch FROM end_at-start_at)/5)::int*5),5) AS tick(n)
    ), sampled AS (
      SELECT tenant_id,second,
        count(*) FILTER (WHERE received_at<=t) AS admitted,
        count(*) FILTER (WHERE completed_at<=t) AS completed,
        coalesce(extract(epoch FROM max(t-received_at)
            FILTER (WHERE received_at<=t AND completed_at>t)),0) AS oldest_pending_s
      FROM ranked CROSS JOIN ticks GROUP BY tenant_id,second
    ), history AS (
      SELECT tenant_id,json_agg(json_build_object('second',second,'admitted',admitted,
          'completed',completed,'pending',admitted-completed,'oldest_pending_s',oldest_pending_s)
          ORDER BY second) AS samples
      FROM sampled GROUP BY tenant_id
    )
    SELECT json_build_object('tenant',tenant_id,'events',count(*),
        'durable',(SELECT row_to_json(d) FROM durable d WHERE d.tenant_id=ranked.tenant_id),
        'progress_5s',(SELECT samples FROM history h WHERE h.tenant_id=ranked.tenant_id),
        'dependency',json_build_object(
            'waited',count(*) FILTER (WHERE waited),
            'invalid',count(*) FILTER (WHERE waited AND (NOT linked OR available>completed_at)),
            'late_parent',count(*) FILTER (WHERE available>received_at),
            'over_1s',count(*) FILTER (WHERE completed_at-received_at>interval '1 second'),
            'parent_gap_over_1s',count(*) FILTER (WHERE available-received_at>interval '1 second'),
            'adjusted_p95_ms',percentile_cont(0.95) WITHIN GROUP
                (ORDER BY extract(epoch FROM completed_at-available)*1000),
            'never_waited_p95_ms',percentile_cont(0.95) WITHIN GROUP
                (ORDER BY extract(epoch FROM completed_at-received_at)*1000) FILTER (WHERE NOT waited)),
        'last_receipt_s',extract(epoch FROM max(received_at)-min(t0)),
        'tail_drain_s',extract(epoch FROM max(completed_at)-max(received_at)),
        'receipt_to_done_ms',percentile_cont(ARRAY[0.5,0.95,0.99]) WITHIN GROUP
            (ORDER BY extract(epoch FROM completed_at-received_at)*1000),
        'done',count(*) FILTER(WHERE status='DONE' AND completed_at>=received_at),
        'first_done_s',extract(epoch FROM min(completed_at)-min(t0)),
        'last_done_s',extract(epoch FROM max(completed_at)-min(t0)),
        'max_between_completions_s',extract(epoch FROM max(completed_at-prev)),
        'completed_by_5s',count(*) FILTER(WHERE completed_at<=t0+interval '5 seconds'),
        'completed_by_10s',count(*) FILTER(WHERE completed_at<=t0+interval '10 seconds'))
    FROM ranked GROUP BY tenant_id ORDER BY tenant_id;
    """
    # The 10k cluster with WAL exceeds the 512 MiB RAM fixture. Docker owns
    # the anonymous destination and removes it with this one-shot container.
    destination = (["--mount", "type=volume,dst=/var/lib/postgresql,volume-nocopy", "--memory=512m"]
                   if pilot else ["--tmpfs", "/var/lib/postgresql:size=512m"])
    output = subprocess.check_output(["docker", "run", "--rm", "--network=none", "--pull=never",
        "--mount", f"type=volume,src={volume},dst=/snapshot,readonly", *destination, "-i", meta["Image"], "sh", "-ec", setup],
        text=True, input=query, timeout=180 if pilot else 60)
    return [json.loads(line) for line in output.splitlines()]


def check_transport(stats, percent, batch, samples, *, pilot=False):
    require(type(percent) is int and 0 <= percent <= 300 and type(batch) is int and 1 <= batch <= 64,
            "invalid replay settings")
    count = stats["events"]
    require(type(count) is int and 0 < count <= (32900 if pilot and percent == 0 else 10000), "invalid population")
    # Reconstruct request counts independently using cumulative delivery budgets.
    requests = 0
    for start in range(0, count, batch):
        end = min(start + batch, count)
        deliveries = end * percent // 100 - start * percent // 100
        requests += (deliveries + end - start - 1) // (end - start)
    duplicates = count * percent // 100
    initial = (count + batch - 1) // batch
    ns = []
    for line in samples:
        require(len(ns) < requests and re.fullmatch(r"[1-9][0-9]{0,18}", line.strip()), "bad replay sample")
        ns.append(int(line))
    require(len(ns) == requests and stats["receipt_samples"] == initial, "incomplete HTTP samples")
    ns.sort()
    expected = dict(extra_percent=percent, unique_accepted=count, duplicates=duplicates,
                    delivery_attempts=count + duplicates, replay_requests=requests, initial_requests=initial,
                    replay_latency_ms=[round(ns[(p * requests - 1) // 100] / 1e6, 3)
                                       for p in (50, 95, 99)] if requests else [])
    require(stats["transport"] == expected, "invalid transport evidence")
    require(stats["after_drain"] == dict(concurrent_duplicates=2, identity_conflict=409, foreign_tenant=403,
                                         unchanged_tables=5), "post-drain check mismatch")


def check_measurements(stats, folder, row):
    span = row["last_done_s"]
    require(span > 0 and abs(stats["receipt_to_done_seconds"][1] * 1000 - row["receipt_to_done_ms"][1]) < .001,
            "tenant latency mismatch")
    samples = []
    with (folder / "receipt-latency-ns.txt").open(encoding="ascii") as stream:
        for line in stream:
            require(len(samples) < stats["events"] and re.fullmatch(r"[1-9][0-9]{0,18}", line.strip()),
                    "invalid initial request sample")
            samples.append(int(line))
    require(len(samples) == stats["receipt_samples"] and samples, "missing initial samples")
    samples.sort()
    for p in (50, 95, 99):
        expected = round(samples[(p * len(samples)-1)//100] / 1e6, 3)
        require(stats["receipt_latency"][f"p{p}_ms"] == expected, "initial request percentile mismatch")
    seconds = stats["ingest_seconds"]
    rate = stats["accepted_events_per_second"]
    require(seconds > 0 and rate > 0 and (seconds-.0005)*(rate-.0005) <= stats["events"]
            <= (seconds+.0005)*(rate+.0005), "tenant admission rate mismatch")


def recheck(run, source, report):
    # Repartition the original checked input. Do not trust a retained per-tenant input copy.
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        _, groups = partition(source, root)
        for tenant, metadata in groups.items():
            inputs = root / tenant / "input"
            outputs = run / "oracle" / tenant / "oracle"
            expected = digest_workload(inputs, root, tenant)
            result = report["tenants"][tenant]
            require(result["manifest"] == metadata, "partition mismatch")
            require(actual_digest(outputs / "canonical.json") == expected["canonical_sha256"],
                    "financial export mismatch")
            for field in ("verified_journals", "verified_payouts", "canonical_sha256"):
                require(expected[field] == result[field], "oracle result mismatch")
            with (outputs / "payment-projection.ndjson").open(encoding="utf-8") as stream:
                events = verified_rows(inputs / "events.ndjson", metadata["event_sha256"])
                verified = compare_disk(events, (json.loads(line) for line in stream), root)
                require(verified == metadata["logical_payments"], "payment mismatch")


def validate_outage(config, outage, tenants):
    require(outage["victim"] == config["project"] + "-db-1" and outage["state"] == "exited:0"
            and outage["ready_s"] >= outage["stopped_s"] + 7 > 7
            and outage["before"]["DONE"] > 300, "database outage not confirmed")
    validate_retries(tenants)


def validate_pressure(config, pressure, tenants):
    require(not config.get("database_outage") and not config.get("worker_loss")
            and pressure["victim"] == config["project"] + "-db-1"
            and pressure["blocked"] == pressure["pool"] == 6 and pressure["timeout_ms"] == 3000
            and pressure["before"]["DONE"] > 300, "pool pressure not confirmed")
    require(config["pool_pressure"] and config["clients"] == 16 and config["http_batch"] == 1
            and config["input"]["logical_payments"] == 1000 and config["replay_percent"] == 0
            and set(tenants) == set(config["input"]["tenant_event_counts"]), "unexpected pressure fixture")
    validate_retries(tenants)
    for stats in tenants.values():
        obs = stats["outage"]
        times = obs["rejected_request_ms"]
        require(len(times) == obs["storage_503"] and all(
            math.isfinite(t) and pressure["timeout_ms"] - 50 <= t < 12000 for t in times
        ), "invalid pressure rejection timing")


def validate_retries(tenants):
    for stats in tenants.values():
        obs = stats["outage"]
        require(stats["accepted"] == stats["transport"]["unique_accepted"]
                and 0 < obs["verified_retries"] <= obs["storage_503"] <= obs["verified_retries"] * 6
                and obs["total_attempts"] == stats["accepted"] + obs["storage_503"] + obs["verified_retries"]
                and obs["first_503_ns"] <= obs["last_503_ns"] < obs["last_verified_retry_ns"]
                and obs["first_503_ns"] < obs["first_verified_retry_ns"] <= obs["last_verified_retry_ns"],
                "invalid storage rejection or recovery evidence")


def summarize(run, source):
    config = read(run / "configuration.json")
    report = read(run / "oracle/multi-tenant-report.json")
    manifest = read(source / "manifest.json")
    pilot = sustained_input(manifest)
    require(config["input"] == manifest == report["manifest"] and (manifest["logical_payments"] == 1000 or pilot),
            "expected matched 1k or sustained input manifest")
    if pilot:
        require(config.get("events_per_second") and config.get("replay_percent") == 0
                and not config.get("worker_loss") and not config.get("database_outage"), "expected paced control")
    require(not config["worktree_dirty"] and config["profile_concurrent"], "require clean concurrent trial")
    for kind in ("event", "label"):
        require(digest(source / (kind + "s.ndjson")) == manifest[kind + "_sha256"], "input digest mismatch")
    checks = (run / "oracle/sql-invariants.txt").read_text(encoding="utf-8-sig").splitlines()
    expected = re.findall(r"^SELECT '([a-z_]+)'", Path("verify/invariants.sql").read_text(), re.M)
    require(len(expected) >= 8 and checks == [n + "|0" for n in expected], "invariant failure")
    before, after = [read(run / f"drain-{phase}.json") for phase in ("before", "after")]
    for sample in (before, after):
        require(sample["fsync"] == sample["synchronous_commit"] == "on", "unexpected durability")
    recheck(run, source, report)
    rows = progress(config["project"], manifest["seed"], pilot=pilot)
    require(len(rows) == 2 and {r["tenant"] for r in rows} == set(report["tenants"])
            == set(manifest["tenant_event_counts"]), "incomplete tenant population")
    pacers = pacing(manifest, config.get("events_per_second"))
    for row in rows:
        require(row["dependency"]["invalid"] == 0, "missing or late prerequisite at completion")
        tenant = row["tenant"]
        stats = report["tenants"][tenant]
        expected_rate = pacers[tenant].share if pacers else None
        require(stats.get("target_events_per_second") == expected_rate, "pacing configuration mismatch")
        if pacers and ("replay_percent" in config or "transport" in stats):
            with (run / "oracle" / tenant / "oracle/replay-latency-ns.txt").open(encoding="ascii") as samples:
                check_transport(stats, config["replay_percent"], config["http_batch"], samples, pilot=pilot)
            check_measurements(stats, run / "oracle" / tenant / "oracle", row)
            db = row["durable"]
            require(db["conflicts"] == db["conflict_audits"] == 1, "missing conflict or audit")
            require(db["facts"] == row["events"] and db["journals"] == stats["verified_journals"],
                    "incorrect economic fact or journal population")
        require(row["progress_5s"][-1]["completed"] == row["events"], "incomplete progress history")
        require(row["events"] == row["done"] == stats["events"] == stats["accepted"]
                == manifest["tenant_event_counts"][tenant], "receipt mismatch")
        require(stats["verified_payments"] == stats["manifest"]["logical_payments"]
                and stats["verified_payouts"] == stats["manifest"]["payout_count"], "incomplete projection")
    with (run / "drain-statements.csv").open(encoding="utf-8-sig", newline="") as stream:
        locks = [{k: row[k] for k in ("calls", "total_ms", "mean_ms")} for row in csv.DictReader(stream)
                 if row["statement"].startswith("SELECT pg_advisory_xact_lock(")]
    loss = None
    if config.get("worker_loss"):
        loss = read(run / "worker-loss.json")
        require(loss["victim"] == config["project"] + "-worker-2" and loss["state"] == "exited:137:false"
                and loss["ready"] >= 100 and loss["done"] > 5, "interruption not verified")
    if "database_outage" in config:
        require(all(t["size_rejections_413"] == 3 for t in report["tenants"].values()), "missing bound check")
    if config.get("database_outage"):
        report["database_outage"] = read(run / "database-outage.json")
        validate_outage(config, report["database_outage"], report["tenants"])
    if config.get("pool_pressure"):
        report["pool_pressure"] = read(run / "pool-pressure.json")
        validate_pressure(config, report["pool_pressure"], report["tenants"])
    observed = container_samples(run, config)
    require({"api-1", "db-1", "worker-1"} <= observed.keys(), "missing container evidence")
    elapsed = max(row["last_done_s"] for row in rows)
    require(abs(elapsed - report["aggregate_receipt_to_done_seconds"]) < .00001
            and abs(sum(row["events"] for row in rows) / elapsed -
                    report["aggregate_durable_events_per_second"]) < .0001, "invalid aggregate throughput")
    return dict(configuration=config, progress=rows, container_observations=observed,
                temp_bytes=after["database"]["temp_bytes"] - before["database"]["temp_bytes"], results=report, invariant_counts=checks, worker_loss=loss,
                advisory_sql=locks, wal_bytes=int(after["wal"]["wal_bytes"])-int(before["wal"]["wal_bytes"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.run, args.source), indent=2))
