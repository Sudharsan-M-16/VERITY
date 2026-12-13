"""Read-only review of complete, operator-attested recovery inventories."""
import json
import re
import sys
import time


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate field")
    return result


def lsn(value):
    require(re.fullmatch(r"[0-9A-F]{1,8}/[0-9A-F]{1,8}", value), "LSN")
    high, low = value.split("/")
    return int(high, 16) << 32 | int(low, 16)


def plan(report, now):
    require(report["schema"] == "verity-retention-1" and report["complete"] is True,
            "incomplete inventory")
    require(report["replication_healthy"] is True and report["archive_healthy"] is True,
            "degraded redundancy")
    system = report["system"]
    require(re.fullmatch(r"[1-9][0-9]{0,19}", system), "cluster")
    archive = report["archive"]
    require(isinstance(archive, dict) and archive, "archive inventory")
    for name, digest in archive.items():
        require(re.fullmatch(r"[0-9A-F]{8}([0-9A-F]{16}|\.history)", name)
                and re.fullmatch("[0-9a-f]{64}", digest), "archive entry")

    chains = report["chains"]
    require(isinstance(chains, list) and len(chains) >= 2, "insufficient backups")
    ids, manifests, dates = set(), set(), set()
    for chain in chains:
        require(chain["system"] == system and chain["restore_verified"] is True
                and chain["receipts_verified"] is True and chain["wal_verified"] is True,
                "unverified recovery")
        require(chain["hold"] is False, "hold")
        stamp = chain["epoch"]
        require(type(stamp) is int and 0 < stamp <= now and stamp not in dates, "backup time")
        dates.add(stamp)
        key = chain["id"]
        require(re.fullmatch("[A-Za-z0-9_-]{1,100}", key) and key not in ids, "backup identity")
        ids.add(key)
        digest = chain["manifest"]
        require(re.fullmatch("[0-9a-f]{64}", digest) and digest not in manifests, "manifest")
        manifests.add(digest)
        require(re.fullmatch("[0-9a-f]{64}", chain["receipt_checkpoint"]), "receipts")
        require(lsn(chain["start"]) < lsn(chain["end"]), "backup range")
        timeline = chain["timeline"]
        require(type(timeline) is int and 1 <= timeline <= 0xffffffff, "timeline")
        required = chain["required"]
        require(isinstance(required, dict) and required and all(
            name in archive and archive[name] == checksum for name, checksum in required.items()
        ), "missing or changed archive")
        prefix = f"{timeline:08X}"
        require(any(len(name) == 24 and name.startswith(prefix) for name in required), "WAL")
        require(timeline == 1 or prefix + ".history" in required, "history")

    require(now - max(dates) <= 86400, "stale backup")
    ordered = sorted(chains, key=lambda c: c["epoch"], reverse=True)
    return {"retain": [c["id"] for c in ordered[:2]],
            "review_only": [c["id"] for c in ordered[2:]], "retain_all_wal": True}


if __name__ == "__main__":
    try:
        print(json.dumps(plan(json.load(sys.stdin, object_pairs_hook=unique), int(time.time()))))
    except (KeyError, ValueError, TypeError) as exc:
        sys.exit(f"Retention blocked ({type(exc).__name__})")
