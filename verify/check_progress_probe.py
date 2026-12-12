"""Run the exact collector SQL on a disposable PostgreSQL fixture with competing scopes."""
from pathlib import Path
import secrets
import subprocess
from bench.database_state import progress_query


def main():
    image = next(line.split("image: ")[1] for line in Path("compose.yml").read_text().splitlines()
                 if "image: postgres:" in line)
    setup = """
    export PGDATA=/var/lib/postgresql/probe
    initdb -A peer --auth-host=reject -D "$PGDATA" >/dev/null
    pg_ctl -s -w -l /tmp/postgres.log -o "-c listen_addresses=''" start
    trap 'pg_ctl -s -w -m fast stop' EXIT
    psql -XAtq -F , -v ON_ERROR_STOP=1 -v tenant=a -v prefix=bench-52- -d postgres
    """
    sql = """
    CREATE TEMP TABLE source_events(tenant_id text,event_id int,source_event_id text);
    CREATE TEMP TABLE work_items(tenant_id text,event_id int,status text);
    INSERT INTO source_events VALUES ('b',1,'bench-52-other'),('a',3,'bench-520-unrelated');
    INSERT INTO work_items VALUES ('b',1,'QUARANTINED'),('a',3,'READY');
    """
    cases = [
        ("", ""),
        ("INSERT INTO source_events VALUES ('a',1,'bench-52-1'),('a',2,'bench-52-2');"
         "INSERT INTO work_items VALUES ('a',1,'DONE');", "DONE,1"),
        ("INSERT INTO work_items VALUES ('a',2,'READY');", "PENDING,1"),
        ("UPDATE work_items SET status='WAITING' WHERE event_id=2;", "PENDING,1"),
        ("UPDATE work_items SET status='RETRY' WHERE event_id=2;", "PENDING,1"),
        ("UPDATE work_items SET status='QUARANTINED' WHERE tenant_id='a' AND event_id=1;", "QUARANTINED,1"),
        ("UPDATE work_items SET status='DONE' WHERE tenant_id='a' AND event_id IN (1,2);", "DONE,2"),
        ("", "DONE,2"),
    ]
    expected = []
    for i, (change, answer) in enumerate(cases):
        sql += f"{change}\n\\echo case-{i}\n" + progress_query(i != len(cases)-1) + "\n"
        expected.append(f"case-{i}")
        if answer:
            expected.append(answer)
    rows = subprocess.check_output(["docker", "run", "--rm", "--name", "verity-probe-" + secrets.token_hex(6),
        "--pull=never", "--network=none", "--tmpfs", "/var/lib/postgresql:size=256m",
        "-i", "--user=postgres", "--entrypoint=sh", image, "-ec", setup],
        text=True, input=sql, timeout=90).splitlines()
    if rows != expected:
        raise ValueError(rows)
    print("PASS eight checks including quarantine priority, scope, incomplete counts and full drain")


if __name__ == "__main__":
    main()
