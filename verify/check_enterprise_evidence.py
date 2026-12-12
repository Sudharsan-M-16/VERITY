"""Challenge the profile summary gate using copies of a completed synthetic trial."""
import json
from pathlib import Path
import sys
import tempfile

from bench.enterprise_evidence import summarize
from bench.enterprise_evidence import validate_timings


def check(run, source):
    result = summarize(run, source)
    samples = (run / "oracle/receipt-latency-ns.txt").read_text(encoding="ascii").splitlines()
    report = result["oracle"]
    completed = result["durable_completion"]
    timing = result["timing"]
    for candidate, durations, payouts, lines, reason in [
        (dict(report, accepted_events_per_second=1), completed, timing, samples, "admission rate mismatch"),
        (report, dict(completed, events_per_second=0), timing, samples, "durable rate mismatch"),
        (report, dict(completed, completion_span_seconds=-1), timing, samples, "invalid completion interval"),
        (report, completed, dict(timing, last_receipt_to_final_decision_ms=[2, 1, 3]), samples,
         "invalid payout latency"),
        (report, completed, timing, samples[:-1], "incomplete request samples"),
        (dict(report, receipt_latency={"p50_ms": -1}), completed, timing, samples, "receipt percentile mismatch"),
    ]:
        try:
            validate_timings(candidate, durations, payouts, lines)
        except ValueError as exc:
            if str(exc) != reason:
                raise
            print("PASS rejected", reason)
        else:
            raise AssertionError(f"accepted {reason}")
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
