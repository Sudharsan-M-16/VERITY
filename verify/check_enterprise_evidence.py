"""Challenge the profile summary gate using copies of a completed synthetic trial."""
import json
from pathlib import Path
import sys
import tempfile

from bench.enterprise_evidence import summarize


def check(run, source):
    result = summarize(run, source)
    mutations = [
        ("configuration.json", "worktree_dirty", True, "need clean concurrent profile"),
        ("drain-completions.json", "completed_events", result["oracle"]["accepted"] - 1,
         "admitted and completed populations differ"),
        ("oracle/durable-timings.json", "fsync", "off", "unexpected durability"),
        ("oracle/payment-verification.json", "verified_payment_projections", result["verified_payments"] - 1,
         "incomplete payment comparison"),
        ("oracle/sql-invariants.txt", None, None, "SQL gate incomplete"),
    ]
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder)
        (copy / "oracle").mkdir()
        for name in ["oracle/report.json"] + [row[0] for row in mutations]:
            (copy / name).write_bytes((run / name).read_bytes())
        for name, key, value, reason in mutations:
            file = copy / name
            original = file.read_bytes()
            altered = (json.dumps({**json.loads(original), key: value}) if key else
                       original.decode("utf-8-sig").replace("|0", "|1", 1))
            file.write_text(altered)
            try:
                summarize(copy, source)
            except ValueError as exc:
                if str(exc) != reason:
                    raise
                print("PASS rejected", reason)
            else:
                raise AssertionError(f"accepted invalid {name}")
            file.write_bytes(original)


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:]))
