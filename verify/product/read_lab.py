"""Bounded reader comparison on an isolated, running synthetic Fedora site.

Keep one real auditor session. Alternate API replicas and time the complete
local HTTPS calls including connection setup and the transfer of each page.
There is no adaptive fan-out, write throughput claim or synthetic traffic to
an external host.
"""
from concurrent.futures import ThreadPoolExecutor
import json
from math import ceil
from pathlib import Path
import re
from statistics import median
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from site_check import login
from site_config import APPS
from site_runtime import local_engine, require, run

READS = {
    "payments": "console/payments?limit=26",
    "prefix": "console/payments?prefix=TXN-8040&limit=26",
    "payouts": "console/payouts?limit=26",
    "ledger": "ledger/journals?limit=26",
    "operator": "console/operator-audit?limit=26",
    "receipts": "console/audit?limit=26",
    "cases": "cases?status=OPEN&limit=26",
    "report": "reports/integrity",
}
CYCLES = 12


def measure(fetch, port, clients):
    def read(i):
        name = list(READS)[i % len(READS)]
        api = port + (i + i // len(READS)) % 2
        url = f"https://127.0.0.1:{api}/api/v1/{READS[name]}"
        start = perf_counter()
        data = fetch(url)
        elapsed = (perf_counter() - start) * 1000
        rows = json.loads(data)
        if name == "report":
            require(rows["balances"] and rows["payouts"], "Missing synthetic report")
        elif name == "prefix":
            require(len(rows) == 9, "Unexpected search result")
        else:
            require(isinstance(rows, list) and 1 <= len(rows) <= 26, "Expected bounded synthetic page")
        return name, round(elapsed, 3), len(data.encode())

    with ThreadPoolExecutor(max_workers=clients) as pool:
        list(pool.map(read, range(len(READS) * 2)))
        start = perf_counter()
        results = list(pool.map(read, range(len(READS) * CYCLES * clients)))
        seconds = perf_counter() - start

    costs = {}
    for name in READS:
        samples = sorted(ms for key, ms, _ in results if key == name)
        sizes = [size for key, _, size in results if key == name]
        costs[name] = dict(n=len(samples), median_ms=round(median(samples), 3),
                           p95_ms=samples[ceil(len(samples)*.95)-1],
                           max_ms=max(samples), max_bytes=max(sizes))
    return dict(concurrency=clients, seconds=round(seconds, 4), reads=len(results),
                reads_per_second=round(len(results) / seconds, 2), endpoints=costs)


def main(site, revision, output):
    local_engine()
    require(re.fullmatch("verity-[a-z][a-z0-9-]{2,28}", site) and
            site not in ("verity-orchid", "verity-spruce", "verity-cedar"), "Use a test site")
    root = Path.home() / ".local/share/verity-sites" / site
    require(root == root.resolve() and not Path(output).exists(), "Use a direct site and new output")
    config = json.loads((root / "site.json").read_bytes())
    require((config["project"],config["revision"]) == (site,revision), "Site or revision mismatch")
    for service in ("api", "peer"):
        identity = run("docker", "inspect", "--format", "{{.Image}}", f"{site}-{service}-1")
        require(identity == APPS[revision], "Running API image mismatch")
    people = json.loads((root / "secrets" / "people.json").read_bytes())
    actor, = [p for p in people if p["name"] == "operator-auditor"]
    fetch, _, logout = login(root, config["port"], actor)
    results = dict(revision=revision, image=APPS[revision], warmup_reads_per_stage=2*len(READS),
                   cycles_per_client=CYCLES, stages=[])
    try:
        for clients in (1,4):
            data = measure(fetch, config["port"], clients)
            results["stages"].append(data)
            print(clients, data["reads"], "successful reads", data["reads_per_second"], "reads/s")
    finally:
        logout()
    with open(output, "x", encoding="utf8") as stream:
        json.dump(results, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
