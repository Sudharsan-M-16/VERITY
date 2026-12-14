"""Resolve unlabelled Keycloak JARs only after a Maven Central byte match."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.error import URLError
from urllib.request import urlopen
from xml.etree import ElementTree

from verify.component_review import BASE, query


def candidate(filename):
    # Quarkus uses group.artifact-version.jar, including dotted artifact IDs.
    stem = Path(filename).name.removesuffix(".jar")
    match = re.fullmatch(r"([\w.-]+)-(\d+\.[\w.]+(?:-[a-zA-Z][\w.-]*)?)", stem)
    if not match or "." not in match[1]:
        return None
    name, version = match.groups()
    if name.startswith("org.osgi.org.osgi."):
        return "org.osgi", name[9:], version
    if name.startswith("io.opentelemetry.instrumentation."):
        return "io.opentelemetry.instrumentation", name.removeprefix("io.opentelemetry.instrumentation."), version
    group, artifact = name.rsplit(".", 1)
    return group, artifact, version


def fetch(url, limit):
    with urlopen(url, timeout=15) as response:
        if response.geturl() != url:
            raise ValueError("unexpected redirect")
        body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError("artifact exceeds bound")
    return body


def resolve(item):
    path, entry = item
    row = dict(path=path, sha256=entry["sha256"])
    coords = candidate(path)
    if coords is None:
        return dict(row, status="NO_COORDINATE")
    group, artifact, version = coords
    url = f"https://repo.maven.apache.org/maven2/{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}"
    row["url"] = url + ".jar"
    try:
        jar = fetch(row["url"], 48 << 20)
        if sha256(jar).hexdigest() != entry["sha256"]:
            return dict(row, status="HASH_MISMATCH", central_sha256=sha256(jar).hexdigest())
        row.update(status="MATCH", name=group + ":" + artifact, version=version)
        pom = fetch(url + ".pom", 2 << 20)
        root = ElementTree.fromstring(pom)
        row["pom_sha256"] = sha256(pom).hexdigest()
        row["direct_licenses"] = [lic.findtext("{*}name") for lic in root.findall("{*}licenses/{*}license")]
    except (URLError, OSError, ValueError, ElementTree.ParseError) as err:
        row.setdefault("status", "UNVERIFIED")
        row["error"] = type(err).__name__ + " " + str(getattr(err, "code", ""))
    return row


def compare_h2(report, installed):
    from io import BytesIO
    from zipfile import ZipFile

    def entries(raw, expected):
        if sha256(raw).hexdigest() != expected:
            raise ValueError("wrong comparison artifact")
        with ZipFile(BytesIO(raw)) as archive:
            paths = archive.namelist()
            if len(paths) != len(set(paths)):
                raise ValueError("duplicate entry")
            return {p: sha256(archive.read(p)).hexdigest() for p in paths if not p.endswith("/")}

    row, = (r for r in report["rows"] if r["path"].endswith("/com.h2database.h2-2.4.240.jar"))
    local = entries(installed.read_bytes(), row["sha256"])
    public = entries(fetch(row["url"], 48 << 20), row["central_sha256"])
    diff = sorted(p for p in local.keys() | public.keys() if local.get(p) != public.get(p))
    if not diff or any(p.endswith(".class") for p in diff):
        raise ValueError("unexpected H2 class comparison")
    digest, hits = query([("Maven", "com.h2database:h2", "2.4.240")])
    row["comparison"] = dict(matching_classes=sum(p.endswith(".class") for p in local),
                             differences=diff, central_osv_sha256=digest, central_hits=hits[0])


def main(output, installed_h2=None):
    inventory = json.loads((BASE / "identity-libraries.json").read_bytes())
    missing = [(k, v) for k, v in inventory["libraries"].items() if not v["maven"]]
    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(resolve, missing))
    report = dict(image=inventory["image"], checked=datetime.now(timezone.utc).isoformat(), rows=rows)
    output.write_bytes((json.dumps(report, indent=2) + "\n").encode())
    verified = [r for r in rows if r["status"] == "MATCH"]
    if not verified:
        raise ValueError("no confirmed artifacts")
    report["osv_sha256"], results = query([("Maven", r["name"], r["version"]) for r in verified])
    if installed_h2:
        compare_h2(report, installed_h2)
    for row, hits in zip(verified, results, strict=True):
        row["advisories"] = hits
    output.write_bytes((json.dumps(report, indent=2) + "\n").encode())


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
