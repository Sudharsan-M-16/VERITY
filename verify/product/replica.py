"""One planned API interruption on the explicitly named synthetic qualification site.

Run as the operator after smoke and audit with serve still running. Do not use
on retained owner installations. Check the same session and historical report
on each instance. No automatic routing, failover or host-loss claim.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
from time import monotonic
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
from scripts.site import validate_material
from site_backup import private_directory
from site_check import login
from site_config import CURRENT, profile
from site_runtime import Runtime, local_engine, require, verify_release


def exercise(runtime, spec):
    root, port = runtime.root, runtime.port
    runtime.ready(spec)
    before = {name: info["Id"] for name, info in runtime.containers().items()}
    require(before == json.loads((root / "running.json").read_bytes()), "Site not armed")
    original = json.loads((root / "cutoff.json").read_bytes())
    require(original["balances"], "Run the smoke and audit commands first")
    auditor, = [actor for actor in json.loads((root / "secrets/people.json").read_bytes())
                if actor["name"] == "operator-auditor"]
    fetch, _, logout = login(root, port, auditor)

    def fixed(api):
        url = f"https://127.0.0.1:{api}/api/v1/reports/integrity"
        query = "?" + urlencode({"asOf": original["asOf"]})
        require(json.loads(fetch(url + query)) == original, "Cutoff report changed")
        digest = hashlib.sha256(fetch(url + ".csv" + query).encode()).hexdigest()
        require(digest == original["csvSha256"], "CSV changed")

    try:
        fixed(port)
        fixed(port + 1)
        # Share the site's maintenance protocol and hold its lock. If recovery
        # fails, keep the site disarmed for manual inspection, like site.py.
        runtime.disarm()
        start = monotonic()
        try:
            runtime.stop("peer")
            require(runtime.containers("peer")["peer"]["State"]["Status"] == "exited",
                    "Peer did not stop")
            fixed(port)
            print("Primary served the same cutoff and CSV during peer maintenance", flush=True)
        finally:
            runtime.compose("start", "peer")
            runtime.ready(spec)
            restored = monotonic()
            require(before == {n: info["Id"] for n, info in runtime.containers().items()},
                    "Unexpected container replacement")
            runtime.arm(spec)
        fixed(port + 1)
        print("Same session on recovered peer", original["csvSha256"])
        print("Seconds from stop request to full readiness including monitoring", round(restored - start, 2))
    finally:
        logout()


def main(site, revision):
    os.umask(0o077)
    os.chdir(ROOT)
    require(site == "verity-larch" and revision == CURRENT, "Needs the isolated Larch site and current SHA")
    local_engine()
    root = Path.home() / ".local/share/verity-sites" / site
    require(root.resolve() == root, "Unexpected site path")
    private_directory(root)
    with (root / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cfg = json.loads((root / "site.json").read_bytes())
        require(cfg == dict(project=site, port=58940, subnet=120, revision=revision)
                and (root / "initialized").exists(), "Unexpected site configuration")
        validate_material(root)
        spec = profile(root, cfg["port"], revision, cfg["subnet"], False)
        verify_release(revision, spec)
        exercise(Runtime(root, cfg), spec)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except (RuntimeError, ValueError, OSError, TypeError, KeyError) as failure:
        sys.exit(f"Peer interruption stopped ({type(failure).__name__}). Check site status and health.")
