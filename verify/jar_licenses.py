"""Emit a license review inventory from SHA-256-matched nested JARs and cached Maven POMs.

Run python verify/jar_licenses.py > report.json with UTF-8 shell redirection.
Windows users can use --output report.json. No registry or network lookups.
"""
import argparse
import hashlib
import io
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pom_chain(repo, path):
    seen = set()
    chain = []
    while path.is_file():
        name = path.relative_to(repo).as_posix()
        if name in seen or len(seen) >= 20:
            raise ValueError("invalid Maven parent chain")
        seen.add(name)
        raw = path.read_bytes()
        chain.append({"path": name, "sha256": sha(raw)})
        pom = ET.fromstring(raw)
        licenses = [{"name": lic.findtext("{*}name"), "url": lic.findtext("{*}url")}
                    for lic in pom.findall("{*}licenses/{*}license")]
        if licenses:
            return chain, licenses
        parent = pom.find("{*}parent")
        if parent is None:
            break
        group, artifact, version = [parent.findtext("{*}" + field, "")
                                    for field in ("groupId", "artifactId", "version")]
        if not all(re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9._-]*", part)
                   for part in (group, artifact, version)):
            break
        path = repo / group.replace(".", "/") / artifact / version / f"{artifact}-{version}.pom"
    return chain, []


def review(name, raw, cache):
    entry = {"name": name, "sha256": sha(raw)}
    with ZipFile(io.BytesIO(raw)) as jar:
        files = {f.filename: jar.read(f) for f in jar.infolist()
                 if not f.is_dir() and re.search(r"(?i)(^|/)(license|notice|copying|copyright)([._-]|$)", f.filename)}
    entry["embedded"] = {n: sha(data) for n, data in sorted(files.items())}
    if name in cache:
        repo, pom = cache[name]
        entry["pom_chain"], declarations = pom_chain(repo, pom)
        entry["source"] = "cached Maven declaration" if declarations else "unresolved"
    else:
        declarations = []
        entry["source"] = "unresolved"
    if not declarations and b"under the Apache License, Version 2.0" in files.get("META-INF/NOTICE.txt", b""):
        entry["source"] = "META-INF/NOTICE.txt"
        declarations = [{"name": "Apache License, Version 2.0"}]
    entry["licenses"] = declarations
    return entry


def build(bom, application, repo):
    raw = bom.read_bytes()
    inventory = json.loads(raw)
    expected = {}
    for item in inventory["components"]:
        if item["name"].endswith(".jar"):
            name = item["name"]
            if name in expected:
                raise ValueError("duplicate component")
            digest, = [h["content"] for h in item["hashes"] if h["alg"] == "SHA-256"]
            expected[name] = digest
    if not expected:
        raise ValueError("no nested JARs")
    cache = {}
    for jar in repo.rglob("*.jar"):
        if jar.name in expected and sha(jar.read_bytes()) == expected[jar.name]:
            if jar.name in cache:
                raise ValueError("ambiguous Maven cache mapping")
            cache[jar.name] = (repo, jar.with_suffix(".pom"))
    rows = []
    with ZipFile(application) as archive:
        for item in archive.infolist():
            if item.filename.startswith("BOOT-INF/lib/") and item.filename.endswith(".jar"):
                name = item.filename.split("/")[-1]
                content = archive.read(item)
                if expected.pop(name, None) != sha(content):
                    raise ValueError("extra, duplicate or altered JAR: " + name)
                rows.append(review(name, content, cache))
    if expected:
        raise ValueError("missing nested JARs")
    return {
        "revision": inventory["metadata"]["component"]["version"],
        "bom_sha256": sha(raw),
        "scope": "Nested library bytes only. POMs are local metadata, not signed attestations. "
                 "First nonempty declaration up the parent chain. Preserve embedded license and notice "
                 "files and review shaded dependencies, alternatives and distribution terms separately.",
        "libraries": sorted(rows, key=lambda row: row["name"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bom", type=Path, default=Path("docs/evidence/5debe80-bom.json"))
    parser.add_argument("--application", type=Path, default=Path("target/verity-0.1.0-SNAPSHOT.jar"))
    parser.add_argument("--repo", type=Path, default=Path.home() / ".m2/repository")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    data = json.dumps(build(args.bom, args.application, args.repo), indent=2) + "\n"
    if args.output:
        args.output.write_bytes(data.encode())
    else:
        print(data, end="")
