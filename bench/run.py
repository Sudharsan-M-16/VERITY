
"""Verify an HTTP workload against the independent oracle and generator labels."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from itertools import batched
import json
from pathlib import Path
import platform
import shutil
import sys
import time
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.demo import request
from bench import database_state
from bench.observation_spool import open_spool
from verify.disk_workload_oracle import digest_workload
from verify.workload_input import verified_rows


def read_verified(path, digest):
    return list(verified_rows(path, digest))


def bounded_map(pool, function, values, clients):
    for chunk in batched(values, clients * 16):
        yield from pool.map(function, chunk)


def replay_batches(rows, size, percent):
    """Extra deliveries per 100 unique rows, evenly apportioned across batches."""
    if type(percent) is not int or not 0 <= percent <= 300:
        raise ValueError("Replay percentage must be an integer from 0 to 300")
    offset = 0
    for batch in batched(rows, size):
        extra = (offset + len(batch)) * percent // 100 - offset * percent // 100
        yield batch, extra
        offset += len(batch)


def check_replay(entries, result):
    if len(result) != len(entries) or any(
            item["disposition"] != "DUPLICATE" or item["eventId"] != expected[0]
            for item, expected in zip(result, entries, strict=True)):
        raise RuntimeError("Replay changed receipt identity or disposition")


def read_http_state(url, folder, manifest, spool, clients, deadline):
    def status_of(event_id):
        return event_id, request(url, "events/" + event_id, "auditor")[1]

    def read_payout(ref):
        try:
            return ref, request(url, "payouts/" + ref, "auditor")[1]
        except HTTPError as ex:
            if ex.code != 404:
                raise
            return ref, None

    with ThreadPoolExecutor(max_workers=clients) as pool:
        while time.perf_counter_ns() < deadline:
            remaining = spool.db.execute("SELECT count(*) FROM receipts WHERE seen=0").fetchone()[0]
            if not remaining:
                break
            ids = (row[0] for row in spool.db.execute("SELECT id FROM receipts WHERE seen=0 ORDER BY id"))
            for event_id, state in bounded_map(pool, status_of, ids, clients):
                if state["processingStatus"] == "QUARANTINED":
                    raise RuntimeError(f"Unexpected quarantine: {state}")
                if state["processingStatus"] == "DONE":
                    if state["eventId"] != event_id:
                        raise RuntimeError("HTTP status returned a different event identity")
                    spool.db.execute("UPDATE receipts SET seen=1 WHERE id=?", (event_id,))
            time.sleep(0.1)
        else:
            raise RuntimeError("Source processing did not complete before the deadline")
        refs = (row["payoutRef"] for row in verified_rows(folder / "labels.ndjson", manifest["label_sha256"]))
        for ref, payout in bounded_map(pool, read_payout, refs, clients):
            while (payout is None or payout["status"] == "PENDING") and time.perf_counter_ns() < deadline:
                time.sleep(0.1)
                _, payout = read_payout(ref)
            if payout is None or payout["status"] == "PENDING":
                raise RuntimeError(f"Payout did not reach a terminal state: {ref}")
            spool.observe(dict(kind="payout", ref=ref, details=payout))

    after = ""
    while True:
        _, page = request(url, "ledger/journals?limit=200" + after, "auditor")
        for journal in page:
            if spool.db.execute("SELECT 1 FROM receipts WHERE id=?", (journal["eventId"],)).fetchone():
                spool.observe(dict(kind="journal", **journal))
        if len(page) < 200:
            break
        after = "&after=" + page[-1]["journalId"]


def queue_retry_after(error):
    """Only a declared queue refusal is known not to have admitted this event."""
    if error.code != 429:
        return None
    problem = json.load(error)
    if problem.get("code") != "QUEUE_PRESSURE" or error.headers.get("Retry-After") != "2":
        raise RuntimeError("Unrecognized pressure response")
    return 2


def run(url, folder, output, clients, http_batch=1, database_container=None, distro="FedoraLinux-42",
        admission_marker=None, completion_timeout=None, resume=False, tenant="demo-merchant-01", probe=False,
        pacer=None, replay_percent=0, database_outage=False, queue_pressure=False):
    if probe and not database_container:
        raise ValueError("The progress probe requires database verification")
    with open_spool(output) as spool:
        run_workload(url, folder, output, clients, http_batch, database_container, distro,
                     admission_marker, completion_timeout, resume, tenant, spool, probe, pacer, replay_percent, database_outage, queue_pressure)


def run_workload(url, folder, output, clients, http_batch, database_container, distro,
                 admission_marker, completion_timeout, resume, tenant, spool, probe=False, pacer=None, replay_percent=0, database_outage=False, queue_pressure=False):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if tenant not in {"demo-merchant-01", "demo-merchant-02"}:
        raise ValueError("Input tenant must agree with the selected ingestion principal")
    if tenant == "demo-merchant-02" and not database_container:
        raise ValueError("Second-tenant verification requires the disposable PostgreSQL snapshot")
    ingestor = "ingestor-two" if tenant == "demo-merchant-02" else "ingestor"
    staged = spool.path.parent / "input"
    staged.mkdir()
    for name in ("manifest.json", "events.ndjson", "labels.ndjson"):
        shutil.copyfile(folder / name, staged / name)
    folder = staged
    expected = digest_workload(folder, spool.path.parent, tenant)
    event_count = sum(manifest["source_counts"].values())
    if database_outage and (not pacer or not database_container or resume or replay_percent or http_batch != 1):
        raise ValueError("Outage requires fresh single-event paced admission")
    if replay_percent and (not pacer or not database_container or resume or event_count > 10000):
        raise ValueError("Replay requires a bounded paced PostgreSQL workload")
    rows = verified_rows(folder / "events.ndjson", manifest["event_sha256"])
    if pacer:
        pacer.ready()
    start = time.perf_counter_ns()
    new_receipts = 0
    replayed_receipts = 0

    if queue_pressure and (http_batch != 1 or resume or replay_percent or database_outage):
        raise ValueError("Queue comparison requires fresh single-event requests without other faults")
    pressure_samples = []
    # Trace the actual client window and attempts separately from the configured
    # budget. Only the bounded, single-event comparison records this trace.
    attempts = []
    failure_ms = []
    failures = []
    recovered = []

    def submit(job):
        batch, extra = job
        if any(row["tenantId"] != tenant for row in batch):
            raise ValueError("Input tenant must agree with the selected ingestion principal")
        payloads = [json.dumps(row).encode() for row in batch]
        if pacer:
            pacer.offer(len(batch))
        offered = time.perf_counter_ns()
        retries = 0
        while True:
            started = time.perf_counter_ns()
            try:
                if http_batch == 1:
                    if queue_pressure:
                        from bench.signed_request import submit as signed
                        status, receipt = signed(url,batch[0],payloads[0],timeout=15)
                        attempts.append((offered, started, time.perf_counter_ns(), status))
                    else:
                        status, receipt = request(url, "events", ingestor, payloads[0], timeout=12 if database_outage else 5)
                    result = [receipt]
                    valid = (status == 202 and receipt["disposition"] == "ACCEPTED"
                             or resume and status == 200 and receipt["disposition"] == "DUPLICATE")
                else:
                    status, result = request(url, "events/batch", ingestor, b"\n".join(payloads),
                                             content_type="application/x-ndjson", timeout=60)
                    valid = status == 200 and len(result) == len(batch)
                break
            except HTTPError as error:
                with error:
                    retry = resume and error.code == 503 and retries < 4
                    pressure = queue_pressure and error.code == 429
                    if pressure:
                        queue_retry_after(error)
                        returned = time.perf_counter_ns()
                        attempts.append((offered, started, returned, 429))
                        pressure_samples.append((time.time_ns(), returned - started))
                        retry = retries < 30
                    if database_outage and error.code == 503 and retries < 6:
                        retry = json.load(error).get("code") == "STORAGE_UNAVAILABLE"
                        if retry:
                            failure_ms.append((time.perf_counter_ns() - started) / 1e6)
                            failures.append(time.time_ns())
                if not retry:
                    raise
                retries += 1
                time.sleep(2 if pressure else retries)
        latency = time.perf_counter_ns() - offered
        allowed = {"ACCEPTED", "DUPLICATE"} if resume else {"ACCEPTED"}
        if not valid or any(item["disposition"] not in allowed for item in result):
            raise RuntimeError(f"Unexpected workload disposition. HTTP status {status}")
        entries = [(item["eventId"], row["source"], row["sourceEventId"])
                   for row, item in zip(batch, result, strict=True)]
        if any(not isinstance(entry[0], str) or not entry[0] for entry in entries):
            raise RuntimeError("Ingestion returned a missing or invalid event ID")
        if database_outage and retries:
            # Discard the successful response for client purposes, retaining it as witness only.
            code, duplicate = request(url, "events", ingestor, payloads[0])
            if code != 200:
                raise RuntimeError("Lost response replay was not a duplicate")
            check_replay(entries, [duplicate])
            recovered.append(time.time_ns())
        durations = []
        while extra:
            count = min(len(batch), extra)
            then = time.perf_counter_ns()
            code, duplicate = request(url, "events/batch", ingestor, b"\n".join(payloads[:count]),
                                      content_type="application/x-ndjson", timeout=60)
            durations.append(time.perf_counter_ns() - then)
            if code != 200:
                raise RuntimeError("Unexpected replay status")
            check_replay(entries[:count], duplicate)
            extra -= count
        return entries, latency, sum(item["disposition"] == "ACCEPTED" for item in result), retries, durations, job[1]

    retries_total = 0
    recorder_ns = 0
    replay_ns = []
    extra_count = 0
    with closing(rows), ThreadPoolExecutor(max_workers=clients) as pool:
        last_progress = 0
        jobs = replay_batches(rows, http_batch, replay_percent)
        for entries, latency, accepted_rows, retries, durations, extra in bounded_map(pool, submit, jobs, clients):
            replay_ns.extend(durations)
            extra_count += extra
            recording_started = time.perf_counter_ns()
            spool.acknowledge(entries, latency)
            recorder_ns += time.perf_counter_ns() - recording_started
            new_receipts += accepted_rows
            replayed_receipts += len(entries) - accepted_rows
            retries_total += retries
            progress = spool.receipts // 5000
            if progress > last_progress:
                print(f"Accepted {spool.receipts} / {event_count} source events", file=sys.stderr, flush=True)
                last_progress = progress
        accepted = time.perf_counter_ns()
    if spool.receipts != event_count:
        raise RuntimeError("Ingestion returned duplicate or missing receipt identities")

    if admission_marker:
        admission_marker.write_text(str(spool.receipts), encoding="utf-8")
    timeout_ns = (completion_timeout * 10**9 if completion_timeout is not None
                  else max((1800 if admission_marker else 180) * 10**9, (accepted - start) * 8))
    deadline = accepted + timeout_ns
    if database_container:
        database_state.collect(database_container, distro, manifest["seed"], spool, deadline, tenant, probe)
    else:
        read_http_state(url, folder, manifest, spool, clients, deadline)
    terminal = time.perf_counter_ns()
    pending = spool.path.parent / "canonical.json"
    with pending.open("wb") as stream:
        actual = spool.export(stream)
    if any(expected[key] != value for key, value in actual.items()):
        raise RuntimeError(f"Observed state differs from independent oracle: {actual}, expected {expected}")
    spool.write_latencies(output / "receipt-latency-ns.txt")
    report = {"manifest": manifest, "python": platform.python_version(), "os": platform.platform(),
              "accepted": spool.receipts, **actual, "receipt_samples": spool.samples,
              "progress_probe": probe, "observer_receipt_recording_seconds": round(recorder_ns / 1e9, 6),
              "receipt_latency": spool.latency_percentiles(), "receipt_latency_file": "receipt-latency-ns.txt",
              "observed_spool_bytes": spool.path.stat().st_size, "expected_spool_bytes": expected["spool_bytes"],
              "expected_oracle_seconds": expected["seconds"],
              "ingest_seconds": round((accepted - start) / 1e9, 3),
              "observed_terminal_seconds": round((terminal - start) / 1e9, 3),
              "completion_timeout_seconds": round(timeout_ns / 1e9, 3),
              "accepted_events_per_second": round(spool.receipts * 1e9 / (accepted - start), 3),
              "total_verified_seconds": round((time.perf_counter_ns() - start) / 1e9, 3),
              "clients": clients, "http_batch_size": http_batch, "verification_transport": "postgres" if database_container else "http",
              "method": "Closed-loop HTTP admission; latency samples are per request; state verified after intake and drain"}
    if pacer:
        report.update(method="Rate-limited closed-loop HTTP admission; request latency excludes pacing waits",
                      target_events_per_second=pacer.share,
                      pacing_clock=pacer.clock.__name__,
                      pacing_resolution_s=time.get_clock_info(pacer.clock.__name__).resolution)
        if extra_count != event_count * replay_percent // 100:
            raise RuntimeError("Replay count mismatch")
        replay_ns.sort()
        (output / "replay-latency-ns.txt").write_text(
            "".join(f"{ns}\n" for ns in replay_ns), encoding="ascii")
        report["transport"] = dict(extra_percent=replay_percent, unique_accepted=new_receipts,
                                   duplicates=extra_count, delivery_attempts=new_receipts + extra_count,
                                   replay_requests=len(replay_ns), initial_requests=spool.samples,
                                   replay_latency_ms=[round(replay_ns[(len(replay_ns)*p-1)//100]/1e6, 3)
                                                      for p in (50, 95, 99)] if replay_ns else [])
    if queue_pressure:
        report["admission_authentication"] = "HMAC-SHA256"
        if len(pressure_samples) != retries_total or len(attempts) != event_count+retries_total:
            raise RuntimeError("Unaccounted admission attempt")
        with (output/"admission-attempts.json").open("x",encoding="ascii") as trace:
            json.dump(sorted(attempts),trace)
        report["pressure"] = dict(start_ns=start, end_ns=accepted,
                                  rejections=len(pressure_samples), minimum_retry_after_seconds=2,
                                  response_ns=[latency for _,latency in pressure_samples],
                                  rejected_at_ns=[stamp for stamp,_ in pressure_samples],
                                  offered_requests=len(attempts))
    if database_outage:
        if not failures or not recovered or retries_total != len(failures):
            raise RuntimeError("Outage did not exercise storage rejection and recovery")
        report["outage"] = dict(storage_503=len(failures), rejected_request_ms=sorted(failure_ms), verified_retries=len(recovered),
                                total_attempts=new_receipts + len(failures) + len(recovered),
                                first_503_ns=min(failures), last_503_ns=max(failures),
                                first_verified_retry_ns=min(recovered), last_verified_retry_ns=max(recovered))
    if resume:
        report.update(method="Recovery replay of the same checksummed input; sampled HTTP requests can include replays",
                      new_receipts=new_receipts, replayed_receipts=replayed_receipts, http_503_retries=retries_total)
        report["recovery_receipts_per_second"] = report.pop("accepted_events_per_second")
    pending.replace(output / "canonical.json")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("workload", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--clients", type=int, choices=range(1, 17), default=1)
    parser.add_argument("--http-batch", type=int, choices=range(1, 65), default=1)
    parser.add_argument("--database-container")
    parser.add_argument("--progress-probe", action="store_true")
    parser.add_argument("--distro", default="FedoraLinux-42")
    parser.add_argument("--admission-marker", type=Path)
    parser.add_argument("--completion-timeout", type=int, help="Seconds to wait for terminal state after intake")
    parser.add_argument("--resume", action="store_true", help="Accept exact durable replays from a retained, interrupted run")
    options = parser.parse_args()
    if options.completion_timeout is not None and options.completion_timeout < 1:
        parser.error("--completion-timeout must be positive")
    run(options.url, options.workload, options.output, options.clients, options.http_batch,
        options.database_container, options.distro, options.admission_marker, options.completion_timeout, options.resume,
        probe=options.progress_probe)
