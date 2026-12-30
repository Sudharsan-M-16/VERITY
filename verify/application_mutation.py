"""Run one isolated, intentionally incorrect application build against real PostgreSQL.

Accounting faults must build and fail the source-only comparison. Guard faults
must fail one named assertion after a passing control. A compilation error,
skipped test or unrelated failure never counts. Original builds stay untouched.
"""
import argparse
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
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


@dataclass(frozen=True)
class Guard:
    source: str
    original: str
    changed: str
    suite: str
    method: str
    signature: tuple[str, ...]


# The owner supplied these four categories from Claude's review. Substitutions
# and detector assertions were selected here, on isolated synthetic databases.
RECEIPTS = "src/main/java/com/verity/ingestion/Receipts.java"
INGEST_TEST = "ingestionReplaysConflictAndTenantIsolation"
WORKER = "src/main/java/com/verity/ledger/LedgerWorker.java"
EFFECT_TEST = "EconomicIdentityPostgresIT"
# M1–M5 were specified by an external AI reviewer via the owner. The code
# substitutions and executable evidence were developed here, not by a human auditor.
REVIEWER_FAULTS = {
    "M1": Guard(
        WORKER, "&& Objects.equals(payout, other.payout) &&", "&&",
        EFFECT_TEST, "payoutReassignmentConflictsWithoutReplacingCapture",
        ("payout reassignment", "ECONOMIC_CONFLICT", "DUPLICATE_ECONOMIC_EFFECT")),
    "M2": Guard(
        "src/main/resources/db/migration/V24__payment_receipt_fence_and_overlap_review.sql",
        "SELECT pg_advisory_xact_lock(hashtextextended(tenant || ':' || payment, 108732));",
        "SELECT pg_advisory_xact_lock(hashtextextended(tenant || ':' || payment, 108732)) WHERE false;",
        "ReceiptFencePostgresIT", "paymentFenceOrdersReceiptAndReview",
        ("receipt behind review", "BLOCKED", "FINISHED")),
    "M3": Guard(
        WORKER, "!Objects.equals(parent.payment(), e.payment()) || !parent.currency()", "!parent.currency()",
        EFFECT_TEST, "refundCannotSpendAnotherPaymentsCapture",
        ("foreign payment parent", "QUARANTINED/0", "DONE/1")),
    "M4": Guard(
        WORKER,
        'WHERE f.tenant_id=? AND f.source=? AND f.event_type=? AND e.related_record_ref=?\n'
        '                """, BigDecimal.class, e.tenant(), e.source(), e.type().name(), e.related());',
        'WHERE f.source=? AND f.event_type=? AND e.related_record_ref=?\n'
        '                """, BigDecimal.class, e.source(), e.type().name(), e.related());',
        EFFECT_TEST, "tenantLocalCapsOnSharedReferences",
        ("local cap demo-merchant-02 refund", "DONE", "QUARANTINED")),
    "M5": Guard(
        "src/main/java/com/verity/api/IntegrityReportController.java",
        'WHERE j.tenant_id=? AND j.posted_at<=? AND j.effective_at<=?\n'
        '                GROUP BY l.currency,l.account_code ORDER BY l.currency,l.account_code\n'
        '                """, tenant, cutoff, cutoff);',
        'WHERE j.tenant_id=? AND j.posted_at<=?\n'
        '                GROUP BY l.currency,l.account_code ORDER BY l.currency,l.account_code\n'
        '                """, tenant, cutoff);',
        "EffectiveCutoffPostgresIT", "reportSeparatesPostingFromEffectiveTimeAndApproval",
        ("future capture excluded", "expected: 100", "but was: 137")),
}
GUARDS = {
    **REVIEWER_FAULTS,
    "idempotency": Guard(
        RECEIPTS, "Arrays.equals(previous.canonical(), decoded.canonical())", "previous != null",
        "VerityPostgresIT", INGEST_TEST, ("DUPLICATE", "expected: 409", "but was: 200")),
    "tenant-predicate": Guard(
        RECEIPTS,
        'WHERE e.tenant_id=? AND e.event_id=?\n                """, Receipts::stored, tenant, id)',
        'WHERE e.event_id=?\n                """, Receipts::stored, id)',
        "VerityPostgresIT", INGEST_TEST, ("expected: 404", "but was: 200")),
    "maker-review": Guard(
        "src/main/java/com/verity/matching/PayoutRecommendations.java",
        "if (reviewer.equals(original.createdBy()))", "if (false)",
        "PayoutTenantPostgresIT", "reviewerCannotApproveTheirOwnAllocationAfterChangingRoles",
        ("maker must be refused before the database constraint", "DataIntegrityViolationException",
         "violates check constraint", "payout_recommendation_approvals")),
    "admission": Guard(
        "src/main/resources/db/migration/V25__queue_admission_limits.sql",
        "WHERE stop_at>0 AND (tenant_id IS NULL OR tenant_id=NEW.tenant_id)", "WHERE false",
        "AdmissionPostgresIT", "globalGateSurvivesPeerStartupAndPreservesReplaysAndConflicts",
        ("ACCEPTED", "expected: 429", "but was: 202")),
}
BUILD_INPUTS = ("pom.xml", ".mvn", "mvnw.cmd", "mvnw", "src", "scripts/verify-local.ps1", "scripts/wsl-lifetime.ps1",
                "compose.yml", "infra/init-db.sh", "infra/managed-tenant-admission.sql")


def guard_report(target, guard, mutated):
    """Require the named control to pass, or exactly the intended assertion to fail."""
    report = target / "failsafe-reports" / f"TEST-com.verity.{guard.suite}.xml"
    suite = ET.parse(report).getroot()
    cases = suite.findall("testcase")
    named = [case for case in cases if case.get("name") == guard.method
             and case.get("classname") == "com.verity." + guard.suite]
    if (len(named) != 1 or suite.get("tests") != str(len(cases)) or
            any(suite.get(field) != "0" for field in ("errors", "skipped", "flakes")) or
            suite.get("failures") != str(int(mutated)) or
            any(child.tag not in {"system-out", "system-err", "failure"} for case in cases for child in case)):
        raise ValueError("Missing, skipped or unexpected Failsafe result")
    failures = suite.findall("testcase/failure")
    if len(failures) != int(mutated):
        raise ValueError("Unexpected failure count")
    if mutated:
        failure = failures[0]
        message = " ".join(failure.get("message", "").split())
        if (len(cases) != 1 or failure.get("type") not in
                {"org.opentest4j.AssertionFailedError", "java.lang.AssertionError"} or
                not all(part in message for part in guard.signature)):
            raise ValueError("Failure is not the intended assertion")
    return hashlib.sha256(report.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def run(args):
    if git("status", "--porcelain", "--", "verify", "scripts", *BUILD_INPUTS):
        raise ValueError("Commit the source, verifier and harness before running the experiment")
    if args.ci_fixture:
        if (args.fault not in REVIEWER_FAULTS or os.getenv("GITHUB_ACTIONS") != "true"
                or os.getenv("VERITY_IT_ADMIN_JDBC_URL") != "jdbc:postgresql://127.0.0.1:55432/postgres"):
            raise ValueError("CI mode requires the disposable workflow fixture and a reviewer fault")
    elif not args.port or not args.subnet:
        raise ValueError("Local experiments require both port and subnet")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", args.image):
        raise ValueError("Specify a verified local PostgreSQL image by SHA-256")
    revision = git("rev-parse", "HEAD")
    # A known-good, unmodified run is mandatory. Never claim discrimination
    # if the same comparator already rejects the original implementation.
    stages = read(SCENARIO)
    compare(stages, read(args.control))
    guard = GUARDS.get(args.fault)
    if guard:
        target = args.control.resolve().parent
        checkout = target.parent
        if (target.name != "target" or git("-C", str(checkout), "status", "--porcelain") or
                git("-C", str(checkout), "rev-parse", "--show-toplevel") != checkout.as_posix()):
            raise ValueError("Use the lifecycle export and Failsafe reports of a clean checkout")
        control_revision = git("-C", str(checkout), "rev-parse", "HEAD")
        git("diff", "--quiet", control_revision, revision, "--", *BUILD_INPUTS)
        control_hash = guard_report(target, guard, False)
    base = ROOT / ".local"
    base.mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(dir=base, prefix="mutant-"))
    print(f"Testing {args.fault} in {dest.name} from {revision}", flush=True)
    archive = dest / "source.zip"
    git("archive", "--format=zip", f"--output={archive}", revision, "--", *BUILD_INPUTS)
    with ZipFile(archive) as z:
        z.extractall(dest)
    if guard:
        path = dest / guard.source
        original, changed = guard.original, guard.changed
        selector = f"{guard.suite}#{guard.method}"
    else:
        relative, original, changed, rejection = FAULTS[args.fault]
        path = dest / "src/main/java/com/verity" / relative
        selector = "LifecyclePostgresIT"
    data = path.read_bytes()
    if data.count(original.encode()) != 1:
        raise ValueError("Mutation no longer applies exactly once")
    modified = data.replace(original.encode(), changed.encode())
    env = dict(os.environ, MAVEN_ARGS=f"-o -Dtest=EventCodecTest -Dit.test={selector}")
    log = dest / "verification.log"
    try:
        path.write_bytes(modified)
        with log.open("xb") as stream:
            command = (["sh", "mvnw", "-B", "-ntp", "verify"] if args.ci_fixture else
                       ["pwsh", "-NoProfile", "-File", "scripts/verify-local.ps1",
                        "-DbPort", str(args.port), "-NetworkSubnet", args.subnet,
                        "-DatabaseImage", args.image])
            result = subprocess.run(command, cwd=dest, env=env, stdout=stream,
                                    stderr=subprocess.STDOUT, check=not guard)
    finally:
        path.write_bytes(data)
        if path.read_bytes() != data:
            raise RuntimeError("Could not restore archived source")
    if guard:
        output = log.read_bytes()
        if (result.returncode != 1 or b"BUILD FAILURE" not in output
                or (not args.ci_fixture and b"Maven verification failed" not in output)
                or b"Also failed to stop" in output):
            raise ValueError("Expected a targeted verification failure and clean stop")
        observed = guard_report(dest / "target", guard, True)
        finding = (f"{selector} rejected the fault ({', '.join(guard.signature)})\n"
                   f"control {control_revision} report sha256 {control_hash}\n"
                   f"rejected report sha256 {observed}")
    else:
        export = dest / "target/lifecycle-observed.json"
        try:
            compare(stages, read(export))
        except ValueError as exc:
            if str(exc) != rejection + " differs from the source-only reconstruction":
                raise
            finding = f"{exc}\nexport sha256 {hashlib.sha256(export.read_bytes()).hexdigest()}"
        else:
            raise AssertionError("Incorrect application survived the independent checker")
    summary = (f"{revision} {args.fault}: {finding}\n"
               f"modified source sha256 {hashlib.sha256(modified).hexdigest()}\n"
               f"restored source sha256 {hashlib.sha256(data).hexdigest()}\n")
    (dest / "result.txt").write_text(summary, encoding="utf-8")
    print(summary, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fault", choices=sorted(FAULTS.keys() | GUARDS.keys()))
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--port", type=int)
    parser.add_argument("--subnet")
    parser.add_argument("--ci-fixture", action="store_true")
    run(parser.parse_args())
