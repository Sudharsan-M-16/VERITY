"""Read byte-verified NDJSON without retaining a second copy of its raw bytes."""

import hashlib
import json


def verified_rows(path, digest):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for line in stream:
            checksum.update(line)
            yield json.loads(line)
    if checksum.hexdigest() != digest:
        raise RuntimeError(f"Checksum mismatch: {path}")
