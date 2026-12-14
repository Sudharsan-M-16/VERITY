"""Cross-reference local Prometheus Go name metadata with downloaded Go advisory records."""
from pathlib import Path
import hashlib
import json
import mmap
import sys


def inventory(binary, directory):
    register = json.loads(Path("docs/evidence/monitoring-advisory-disposition.json").read_bytes())
    observations = {}
    with binary.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        if not data[:4] == b"\x7fELF" or data.find(b"go1.27.4") < 0:
            raise ValueError("Unexpected build")
        digest = hashlib.sha256(data).hexdigest()
        for identifier, row in register["prometheus_go_1_27_4"].items():
            if row["status"] != "AI_EXECUTABLE":
                continue
            raw = (directory / (identifier + ".json")).read_bytes()
            advisory = json.loads(raw)
            if advisory["id"] != identifier or row["cve"] not in advisory["aliases"]:
                raise ValueError("Advisory identity mismatch")
            packages = [v for v in advisory["affected"] if v["package"]["name"] == "stdlib"
                        and any({"fixed": "1.27.5"} in r["events"] for r in v["ranges"])]
            if not packages:
                raise ValueError("Review the pinned 1.27 branch before updating")
            present, absent = [], []
            for entry in (e for p in packages for e in p["ecosystem_specific"]["imports"]):
                prefix = entry["path"] + "."
                for name in entry["symbols"]:
                    receiver, dot, method = name.partition(".")
                    candidates = [prefix + name]
                    if dot:
                        candidates.append(prefix + "(*" + receiver + ")." + method)
                    found = any(data.find(b"\0" + candidate.encode() + b"\0") >= 0 for candidate in candidates)
                    (present if found else absent).append(prefix + name)
            observations[identifier] = dict(source="https://vuln.go.dev/ID/" + identifier + ".json",
                sha256=hashlib.sha256(raw).hexdigest(), ranges=[p["ranges"] for p in packages],
                names_found=sorted(present), names_unconfirmed=sorted(absent))
    return dict(binary_sha256=digest, scope="NUL-delimited Go names in /bin/prometheus. "
                "Names do not establish call paths. Inlining or stripping can hide symbols.",
                observations=observations)


if __name__ == "__main__":
    result = inventory(Path(sys.argv[1]), Path(sys.argv[2]))
    Path(sys.argv[3]).write_bytes((json.dumps(result, indent=2) + "\n").encode())
