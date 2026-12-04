
"""Generate seeded independent synthetic payout histories as NDJSON."""
import argparse
import hashlib
import json
from pathlib import Path
import random


def event(name, kind, source, batch, amount, **extra):
    return {"schemaVersion": 1, "tenantId": "demo-merchant-01", "sourceEventId": name, "sourceRecordId": name,
            "eventType": kind, "source": source, "payoutRef": batch, "amountMinor": amount, "currency": "INR",
            "occurredAt": "2026-12-03T09:00:00Z", **extra}


def generate(path, count, seed, batch_size):
    path.mkdir(parents=True, exist_ok=True)
    data = path / "events.ndjson"
    labels = path / "labels.ndjson"
    randomizer = random.Random(seed)
    source_counts = {}
    digest = hashlib.sha256()
    label_digest = hashlib.sha256()
    with data.open("wb") as stream, labels.open("wb") as truth:
        for start in range(0, count, batch_size):
            batch_number = start // batch_size
            batch = f"bench-{seed}-{batch_number}"
            rows = []
            net = 0
            for offset in range(start, min(start + batch_size, count)):
                payment = f"{batch}-p{offset}"
                capture = payment + "-cap"
                gross = randomizer.randrange(5000, 500000)
                fee = gross // 50
                refund = gross // 9 if offset % 4 == 0 else 0
                net += gross - fee - refund
                rows.extend([
                    event(payment + "-order", "ORDER_CREATED", "MERCHANT", None, gross,
                          paymentRef=payment, orderRef=payment + "-order"),
                    event(capture, "CAPTURE", "PROCESSOR", batch, gross,
                          paymentRef=payment, orderRef=payment + "-order"),
                    event(payment + "-fee", "PROCESSING_FEE", "PROCESSOR", batch, fee,
                          paymentRef=payment, relatedRecordRef=capture),
                ])
                if refund:
                    rows.append(event(payment + "-refund", "REFUND", "PROCESSOR", batch, refund,
                                      paymentRef=payment, relatedRecordRef=capture))
            shortfall = 150 if batch_number % 3 == 1 else 0
            rows.extend([event(batch + "-decl", "PAYOUT_DECLARED", "PROCESSOR", batch, net),
                         event(batch + "-bank", "BANK_SETTLEMENT", "BANK", batch, net - shortfall)])
            randomizer.shuffle(rows)
            for row in rows:
                raw = (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
                digest.update(raw)
                stream.write(raw)
                source_counts[row["source"]] = source_counts.get(row["source"], 0) + 1
            label = (json.dumps({"payoutRef": batch, "expectedNetMinor": net, "observedNetMinor": net - shortfall,
                                 "deltaMinor": -shortfall, "status": "AMOUNT_MISMATCH" if shortfall else "MATCHED"},
                                sort_keys=True, separators=(",", ":")) + "\n").encode()
            truth.write(label)
            label_digest.update(label)
    manifest = {"seed": seed, "generator_version": 1, "rule_version": 1, "logical_payments": count,
                "batch_size": batch_size, "payout_count": (count + batch_size - 1) // batch_size,
                "source_counts": source_counts, "event_sha256": digest.hexdigest(),
                "label_sha256": label_digest.hexdigest()}
    (path / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--payments", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--batch-size", type=int, default=5)
    options = parser.parse_args()
    if options.payments < 1 or not 1 <= options.batch_size <= 500 or options.seed < 0:
        parser.error("Pass a positive payment count, batch size 1–500, and a nonnegative seed")
    generate(options.output, options.payments, options.seed, options.batch_size)
