"""Compare the real Java query texts on one read-only synthetic site snapshot.

Run from a full Git checkout after product-demo. Uses fixed test parameters and
does not emit rows, raw plans, access details or database identifiers.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys

BASE = "eb001ec7a5958740f5b260e0be0432352d35ad1c"
HERE = Path(__file__).resolve().parents[2]
T, EMPTY, NULL = "'demo-merchant-01'", "''", "NULL"
WARM, N = 2, 12


def java(revision, name, marker):
    path = f"src/main/java/com/verity/{name}.java"
    src = subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=HERE, encoding="utf8")
    query, = [sql.strip() for sql in re.findall('"""(.*?)"""', src, re.S) if marker in sql]
    return query


def bind(query, *values):
    # Constants below stand for the JDBC bind values. No user input in SQL.
    args = iter(values)
    if query.count("?") != len(values):
        raise ValueError("Query shape changed, update benchmark inputs")
    return re.sub(r"\?", lambda _: "(" + str(next(args)) + ")", query)


def queries(rev):
    before = rev == BASE
    console = "api/ConsoleIdentityController"
    collection = (java(rev, console, "SELECT reference,status,currency") if before else
                  java(rev, "api/ConsoleDecisionController", "WITH heads AS"))
    for entity, ref in (("payment", "TXN-80401"), ("payout", "STL-7401")):
        query = collection.replace("%1$s", entity)
        for mode in (["first", "prefix", "cursor"] if before else
                     ["first", "prefix", "cursor", "descending", "recent", "dates", "recent-cursor"]):
            key = entity + "-" + mode
            prefix = "'" + ref[:-1] + "'" if mode == "prefix" else EMPTY
            after = ("'TXN-80425'" if entity == "payment" else "'STL-7425'") if "cursor" in mode else EMPTY
            if before:
                yield key, bind(query, T, after, prefix, EMPTY, EMPTY, 26)
            else:
                recent = mode.startswith("recent")
                order = "decided_at DESC, reference DESC" if recent else (
                    "reference DESC" if mode == "descending" else "reference")
                ordered = query.replace("%2$s", "<" if mode == "descending" else ">").replace("%3$s", order)
                since, until = ("(current_date-30)", "(current_date+1)") if mode=="dates" else (NULL,NULL)
                bound = ("(SELECT decided_at FROM " + entity + "_decisions WHERE tenant_id=" + T +
                         " AND " + entity + "_ref=" + after + " ORDER BY decision_id DESC LIMIT 1)"
                         if mode=="recent-cursor" else NULL)
                yield key, bind(ordered, T, prefix, EMPTY if recent else after, after, EMPTY, EMPTY,
                                since, since, until, until, bound, bound, after, 5 if mode=="recent" else 26,
                                T, "'payment:'" if entity=="payment" else EMPTY)
        life = java(rev, console, "e.%s=?").replace("%s", entity+"_ref")
        yield entity+"-lifecycle", bind(life, T, "'"+ref+"'", 0, 26)
    cases = java(rev, "matching/Decisions", "WITH combined AS")
    if before:
        yield "cases", bind(cases, T, EMPTY, T, EMPTY, EMPTY, EMPTY, EMPTY, EMPTY, 26)
    else:
        for mode in ["", "shortfall"]:
            yield ("attention" if mode else "cases"), bind(cases, T, EMPTY, EMPTY, T, EMPTY, EMPTY, EMPTY,
                EMPTY, EMPTY, EMPTY, EMPTY, "'"+mode+"'", 26)
        activity = java(rev, "api/IntegrityReportController", "WITH totals AS")
        yield "activity", bind(activity, T, "now()", "current_date-13", "now()", "current_date-13", 14)
    ledger = java(rev, "api/LedgerController", "economicEffectKey")
    yield "ledger", bind(ledger, T, *([NULL]*(2 if before else 8)), 26)
    if not before:
        receipt = "(SELECT event_id FROM journals WHERE tenant_id="+T+" AND event_id IS NOT NULL LIMIT 1)"
        yield "linked-journal", bind(ledger, T, NULL, NULL, NULL, NULL, receipt, receipt, NULL, NULL, 26)
    audit = java(rev, console, "correlationId")
    yield "receipts", bind(audit, T, 0, EMPTY, 26)
    operators = java(rev, console, "PAYMENT_PROPOSED")
    yield "operator-history", bind(operators, *([T]*(9 if before else 1)), NULL, NULL, EMPTY, EMPTY, 26)


def summarize(samples):
    def nodes(plan):
        yield plan["Node Type"]
        for child in plan.get("Plans", []):
            yield from nodes(child)
    times = sorted(s["Execution Time"] for s in samples)
    plans = [s["Plan"] for s in samples]
    return dict(rows=plans[0]["Actual Rows"], ms_median=round(median(times), 4),
                ms_p95=times[-1], plan_ms_median=round(median(s["Planning Time"] for s in samples),4),
                shared_hits_max=max(p["Shared Hit Blocks"] for p in plans),
                shared_reads_max=max(p["Shared Read Blocks"] for p in plans),
                temp_written_max=max(p["Temp Written Blocks"] for p in plans),
                operations=Counter(nodes(plans[0])))


def main(site, app, output):
    if not re.fullmatch(r"verity-[a-z][a-z0-9-]{2,28}", site) or site in {"verity-spruce","verity-orchid","verity-cedar"}:
        raise ValueError("Use an isolated qualification site")
    if not re.fullmatch("[0-9a-f]{40}", app) or app == BASE:
        raise ValueError("Supply an exact candidate revision")
    definitions = [(label, name, sql) for label,rev in [("baseline",BASE), ("candidate",app)]
                   for name,sql in queries(rev)]
    docker = (["wsl.exe","-d","FedoraLinux-42","--exec"] if sys.platform=="win32" else []) + ["docker"]
    command = [*docker, "exec","-i",site+"-db-1","psql","-XAtq","-v","ON_ERROR_STOP=1",
               "-U","verity_bootstrap","-d","verity"]
    batch = ["BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;", "SET LOCAL ROLE verity_runtime;",
             "SET LOCAL TIME ZONE 'UTC';", "SET LOCAL statement_timeout='5s';",
             "SELECT current_setting('server_version'), current_date," +
             ",".join(f"(SELECT count(*) FROM {table} WHERE tenant_id={T})" for table in
                      ("source_events","payment_decisions","payout_decisions","journals"))+";"]
    # Alternate order on every round. Force no particular plan or caching setting.
    keys = []
    for i in range(WARM+N):
        for label,name,sql in (definitions if i%2==0 else reversed(definitions)):
            batch.append("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "+sql+";")
            keys.append((i,label,name))
    batch.append("ROLLBACK;")
    raw = subprocess.check_output(command,input="\n".join(batch).encode(),timeout=90).decode()
    header, raw = raw.split("\n",1)
    pg,utc,*counts = header.strip().split("|")
    parsed = defaultdict(list)
    decoder = json.JSONDecoder()
    for i,label,name in keys:
        raw = raw.lstrip()
        (result,),end = decoder.raw_decode(raw)
        if i>=WARM:
            parsed[label,name].append(result)
        raw = raw[end:]
    if raw.strip() or int(counts[0])<186:
        raise ValueError("Unexpected data, run the synthetic walkthrough first")
    report = dict(base=BASE, candidate=app, postgres=pg, utc=utc, warmups=WARM, samples=N,
                  counts=dict(zip(["sources","payment_decisions","payout_decisions","journals"],map(int,counts))),
                  baseline={},candidate_plans={})
    for label,name,sql in definitions:
        stats = summarize(parsed[label,name])
        stats["statement_sha256"] = hashlib.sha256(sql.encode()).hexdigest()
        report["baseline" if label=="baseline" else "candidate_plans"][name] = stats
        print(label,name,stats["rows"],stats["ms_median"],stats["ms_p95"],stats["temp_written_max"])
    with Path(output).open("x",encoding="utf8") as f:
        json.dump(report, f,indent=2,sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("site")
    cli.add_argument("app")
    cli.add_argument("output")
    main(**vars(cli.parse_args()))
