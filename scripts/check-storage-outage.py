
"""Verify receipt admission fails with a storage error during a disposable DB outage."""
import argparse
import json
from pathlib import Path
import sys
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.demo import request
from simulator.adapters import events


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("sources", type=Path)
    parser.add_argument("--url", required=True)
    options = parser.parse_args()
    event = next(events(options.sources, "demo-merchant-01"))
    try:
        status, _ = request(options.url, "events", "ingestor", json.dumps(event).encode())
    except HTTPError as error:
        problem = json.load(error)
        if error.code != 503 or problem.get("code") != "STORAGE_UNAVAILABLE":
            raise RuntimeError(f"Unexpected database outage response: {error.code} {problem}") from error
        print("PASS: An ingest retry during the database outage returned 503 STORAGE_UNAVAILABLE.")
    else:
        raise RuntimeError(f"The API acknowledged a receipt without storage: {status}")
