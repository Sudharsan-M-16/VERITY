"""Deterministic tests for the optional shared workload rate."""
from concurrent.futures import ThreadPoolExecutor
import time
import unittest
from copy import deepcopy
from pathlib import Path
from bench.compare_replay import compare
from bench.enterprise_evidence import read

from bench.multitenant import TenantPacer, pacing
from bench.run import check_replay, replay_batches
from bench.tenant_evidence import check_transport, validate_outage, validate_pressure


class TenantPacingTest(unittest.TestCase):
    def test_pressure_recovery_and_evidence(self):
        root = Path(__file__).resolve().parents[1] / "docs/evidence"
        trial = read(root / "2026-12-14-pressure-123.json")
        control = read(root / "2026-12-13-replay-89.json")
        config = trial["configuration"]
        self.assertEqual(config["input"], control["configuration"]["input"])
        self.assertEqual(trial["invariant_counts"], control["invariant_counts"])
        self.assertEqual(len(trial["invariant_counts"]), 8)
        expected = {row["tenant"]: row["durable"] for row in control["progress"]}
        self.assertEqual({row["tenant"]: row["durable"] for row in trial["progress"]}, expected)
        tenants = trial["results"]["tenants"]
        pressure = trial["results"]["pool_pressure"]
        validate_pressure(config, pressure, tenants)
        for tenant, record in tenants.items():
            self.assertEqual(record["canonical_sha256"], control["results"]["tenants"][tenant]["canonical_sha256"])
            self.assertEqual(record["accepted"], expected[tenant]["facts"])
            for field, value in (("rejected_request_ms", []), ("verified_retries", 0), ("total_attempts", 1)):
                bad = deepcopy(tenants)
                bad[tenant]["outage"][field] = value
                with self.assertRaises(ValueError):
                    validate_pressure(config, pressure, bad)
        for field, value in (("blocked", 5), ("timeout_ms", 500), ("victim", "another-project")):
            with self.assertRaises(ValueError):
                validate_pressure(config, dict(pressure, **{field: value}), tenants)

    def test_replay_comparison_rejects_altered_evidence(self):
        root = Path(__file__).resolve().parents[1] / "docs/evidence"
        heavy, control = [read(root / f"2026-12-13-replay-{i}.json") for i in (80, 81)]
        self.assertEqual([row["deliveries"] for row in compare([control, heavy])], [3650, 10950])
        for path in (("results", "aggregate_durable_events_per_second"),
                     ("invariant_counts", 2), ("progress", 0, "done"),
                     ("results", "tenants", "demo-merchant-01", "transport", "duplicates"),
                     ("configuration", "workers"), ("progress", 1, "durable", "ownership_sha256"),
                     ("results", "tenants", "demo-merchant-01", "canonical_sha256"),
                     ("results", "tenants", "demo-merchant-02", "transport", "delivery_attempts")):
            altered = deepcopy(heavy)
            value = altered
            for key in path[:-1]:
                value = value[key]
            value[path[-1]] = "altered"
            with self.subTest(path=path), self.assertRaises(ValueError):
                compare([control, altered])
        for trials in ([heavy], [control], [control, heavy, heavy]):
            with self.assertRaises(ValueError):
                compare(trials)

    def test_recovery_preserves_control_financial_and_ownership_results(self):
        root = Path(__file__).resolve().parents[1] / "docs/evidence"
        control, trial = [read(root / f"2026-12-13-replay-{i}.json") for i in (89, 91)]
        self.assertEqual(control["configuration"]["input"], trial["configuration"]["input"])
        self.assertEqual(control["invariant_counts"], trial["invariant_counts"])
        self.assertEqual(len(trial["invariant_counts"]), 8)
        self.assertTrue(all(line.endswith("|0") for line in trial["invariant_counts"]))
        report = trial["results"]
        validate_outage(trial["configuration"], report["database_outage"], report["tenants"])
        for record in (control, trial):
            self.assertEqual(len(record["progress"]), 2)
            self.assertEqual({row["tenant"] for row in record["progress"]},
                             set(control["configuration"]["input"]["tenant_event_counts"]))
        expected = {row["tenant"]: row["durable"] for row in control["progress"]}
        for row in trial["progress"]:
            tenant = row["tenant"]
            self.assertEqual(row["durable"], expected[tenant])
            self.assertEqual(row["done"], expected[tenant]["facts"])
            item = report["tenants"][tenant]
            self.assertEqual(item["size_rejections_413"], 3)
            for field in ("canonical_sha256", "verified_journals", "verified_payouts", "verified_payments"):
                self.assertEqual(item[field], control["results"]["tenants"][tenant][field])

    def test_active_outage_evidence(self):
        config = dict(project="fixture")
        outage = dict(victim="fixture-db-1", state="exited:0", stopped_s=1, ready_s=9, before=dict(DONE=301))
        stats = dict(accepted=360, transport=dict(unique_accepted=360))
        obs = dict(verified_retries=2, storage_503=4, total_attempts=366, first_503_ns=1,
                   last_503_ns=4, first_verified_retry_ns=5, last_verified_retry_ns=6)
        validate_outage(config, outage, {"t": dict(stats, outage=obs)})
        for change in (dict(total_attempts=360), dict(verified_retries=0, total_attempts=364),
                       dict(last_503_ns=7), dict(storage_503=13, total_attempts=375)):
            with self.assertRaises(ValueError):
                validate_outage(config, outage, {"t": dict(stats, outage=obs | change)})
        for change in (dict(victim="other-db-1"), dict(state="running:0"), dict(ready_s=5)):
            with self.assertRaises(ValueError):
                validate_outage(config, outage | change, {"t": dict(stats, outage=obs)})

    def test_replay_bounds_and_partial_batch(self):
        for p in (0, 1, 5, 50, 100, 201, 300):
            jobs = list(replay_batches(range(3290), 8, p))
            self.assertEqual(sum(n for _, n in jobs), 3290 * p // 100)
            self.assertEqual([v for batch, _ in jobs for v in batch], list(range(3290)))
            self.assertTrue(all(0 <= n <= 3 * len(batch) for batch, n in jobs))
        for bad in (-1, True, 1.5, 301):
            with self.assertRaises(ValueError):
                list(replay_batches(range(10), 8, bad))

    def test_replay_requires_exact_identity_and_disposition(self):
        result = [dict(eventId=x, disposition="DUPLICATE") for x in ("a", "b")]
        check_replay([("a",), ("b",)], result)
        for changed in (result[::-1], result[:1], [dict(result[0], disposition="ACCEPTED"), result[1]]):
            with self.assertRaises(RuntimeError):
                check_replay([("a",), ("b",)], changed)

    def test_reject_mutated_delivery_measurements(self):
        stats = dict(events=9, receipt_samples=2,
                     transport=dict(extra_percent=50, unique_accepted=9, duplicates=4, delivery_attempts=13,
                                    replay_requests=1, initial_requests=2, replay_latency_ms=[1, 1, 1]),
                     after_drain=dict(concurrent_duplicates=2, identity_conflict=409,
                                      foreign_tenant=403, unchanged_tables=5))
        check_transport(stats, 50, 8, ["1000000"])
        for sample in ([], ["1000001", "1"], ["2000000"], ["0"]):
            with self.assertRaises(ValueError):
                check_transport(stats, 50, 8, sample)
        for key in ("delivery_attempts", "unique_accepted", "duplicates", "replay_requests"):
            with self.assertRaises(ValueError):
                check_transport(dict(stats, transport={**stats["transport"], key: 99}), 50, 8, ["1000000"])

    manifest = {"logical_payments": 1000, "tenant_event_counts": {"a": 3300, "b": 350}}

    def test_rate_tracks_count_not_client_split(self):
        pacers = pacing(self.manifest, 365)
        # Windows Python 3.12 monotonic() only ticks every 15.625 ms.
        # Each target interval needs at least one distinct clock tick.
        for pacer in pacers.values():
            clock = time.get_clock_info(pacer.clock.__name__)
            self.assertTrue(clock.monotonic)
            self.assertLessEqual(clock.resolution, 1 / pacer.share)
        self.assertEqual([p.share for p in pacers.values()], [330, 35])
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda p: p.ready(), pacers.values()))
        self.assertEqual(pacing(self.manifest, None), {})
        for invalid in (0, 24, 2001, True, 35.5):
            with self.assertRaises(ValueError):
                pacing(self.manifest, invalid)
        with self.assertRaises(ValueError):
            pacing(dict(self.manifest, logical_payments=10000), 100)

    def test_sustained_comparison_rejects_mutations(self):
        from bench.compare_sustained import compare as compare_controls
        root = Path(__file__).resolve().parents[1] / "docs/evidence"
        high, low = [read(root / ("2026-12-13-dominant-10k" + suffix + ".json")) for suffix in ("", "-100eps")]
        left, right = compare_controls(high, low)
        self.assertEqual((left["peak_pending"], right["peak_pending"]), (12127, 22))
        self.assertEqual(right["overlap_intervals"], right["both_progressed"])
        for path in [
            ("configuration", "project"), ("configuration", "workers"),
            ("results", "aggregate_receipt_to_done_seconds"),
            ("progress", 0, "receipt_to_done_ms", 1),
            ("progress", 1, "progress_5s", 3, "pending"),
            ("progress", 1, "durable", "ownership_sha256"),
            ("results", "tenants", "demo-merchant-01", "canonical_sha256"),
        ]:
            altered = deepcopy(low)
            target = altered
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = high["configuration"]["project"] if path[-1] == "project" else -1
            with self.subTest(path=path), self.assertRaises(ValueError):
                compare_controls(high, altered)

    def test_sustained_profile_rejects_changed_populations_and_excess_rate(self):
        manifest = dict(logical_payments=10000, generator_version=2, batch_size=5, payout_count=2000,
                        tenant_topology="dominant", tenant_event_counts={"demo-merchant-01": 32900, "demo-merchant-02": 3600},
                        source_counts={"BANK": 2000, "MERCHANT": 10000, "PROCESSOR": 24500})
        self.assertAlmostEqual(sum(p.share for p in pacing(manifest, 250).values()), 250)
        for key in ("generator_version", "batch_size", "payout_count", "tenant_topology", "tenant_event_counts", "source_counts"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                pacing({**manifest, key: 0}, 250)
        with self.assertRaises(ValueError):
            pacing(manifest, 301)

    def test_batch_size_no_catchup_and_concurrent_reservations(self):
        class Clock:
            now = 0

            def advance(self, duration):
                self.now += duration

        clock = Clock()
        pacer = TenantPacer(None, 8, lambda: clock.now, clock.advance)
        pacer.offer(8)
        self.assertEqual(clock.now, 0)
        pacer.offer(4)
        self.assertEqual(clock.now, 1)
        pacer.offer(2)
        self.assertEqual(clock.now, 1.5)
        clock.advance(10)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(pacer.offer, [2] * 8))
        self.assertEqual(clock.now, 11.5 + 7 * .25)
