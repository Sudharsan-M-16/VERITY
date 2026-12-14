"""Run from the repository root in Fedora WSL with local Docker images."""
import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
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


def recovery_alerts(stats):
    alerts = []
    if stats["synchronous_peers"] < 1:
        alerts.append("NO_SYNC_PEER")
    elif stats["replay_gap_bytes"] is None or stats["replay_gap_bytes"] > 16 * 1024 * 1024:
        alerts.append("REPLAY_BEHIND")
    if stats["sync_waiters"] > 0:
        alerts.append("SYNC_WAIT")
    if not stats["archive_enabled"] or stats["archive_error"] or stats["oldest_archive_wait_s"] > 60:
        alerts.append("ARCHIVE_UNHEALTHY")
    if stats["manifest_age_s"] is None or not 0 <= stats["manifest_age_s"] <= 86400:
        alerts.append("BACKUP_MISSING_OR_STALE")
    if stats["space_used_percent"] >= 85:
        alerts.append("STORAGE_PRESSURE")
    return alerts


def health(service, phase):
    stats = json.loads(sql(service, Path("verify/recovery-health.sql").read_text()))
    usage = execute(service, "df", "-P", "/var/lib/postgresql").splitlines()[-1].split()
    stats["space_used_percent"] = int(usage[4].rstrip("%"))
    alerts = recovery_alerts(stats)
    print("health", json.dumps(dict(phase=phase, stats=stats, alerts=alerts)))
    return stats, alerts


def wait_for(check, description):
    deadline = time.monotonic() + 80
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.4)
    raise TimeoutError(description)


def standby_drained():
    stats, _ = health("replica", "standby rejoined")
    return stats["synchronous_peers"] == 1 and stats["sync_waiters"] == 0


def ready(service):
    def probe():
        try:
            return execute(service, "pg_isready", "-h", "127.0.0.1", "-U", "verity_bootstrap",
                           "-d", "verity").endswith("accepting connections")
        except RuntimeError:
            return False
    wait_for(probe, service)


def application(service, image, db, profile, extra_keys=()):
    options = ["--read-only", "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777",
               "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
               "-e", f"VERITY_JDBC_URL=jdbc:postgresql://{db}:5432/verity",
               "-e", "JAVA_TOOL_OPTIONS=-Xmx192m -XX:ActiveProcessorCount=2"]
    keys = ["VERITY_DB_PASSWORD", *extra_keys]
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
    assert sorted(sql(db, "select event_id from source_events").splitlines()) == sorted(expected)
    assert sql(db, "select count(*) from journals") == str(len(expected))
    checks = sql(db, Path("verify/invariants.sql").read_text()).splitlines()
    assert len(checks) == 8 and all(row.endswith("|0") for row in checks), checks
    print(db, "verified receipts and journals", len(expected), "minor", sum(expected.values()), "SQL 8/8")


def clone_backup(source, suffix, setup, data=None, mounts=()):
    volume = project + "-" + suffix
    docker("volume", "create", volume)
    docker("run", "--rm", "-i", "--network=none", "-v", source + ":/src:ro", "-v", volume + ":/dst",
           *mounts, postgres, "sh", "-ec", """mkdir -p /dst/18
cp -a /src/backup /dst/18/docker
cd /dst/18/docker
pg_verifybackup .
""" + setup, data=data)
    return volume


archive_settings = ["-c", "archive_mode=on", "-c",
    "archive_command=cd /var/lib/postgresql/18/docker && "
    "dest=/var/lib/postgresql/archive/%f && "
    "if test -e $dest; then cmp %p $dest; else cp %p $dest.tmp && sync $dest.tmp && "
    "mv $dest.tmp $dest && sync /var/lib/postgresql/archive; fi"]


def standby(source, primary="primary", follower="replica"):
    password = secrets.token_hex(30)
    sql(primary, f"CREATE ROLE drill_{follower} LOGIN REPLICATION PASSWORD '{password}'")
    execute(primary, "sh", "-ec",
            f"""echo 'host replication drill_{follower} all scram-sha-256' >> "$PGDATA/pg_hba.conf" """)
    sql(primary, "select pg_reload_conf()")
    volume = clone_backup(source, follower, f"""umask 077
install -d -m 700 -o postgres /dst/archive
cat >standby.pass
cat >>postgresql.auto.conf <<'EOF'
primary_conninfo = 'host={primary} user=drill_{follower} application_name=drill passfile=/var/lib/postgresql/18/docker/standby.pass'
EOF
touch standby.signal
chown postgres postgresql.auto.conf standby.pass standby.signal""", f"{primary}:5432:replication:drill_{follower}:" + password + "\n")
    start(follower, postgres, ["-v", volume + ":/var/lib/postgresql"], archive_settings)
    ready(follower)
    sql(primary, "ALTER SYSTEM SET synchronous_standby_names = 'FIRST 1 (drill)'")
    sql(primary, "select pg_reload_conf()")
    wait_for(lambda: sql(primary, """select count(*) from pg_stat_replication
             where application_name='drill' and state='streaming' and sync_state='sync'""") == "1", "sync")
    assert sql(primary, "show synchronous_commit") == "on"
    assert sql(follower, "select pg_is_in_recovery()") == "t"
    print("synchronous standby streaming")


def require_fence():
    primary = project + "-primary"
    if (docker("inspect", "-f", "{{.State.Running}}", primary) != "false" or
            project in json.loads(docker("inspect", "-f", "{{json .NetworkSettings.Networks}}", primary))):
        raise RuntimeError("former primary not fenced")


def promote(interrupt=False):
    require_fence()
    # A controller that lost the acknowledgement must inspect the node before retrying.
    if sql("replica", "select pg_is_in_recovery()") == "t":
        try:
            assert sql("replica", "select pg_promote(false)") == "t"
        except RuntimeError as exc:
            # An earlier asynchronous request can complete between the two connections.
            # Only the retry may observe this race. Never absorb a transport failure.
            if (interrupt or str(exc).partition("\n")[0] != "ERROR:  recovery is not in progress"
                    or sql("replica", "select pg_is_in_recovery()") != "f"):
                raise
            print("observed concurrent promotion completion on retry")
        if interrupt:
            os._exit(75)  # Lose the controller before checking the result.
    wait_for(lambda: sql("replica", "select pg_is_in_recovery()") == "f", "promotion")
    wait_for(lambda: sql("replica", "select timeline_id from pg_control_checkpoint()") == "2",
             "post-promotion checkpoint on timeline 2")
    require_fence()


def eligible_writer(node, system_id):
    return sql(node, """select s.system_identifier,c.timeline_id,pg_is_in_recovery()
        from pg_control_system() s cross join pg_control_checkpoint() c""") == f"{system_id}|2|f"


def stale_copy(source, system_id):
    # Never restart the original. Crash-recover only an offline copy with no NIC.
    volume = project + "-stale"
    docker("volume", "create", volume)
    docker("run", "--rm", "--network=none", "-v", source + ":/src:ro", "-v", volume + ":/dst",
           postgres, "cp", "-a", "/src/18", "/dst/18")
    name = project + "-stale"
    docker("run", "-d", "--network=none", "--name", name, "-v", volume + ":/var/lib/postgresql",
           postgres, "-c", "archive_mode=off", "-c", "default_transaction_read_only=on")
    containers.append(name)
    ready("stale")
    assert sql("stale", "select system_identifier from pg_control_system()") == system_id
    assert sql("stale", "select timeline_id from pg_control_checkpoint()") == "1"
    assert not eligible_writer("stale", system_id)
    docker("stop", name)
    print("PASS stale timeline 1 copy refused writer eligibility")


def failover(image, expected, pending, pending_id):
    system_id = sql("primary", "select system_identifier from pg_control_system()")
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
    try:
        promote()
    except RuntimeError as exc:
        assert str(exc) == "former primary not fenced"
        print("PASS partition alone insufficient for promotion")
    else:
        raise AssertionError("promoted without fence")
    docker("kill", primary)
    assert docker("inspect", "-f", "{{.State.Running}}", primary) == "false"
    assert project not in json.loads(docker("inspect", "-f", "{{json .NetworkSettings.Networks}}", primary))
    docker("kill", project + "-interrupted")
    controller = os.fork()
    if controller == 0:
        try:
            promote(interrupt=True)
        finally:
            os._exit(76)
    assert os.waitstatus_to_exitcode(os.waitpid(controller, 0)[1]) == 75
    promote()
    assert eligible_writer("replica", system_id)
    print("PASS resumed after promotion controller exit")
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
    committed = {**expected, pending_id: 17, new_id: 23}
    verify("rebuilt", committed)
    assert sql("replica", "show archive_mode") == "on"
    sql("replica", "select pg_switch_wal()")
    print("child restore point", sql("replica", "select pg_create_restore_point('after_failover')"))
    cutoff = sql("replica", "select clock_timestamp()")
    # A synchronous acknowledgement must stall while the only standby is unavailable.
    docker("stop", project + "-rebuilt")
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(receipt, api, "ingestor", 202, capture("beyond-promotion", 31))
        wait_for(lambda: int(sql("replica", """select count(*) from pg_stat_activity
            where usename='verity_runtime' and wait_event='SyncRep'""")) > 0, "sync wait")
        stats, alerts = health("replica", "standby stopped")
        assert "NO_SYNC_PEER" in alerts and "SYNC_WAIT" in alerts
        assert not future.done()
        docker("start", project + "-rebuilt")
        beyond = future.result()["eventId"]
    # The receipt commits before a worker can post its journal. That second
    # transaction can itself wait for SyncRep after the HTTP response.
    wait_for(standby_drained, "synchronous standby rejoined and waiters drained")
    print("PASS synchronous commit waited for replacement standby restart")
    verify("replica", {**committed, beyond: 31})
    verify("rebuilt", {**committed, beyond: 31})
    segment = sql("replica", "select pg_walfile_name(pg_switch_wal())")
    assert segment.startswith("00000002")
    wait_for(lambda: sql("replica", "select last_archived_wal from pg_stat_archiver") == segment, "child WAL")
    history = execute("replica", "cat", "/var/lib/postgresql/archive/00000002.history")
    assert history.split()[0] == "1"
    print("child archive", segment, "history", history)
    docker("stop", *[project + "-" + name for name in ("replacement", "worker-a", "worker-b")])
    return committed, beyond, segment, cutoff, system_id


def restore(source, service, timeline, target, fault="", segment="", by_time=False):
    begin = time.monotonic()
    mounts = ()
    setup = "cp -a /src/archive /dst/archive\n"
    if timeline == 2:
        mounts = ("-v", project + "-replica:/child:ro")
        setup += "cp -a /child/archive/00000002* /dst/archive/\n"
    if fault == "missing":
        setup += f"mv /dst/archive/{segment} /dst/withheld\n"
    elif fault == "truncated":
        setup += f"test -s /dst/archive/{segment} && truncate -s 64 /dst/archive/{segment}\n"
    volume = clone_backup(source, service, setup + f"""cat >>postgresql.auto.conf <<'EOF'
archive_mode = off
restore_command = 'cp /var/lib/postgresql/archive/%f %p'
recovery_target_{'time' if by_time else 'name'} = '{target}'
recovery_target_timeline = '{timeline}'
recovery_target_action = 'promote'
EOF
touch recovery.signal
chown postgres postgresql.auto.conf recovery.signal""", mounts=mounts)
    start(service, postgres, ["-v", volume + ":/var/lib/postgresql"])
    if fault:
        name = project + "-" + service
        wait_for(lambda: docker("inspect", "-f", "{{.State.Running}}", name) == "false", fault)
        assert docker("wait", name) != "0"
        logs = subprocess.run(["docker", "logs", name], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, check=True).stdout
        assert segment in logs and ("recovery ended before configured recovery target was reached" in logs
                                    or "has wrong size" in logs
                                    or "recovery target timeline 2 does not exist" in logs), logs[-1400:]
        print("PASS rejected", fault, segment)
        return
    ready(service)
    wait_for(lambda: sql(service, "select pg_is_in_recovery()") == "f", "promotion")
    print("PITR", timeline, target, "seconds", round(time.monotonic() - begin, 3))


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
          archive_settings,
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
    _, alerts = health("primary", "before backup")
    assert "BACKUP_MISSING_OR_STALE" in alerts
    backup = "/var/lib/postgresql/backup"
    begin = time.monotonic()
    execute("primary", "gosu", "postgres", "pg_basebackup", "-U", "verity_bootstrap",
            "-D", backup, "-X", "stream", "-c", "fast", "--manifest-checksums=SHA256")
    execute("primary", "gosu", "postgres", "pg_verifybackup", backup)
    print("verified backup seconds", round(time.monotonic() - begin, 3), execute("primary", "du", "-sk", backup))
    source = docker("inspect", "-f", '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql"}}{{.Name}}{{end}}{{end}}', project + "-primary")
    assert source
    standby(source)
    stats, alerts = health("primary", "verified backup and synchronous standby")
    assert not alerts and stats["wal_bytes_on_disk"] > 0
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
    restore(source, "restored", 1, "verified_target")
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
    committed, beyond, segment, cutoff, system_id = failover(image, {**expected, late_id: 1}, pending, pending_id)
    stale_copy(source, system_id)
    restore(source, "nohistory", 2, "after_failover", "missing", "00000002.history")
    restore(source, "missing", 2, "after_failover", "missing", segment)
    restore(source, "truncated", 2, "after_failover", "truncated", segment)
    restore(source, "clock", 2, cutoff, by_time=True)
    verify("clock", committed)
    restore(source, "child", 2, "after_failover")
    verify("child", committed)
    recovered = application("recovered", image, "child", "api")
    receipt(recovered, "auditor", 404, event_id=beyond)
    assert receipt(recovered, "ingestor", 200, pending)["eventId"] == pending_id
    application("recovered-worker", image, "child", "worker")
    fresh = receipt(recovered, "ingestor", 202, capture("post-restore", 11))["eventId"]
    verify("child", {**committed, fresh: 11})
    # Corrupt only an ephemeral copy. The verified base backup stays mounted read-only.
    docker("run", "--rm", "--network=none", "-v", source + ":/src:ro", postgres,
           "sh", "-ec", """cp -a /src/backup /tmp/damaged
echo changed >> /tmp/damaged/PG_VERSION
if pg_verifybackup /tmp/damaged > /tmp/check 2>&1; then exit 1; fi
grep -q PG_VERSION /tmp/check""")
    print("PASS damaged physical backup rejected")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (4, 5):
        sys.exit("Usage: python3 verify/recovery_drill.py REVISION PREVIOUS_IMAGE FREE_SUBNET [DATABASE_IMAGE_ID] (assertions required)")
    if len(sys.argv) == 5:
        postgres = sys.argv[4]
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", postgres) or docker(
                "image", "inspect", "-f", "{{.Id}}", postgres) != postgres:
            sys.exit("Expected a local immutable database image ID")
    try:
        drill(sys.argv[1], sys.argv[2])
    finally:
        if containers:
            docker("stop", *reversed(containers))
