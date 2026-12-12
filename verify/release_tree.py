"""Offline release-tree tripwires. Never echo matched content or credentials."""
import re
import subprocess
import sys

PATTERNS = {
    "private key": rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
    "github token": rb"(?:gh[pousr]_|github_pat_)[a-zA-Z0-9_]{32,}",
    "access key": rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "connection credential": rb"(?i)(?:postgres(?:ql)?|https?)://[^\s/:@]+:[^\s/@$]{6,}@",
    "bearer": rb"(?i)bearer [a-z0-9_.-]{32,}",
}
ARTIFACT = re.compile(rb"(?i)(?:^|/)(?:\.env|\.local|pgdata|pg_wal)(?:$|/)|\.(?:p12|pfx|key|jks|dump|sqlite3?|db|tar|zip|jar)$")


def check(revision):
    sha = subprocess.check_output(["git", "rev-parse", "--verify", "--end-of-options",
                                   revision + "^{commit}"]).strip().decode("ascii")
    listing = subprocess.check_output(["git", "ls-tree", "-rzl", sha])
    count = 0
    findings = []
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as git:
        try:
            for row in listing.rstrip(b"\0").split(b"\0"):
                meta, path = row.split(b"\t", 1)
                mode, kind, oid, size = meta.split()
                count += 1
                if kind != b"blob" or mode == b"120000" or int(size) > 2 * 1024 * 1024:
                    findings.append((count, "unexpected object or size"))
                    continue
                if ARTIFACT.search(path):
                    findings.append((count, "restricted artifact path"))
                git.stdin.write(oid + b"\n")
                git.stdin.flush()
                if git.stdout.readline().split() != [oid, kind, size]:
                    raise RuntimeError("unexpected Git object")
                data = git.stdout.read(int(size))
                if len(data) != int(size) or git.stdout.read(1) != b"\n":
                    raise RuntimeError("truncated Git object")
                for category, pattern in PATTERNS.items():
                    if re.search(pattern, data):
                        findings.append((count, category))
        finally:
            git.stdin.close()
    if git.returncode:
        raise RuntimeError("Git read failed")
    print(sha, count, "entries,", len(findings), "findings by 1-based ls-tree position", findings)
    return bool(findings)


if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
