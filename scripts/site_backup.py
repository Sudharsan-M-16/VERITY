"""Quiescent paired PostgreSQL backups and offline same-host restore verification."""
import hashlib
from datetime import datetime, timezone
from ipaddress import IPv4Network
import sys
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tarfile
import time
from uuid import uuid4


DATABASES = {"db": ("verity_bootstrap", "verity"), "identitydb": ("postgres", "keycloak")}
FILES = {"secrets.tar"} | {service + suffix for service in DATABASES
                           for suffix in (".dump", ".roles", ".tables")}

# Hash sorted per-row hashes so memory in the Python process stays bounded.
# PostgreSQL can spill the sort to disk. Only hashes and row counts are retained.
SNAPSHOT = r"""
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL TIME ZONE 'UTC';
SELECT format($q$SELECT %L, count(*), encode(sha256(convert_to(
  coalesce(string_agg(h, '' ORDER BY h COLLATE "C"), ''), 'UTF8')), 'hex')
  FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')), 'hex') h
        FROM %I.%I t) r$q$, schemaname || '.' || tablename, schemaname, tablename)
FROM pg_tables WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
 AND schemaname NOT LIKE 'pg_%' ORDER BY schemaname COLLATE "C", tablename COLLATE "C"
\gexec
COMMIT;
"""


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def docker(*args, **options):
    # Keep role hashes and failed restore SQL out of console output.
    proc = subprocess.run(["docker", *args], timeout=600, stderr=subprocess.PIPE,
                          **{"stdout": subprocess.PIPE, **options})
    require(proc.returncode == 0, f"Backup or restore failed during docker {args[0]} {args[2] if args[0]=='exec' else ''}")
    return proc.stdout or b""


def sql(container, user, db, statement):
    return docker("exec", "-i", container, "psql", "-XAtq", "-v", "ON_ERROR_STOP=1",
                  "-U", user, "-d", db, input=statement.encode())


def checksum(path):
    require(path.is_file() and not path.is_symlink(), "Missing or indirect backup component")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def private_directory(path):
    require(path.is_dir() and not path.is_symlink() and path.stat().st_uid == os.getuid()
            and path.stat().st_mode & 0o077 == 0, "Private Linux directory required")


def store(root, project):
    private_directory(root)
    require(re.fullmatch("[a-z0-9][a-z0-9_-]*", project), "Invalid project name")
    directory = root / "backups"
    directory.mkdir(mode=0o700, exist_ok=True)
    private_directory(directory)
    return directory


def signing_key(root, create=False):
    path = root / "backup.mac"
    if create and not path.exists():
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as out:
            out.write(secrets.token_bytes(32))
    require(path.is_file() and not path.is_symlink() and path.stat().st_uid == os.getuid()
            and path.stat().st_mode & 0o077 == 0 and path.stat().st_size == 32,
            "Missing or unsafe backup integrity key")
    return path.read_bytes()


def quiescent(project):
    active = docker("ps", "--filter", "label=com.docker.compose.project=" + project,
                    "--format", "{{.Names}}").decode().split()
    allowed = {f"{project}-{s}-1" for s in (*DATABASES, "prometheus", "grafana")}
    require(set(active) <= allowed, "Stop all writers before backup")


def continuity(root):
    """Take a bounded comparison on a quiescent synthetic site, excluding volatile sessions."""
    tables = ('source_events','journals','journal_lines','economic_facts','payment_decisions',
              'payout_decisions','payout_movement_ownership','payout_allocations','payout_allocation_releases',
              'payout_shortfall_adjustments','shortfall_reversal_approvals','operator_grants','operator_revocations')
    selected = ','.join("'"+name+"'" for name in tables)
    statement = SNAPSHOT.replace('FROM pg_tables WHERE',f'FROM pg_tables WHERE tablename IN ({selected}) AND')
    rows = sql(root.name+'-db-1','verity_bootstrap','verity',statement)
    require(len(rows.splitlines())==len(tables),'Incomplete continuity snapshot')
    identities = sql(root.name+'-identitydb-1','postgres','keycloak',"""
        SELECT u.id,u.enabled,u.username FROM user_entity u JOIN realm r ON r.id=u.realm_id
        WHERE r.name='verity' ORDER BY u.id;
    """)
    require(identities,'Missing identity state')
    volumes = docker('volume','inspect','--format','{{.Name}} {{.CreatedAt}}',
                     *(root.name+'_'+name for name in ('db','identitydb','metrics','dashboard')))
    return {name:hashlib.sha256(value).hexdigest() for name,value in
            [('volumes',volumes),('files',(root/'files.json').read_bytes()),
             ('ledger and grants',rows),('operators',identities)]}


def backup(root, project):
    root = Path(root)
    folder = store(root, project) / uuid4().hex
    folder.mkdir(mode=0o700)
    key = signing_key(root, create=True)
    quiescent(project)
    config = root / "secrets"
    require(config.is_dir() and not config.is_symlink(), "Missing private site material")
    members = sorted(config.rglob("*"))
    require(members and all(not p.is_symlink() and (p.is_dir() or p.is_file()) for p in members),
            "Unsafe private site material")
    with tarfile.open(folder / "secrets.tar", "x", dereference=True) as archive:
        archive.add(config, arcname="secrets")
        if (root / "cutoff.json").is_file():
            archive.add(root / "cutoff.json", arcname="cutoff.json")
        for name in ("site.json", "files.json", "initialized"):
            path = root / name
            require(path.is_file() and not path.is_symlink(), "Incomplete site metadata")
            archive.add(path, arcname=name)
    images = {}
    for service, (user, db) in DATABASES.items():
        name = f"{project}-{service}-1"
        info = docker("inspect", "-f", '{{.Image}} {{index .Config.Labels "com.docker.compose.project"}} '
                      '{{index .Config.Labels "com.docker.compose.service"}}', name).decode().split()
        require(info[1:] == [project, service] and re.fullmatch(r"sha256:[0-9a-f]{64}", info[0]),
                "Unexpected database container")
        images[service] = info[0]
        snapshot = sql(name, user, db, SNAPSHOT)
        require(snapshot, "Refusing an empty schema")
        (folder / (service + ".tables")).write_bytes(snapshot)
        with (folder / (service + ".roles")).open("xb") as out:
            docker("exec", name, "pg_dumpall", "--roles-only", "-U", user, stdout=out)
        with (folder / (service + ".dump")).open("xb") as out:
            docker("exec", name, "pg_dump", "-Fc", "-U", user, db, stdout=out)
    quiescent(project)
    for service, (user, db) in DATABASES.items():
        require(sql(f"{project}-{service}-1", user, db, SNAPSHOT) ==
                (folder / (service + ".tables")).read_bytes(), "Database changed during backup")
    record = dict(project=project, backup=folder.name, images=images, created=int(time.time()),
                  files={name: checksum(folder / name) for name in sorted(FILES)})
    manifest = json.dumps(record, sort_keys=True, indent=2).encode()
    (folder / "manifest.json").write_bytes(manifest)
    (folder / "manifest.mac").write_bytes(hmac.digest(key, manifest, "sha256"))
    verify(root, project, folder.name)
    return folder.name


def verify(root, project, backup_id):
    root = Path(root)
    require(isinstance(backup_id, str) and re.fullmatch("[0-9a-f]{32}", backup_id), "Invalid backup ID")
    folder = store(root, project) / backup_id
    private_directory(folder)
    manifest = (folder / "manifest.json").read_bytes()
    require(hmac.compare_digest((folder / "manifest.mac").read_bytes(),
                                hmac.digest(signing_key(root), manifest, "sha256")),
            "Backup manifest authentication failed")
    record = json.loads(manifest)
    require(record["project"] == project and record["backup"] == backup_id and
            set(record["files"]) == FILES and set(record["images"]) == set(DATABASES),
            "Incomplete or wrong-site backup")
    for name, digest in record["files"].items():
        require(checksum(folder / name) == digest, "Backup checksum mismatch for " + name)
    return record


def retention(root, project):
    """Identify mandatory holds. Unknown or invalid sets can never age out."""
    records = []
    for folder in store(Path(root), project).iterdir():
        records.append(verify(root,project,folder.name))
    days, weeks = set(), set()
    for record in sorted(records, key=lambda row: row["created"], reverse=True):
        when = datetime.fromtimestamp(record["created"],timezone.utc)
        require(record["created"] <= time.time(), "Clock error, hold every backup")
        day, week = when.date(), when.isocalendar()[:2]
        reasons = []
        if len(days)<7 and day not in days:
            reasons.append("daily")
        if len(weeks)<4 and week not in weeks:
            reasons.append("weekly")
        days.add(day)
        weeks.add(week)
        # Off-host copy, exceptional recovery points and incident holds
        # require the custodian's independent evidence.
        print(record["backup"], when.isoformat(), "KEEP", ",".join(reasons) or "custodian review")
    print(len(records), "verified sets. No expiry or deletion authorized.")


def restored_post(work, folder, port, subnet, identity):
    """Recreate only the signed posting runtime against the isolated restored ledger."""
    from site_runtime import wait
    if __package__:
        from . import site_config, site_finance
    else:
        import site_config
        import site_finance

    with tarfile.open(folder / "secrets.tar") as archive:
        archive.extractall(work, filter="data")
    # The per-site root stays 0700. Configtree mounts need traverse for UID 10001.
    for directory in ("worker", "api"):
        (work / "secrets" / directory).chmod(0o755)
    site = json.loads((work/"site.json").read_bytes())
    revision = site["revision"]
    require(revision in site_config.APPS, "Unsupported backup application")
    services = site_config.profile(work, port, revision, 1, False, site.get("platform"))["services"]
    image = site_config.APPS[revision]
    subprocess.run([sys.executable, str(Path(__file__).with_name("operator_sign.py")),
                    "verify", revision, image], check=True, stdout=subprocess.DEVNULL)
    selected = {key: services[key] for key in ("worker", "api")}
    selected["api"]["networks"] = ["finance", "front"]
    selected["worker"]["networks"] = ["finance"]
    networks = {"finance": {"external": True, "name": work.name},
                "front": {"ipam": {"config": [{"subnet": str(subnet)}]}}}
    if identity:
        selected["peer"] = services["peer"]
        selected["peer"]["networks"] = ["finance", "front"]
        selected["idp"] = services["idp"]
        selected["idp"]["networks"] = ["identity", "front"]
        networks["identity"] = {"external": True, "name": work.name + "-id"}
    # A stopped recovery drill must never restart as another writer on daemon resume.
    for service in selected.values():
        service["restart"] = "no"
    manifest = work / "posting.json"
    manifest.write_text(json.dumps(dict(services=selected, networks=networks)))
    cmd = ("compose", "--env-file", "/dev/null", "-f", str(manifest), "-p", work.name)
    try:
        if identity:
            docker("start", work.name + "-identitydb-1")
        docker(*cmd, "up", "--pull", "never", "-d", "--no-build")
        for name in selected:
            require(docker("inspect", "-f", "{{.Image}}", work.name + "-" + name + "-1")
                    .decode().strip() == selected[name]["image"].split("@")[-1], "Unexpected recovery runtime")
        ca = str(work / "secrets/ca.crt")
        health = wait(f"https://127.0.0.1:{port}/actuator/health",ca)
        require(health["status"]=="UP", "Restored API not ready")
        observed = site_finance.run(work, port, "recover" + secrets.token_hex(5))
        require(observed["new"] == 5, "Recovery posting must be fresh")
        if identity:
            from site_check import check
            issuer = f"https://127.0.0.1:{port+2}/realms/verity"
            require(wait(issuer+'/.well-known/openid-configuration', ca)['issuer']==issuer,
                    'Restored issuer mismatch')
            wait(f'https://127.0.0.1:{port+1}/actuator/health',ca)
            check(work, port, audit=True)
            observed["cutoff_sha256"] = json.loads((work/"cutoff.json").read_bytes())["csvSha256"]
        return observed
    finally:
        try:
            docker(*cmd, "stop", *selected)
        finally:
            if identity:
                docker("stop", work.name + "-identitydb-1")


def restore(root, project, backup_id, posting_port=None, subnet="10.111.250.0/24", identity=False):
    root = Path(root)
    record = verify(root, project, backup_id)
    folder = root / "backups" / backup_id
    prefix = "verity-recovery-" + uuid4().hex[:16]
    require(not identity or posting_port is not None, "Supply posting port")
    if identity:
        # Check the authenticated archive before allocating networks or storage.
        with tarfile.open(folder / "secrets.tar") as archive:
            site = json.load(archive.extractfile("site.json"))
            require(site["project"] == project, "Backup site metadata mismatch")
            require(site["port"] == posting_port, "Use the backed-up port for exact redirects")
            require("cutoff.json" in archive.getnames() and archive.getmember("cutoff.json").isfile(),
                    "Take a fresh backup after audit")
    if posting_port is not None:
        require(subnet, "Supply a fresh private /24 via --restore-subnet")
        network = IPv4Network(subnet)
        size = 3 if identity else 1
        require(1024 <= posting_port <= 65536-size and network.prefixlen == 24 and
                network.is_private and not network.is_loopback, "Invalid recovery port or subnet")
        from site_runtime import available
        available([subnet], range(posting_port, posting_port+size), wait_seconds=65 if identity else 0)
    work = root / prefix
    work.mkdir(mode=0o700)
    password = work / "bootstrap"
    password.write_text(secrets.token_hex(32))
    password.chmod(0o444)  # Readable by postgres inside the private bind mount.
    result = {"target": prefix, "backup": backup_id, "tables": {}}
    role = "check_" + uuid4().hex
    if posting_port is not None:
        ledger, front = network.subnets()
        if identity:
            ledger, identity_net = ledger.subnets()
            docker("network", "create", "--internal", "--subnet", str(identity_net), prefix + "-id")
        docker("network", "create", "--internal", "--subnet", str(ledger), prefix)
    for service in ("identitydb", "db"):
        _, db = DATABASES[service]
        name = prefix + "-" + service + "-1"
        image = record["images"][service]
        require(docker("image", "inspect", "-f", "{{.Id}}", image).decode().strip() == image,
                "Backup image unavailable")
        # Anonymous volume on docker run is always new. Never mount a source volume.
        posting = service == "db" and posting_port is not None
        net = ["--network", prefix, "--network-alias", "db"] if posting else ["--network=none"]
        if identity and service == "identitydb":
            net = ["--network", prefix + "-id", "--network-alias", "identitydb"]
        cid = docker("run", "-d", "--pull=never", "--name", name, *net,
                     "--memory=768m", "--log-opt", "max-size=5m", "--log-opt", "max-file=2",
                     "-v", f"{password}:/run/bootstrap:ro", "-e", "POSTGRES_PASSWORD_FILE=/run/bootstrap",
                     "-e", "POSTGRES_USER=" + role, "-e", "POSTGRES_DB=postgres", image).decode().strip()
        try:
            for _ in range(90):
                if not subprocess.run(["docker", "exec", cid, "pg_isready", "-q", "-h", "127.0.0.1",
                                       "-U", role, "-d", "postgres"], capture_output=True, timeout=10).returncode:
                    break
                time.sleep(1)
            else:
                raise RuntimeError("Restore target unavailable")
            require(not sql(cid, role, "postgres", f"SELECT 1 FROM pg_database WHERE datname='{db}'"),
                    "Restore destination already populated")
            with (folder / (service + ".roles")).open("rb") as source:
                docker("exec", "-i", cid, "psql", "-Xq", "-v", "ON_ERROR_STOP=1", "-U", role,
                       "-d", "postgres", stdin=source)
            with (folder / (service + ".dump")).open("rb") as source:
                docker("exec", "-i", cid, "pg_restore", "--create", "--exit-on-error", "-U", role,
                       "-d", "postgres", stdin=source)
            snapshot = sql(cid, role, db, SNAPSHOT)
            require(snapshot == (folder / (service + ".tables")).read_bytes(),
                    f"Restored {service} table comparison failed")
            result["tables"][service] = len(snapshot.splitlines())
            if service == "db":
                checks = (Path(__file__).resolve().parents[1] / "verify/invariants.sql").read_text()
                rows = sql(cid, role, db, checks).splitlines()
                require(len(rows) == len(set(rows)) == 8 and
                        all(re.fullmatch(rb"[a-z_]+[|]0", row) for row in rows),
                        "Restored ledger invariant failed")
                result["zero_checks"] = len(rows)
                if posting:
                    result["posting"] = restored_post(work, folder, posting_port, front, identity)
            else:
                count = sql(cid, role, db, """
                    SELECT count(*) FROM user_entity u JOIN realm r ON u.realm_id=r.id
                    WHERE r.name='verity' AND r.enabled AND u.enabled;
                """)
                result["enabled_operators"] = int(count)
                require(int(count) > 0, "Restored realm has no enabled operators")
        finally:
            docker("stop", cid)
    (work / "result.json").write_text(json.dumps(result, indent=2))
    return result
