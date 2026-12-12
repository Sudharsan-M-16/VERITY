"""Verify scoped progress on a RAM copy of a stopped 1k workload volume in Fedora WSL."""
import argparse
import csv
import json
from pathlib import Path
import re
import subprocess
import tempfile

from bench.enterprise_evidence import digest, read, require
from verify.disk_workload_oracle import digest_workload, actual_digest
from verify.compare_payments import compare_disk
from verify.workload_input import verified_rows
from bench.multitenant import partition


def progress(project, seed):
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
      SELECT tenant_id,received_at,completed_at,status
      FROM source_events JOIN work_items USING(tenant_id,event_id)
      WHERE starts_with(source_event_id,'bench-{int(seed)}-')
    ), ranked AS (
      SELECT *,min(received_at) OVER () AS t0,
          lag(completed_at) OVER (PARTITION BY tenant_id ORDER BY completed_at) AS prev
      FROM events
    )
    SELECT json_build_object('tenant',tenant_id,'events',count(*),
        'done',count(*) FILTER(WHERE status='DONE' AND completed_at>=received_at),
        'first_done_s',extract(epoch FROM min(completed_at)-min(t0)),
        'last_done_s',extract(epoch FROM max(completed_at)-min(t0)),
        'max_between_completions_s',extract(epoch FROM max(completed_at-prev)),
        'completed_by_5s',count(*) FILTER(WHERE completed_at<=t0+interval '5 seconds'),
        'completed_by_10s',count(*) FILTER(WHERE completed_at<=t0+interval '10 seconds'))
    FROM ranked GROUP BY tenant_id ORDER BY tenant_id;
    """
    output = subprocess.check_output(["docker", "run", "--rm", "--network=none", "--pull=never",
        "--mount", f"type=volume,src={volume},dst=/snapshot,readonly", "--tmpfs",
        "/var/lib/postgresql:size=512m", "-i", meta["Image"], "sh", "-ec", setup],
        text=True, input=query, timeout=60)
    return [json.loads(line) for line in output.splitlines()]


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


def summarize(run, source):
    config = read(run / "configuration.json")
    report = read(run / "oracle/multi-tenant-report.json")
    manifest = read(source / "manifest.json")
    require(config["input"] == manifest == report["manifest"] and manifest["logical_payments"] == 1000,
            "expected matched 1k input manifest")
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
    rows = progress(config["project"], manifest["seed"])
    require(len(rows) == 2 and {r["tenant"] for r in rows} == set(report["tenants"])
            == set(manifest["tenant_event_counts"]), "incomplete tenant population")
    for row in rows:
        tenant = row["tenant"]
        stats = report["tenants"][tenant]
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
    return dict(configuration=config, progress=rows, results=report, invariant_counts=checks, worker_loss=loss,
                advisory_sql=locks, wal_bytes=int(after["wal"]["wal_bytes"])-int(before["wal"]["wal_bytes"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.run, args.source), indent=2))
