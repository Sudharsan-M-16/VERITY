"""Reconcile the persistent Keycloak image with the publisher's ZIP, notice and Maven coordinates.

Run after verify.identity_inventory --v21. The supplier endpoints receive only
public artifact names and versions. A changed result requires a new review.
"""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from scripts.site_config import KC21
from verify import test_identity_review as vendor

VERSION = "26.8.3"
ARCHIVE = "288125e5bcb833cd4fee47deeee4a01ede0d5100d2a024cd50f0955df077b726"
NOTICE = "0ecf1fc284c80c067ee9f4a6a821f90cc09231022b8ec409c69e74f7d5281c31"


def require(value, message):
    if not value:
        raise ValueError(message)


def coordinates(libraries):
    keys = {f"{m['groupId']}:{m['artifactId']}:{m['version']}"
            for lib in libraries.values() for m in lib["maven"]}
    # Reuse only byte-identical coordinate assignments. For changed JARs
    # without pom.properties match the exact prior group/artifact plus version.
    prior = {r["path"]: r for r in vendor.record("identity-coordinates")["rows"]}
    known = {r["name"] for r in prior.values() if r["status"] == "MATCH"} | {"com.h2database:h2"}
    changes = {}
    for path, lib in sorted(libraries.items()):
        if lib["maven"]:
            continue
        row = prior.get(path)
        if row and row["status"] == "NO_COORDINATE" and path.startswith("lib/quarkus"):
            continue
        if row and row["status"] == "MATCH" and row["sha256"] == lib["sha256"]:
            keys.add(f"{row['name']}:{row['version']}")
            continue
        matches = [(key, match[1]) for key in known if
                   (match := re.fullmatch(re.escape(key.replace(":", ".")) +
                                          r"-([0-9][a-zA-Z0-9.+_-]*)\.jar", Path(path).name))]
        require(len(matches) == 1, "Review unidentified library " + path)
        name, version = matches[0]
        group, artifact = name.split(":")
        url = vendor.CENTRAL + f"{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}.jar"
        central = vendor.digest(vendor.fetch(url, limit=32_000_000))
        equal = central == lib["sha256"]
        require(equal or name == "com.h2database:h2", "Central bytes differ for " + name)
        key = f"{name}:{version}"
        keys.add(key)
        changes[key] = dict(jar=lib["sha256"], central=central,
                            basis="MATCH" if equal else "VERSION_HINT_ONLY")
    return sorted(keys), changes


def review(inventory, archive, notice):
    require(inventory["image"] == KC21 and f":{VERSION}@" in KC21, "Wrong persistent image")
    require(vendor.digest(archive.read_bytes()) == ARCHIVE, "Distributor archive digest changed")
    require(vendor.digest(notice) == NOTICE, "Notice digest changed")
    libs = inventory["libraries"]
    prefix = f"keycloak-{VERSION}/"
    with ZipFile(archive) as dist:
        jars = [n for n in dist.namelist() if n.startswith(prefix + "lib/") and n.endswith(".jar")]
        require(len(jars) == len(libs) and {n.removeprefix(prefix) for n in jars} == set(libs),
                "Publisher and image library paths differ")
        for name in jars:
            require(vendor.digest(dist.read(name)) == libs[name.removeprefix(prefix)]["sha256"],
                    "Publisher library differs " + name)
        project_license = vendor.digest(dist.read(prefix + "LICENSE.txt"))
    licenses = vendor.notice_licenses(notice.decode(), libs, release=VERSION)
    others = {label: sorted(n for n, x in licenses.items() if x == label)
              for label in set(licenses.values()) - {"Apache-2.0"}}
    keys, changes = coordinates(libs)
    request = vendor.query(keys)
    response = vendor.fetch(vendor.OSV, request)
    results = json.loads(response)["results"]
    require(len(results) == len(keys) and not any(r.get("next_page_token") for r in results),
            "Incomplete OSV batch")
    hits = {key: sorted(v["id"] for v in row["vulns"]) for key, row in zip(keys, results) if row.get("vulns")}
    return dict(checked=datetime.now(timezone.utc).isoformat(), image=KC21, release=VERSION,
                publisher=vendor.RELEASE + "tags/" + VERSION, archive_sha256=ARCHIVE, notice_sha256=NOTICE,
                jar_index_sha256=vendor.artifact_index(libs), jars=len(libs), updated_coordinates=changes,
                licenses=dict(counts=Counter(licenses.values()), project_sha256=project_license,
                              other_than_apache_2_0=others),
                osv=dict(endpoint=vendor.OSV, coordinates=len(keys), request_sha256=vendor.digest(request),
                         response_sha256=vendor.digest(response), hits=hits),
                scope="Regular JARs in /opt/keycloak/lib. Three distribution-generated JARs have no Maven "
                      "coordinate. Identifier matches and their absence do not establish runtime impact.")


if __name__ == "__main__":
    inventory, archive, notice, output = map(Path, sys.argv[1:])
    report = review(json.loads(inventory.read_bytes()), archive, notice.read_bytes())
    with output.open("x", encoding="utf8", newline="\n") as stream:
        print(json.dumps(report, sort_keys=True, indent=2), file=stream)
    print(report["jars"], "matched JARs", report["osv"]["coordinates"], "coordinates", report["osv"]["hits"])
