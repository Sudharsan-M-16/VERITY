"""Run from the repository root in Fedora WSL with local Docker images."""
import base64
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
from urllib import request, error


project = "verity-drill-" + secrets.token_hex(5)
containers = []
postgres = next(line.split("image: ")[1] for line in Path("compose.yml").read_text().splitlines()
                if "image: postgres:" in line)
credentials = {name: secrets.token_hex(24) for name in (
    "POSTGRES_PASSWORD", "VERITY_DB_PASSWORD", "VERITY_MIGRATION_PASSWORD",
    "VERITY_INGEST_PASSWORD", "VERITY_AUDIT_PASSWORD", "VERITY_SECOND_AUDIT_PASSWORD")}


def docker(*args, data=None, env=None):
    result = subprocess.run(["docker", *args], text=True, input=data, capture_output=True,
                            env=env, timeout=120)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"Docker {args[0]} failed")
    return result.stdout.strip()


def start(service, image, options, command=(), keys=()):
    name = project + "-" + service
    values = {key: credentials[key] for key in keys}
    docker("run", "-d", "--pull=never", "--name", name, "--network", project,
           "--network-alias", service, *options, *["--env=" + k for k in keys],
           image, *command, env={**os.environ, **values})
    containers.append(name)


def execute(service, *args, data=None):
    return docker("exec", "-i", project + "-" + service, *args, data=data)


def sql(service, statement):
    return execute(service, "psql", "-XAtq", "-v", "ON_ERROR_STOP=1", "-U", "verity_bootstrap",
                   "-d", "verity", data=statement)


def wait_for(check, description):
    deadline = time.monotonic() + 80
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.4)
    raise TimeoutError(description)


def ready(service):
    def probe():
        try:
            return execute(service, "pg_isready", "-h", "127.0.0.1", "-U", "verity_bootstrap",
                           "-d", "verity").endswith("accepting connections")
        except RuntimeError:
            return False
    wait_for(probe, service)


def application(service, image, db, profile):
    options = ["--read-only", "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777",
               "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
               "-e", f"VERITY_JDBC_URL=jdbc:postgresql://{db}:5432/verity",
               "-e", "JAVA_TOOL_OPTIONS=-Xmx192m -XX:ActiveProcessorCount=2"]
    keys = ["VERITY_DB_PASSWORD"]
    if profile == "migrate":
        keys.append("VERITY_MIGRATION_PASSWORD")
    if profile == "api":
        options.extend(["-p", "127.0.0.1::8080", "-e", "SERVER_ADDRESS=0.0.0.0"])
        keys.extend(["VERITY_AUDIT_PASSWORD", "VERITY_SECOND_AUDIT_PASSWORD", "VERITY_INGEST_PASSWORD"])
    start(service, image, options, ["--spring.profiles.active=" + profile], keys)
    if profile == "migrate":
        assert docker("wait", project + "-" + service) == "0", "migration failed"
    if profile == "api":
        url = "http://" + docker("port", project + "-" + service, "8080/tcp")

        def healthy():
            try:
                with request.urlopen(url + "/actuator/health", timeout=2) as response:
                    return json.load(response)["status"] == "UP"
            except OSError:
                return False
        wait_for(healthy, service)
        return url


def receipt(url, username, expected, event=None, event_id=""):
    key = {"ingestor": "VERITY_INGEST_PASSWORD", "auditor": "VERITY_AUDIT_PASSWORD",
           "auditor-two": "VERITY_SECOND_AUDIT_PASSWORD"}[username]
    auth = base64.b64encode((username + ":" + credentials[key]).encode()).decode()
    path = "/api/v1/events" + ("/" + event_id if event_id else "")
    req = request.Request(url + path, data=json.dumps(event).encode() if event else None,
                          headers={"Authorization": "Basic " + auth, "Content-Type": "application/json"})
    try:
        with request.urlopen(req, timeout=15) as response:
            assert response.status == expected, response.status
            return json.load(response)
    except error.HTTPError as exc:
        assert exc.code == expected, (username, exc.code, expected)


def capture(reference, amount):
    return dict(schemaVersion=1, tenantId="demo-merchant-01", source="PROCESSOR",
                eventType="CAPTURE", paymentRef=reference, orderRef=reference,
                sourceRecordId=reference, sourceEventId=reference, amountMinor=amount,
                currency="INR", occurredAt="2025-01-01T00:00:00Z")


def verify(db, expected):
    wait_for(lambda: sql(db, "select count(*) from work_items where status='DONE'") == str(len(expected)),
             "financial work did not drain")
    actual = sql(db, """select j.event_id,l.account_code,l.side,l.amount_minor,l.currency
        from journals j join journal_lines l using(tenant_id,journal_id,currency)
        where j.tenant_id='demo-merchant-01'""")
    lines = [f"{event}|{account}|{side}|{amount}|INR" for event, amount in expected.items()
             for account, side in (("PROCESSOR_RECEIVABLE", "DEBIT"), ("SALES_REVENUE", "CREDIT"))]
    assert sorted(actual.splitlines()) == sorted(lines), actual
    assert sql(db, "select count(*) from source_events") == str(len(expected))
    assert sql(db, "select count(*) from journals") == str(len(expected))
    checks = sql(db, Path("verify/invariants.sql").read_text()).splitlines()
    assert len(checks) == 8 and all(row.endswith("|0") for row in checks), checks
    print(db, "verified receipts and journals", len(expected), "minor", sum(expected.values()), "SQL 8/8")


def clone_backup(source, suffix, setup, data=None):
    volume = project + "-" + suffix
    docker("volume", "create", volume)
    docker("run", "--rm", "-i", "--network=none", "-v", source + ":/src:ro", "-v", volume + ":/dst",
           postgres, "sh", "-ec", """mkdir -p /dst/18
cp -a /src/backup /dst/18/docker
cd /dst/18/docker
pg_verifybackup .
""" + setup, data=data)
    return volume


def standby(source, primary="primary", follower="replica"):
    password = secrets.token_hex(30)
    sql(primary, f"CREATE ROLE drill_{follower} LOGIN REPLICATION PASSWORD '{password}'")
    execute(primary, "sh", "-ec",
            f"""echo 'host replication drill_{follower} all scram-sha-256' >> "$PGDATA/pg_hba.conf" """)
    sql(primary, "select pg_reload_conf()")
    volume = clone_backup(source, follower, f"""umask 077
cat >standby.pass
cat >>postgresql.auto.conf <<'EOF'
archive_mode = off
primary_conninfo = 'host={primary} user=drill_{follower} application_name=drill passfile=/var/lib/postgresql/18/docker/standby.pass'
EOF
touch standby.signal
chown postgres postgresql.auto.conf standby.pass standby.signal""", f"{primary}:5432:replication:drill_{follower}:" + password + "\n")
    start(follower, postgres, ["-v", volume + ":/var/lib/postgresql"])
    ready(follower)
    sql(primary, "ALTER SYSTEM SET synchronous_standby_names = 'FIRST 1 (drill)'")
    sql(primary, "select pg_reload_conf()")
    wait_for(lambda: sql(primary, """select count(*) from pg_stat_replication
             where application_name='drill' and state='streaming' and sync_state='sync'""") == "1", "sync")
    assert sql(primary, "show synchronous_commit") == "on"
    assert sql(follower, "select pg_is_in_recovery()") == "t"
    print("synchronous standby streaming")


def failover(image, expected, pending, pending_id):
    # Hold the first journal insert inside the worker transaction until primary loss.
    execute_lock = """BEGIN;
        LOCK TABLE journals IN SHARE MODE;
        SELECT pg_sleep(100);
        ROLLBACK;"""
    docker("exec", "-d", project + "-primary", "psql", "-X", "-v", "ON_ERROR_STOP=1",
           "-U", "verity_bootstrap", "-d", "verity", "-c", execute_lock)
    wait_for(lambda: sql("primary", """select count(*) from pg_locks
        where relation='journals'::regclass and mode='ShareLock' and granted""") == "1", "journal barrier")
    application("interrupted", image, "primary", "worker")
    wait_for(lambda: sql("primary", """select count(*) from pg_locks l join pg_stat_activity a using(pid)
        where relation='journals'::regclass and mode='RowExclusiveLock' and not granted
        and usename='verity_runtime'""") == "1", "worker journal insert")
    print("runtime worker blocked at journal write")
    print("pre-fault replay gap bytes", sql("primary",
          "select pg_wal_lsn_diff(pg_current_wal_lsn(),replay_lsn) from pg_stat_replication"))
    begin = time.monotonic()
    primary = project + "-primary"
    docker("network", "disconnect", project, primary)
    docker("kill", primary)
    assert docker("inspect", "-f", "{{.State.Running}}", primary) == "false"
    assert project not in json.loads(docker("inspect", "-f", "{{json .NetworkSettings.Networks}}", primary))
    docker("kill", project + "-interrupted")
    assert sql("replica", "select pg_promote(true,30)") == "t"
    print("fence and promote seconds", round(time.monotonic() - begin, 3))
    execute("replica", "install", "-d", "-m", "700", "-o", "postgres", "/var/lib/postgresql/backup")
    execute("replica", "gosu", "postgres", "pg_basebackup", "-U", "verity_bootstrap",
            "-D", "/var/lib/postgresql/backup", "-X", "stream", "-c", "fast", "--manifest-checksums=SHA256")
    standby(project + "-replica", "replica", "rebuilt")
    print("redundancy restored seconds", round(time.monotonic() - begin, 3))
    api = application("replacement", image, "replica", "api")
    assert receipt(api, "ingestor", 200, pending)["eventId"] == pending_id
    assert sql("replica", "select count(*) from journals") == str(len(expected))
    application("worker-a", image, "replica", "worker")
    application("worker-b", image, "replica", "worker")
    new_id = receipt(api, "ingestor", 202, capture("after-promotion", 23))["eventId"]
    verify("replica", {**expected, pending_id: 17, new_id: 23})
    print("failover through new posting seconds", round(time.monotonic() - begin, 3))
    verify("rebuilt", {**expected, pending_id: 17, new_id: 23})
    docker("stop", *[project + "-" + name for name in ("replacement", "worker-a", "worker-b")])


def drill(revision, previous):
    image = docker("image", "inspect", "-f", "{{.Id}}", "verity-local:" + revision[:7])
    assert docker("image", "inspect", "-f", '{{index .Config.Labels "org.opencontainers.image.revision"}}', image) == revision
    old = docker("image", "inspect", "-f", "{{.Id}}", previous)
    # A concurrent rebuild can move the release tag while the drill is still running.
    docker("tag", image, project + ":candidate")
    docker("tag", old, project + ":rollback")
    print(json.dumps(dict(project=project, revision=revision, image=image, rollback=old, postgres=postgres)))
    docker("network", "create", "--subnet", sys.argv[3], project)
    start("primary", postgres, ["-e", "POSTGRES_USER=verity_bootstrap", "-e", "POSTGRES_DB=verity",
          "-v", str(Path("infra/init-db.sh").resolve()) + ":/docker-entrypoint-initdb.d/10-runtime.sh:ro"],
          ["-c", "archive_mode=on", "-c", "archive_command=cp %p /var/lib/postgresql/archive/%f"],
          ["POSTGRES_PASSWORD", "VERITY_DB_PASSWORD", "VERITY_MIGRATION_PASSWORD"])
    execute("primary", "install", "-d", "-o", "postgres", "-m", "700", "/var/lib/postgresql/archive")
    ready("primary")
    wait_for(lambda: sql("primary", "select count(*) from pg_roles where rolname='verity_owner'") == "1", "roles")
    application("migration", image, "primary", "migrate")
    api = application("api", image, "primary", "api")
    application("worker", image, "primary", "worker")
    first = capture("baseline", 901)
    first_id = receipt(api, "ingestor", 202, first)["eventId"]
    verify("primary", {first_id: 901})
    backup = "/var/lib/postgresql/backup"
    begin = time.monotonic()
    execute("primary", "gosu", "postgres", "pg_basebackup", "-U", "verity_bootstrap",
            "-D", backup, "-X", "stream", "-c", "fast", "--manifest-checksums=SHA256")
    execute("primary", "gosu", "postgres", "pg_verifybackup", backup)
    print("verified backup seconds", round(time.monotonic() - begin, 3), execute("primary", "du", "-sk", backup))
    source = docker("inspect", "-f", '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql"}}{{.Name}}{{end}}{{end}}', project + "-primary")
    assert source
    standby(source)
    second = capture("target", 99)
    second_id = receipt(api, "ingestor", 202, second)["eventId"]
    expected = {first_id: 901, second_id: 99}
    verify("primary", expected)
    print("restore point", sql("primary", "select pg_create_restore_point('verified_target')"))
    late_id = receipt(api, "ingestor", 202, capture("after-target", 1))["eventId"]
    verify("primary", {**expected, late_id: 1})
    segment = sql("primary", "select pg_walfile_name(pg_switch_wal())")
    wait_for(lambda: sql("primary", "select last_archived_wal from pg_stat_archiver") == segment, "archive")
    docker("stop", project + "-worker")
    pending = capture("pending", 17)
    pending_id = receipt(api, "ingestor", 202, pending)["eventId"]
    assert sql("primary", "select count(*) from work_items where status <> 'DONE'") == "1"
    docker("stop", project + "-api")
    begin = time.monotonic()
    volume = clone_backup(source, "restore", """cp -a /src/archive /dst/archive
cat >>postgresql.auto.conf <<'EOF'
archive_mode = off
restore_command = 'cp /var/lib/postgresql/archive/%f %p'
recovery_target_name = 'verified_target'
recovery_target_action = 'promote'
EOF
touch recovery.signal
chown postgres postgresql.auto.conf recovery.signal""")
    start("restored", postgres, ["-v", volume + ":/var/lib/postgresql"])
    ready("restored")
    wait_for(lambda: sql("restored", "select pg_is_in_recovery()") == "f", "promotion")
    print("PITR seconds", round(time.monotonic() - begin, 3))
    verify("restored", expected)
    rollback = application("rollback", old, "restored", "api")
    assert receipt(rollback, "auditor", 200, event_id=second_id)["processingStatus"] == "DONE"
    receipt(rollback, "auditor-two", 404, event_id=second_id)
    receipt(rollback, "auditor", 403, second)
    receipt(rollback, "auditor", 404, event_id=late_id)
    application("old-worker", old, "restored", "worker")
    third_id = receipt(rollback, "ingestor", 202, capture("rollback", 7))["eventId"]
    verify("restored", {**expected, third_id: 7})
    print("PASS rollback authorization, receipt history and new posting")
    docker("stop", project + "-rollback", project + "-old-worker")
    failover(image, {**expected, late_id: 1}, pending, pending_id)
    # Corrupt only an ephemeral copy. The verified base backup stays mounted read-only.
    docker("run", "--rm", "--network=none", "-v", source + ":/src:ro", postgres,
           "sh", "-ec", """cp -a /src/backup /tmp/damaged
echo changed >> /tmp/damaged/PG_VERSION
if pg_verifybackup /tmp/damaged > /tmp/check 2>&1; then exit 1; fi
grep -q PG_VERSION /tmp/check""")
    print("PASS damaged physical backup rejected")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        sys.exit("Usage: python3 verify/recovery_drill.py REVISION PREVIOUS_IMAGE FREE_SUBNET (assertions required)")
    try:
        drill(sys.argv[1], sys.argv[2])
    finally:
        if containers:
            docker("stop", *reversed(containers))
