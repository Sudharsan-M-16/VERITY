"""Compare stopped synthetic console fixture copies. Run inside Fedora WSL."""
import argparse
import json
from pathlib import Path
import re
import subprocess


def docker(*args, data=None):
    return subprocess.run(["docker", *args], check=True, input=data, text=True,
                          stdout=subprocess.PIPE, timeout=180).stdout.strip()


SCRIPT = r"""
set -eu
export PGUSER=verity_bootstrap PGDATABASE=verity
test "$(cat /snapshot/18/docker/PG_VERSION)" = 18
cp -a /snapshot/18 /var/lib/postgresql/
pg_controldata "$PGDATA" | grep -Eq '^Database cluster state: +shut down$'
gosu postgres pg_ctl -D "$PGDATA" -o "-c listen_addresses='' -c shared_buffers=32MB" -l /tmp/log -w start >/dev/null
trap 'gosu postgres pg_ctl -D "$PGDATA" -m fast -w stop >/dev/null' EXIT
sql() { psql -XAtq -v ON_ERROR_STOP=1 "$@"; }
sql <<'SQL'
SELECT version(), datcollate, datctype, datcollversion,
       pg_database_collation_actual_version(oid) FROM pg_database WHERE datname=current_database();
SELECT extname, extversion FROM pg_extension ORDER BY 1;
SELECT 'collatable indexes', count(*) FROM pg_index i JOIN pg_class c ON c.oid=i.indexrelid
WHERE c.relnamespace='public'::regnamespace AND EXISTS
(SELECT FROM unnest(i.indcollation) x WHERE x<>0);
DO $$
BEGIN
IF EXISTS (SELECT FROM pg_database WHERE NOT (datname='template0' AND datistemplate AND NOT datallowconn AND datcollversion IS NULL)
           AND datcollversion IS DISTINCT FROM pg_database_collation_actual_version(oid))
OR EXISTS (SELECT FROM pg_collation WHERE collversion IS NOT NULL AND collversion IS DISTINCT FROM pg_collation_actual_version(oid))
THEN RAISE EXCEPTION 'collation mismatch'; END IF;
IF NOT EXISTS (SELECT FROM journals) OR NOT EXISTS (SELECT FROM payout_allocation_releases)
THEN RAISE EXCEPTION 'missing governance fixture'; END IF;
END $$;
SQL
fingerprint() {
    sql -d "$1" <<'SQL'
SELECT format('SELECT %L, count(*), encode(sha256(convert_to(coalesce(string_agg(to_jsonb(t)::text, chr(10) ORDER BY to_jsonb(t)::text COLLATE "C"),''''),''UTF8'')),''hex'') FROM public.%I t',tablename,tablename)
FROM pg_tables WHERE schemaname='public' ORDER BY tablename COLLATE "C"
\gexec
SQL
}
fingerprint verity > /tmp/expected
cat /tmp/expected
pg_dump -Fc -f /tmp/db.dump verity
createdb restored
pg_restore -e -d restored /tmp/db.dump
fingerprint restored > /tmp/actual
cmp /tmp/expected /tmp/actual
cat > /tmp/invariants.sql
for db in verity restored; do
    sql -d "$db" -f /tmp/invariants.sql > /tmp/checks
    cat /tmp/checks
    test "$(grep -c '|0$' /tmp/checks)" = 8
    test "$(wc -l < /tmp/checks)" = 8
    pg_amcheck --install-missing --parent-check --heapallindexed -U "$PGUSER" "$db" >&2
done
"""


def compare(project, candidate):
    info = json.loads(docker("inspect", project + "-db-1"))[0]
    volume = project + "_verity-db"
    if info["State"]["Status"] != "exited" or docker("ps", "-q", "--filter", "volume=" + volume):
        raise RuntimeError("Require stopped fixture")
    if not any(m.get("Name") == volume and m["Destination"] == "/var/lib/postgresql" for m in info["Mounts"]):
        raise RuntimeError("Unexpected fixture volume")
    if candidate == info["Image"]:
        raise RuntimeError("Require distinct images")
    results = []
    for image in (info["Image"], candidate):
        results.append(docker("run", "--rm", "-i", "--pull=never", "--network=none", "--memory=768m",
                              "--mount", f"type=volume,source={volume},target=/snapshot,readonly",
                              "--tmpfs", "/var/lib/postgresql:size=512m", "--entrypoint", "sh", image,
                              "-c", SCRIPT, data=Path("verify/invariants.sql").read_text()))
    if results[0] != results[1]:
        raise RuntimeError("Database comparison failed")
    return dict(project=project, original=info["Image"], candidate=candidate, checks=results[0].splitlines())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("candidate")
    args = parser.parse_args()
    if not re.fullmatch("verity-console-[0-9a-f]{10}", args.project) or not re.fullmatch("sha256:[0-9a-f]{64}", args.candidate):
        parser.error("Expected console project and immutable image ID")
    print(json.dumps(compare(args.project, args.candidate), indent=2))
