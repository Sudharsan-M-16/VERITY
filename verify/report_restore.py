"""Check a stopped, synthetic walkthrough across a logical restore and application rollback.

Run from the project root in Fedora WSL. Retain the donor, target, dump and
all stopped containers. This small-fixture comparison deliberately aggregates
each table in memory and is unsuitable for scale or production databases.
"""
import argparse
from contextlib import contextmanager
import hashlib
from ipaddress import IPv4Network
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic, sleep
from urllib.parse import urlencode
from uuid import uuid4

from scripts.demo import request, wait_for_api


def docker(*args, **options):
    output = subprocess.run(["docker", *args], check=True, timeout=180,
                            **{"stdout": subprocess.PIPE, **options}).stdout
    return output.decode().strip() if output is not None else None


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_history(historical, report, digest, revision):
    # Only the original walkthrough rollback predates the CSV fingerprint.
    if revision != "0b11d3d775b340a517a60f0af9fcb800100391b7" or "csvSha256" in historical:
        require(historical.get("csvSha256") == digest, "Historical export changed")
    totals = {key: value for key, value in historical.items() if key != "csvSha256"}
    require(totals == report, "Historical totals changed across versions")


def retain(path, text):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(text + "\n")


def image(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision), "Supply the full application revision")
    tag = "verity-local:" + revision[:7]
    identity, actual = docker("image", "inspect", "--format",
                              '{{.Id}} {{index .Config.Labels "org.opencontainers.image.revision"}}', tag).split()
    require(actual == revision, f"Revision differs for {tag}")
    return identity


def snapshot(db):
    # One command and deterministic ordering for the same quiescent, tiny fixture.
    sql = r"""
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT format($query$
  SELECT %L, count(*), encode(sha256(convert_to(
    coalesce(string_agg(to_jsonb(t)::text, chr(10) ORDER BY to_jsonb(t)::text COLLATE "C"),''),'UTF8')),'hex')
  FROM public.%I t$query$, tablename, tablename)
FROM pg_tables WHERE schemaname='public' ORDER BY tablename COLLATE "C"
\gexec
COMMIT;
"""
    return query(db, sql)


def query(db, sql):
    return docker("exec", "-i", db, "psql", "-XAtq", "-v", "ON_ERROR_STOP=1",
                  "-U", "verity_bootstrap", "-d", "verity", input=sql.encode())


def backup(demo, output):
    require(demo.parent == Path(".local") and re.fullmatch(r"verity-demo-[A-Za-z0-9]{8}", demo.name),
            "Use the local walkthrough directory")
    require((demo / "first.json").read_bytes() == (demo / "restarted.json").read_bytes()
            and all((demo / f"{f}.json").is_file() for f in ("shortfall", "split")), "Incomplete walkthrough")
    project = demo.name.lower()
    db = project + "-db-1"
    state = docker("inspect", "--format",
                   '{{.State.Status}} {{index .Config.Labels "com.docker.compose.project"}}', db)
    require(state == "exited " + project and not docker("ps", "-q", "--filter",
            "label=com.docker.compose.project=" + project), "The dedicated walkthrough must be stopped")
    donor_image = docker("inspect", "--format", "{{.Image}}", db)
    docker("start", db)
    try:
        for _ in range(60):
            if docker("inspect", "--format", "{{.State.Health.Status}}", db) == "healthy":
                break
            sleep(1)
        else:
            raise RuntimeError("Walkthrough database did not become ready")
        counts = query(db, "SELECT count(*),count(*) FILTER (WHERE status='DONE') FROM work_items")
        require(counts == "14|14", "Expected only the 14 completed synthetic demo events")
        original = snapshot(db)
        require(len(original.splitlines()) == 44, "Expected the 44-table walkthrough schema")
        with output.open("xb") as stream:
            docker("exec", db, "pg_dump", "-Fc", "-U", "verity_bootstrap", "verity", stdout=stream)
        require(snapshot(db) == original, "Walkthrough changed during backup")
    finally:
        docker("stop", db)
    return donor_image, original


@contextmanager
def application(compose, project, image_id, port, stage):
    # One-off containers let us retain each version without replacing a service.
    names = []
    try:
        for service in ("api", "worker"):
            name = f"{project}-{stage}-{service}"
            publish = ["-p", f"127.0.0.1:{port}:8080"] if service == "api" else []
            compose("run", "--no-deps", "--pull", "never", "-d", "-T", "--name", name, *publish, service)
            names.append(name)
            require(docker("inspect", "--format", "{{.Image}}", name) == image_id, "Application image differs")
        url = f"http://127.0.0.1:{port}"
        wait_for_api(url)
        yield url
    finally:
        if names:
            docker("stop", *names)


def drill(args):
    current, previous = image(args.current), image(args.previous)
    require(current != previous and 1024 <= args.port <= 65535, "Use two distinct images and a free port")
    require(args.subnet.is_private and args.subnet.prefixlen == 24, "Choose an unused private /24")
    project = "verity-report-" + uuid4().hex[:10]
    run = Path(".local") / project
    (run / "docker").mkdir(parents=True)
    print("Retained output", run, flush=True)
    os.environ["DOCKER_CONFIG"] = str((run / "docker").resolve())
    for role in ("BOOTSTRAP", "MIGRATION", "DB", "INGEST", "AUDIT", "ANALYST", "REVIEWER"):
        os.environ[f"VERITY_{role}_PASSWORD"] = uuid4().hex
    dump = run / "walkthrough.dump"
    donor, original = backup(args.demo, dump)
    digest = hashlib.sha256(dump.read_bytes()).hexdigest()
    retain(run / "original.txt", original)
    override = run / "fixture.yml"
    override.write_text(f"""services:
  db: {{image: '{donor}', pull_policy: never}}
  api: &app {{image: '${{WALKTHROUGH_IMAGE}}', pull_policy: never}}
  migrate: *app
  worker: *app
networks:
  default:
    ipam:
      config:
        - subnet: {args.subnet}
""")

    def compose(*command):
        return docker("compose", "-p", project, "--env-file", "/dev/null",
                      "-f", "compose.yml", "-f", override, *command)

    os.environ["WALKTHROUGH_IMAGE"] = current
    db = project + "-db-1"
    record = {"database": donor, "archive_sha256": digest, "revisions": [args.current, args.previous, args.current],
              "images": [current, previous, current], "tables": len(original.splitlines()), "stages": []}
    try:
        compose("up", "--no-build", "--pull", "never", "--wait", "-d", "db")
        require(docker("inspect", "--format", "{{.Image}}", db) == donor, "Target database image differs")
        require(not snapshot(db), "Refuse a populated target")
        path = "/tmp/walkthrough.dump"
        docker("cp", dump, db + ":" + path)
        require(docker("exec", db, "sha256sum", path).split()[0] == digest, "Transferred dump differs")
        started = monotonic()
        docker("exec", db, "pg_restore", "--exit-on-error", "--single-transaction", "-U", "verity_bootstrap",
               "-d", "verity", path)
        record["restore_command_seconds"] = round(monotonic() - started, 3)
        restored = snapshot(db)
        retain(run / "restored.txt", restored)
        require(restored == original, "Restored table counts or row digests differ")
        record["table_manifest_sha256"] = hashlib.sha256((run / "original.txt").read_bytes()).hexdigest()
        compose("run", "--no-deps", "--pull", "never", "-T", "--name", project + "-migrate", "migrate")
        require(docker("inspect", "--format", "{{.Image}}", project + "-migrate") == current, "Migration image differs")
        report = None
        prior_journals = {}
        for stage, identity, receipts in zip(("restored", "rollback", "resumed"), record["images"], (14, 18, 22)):
            os.environ["WALKTHROUGH_IMAGE"] = identity
            with application(compose, project, identity, args.port, stage) as url:
                def read(path):
                    return request(url, path, "auditor")[1]

                if report is None:
                    report = read("reports/integrity")
                    record["cutoff"] = report["asOf"]
                    record["csv_sha256"] = report.pop("csvSha256")
                historical = read("reports/integrity?" + urlencode({"asOf": record["cutoff"]}))
                revision = args.previous if stage == "rollback" else args.current
                check_history(historical, report, record["csv_sha256"], revision)
                replay = subprocess.check_output([sys.executable, "scripts/demo.py", args.demo / "golden", "--url", url])
                require(json.loads(replay) == json.loads((args.demo / "first.json").read_bytes()), "Replay differs")
                if stage != "restored":
                    with (run / f"{stage}.json").open("xb") as out:
                        subprocess.run([sys.executable, "scripts/demo_adjustment.py", "--url", url],
                                       stdout=out, check=True, timeout=120)
                require(query(db, "SELECT count(*) FROM work_items WHERE status='DONE'") == str(receipts),
                        "Unexpected number of completed receipts")
                journals = read("ledger/journals?limit=200")
                by_id = {row["journalId"]: row for row in journals}
                # Initial 3 demo, 4 split and 3 shortfall journals. Each additional
                # shortfall posts one capture, one settlement and one write-off.
                require(len(journals) == len(by_id) == 10 + 3 * len(record["stages"]), "Unexpected journal count")
                require(all(by_id.get(k) == v for k, v in prior_journals.items()), "An earlier posting changed")
                prior_journals = by_id
                rows = query(db, Path("verify/invariants.sql").read_text())
                checks = rows.splitlines()
                require(len(set(checks)) == len(checks) == 8 and
                        all(re.fullmatch(r"[a-z_]+\|0", row) for row in checks), "SQL invariant failed")
                retain(run / f"sql-{stage}.txt", rows)
                record["stages"].append({"name": stage, "completed": receipts, "journals": len(journals),
                                         "zero_checks": len(checks)})
                print(stage, receipts, "done, original receipts and totals preserved", flush=True)
    finally:
        compose("stop", "db")
    require((run / "original.txt").read_bytes() == (run / "restored.txt").read_bytes(),
            "Retained table snapshots differ")
    retain(run / "result.json", json.dumps(record, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("demo", type=Path)
    parser.add_argument("--current", required=True)
    parser.add_argument("--previous", required=True)
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--subnet", required=True, type=IPv4Network)
    drill(parser.parse_args())
