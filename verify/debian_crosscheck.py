"""Secondary Debian-source exact-version triage. OSV shares Debian data upstream."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys

from verify.component_review import query

ROOT = Path("docs/evidence")


def crosscheck():
    previous = json.loads((ROOT / "distribution-review.json").read_bytes())
    packages = (ROOT / "2026-12-14-service-pair/postgres.tsv").read_bytes()
    inputs = sorted({(source, revision) for line in packages.decode().splitlines()
                     for name, version, source, revision in [line.split("\t")] if "pgdg" not in revision})
    if {name for name, version in inputs} != set(previous["binary_map"]):
        raise ValueError("distribution scope drift")
    report = dict(checked=datetime.now(timezone.utc).isoformat(), inventory_sha256=sha256(packages).hexdigest(),
                  source="https://api.osv.dev/v1/querybatch", ecosystem="Debian:13", batches=[])
    for i in range(0, len(inputs), 80):
        batch = inputs[i:i+80]
        digest, results = query([("Debian:13", name, version) for name, version in batch])
        rows = []
        for (name, version), hits in zip(batch, results, strict=True):
            known = {entry["id"] for entry in previous["findings"] if entry["source"] == name}
            rows.append(dict(name=name, version=version, tracker_absent=name in previous["missing_tracker_sources"],
                             matches=hits, additional=[k for k in hits if k.removeprefix("DEBIAN-") not in known]))
        report["batches"].append(dict(response_sha256=digest, rows=rows))
    return report


if __name__ == "__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(crosscheck(), indent=2) + "\n").encode())
