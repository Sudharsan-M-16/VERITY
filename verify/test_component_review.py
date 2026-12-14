import json
from pathlib import Path
import unittest

from verify.component_dispositions import review

BASE = Path(__file__).resolve().parents[1] / "docs/evidence"


def read(name):
    return json.loads((BASE / name).read_bytes())


class ComponentReviewTest(unittest.TestCase):
    def test_dispositions_match_exact_queries(self):
        batches = read("osv-component-review.json")["batches"]
        queries = [item for batch in batches for item in batch["records"]]
        self.assertEqual(len(queries), 599)
        matches = {(q["name"], q["version"], key): q for q in queries for key in q["advisories"]}
        self.assertEqual(len(matches), 21)
        for record in read("component-dispositions.json"):
            query = matches.pop((record["name"], record["version"], record["id"]))
            self.assertEqual(record["origins"], query["origins"])
            self.assertEqual(review(query, record), (record["status"], record["context"]))
            if record["status"] == "VERSION_EXCLUDED":
                with self.assertRaises(ValueError):
                    review(query, dict(record, ranges=["< 27.0.0"]))
        self.assertFalse(matches)

    def test_identity_and_build_coverage(self):
        identity = read("identity-libraries.json")
        self.assertIn(identity["image"], (BASE.parents[1] / "scripts/verify-console.ps1").read_text())
        self.assertEqual(len(identity["libraries"]), 479)
        self.assertEqual(len(read("local-toolchain.json")["maven"]["libraries"]), 52)
        for commit, action in read("actions-inventory.json").items():
            self.assertTrue(any(k.startswith("dist/") for k in action["hashes"]))
            for workflow in action["workflows"]:
                self.assertIn(action["name"] + "@" + commit, (BASE.parents[1] / ".github/workflows" / workflow).read_text())

    def test_patched_build_inventory(self):
        distro = read("maven-3.10.3-toolchain.json")["maven"]
        props = dict(line.split("=", 1) for line in
                     (BASE.parents[1] / ".mvn/wrapper/maven-wrapper.properties").read_text().splitlines()
                     if "=" in line and not line.startswith("#"))
        self.assertEqual(distro["url"], props["distributionUrl"])
        self.assertEqual(distro["archives"], {"zip": props["distributionSha256Sum"],
                                              "tar.gz": props["distributionTarGzSha256Sum"]})
        coords = {("Maven", c["groupId"] + ":" + c["artifactId"], c["version"])
                  for jar in distro["libraries"].values() for c in jar["maven"]}
        results = read("maven-3.10.3-osv.json")["results"]
        self.assertEqual(coords, {tuple(r["coordinate"]) for r in results})
        self.assertEqual(len(results), len(coords))
        self.assertFalse(any(r["advisories"] for r in results))
        self.assertEqual([v for _, name, v in coords if name == "com.google.guava:guava"], ["33.8.0-jre"])

    def test_monitoring_ranges(self):
        from verify.monitoring_refresh import assess
        report = read("monitoring-refresh.json")
        grafana = report["grafana"]
        self.assertEqual(assess(grafana["cna"], grafana["reviewed"]), grafana["result"])
        with self.assertRaises(ValueError):
            assess([dict(grafana["cna"][0], defaultStatus="unknown")], grafana["reviewed"])
        self.assertEqual(set(report["prometheus"]["matches"]),
                         set(read("monitoring-advisory-disposition.json")["prometheus_go_1_27_4"]))

    def test_route_matrix_and_idle_expiry(self):
        result = read("route-session-checks.json")
        self.assertEqual(result["oidc-browser"]["idleDenials"], [401, 401])
        self.assertEqual(len(result["routes"]), 63)
        self.assertEqual(len({(r["method"], r["template"]) for r in result["routes"]}), 63)
        self.assertEqual(sum(r.get("denial") == 403 for r in result["routes"]), 59)
        for route in result["routes"]:
            public = route["template"] in ("/actuator/health", "/api/v1/console/login-mode")
            self.assertEqual(route["anonymous"], 200 if public else 401)

    def test_debian_sources_match_database_image_inventory(self):
        import hashlib
        inventory = (BASE / "2026-12-14-service-pair/postgres.tsv").read_bytes()
        cross = read("debian-crosscheck.json")
        self.assertEqual(cross["inventory_sha256"], hashlib.sha256(inventory).hexdigest())
        expected = {(name, revision) for line in inventory.decode().splitlines()
                    for _, _, name, revision in [line.split("\t")] if "pgdg" not in revision}
        rows = [row for batch in cross["batches"] for row in batch["rows"]]
        self.assertCountEqual(expected, [(r["name"], r["version"]) for r in rows])
        tracker = read("distribution-review.json")
        self.assertCountEqual(tracker["missing_tracker_sources"], [r["name"] for r in rows if r["tracker_absent"]])
        self.assertCountEqual([(f["source"], "DEBIAN-" + f["id"]) for f in tracker["findings"]
                               if f["id"].startswith("CVE-")],
                              [(r["name"], advisory) for r in rows for advisory in r["matches"]])

    def test_signed_pgdg_records(self):
        import hashlib
        from verify.pgdg_review import checked, FINGERPRINT
        baseline = read("distribution-review.json")
        report = read("pgdg-review.json")
        self.assertEqual(report["signer"], FINGERPRINT)
        self.assertEqual({name: r["version"] for name, r in report["binaries"].items()},
                         {r["name"].split(":")[0]: r["version"] for r in baseline["pgdg"]})
        self.assertEqual({k: f["fixed"] for k, f in report["fixes"].items()}, baseline["common_sid"])
        for binary in report["binaries"].values():
            self.assertIn(binary["version"], binary["listed"])
            self.assertRegex(report["artifacts"][binary["path"]], "^[a-f0-9]{64}$")
        digest = hashlib.sha256(b"good").hexdigest()
        self.assertEqual(checked(b"good", " " + digest + "  4 src", "src"), digest)
        for content, path in [(b"evil", "src"), (b"good", "other")]:
            with self.assertRaises(ValueError):
                checked(content, " " + digest + "  4 src", path)

    def test_action_artifact_review(self):
        from verify.action_bundle_review import sources
        from unittest.mock import patch
        actions = read("actions-inventory.json")
        expected = {f["id"] for f in read("component-dispositions.json")
                    if any(origin.endswith(" lock") for origin in f["origins"])}
        observed = []
        for result in read("action-bundle-review.json"):
            action = actions[result["revision"]]
            self.assertTrue(result["notices"])
            self.assertEqual(set(result["matches"]), {p for p in action["hashes"] if p.startswith("dist/")})
            observed.extend(result["advisories"])
            if action["name"] == "actions/checkout":
                self.assertGreater(result["matches"]["dist/index.js"]["count"], 0)
        self.assertEqual(len(expected), 14)
        self.assertCountEqual(observed, expected)
        with patch("verify.action_bundle_review.download", return_value=b"corrupt"):
            with self.assertRaisesRegex(ValueError, "integrity mismatch"):
                sources("undici", {"version": "6.27.0", "integrity": "invalid"})

    def test_observed_access_responses_are_documented(self):
        spec = json.loads((BASE.parents[1] / "specs/openapi.json").read_bytes())
        for row in read("c562bde-regression.json")["routes"]:
            path = row["template"]
            with self.subTest(method=row["method"], path=path):
                op = spec["paths"][path][row["method"].lower()]
                for probe in ("anonymous", "denial", "malformed"):
                    if probe in row:
                        self.assertIn(str(row[probe]), op["responses"])
                if path.startswith("/api/v1/console/"):
                    limits = [p for p in op.get("parameters", []) if p.get("name") == "limit"]
                    if limits:
                        self.assertIn("400", op["responses"])
                        self.assertEqual(limits[0]["schema"]["maximum"], 100)

    def test_rebuild_consistency(self):
        import hashlib
        import re
        evidence = read("c562bde-regression.json")
        bom = read("c562bde-bom.json")
        self.assertEqual(bom["components"], read("5debe80-bom.json")["components"])
        self.assertEqual(evidence["metadata"], bom["metadata"])
        self.assertEqual(evidence["jar"]["rebuilt"]["sha256"], bom["metadata"]["component"]["hashes"][0]["content"])
        digest = hashlib.sha256((BASE / "c562bde-bom.json").read_bytes()).hexdigest()
        self.assertTrue(any(line.startswith(digest + " ") for line in evidence["policy"]))
        self.assertEqual(evidence["identity"]["idleDenials"], [401, 401])
        matrix = (BASE.parent / "API-COVERAGE.md").read_text(encoding="utf-8")
        routes = re.findall(r"^\| (GET|POST) \| `([^`]+)`", matrix, re.M)
        self.assertEqual(len(routes), 63)
        self.assertEqual(routes, [(r["method"], r["template"]) for r in evidence["routes"]])
        for row in evidence["routes"]:
            path = row["template"]
            if path in ("/actuator/health", "/api/v1/console/login-mode"):
                self.assertEqual(row["anonymous"], 200)
            else:
                self.assertEqual((row["anonymous"], row["malformed"]), (401, 401))
                if path not in ("/api/v1/signed-events", "/api/v1/console/identity"):
                    self.assertEqual(row["denial"], 403)
        for run, size in [("regression136", 8), ("browser140", 8), ("staging138", 16)]:
            checks = evidence["sql"][run]
            self.assertEqual(len(set(checks)), size)
            self.assertTrue(all(line.endswith("|0") for line in checks))
