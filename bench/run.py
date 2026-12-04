
"""Verify an HTTP workload against the independent oracle and generator labels."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import batched
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.demo import request
from bench import database_state
from verify.reference import evaluate


def read_verified(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeError(f"Checksum mismatch: {path}")
    return [json.loads(line) for line in data.splitlines()]


def summarize(samples):
    ordered = sorted(samples)
    return {f"p{int(fraction * 100)}_ms": round(ordered[math.ceil(len(ordered) * fraction) - 1] / 1e6, 3)
            for fraction in (0.5, 0.95, 0.99)}


def verify_journals(expected, actual):
    if actual != expected:
        missing = sorted(expected.keys() - actual.keys())
        extra = sorted(actual.keys() - expected.keys())
        changed = sorted(key for key in expected.keys() & actual.keys() if expected[key] != actual[key])
        raise RuntimeError(f"Journal projections differ from the oracle: missing={missing}, extra={extra}, changed={changed}")


def bounded_map(pool, function, values, clients):
    for chunk in batched(values, clients * 16):
        yield from pool.map(function, chunk)


def read_http_state(url, receipts, expected, clients, deadline):
    def status_of(event_id):
        return event_id, request(url, "events/" + event_id, "auditor")[1]

    def read_payout(ref):
        try:
            return ref, request(url, "payouts/" + ref, "auditor")[1]
        except HTTPError as ex:
            if ex.code != 404:
                raise
            return ref, None

    outstanding = set(receipts)
    pending = set(expected["payouts"])
    payouts = {}
    with ThreadPoolExecutor(max_workers=clients) as pool:
        while outstanding and time.perf_counter_ns() < deadline:
            for event_id, state in bounded_map(pool, status_of, sorted(outstanding), clients):
                if state["processingStatus"] == "QUARANTINED":
                    raise RuntimeError(f"Unexpected quarantine: {state}")
                if state["processingStatus"] == "DONE":
                    outstanding.remove(event_id)
            if outstanding:
                time.sleep(0.1)
        if outstanding:
            raise RuntimeError(f"Source processing did not complete for {len(outstanding)} receipts")
        while pending and time.perf_counter_ns() < deadline:
            for ref, payout in bounded_map(pool, read_payout, sorted(pending), clients):
                if payout is not None and payout["status"] != "PENDING":
                    payouts[ref] = payout
                    pending.remove(ref)
            if pending:
                time.sleep(0.1)
    if pending:
        raise RuntimeError(f"Payouts did not reach a terminal state: {sorted(pending)}")

    journals = {}
    after = ""
    while True:
        _, page = request(url, "ledger/journals?limit=200" + after, "auditor")
        for journal in page:
            if journal["eventId"] in receipts:
                key = journal["economicEffectKey"]
                if key in journals:
                    raise RuntimeError(f"Duplicate economic effect {key}")
                journals[key] = {field: journal[field] for field in ("debit", "credit", "amountMinor", "currency")}
        if len(page) < 200:
            break
        after = "&after=" + page[-1]["journalId"]
    return payouts, journals


def run(url, folder, output, clients, http_batch=1, database_container=None, distro="FedoraLinux-42",
        admission_marker=None, completion_timeout=None):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    rows = read_verified(folder / "events.ndjson", manifest["event_sha256"])
    labels = read_verified(folder / "labels.ndjson", manifest["label_sha256"])
    expected = evaluate(rows)
    if len(rows) != sum(manifest["source_counts"].values()):
        raise RuntimeError("Source event count differs from the manifest")
    keys = [label["payoutRef"] for label in labels]
    if len(keys) != manifest["payout_count"] or set(keys) != expected["payouts"].keys():
        raise RuntimeError("Generator labels do not cover the same payouts as the independent oracle")
    for label in labels:
        oracle = expected["payouts"][label["payoutRef"]]
        for key in ("expectedNetMinor", "observedNetMinor", "deltaMinor", "status"):
            if label[key] != oracle[key]:
                raise RuntimeError(f"Independent oracle disagrees with generator label {label}")
    start = time.perf_counter_ns()
    receipts = {}
    latencies = []
    def submit(batch):
        payloads = [json.dumps(row).encode() for row in batch]
        offered = time.perf_counter_ns()
        if http_batch == 1:
            status, receipt = request(url, "events", "ingestor", payloads[0])
            result = [receipt]
            valid = status == 202
        else:
            status, result = request(url, "events/batch", "ingestor", b"\n".join(payloads),
                                     content_type="application/x-ndjson", timeout=60)
            valid = status == 200 and len(result) == len(batch)
        latency = time.perf_counter_ns() - offered
        if not valid or any(item["disposition"] != "ACCEPTED" for item in result):
            raise RuntimeError(f"Expected a fresh workload with every event accepted. HTTP status {status}")
        return [(item["eventId"], row["sourceEventId"]) for row, item in zip(batch, result, strict=True)], latency

    with ThreadPoolExecutor(max_workers=clients) as pool:
        last_progress = 0
        for entries, latency in bounded_map(pool, submit, batched(rows, http_batch), clients):
            receipts.update(entries)
            latencies.append(latency)
            progress = len(receipts) // 5000
            if progress > last_progress:
                print(f"Accepted {len(receipts)} / {len(rows)} source events", file=sys.stderr, flush=True)
                last_progress = progress
        accepted = time.perf_counter_ns()
    if len(receipts) != len(rows):
        raise RuntimeError("Ingestion returned duplicate or missing receipt identities")

    if admission_marker:
        admission_marker.write_text(str(len(receipts)), encoding="utf-8")
    timeout_ns = (completion_timeout * 10**9 if completion_timeout is not None
                  else max((1800 if admission_marker else 180) * 10**9, (accepted - start) * 8))
    deadline = accepted + timeout_ns
    if database_container:
        observed_payouts, actual_journals = database_state.collect(database_container, distro, manifest["seed"], receipts, deadline)
    else:
        observed_payouts, actual_journals = read_http_state(url, receipts, expected, clients, deadline)
    if observed_payouts.keys() != expected["payouts"].keys():
        raise RuntimeError("Payout identities differ from the independent oracle")
    observations = {}
    for ref, payout in observed_payouts.items():
        desired = expected["payouts"][ref]
        observed = {key: payout[key] for key in desired if key != "allocated"}
        observed["allocated"] = sorted(receipts[event_id] for event_id in payout["allocatedEventIds"])
        if observed != desired:
            raise RuntimeError(f"{ref}: expected {desired}, got {observed}")
        observations[ref] = observed
    terminal = time.perf_counter_ns()
    verify_journals(expected["journals"], actual_journals)
    balances = {}
    for journal in actual_journals.values():
        for side, sign in (("debit", 1), ("credit", -1)):
            account = journal[side]
            balances[account] = balances.get(account, 0) + sign * journal["amountMinor"]
    if balances != expected["debit_positive_balances"] or sum(balances.values()) != 0:
        raise RuntimeError("Balances differ or do not sum to zero in debit-positive units")
    canonical = {"payouts": observations, "journals": actual_journals, "debit_positive_balances": balances}
    state = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
    report = {"manifest": manifest, "python": platform.python_version(), "os": platform.platform(),
              "accepted": len(receipts), "verified_payouts": len(observations), "verified_journals": len(actual_journals),
              "canonical_sha256": hashlib.sha256(state).hexdigest(), "receipt_samples": len(latencies),
              "receipt_latency": summarize(latencies), "receipt_latency_ns": latencies,
              "ingest_seconds": round((accepted - start) / 1e9, 3),
              "observed_terminal_seconds": round((terminal - start) / 1e9, 3),
              "completion_timeout_seconds": round(timeout_ns / 1e9, 3),
              "accepted_events_per_second": round(len(receipts) * 1e9 / (accepted - start), 3),
              "total_verified_seconds": round((time.perf_counter_ns() - start) / 1e9, 3),
              "clients": clients, "http_batch_size": http_batch, "verification_transport": "postgres" if database_container else "http",
              "method": "Closed-loop HTTP admission; latency samples are per request; state verified after intake and drain"}
    output.mkdir(parents=True, exist_ok=True)
    (output / "canonical.json").write_bytes(state + b"\n")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "receipt_latency_ns"}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("workload", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--clients", type=int, choices=range(1, 17), default=1)
    parser.add_argument("--http-batch", type=int, choices=range(1, 65), default=1)
    parser.add_argument("--database-container")
    parser.add_argument("--distro", default="FedoraLinux-42")
    parser.add_argument("--admission-marker", type=Path)
    parser.add_argument("--completion-timeout", type=int, help="Seconds to wait for terminal state after intake")
    options = parser.parse_args()
    if options.completion_timeout is not None and options.completion_timeout < 1:
        parser.error("--completion-timeout must be positive")
    run(options.url, options.workload, options.output, options.clients, options.http_batch,
        options.database_container, options.distro, options.admission_marker, options.completion_timeout)
