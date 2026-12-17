"""Check compiled application boundaries with the same JDK used for the build.

This is a direct-dependency and bytecode check. Transaction isolation, SQL
semantics, reflective calls and frontend behavior need their own tests.
"""
from pathlib import Path
import re
import subprocess
import sys


PURE = ("com.verity.domain.", "com.verity.ledger.PostingPolicy")
FINANCIAL = tuple("com.verity." + name + "." for name in ("domain", "ledger", "ingestion", "matching", "api"))
FLOAT_OP = re.compile(r"^\s*\d+:\s+(?:[fd](?:add|sub|mul|div|rem|neg|cmp[lg]|const|load|store|return|2[ildf])"
                      r"|[il]2[fd]|ldc\S*.*// (?:float|double) )", re.M)
MANUAL_TX = re.compile(r"java/sql/Connection\.(?:commit|setAutoCommit|rollback):")
DIRECT_WRITE = re.compile(r"org/springframework/jdbc/core/(?:JdbcTemplate|JdbcOperations)\.(?:update|batchUpdate|execute):")


def output(*command):
    return subprocess.check_output(command, timeout=60, encoding="utf-8", errors="replace")


def check(classes):
    root = classes / "com/verity"
    names = sorted(".".join(p.relative_to(classes).with_suffix("").parts) for p in root.rglob("*.class"))
    required = {"com.verity.domain.Money", "com.verity.ledger.PostingPolicy", "com.verity.ledger.LedgerWorker",
                "com.verity.ingestion.Receipts", "com.verity.api.EventController"}
    if not required.issubset(names):
        raise ValueError("Build the full application first")
    dependencies = output("jdeps", "-verbose:class", "-filter:none", str(classes))
    edges = re.findall(r"^\s*(com\.verity\.\S+) +-> +(\S+)", dependencies, re.M)
    if not required.issubset({src for src, _ in edges}):
        raise ValueError("Incomplete JDK class dependency output")
    for src, dest in edges:
        if src.startswith(PURE) and not dest.startswith(PURE + ("java.lang.", "java.time.", "java.util.", "java.math.")):
            raise ValueError(f"Domain or posting policy acquired infrastructure dependency: {src} -> {dest}")
        if src.startswith(FINANCIAL) and dest in ("java.lang.Float", "java.lang.Double"):
            raise ValueError(f"Floating-point dependency in {src}")

    financial = [name for name in names if name.startswith(FINANCIAL)]
    controllers = [name for name in names if name.split("$")[0].endswith("Controller")]
    for group, rules in ((financial, ((FLOAT_OP, "floating-point operation"), (MANUAL_TX, "manual JDBC transaction"))),
                         (controllers, ((DIRECT_WRITE, "direct controller JDBC write or execute"),))):
        bytecode = output("javap", "-classpath", str(classes), "-p", "-c", *group)
        for rule, label in rules:
            match = rule.search(bytecode)
            if match:
                declarations = re.findall(r"(?:class|interface) (com\.verity\.[\w.$]+)", bytecode[:match.start()])
                raise ValueError(f"Review {label} in {declarations[-1] if declarations else group[0]}")
    print(f"PASS {len(edges)} direct dependency edges, {len(financial)} financial classes, "
          f"{len(controllers)} controller classes including nested types")


if __name__ == "__main__":
    check(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("target/classes"))
