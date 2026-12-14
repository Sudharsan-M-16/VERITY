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
