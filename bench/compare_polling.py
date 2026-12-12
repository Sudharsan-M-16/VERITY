"""Compare two clean single-tenant profiles, allowing only the collector switch to vary."""
import argparse
import csv
import json
from pathlib import Path

from bench.enterprise_evidence import require, summarize


def collect(run, source):
    result = summarize(run, source)
    config = result["config"]
    require(config["worktree_dirty"] is False and config["profile_concurrent"] is True,
            "expected a clean concurrent profile")
    polling = []
    with (run / "drain-statements.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            statement = row["statement"]
            if statement.startswith("SELECT status,count(*) FROM source_events"):
                kind = "full"
            elif "AS quarantined" in statement and "AS unfinished" in statement:
                kind = "hint"
            else:
                continue
            require(int(row["calls"]) > 0, "missing calls")
            polling.append({**{k: row[k] for k in ("calls", "total_ms", "mean_ms",
                                                  "temp_blks_read", "temp_blks_written")}, "type": kind})
    expected = {"full", "hint"} if config["progress_probe"] else {"full"}
    require({row["type"] for row in polling} == expected, "polling evidence mismatch")
    return dict(result, polling=polling)


def compare(first, second):
    a, b = first["config"], second["config"]
    require(a["project"] != b["project"], "same project")
    require({a["progress_probe"], b["progress_probe"]} == {False, True}, "missing control")
    allowed = {"project", "progress_probe", "subnet", "api_port"}
    require(a.keys() == b.keys() and all(a[k] == b[k] for k in a.keys() - allowed), "unmatched configuration")
    require(first["oracle"]["canonical_sha256"] == second["oracle"]["canonical_sha256"],
            "financial digest mismatch")
    return [first, second]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("runs", nargs=2, type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(*(collect(run, args.source) for run in args.runs)), indent=2))
