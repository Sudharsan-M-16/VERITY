"""Fail closed if the full Maven qualification silently omits a test suite or method."""
import argparse
from collections import Counter
from pathlib import Path
import re
from xml.etree import ElementTree

from verify.compare_lifecycle import read
from verify.lifecycle_grammar import SEEDS

SOURCE = Path("src/test/java")
TARGET = Path("target")


def check_suite(source, report, since_ms=0):
    if not report.is_file() or report.stat().st_mtime_ns // 1_000_000 < since_ms:
        raise ValueError("missing or stale XML")
    suite = ElementTree.parse(report).getroot()
    tests = suite.findall("testcase")
    counts = {name: suite.get(name) for name in ("tests", "skipped", "errors", "failures")}
    if (not tests or counts != dict(tests=str(len(tests)), skipped="0", errors="0", failures="0")
            or suite.get("flakes", "0") != "0"
            or any(child.tag not in {"system-out", "system-err"} for test in tests for child in test)):
        raise ValueError(f"failed, flaky, skipped or empty results {counts}")
    if (report.stem != "TEST-" + suite.get("name", "")
            or any(test.get("classname") != suite.get("name") for test in tests)):
        raise ValueError("unexpected class")
    # Keep discovery checks narrow to the JUnit annotations used by this tree.
    code = source.read_text(encoding="utf-8")
    names = re.findall(r"(?m)^\s*@(Test|ParameterizedTest)\b\s*(?:@[^\n]+\n\s*)*(?:public )?void\s+(\w+)\(", code)
    if not names or len(names) != len(re.findall(r"(?m)^\s*@(Test|ParameterizedTest)\b", code)):
        raise ValueError("unrecognized test declarations")
    found = Counter(re.split(r"[\[(]", test.get("name", ""))[0] for test in tests)
    if (set(found) != {method for _, method in names}
            or any(found[method] != 1 for kind, method in names if kind == "Test")):
        raise ValueError("reported methods differ from declarations")
    return len(tests)


def verify(since_ms):
    errors, totals = [], {}
    for suffix, runner in (("Test", "surefire"), ("IT", "failsafe")):
        totals[runner] = 0
        for source in sorted(SOURCE.rglob(f"*{suffix}.java")):
            name = ".".join(source.relative_to(SOURCE).with_suffix("").parts)
            report = TARGET / f"{runner}-reports/TEST-{name}.xml"
            try:
                totals[runner] += check_suite(source, report, since_ms)
            except (ValueError, ElementTree.ParseError) as error:
                errors.append(f"{name} {error}")
        if not totals[runner]:
            errors.append(f"No successful {runner} cases")
    summaries = sorted(TARGET.glob("grammar-*/summary.json"), key=lambda f: f.stat().st_mtime_ns)
    if not summaries or summaries[-1].stat().st_mtime_ns // 1_000_000 < since_ms:
        errors.append("Missing fresh grammar comparison")
    else:
        result = read(summaries[-1])
        if result["failures"] or [t["seed"] for t in result["per_seed"]] != list(SEEDS):
            errors.append("Failed or partial grammar comparison")
    if errors:
        raise SystemExit("Full PostgreSQL qualification incomplete. Use a fresh disposable fixture.\n" + "\n".join(errors))
    print(f"{totals['surefire']} unit and {totals['failsafe']} PostgreSQL tests, zero failures, errors or skips. "
          "Check the separate Python fixture comparisons before claiming financial qualification.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since-ms", type=int, default=0)
    verify(parser.parse_args().since_ms)
