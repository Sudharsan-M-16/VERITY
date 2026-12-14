"""Read-only audit of the entire outgoing range and tracked Markdown file references."""
from pathlib import Path
import re
import subprocess
import sys

from verify.release_tree import check


def git(*args):
    return subprocess.check_output(["git", *args]).decode("utf-8")


def audit(base):
    if not re.fullmatch("[0-9a-f]{40}", base):
        raise ValueError("supply the full published commit")
    head = git("rev-parse", "HEAD").strip()
    subprocess.run(["git", "merge-base", "--is-ancestor", base, head], check=True)
    if git("status", "--porcelain"):
        raise RuntimeError("audit requires clean tree")
    revisions = git("rev-list", base + ".." + head).splitlines() or [head]
    findings = sum(bool(check(commit)) for commit in revisions)
    if findings:
        raise RuntimeError(f"review findings in {findings} trees")
    files = git("ls-files", "-z", "*.md").strip("\0").split("\0")
    count = 0
    for filename in files:
        doc = Path(filename)
        for uri in re.findall(r"\]\(([^ )\n]+)\)", doc.read_text(encoding="utf-8")):
            target = uri.split("#")[0]
            if not target or ":" in target:
                continue
            count += 1
            if not (doc.parent / target).exists():
                raise RuntimeError(f"missing local target in {doc}")
    if git("status", "--porcelain") or git("rev-parse", "HEAD").strip() != head:
        raise RuntimeError("tree changed during audit")
    print(f"{len(revisions)} trees, {count} inline file targets across {len(files)} Markdown files")


if __name__ == "__main__":
    audit(sys.argv[1])
