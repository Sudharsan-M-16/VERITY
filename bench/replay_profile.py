"""Fedora Docker, stopped disposable workload only. Inspect read-only plans on a private copy."""
import argparse
import json
from pathlib import Path
import re
import secrets
import subprocess

from bench.enterprise_evidence import read, require


def replay(run, spill=False):
    config = read(run / "configuration.json")
    project = config["project"]
    require(re.fullmatch(r"verity-check-[0-9a-f]{10}", project), "unexpected project")
    meta, = json.loads(subprocess.check_output(["docker", "inspect", project + "-db-1"]))
    require(meta["State"]["Status"] == "exited" and meta["State"]["ExitCode"] == 0, "stop database cleanly")
    volume, = [m["Name"] for m in meta["Mounts"] if m["Destination"] == "/var/lib/postgresql"]
    require(volume == project + "_verity-db", "unexpected volume")
    manifest = config["input"]
    require(config["profile_concurrent"] and "tenant_topology" not in manifest
            and manifest["logical_payments"] <= 100000, "expected a single-tenant concurrent trial up to 100k")
    setup = """
    export PGDATA=/var/lib/postgresql/18/docker
    cp -a /snapshot/18 /var/lib/postgresql/
    gosu postgres pg_ctl -s -w -l /tmp/server.log -o "-c listen_addresses='' -c shared_preload_libraries=pg_stat_statements -c default_transaction_read_only=on" start
    trap 'gosu postgres pg_ctl -s -w -m fast stop' EXIT
    psql -XAtq -U verity_bootstrap -d verity -v ON_ERROR_STOP=1
    """
    base = Path("verify/workload-progress.sql").read_text().split("SELECT status,", 1)[1]
    baseline = "SELECT status," + base.strip().removesuffix(";")
    prefix = f"bench-{int(manifest['seed'])}-"
    queries = {
        "full": baseline,
        "unfinished": """SELECT EXISTS (SELECT 1 FROM work_items w JOIN source_events e USING (tenant_id,event_id)
            WHERE status IN ('READY','RETRY','WAITING') AND w.tenant_id=:'tenant'
              AND starts_with(e.source_event_id,:'prefix'))""",
    }
    order = ["full", "unfinished", "unfinished", "full"] * 2
    if spill:
        probe = Path("verify/workload-probe.sql").read_text().split(r"\gset", 1)[0]
        queries["hint"] = "SELECT EXISTS" + probe.split("SELECT EXISTS", 1)[1]
        queries["full_32mb"] = baseline
        order = ["full", "hint", "full_32mb", "full_32mb", "hint", "full"]
    sql = f"""\\set tenant demo-merchant-01
\\set prefix {prefix}
SELECT json_build_object('db_bytes',pg_database_size(current_database()),
    'block_size',current_setting('block_size')::bigint,'work_mem',current_setting('work_mem'),
    'hash_mem_multiplier',current_setting('hash_mem_multiplier'),
    'events',(SELECT count(*) FROM source_events),'journals',(SELECT count(*) FROM journals));
SELECT coalesce(jsonb_agg(s),'[]') FROM (
    SELECT queryid,calls,temp_blks_read,temp_blks_written,
        temp_blks_written*current_setting('block_size')::bigint AS temp_write_bytes,
        CASE WHEN query LIKE 'SELECT status,count(*) FROM source_events%' THEN 'progress'
             ELSE 'other' END AS category
    FROM pg_stat_statements WHERE dbid=(SELECT oid FROM pg_database WHERE datname=current_database())
      AND temp_blks_written>0 ORDER BY temp_blks_written DESC LIMIT 10
) s;
SELECT json_object_agg(status,n) FROM (SELECT status,count AS n FROM ({baseline}) grouped) q;
{queries['unfinished']};
"""
    if spill:
        sql += queries["hint"] + ";\n"
    for key in order:
        sql += "SET work_mem='32MB';" if key == "full_32mb" else "RESET work_mem;"
        sql += "EXPLAIN (ANALYZE,BUFFERS,TIMING OFF,FORMAT JSON) " + queries[key] + ";\n"
    process = subprocess.run(["docker", "run", "--rm", "--pull=never", "--network=none",
        "--name", "verity-plan-" + secrets.token_hex(5),
        "--mount", f"type=volume,src={volume},dst=/snapshot,readonly", "-i", meta["Image"], "sh", "-ec", setup],
        text=True, capture_output=True, input=sql, timeout=240)
    if process.returncode:
        raise RuntimeError(process.stderr[-800:])
    db, temp, counts, unfinished, plans = process.stdout.split("\n", 4)
    if spill:
        hints, plans = plans.split("\n", 1)
        require(hints == "f|f", "unexpected quarantine or pending work")
    require(json.loads(counts) == {"DONE": sum(manifest["source_counts"].values())}
            and unfinished == "f", "unexpected queue population")
    results = []
    for key in order:
        plan, end = json.JSONDecoder().raw_decode(plans.lstrip())
        plans = plans.lstrip()[end:]
        results.append(dict(query=key, elapsed_ms=plan[0]["Execution Time"], plan=plan[0]["Plan"]))
    require(not plans.strip(), "unexpected profile output")
    return dict(project=project, database=json.loads(db), original_temp_stats=json.loads(temp), replay=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--spill", action="store_true", help="Compare production hint and session-only memory control")
    args = parser.parse_args()
    print(json.dumps(replay(args.run, args.spill), indent=2))
