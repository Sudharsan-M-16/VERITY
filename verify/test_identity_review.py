"""Check the pinned identity assessment offline, or compare the public artifacts with --verify-vendor."""
from collections import Counter
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "evidence"
VERSION = "26.8.2"
CENTRAL = "https://repo.maven.apache.org/maven2/"
RELEASE = "https://api.github.com/repos/keycloak/keycloak/releases/"
ZIP = CENTRAL + f"org/keycloak/keycloak-quarkus-dist/{VERSION}/keycloak-quarkus-dist-{VERSION}.zip"
NOTICE = f"https://github.com/keycloak/keycloak/releases/download/{VERSION}/third-party-notice-keycloak.html"
OSV = "https://api.osv.dev/v1/querybatch"


def record(name):
    return json.loads((EVIDENCE / (name + ".json")).read_bytes())


def digest(raw):
    return sha256(raw).hexdigest()


def artifact_index(libs):
    paths = {path: meta["sha256"] for path, meta in libs.items()}
    return digest(json.dumps(paths, sort_keys=True, separators=(",", ":")).encode())


def coordinates(libs):
    # Include ALL pom.properties entries. Picking just one per JAR misses bundled projects.
    result = {f"{m['groupId']}:{m['artifactId']}:{m['version']}"
              for item in libs.values() for m in item["maven"]}
    for row in record("identity-coordinates")["rows"]:
        if row["sha256"] != libs[row["path"]]["sha256"]:
            raise ValueError("Coordinate and inventory hashes disagree")
        if row["status"] == "MATCH":
            result.add(f"{row['name']}:{row['version']}")
        elif row["path"].endswith("/com.h2database.h2-2.4.240.jar"):
            # Distribution repack. The version query is a hint, not Central artifact equivalence.
            result.add("com.h2database:h2:2.4.240")
        elif not row["path"].startswith("lib/quarkus"):
            raise ValueError("Unexpected unidentified JAR")
    return sorted(result)


def query(keys):
    rows = [{"package": {"name": key.rsplit(":", 1)[0], "ecosystem": "Maven"},
             "version": key.rsplit(":", 1)[1]} for key in keys]
    return json.dumps({"queries": rows}, separators=(",", ":")).encode()


def notice_licenses(notice, libs, *, release=VERSION):
    identifiers = {}
    for license_id, html in re.findall(
            r'<td>([^<]+)</td>\s*<td>\s*<div class="dependencies">(.*?)</div>', notice, re.S):
        for key in re.findall(r'<a href="#([^"]+)">', html):
            if key.count(":") == 2:
                group, name, version = key.split(":")
                jar = f"{group}.{name}-{version}.jar"
                if jar in identifiers and identifiers[jar] != license_id:
                    raise ValueError("Changed license declaration")
                identifiers[jar] = license_id
    result = {}
    for path, meta in libs.items():
        # Only the two Netty native classifiers use the same base Maven coordinate.
        name = re.sub(r"-linux-(?:aarch_64|x86_64)\.jar$", ".jar", Path(path).name)
        if name in identifiers:
            result[path] = identifiers[name]
        elif any(m["groupId"] == "org.keycloak" and m["version"] == release for m in meta["maven"]):
            result[path] = "Keycloak-project"
        elif path.startswith("lib/quarkus"):
            result[path] = "Distribution-generated"
        else:
            raise ValueError(f"Unmapped license for {path}")
    return result


def fetch(url, body=None, limit=10_000_000):
    # Public data only. Refuse HTTP fallback and cap the size before parsing.
    curl = shutil.which("curl.exe") or shutil.which("curl") or "curl"
    args = [curl, "-q", "--fail", "--silent", "--show-error", "--location", "--proto", "=https",
            "--max-time", "180", "--max-filesize", str(limit)]
    if body is not None:
        args.extend(["--header", "Content-Type: application/json", "--data-binary", "@-"])
    return subprocess.check_output([*args, url], input=body)


def vendor_check(review, libs):
    latest = json.loads(fetch(RELEASE + "latest"))
    if latest["tag_name"] != VERSION or latest["draft"] or latest["prerelease"]:
        raise ValueError("Community release changed. Reassess before reusing this disposition.")
    assets = {a["name"]: a["digest"] for a in latest["assets"]}
    for name, expected in review["upstream"]["assets"].items():
        if assets[name] != "sha256:" + expected:
            raise ValueError(f"Publisher digest changed for {name}")
    raw = fetch(ZIP, limit=180_000_000)
    prefix = f"keycloak-{VERSION}/"
    if digest(raw) != review["upstream"]["assets"][f"keycloak-{VERSION}.zip"]:
        raise ValueError("Central ZIP does not match the recorded release")
    with ZipFile(io.BytesIO(raw)) as archive:
        paths = [n for n in archive.namelist() if n.startswith(prefix + "lib/") and n.endswith(".jar")]
        if len(paths) != len(libs) or {n.removeprefix(prefix) for n in paths} != set(libs):
            raise ValueError("Distribution library set differs")
        for name in paths:
            if digest(archive.read(name)) != libs[name.removeprefix(prefix)]["sha256"]:
                raise ValueError(f"Distribution differs for {name}")
        if digest(archive.read(prefix + "LICENSE.txt")) != review["licenses"]["project_sha256"]:
            raise ValueError("License differs")
    del raw
    notice = fetch(NOTICE)
    if digest(notice) != review["upstream"]["assets"]["third-party-notice-keycloak.html"]:
        raise ValueError("Notice digest changed")
    if notice_licenses(notice.decode(), libs) != recorded_licenses(review, libs):
        raise ValueError("Vendor notice assignments differ")
    keys = coordinates(libs)
    results = json.loads(fetch(OSV, query(keys)))["results"]
    if len(results) != len(keys) or any(r.get("next_page_token") for r in results):
        raise ValueError("Incomplete advisory response")
    actual = {key: sorted(v["id"] for v in row["vulns"])
              for key, row in zip(keys, results) if row.get("vulns")}
    if actual != review["osv"]["hits"]:
        raise ValueError("Advisory set changed. Review and reassess.")
    print(f"Verified {len(paths)} Keycloak distribution JARs and notice assignments, "
          f"{len(keys)} public Maven coordinates and {sum(map(len, actual.values()))} advisory IDs.")


def recorded_licenses(review, libs):
    groups = review["licenses"]["other_than_apache_2_0"]
    result = dict.fromkeys(libs, "Apache-2.0")
    for label, names in groups.items():
        for path in names:
            if result[path] != "Apache-2.0":
                raise ValueError("Overlapping license groups")
            result[path] = label
    return result


class KeycloakDistribution(unittest.TestCase):
    def test_records_belong_to_fixture(self):
        review = record("fa79a57-identity-review")
        inventory = record("identity-libraries")
        script = (ROOT / "scripts/verify-console.ps1").read_text(encoding="utf8")
        self.assertIn("image: " + inventory["image"], script)
        self.assertIn('command: ["start-dev",', script)
        self.assertIn("127.0.0.1:${OidcPort}:$idpTarget", script)
        self.assertEqual(digest(script.encode()), review["fixture_sha256_lf"])
        self.assertEqual(review["image"], inventory["image"])
        libs = inventory["libraries"]
        self.assertEqual(len(libs), 479)
        self.assertEqual(artifact_index(libs), review["upstream"]["jar_index_sha256"])
        labels = recorded_licenses(review, libs)
        self.assertEqual(Counter(labels.values()), review["licenses"]["counts"])
        self.assertEqual(labels["lib/lib/main/com.h2database.h2-2.4.240.jar"], "EPL-1.0")
        self.assertEqual(labels["lib/lib/main/com.google.protobuf.protobuf-java-4.35.0.jar"], "BSD-3-Clause")

    def test_persistent_update_matches_reviewed_release_and_prior_records(self):
        from verify import identity_update as current
        report = json.loads((ROOT / "docs/v21/identity.json").read_bytes())
        self.assertEqual(report["image"], current.KC21)
        self.assertEqual(report["release"], current.VERSION)
        self.assertEqual(report["archive_sha256"], current.ARCHIVE)
        self.assertEqual(report["notice_sha256"], current.NOTICE)
        self.assertEqual(sum(report["licenses"]["counts"].values()), report["jars"])
        prior = record("fa79a57-identity-review")
        ids = {identifier for ids in prior["osv"]["hits"].values() for identifier in ids}
        self.assertEqual(set(report["advisories"]), ids)
        self.assertEqual({key for key, row in report["updated_coordinates"].items()
                          if row["central"] != row["jar"]}, {"com.h2database:h2:2.5.252"})
        for key, hits in report["osv"]["hits"].items():
            for advisory in hits:
                self.assertIn(key.rsplit(":", 1)[0], {r[0] for r in report["advisories"][advisory]["rows"]})

    def test_every_match_has_a_disposition(self):
        review = record("fa79a57-identity-review")
        keys = coordinates(record("identity-libraries")["libraries"])
        self.assertEqual(len(keys), 487)
        self.assertEqual(digest(query(keys)), review["osv"]["request_sha256"])
        matches = review["osv"]["hits"]
        self.assertTrue(set(matches).issubset(keys))
        seen = {}
        for item in review["dispositions"]:
            for advisory in item["ids"]:
                self.assertNotIn(advisory, seen)
                seen[advisory] = item["status"]
        self.assertEqual(set(seen), {v for group in matches.values() for v in group})
        self.assertEqual(Counter(seen.values()), {"UPSTREAM_BLOCKED": 2, "VERSION_EXCLUDED": 2,
                                                  "CONFIGURATION_EXCLUDED": 4})


if __name__ == "__main__":
    if sys.argv[1:] == ["--verify-vendor"]:
        vendor_check(record("fa79a57-identity-review"), record("identity-libraries")["libraries"])
    else:
        unittest.main()
