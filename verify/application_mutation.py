"""Run one isolated, intentionally incorrect application build against real PostgreSQL.

The unchanged source-only checker must reject the observed accounting outcome.
A failed compilation, failing IT, skipped export or unrelated mismatch is a failure
of this experiment. The working tree and every original build are left untouched.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import ZipFile

from verify.compare_lifecycle import SCENARIO, compare, read

ROOT = Path(__file__).resolve().parents[1]
FAULTS = {
    "fee-direction": (
        "ledger/PostingPolicy.java",
        'new Posting("PROCESSING_FEE_EXPENSE", "PROCESSOR_RECEIVABLE", amount)',
        'new Posting("PROCESSOR_RECEIVABLE", "PROCESSING_FEE_EXPENSE", amount)',
        "journal PROCESSOR:PROCESSING_FEE:fee-101",
    ),
    "refund-direction": (
        "ledger/PostingPolicy.java",
        'new Posting("SALES_RETURNS", "PROCESSOR_RECEIVABLE", amount)',
        'new Posting("PROCESSOR_RECEIVABLE", "SALES_RETURNS", amount)',
        "journal PROCESSOR:REFUND:ref-105-a",
    ),
    "return-direction": (
        "ledger/PostingPolicy.java",
        'new Posting("PROCESSOR_RECEIVABLE", "CHARGEBACK_EXPENSE", amount)',
        'new Posting("CHARGEBACK_EXPENSE", "PROCESSOR_RECEIVABLE", amount)',
        "journal PROCESSOR:CHARGEBACK_REVERSAL:debit-return-105-a",
    ),
    "parent-limit": (
        "ledger/LedgerWorker.java",
        'e.type() != Type.PROCESSING_FEE && exceedsParent(e, parent)',
        'false && exceedsParent(e, parent)',
        "worker disposition",
    ),
    "missed-overlap": (
        "matching/Reconciliation.java", "excess.signum() > 0", "excess.signum() < 0", "PAY-105 status",
    ),
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def run(args):
    if git("status", "--porcelain", "--", "src", "verify", "pom.xml", ".mvn", "mvnw.cmd", "scripts",
           "compose.yml", "infra/init-db.sh"):
        raise ValueError("Commit the source, verifier and harness before running the experiment")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", args.image):
        raise ValueError("Specify a verified local PostgreSQL image by SHA-256")
    revision = git("rev-parse", "HEAD")
    # A known-good, unmodified run is mandatory. Never claim discrimination
    # if the same comparator already rejects the original implementation.
    stages = read(SCENARIO)
    compare(stages, read(args.control))
    base = ROOT / ".local"
    base.mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(dir=base, prefix="mutant-"))
    print(f"Testing {args.fault} in {dest.name} from {revision}", flush=True)
    archive = dest / "source.zip"
    git("archive", "--format=zip", f"--output={archive}", revision, "--", "pom.xml", ".mvn", "mvnw.cmd",
        "src", "scripts/verify-local.ps1", "scripts/wsl-lifetime.ps1", "compose.yml", "infra/init-db.sh")
    with ZipFile(archive) as z:
        z.extractall(dest)
    relative, original, changed, rejection = FAULTS[args.fault]
    path = dest / "src/main/java/com/verity" / relative
    data = path.read_bytes()
    if data.count(original.encode()) != 1:
        raise ValueError("Mutation no longer applies exactly once")
    path.write_bytes(data.replace(original.encode(), changed.encode()))
    env = dict(os.environ, MAVEN_ARGS="-o -Dtest=EventCodecTest -Dit.test=LifecyclePostgresIT")
    log = dest / "verification.log"
    with log.open("xb") as stream:
        subprocess.run(["pwsh", "-NoProfile", "-File", "scripts/verify-local.ps1", "-DbPort", str(args.port),
                        "-NetworkSubnet", args.subnet, "-DatabaseImage", args.image],
                       cwd=dest, env=env, stdout=stream, stderr=subprocess.STDOUT, check=True)
    export = dest / "target/lifecycle-observed.json"
    try:
        compare(stages, read(export))
    except ValueError as exc:
        if str(exc) != rejection + " differs from the source-only reconstruction":
            raise
        result = (f"{revision} {args.fault}: {exc}\n"
                  f"modified source sha256 {hashlib.sha256(path.read_bytes()).hexdigest()}\n"
                  f"export sha256 {hashlib.sha256(export.read_bytes()).hexdigest()}\n")
        (dest / "result.txt").write_text(result, encoding="utf-8")
        print(result, end="")
        return
    raise AssertionError("Incorrect application survived the independent checker")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fault", choices=FAULTS)
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--subnet", required=True)
    run(parser.parse_args())
