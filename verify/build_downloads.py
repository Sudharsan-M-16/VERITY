"""Resolve successful Maven Central download records against a local repository."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from verify.jar_licenses import pom_chain
from verify.component_review import query


def downloads(raw):
    text = raw.decode("utf-16" if raw.startswith(b"\xff\xfe") else "utf-8", errors="replace")
    # PowerShell can wrap Docker output in the middle of a Maven URL.
    text = "".join(line.strip() for line in text.splitlines())
    return sorted(set(re.findall(r'Downloaded from central:\s*https://repo.maven.apache.org/maven2/([\w./+-]+\.jar)\s*\(', text)))


def review(repo, name):
    path = (repo / name).resolve()
    if not path.is_relative_to(repo.resolve()) or not path.is_file():
        raise ValueError("missing or untrusted cache path")
    *group, artifact, version, filename = name.split("/")
    if not group or not filename.startswith(artifact + "-" + version):
        raise ValueError(name)
    chain, licenses = pom_chain(repo, path.with_name(artifact + "-" + version + ".pom"))
    with ZipFile(path) as jar:
        notices = {n: sha256(jar.read(n)).hexdigest() for n in jar.namelist()
                   if re.fullmatch(r"(?i)(META-INF/)?(LICENSE|NOTICE|COPYING)([._-].*)?", n)}
    return dict(path=name, name=".".join(group) + ":" + artifact, version=version,
                cache_sha256=sha256(path.read_bytes()).hexdigest(), licenses=licenses, notices=notices,
                license_pom=chain[-1] if licenses else None)


def main(log, destination):
    raw = log.read_bytes()
    text = raw.decode("utf-16" if raw.startswith(b"\xff\xfe") else "utf-8", errors="replace")
    revision, = re.findall(r"(?m)^revision=([0-9a-f]{40})\s*$", text)
    image, = re.findall(r"(?m)^image=(sha256:[0-9a-f]{64})\s*$", text)
    rows = [review(Path.home() / ".m2/repository", p) for p in downloads(raw)]
    if not rows:
        raise ValueError("no Maven downloads found")
    digests = []
    for start in range(0, len(rows), 100):
        batch = rows[start:start + 100]
        digest, hits = query([("Maven", row["name"], row["version"]) for row in batch])
        digests.append(digest)
        for row, ids in zip(batch, hits, strict=True):
            row["advisories"] = ids
    report = dict(revision=revision, image=image, checked=datetime.now(timezone.utc).isoformat(),
                  log_sha256=sha256(raw).hexdigest(), osv_sha256=digests, rows=rows)
    destination.write_bytes((json.dumps(report, indent=2) + "\n").encode())


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
