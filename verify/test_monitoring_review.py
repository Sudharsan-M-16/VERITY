"""Offline reconciliation of the V22-B supplier review with the recorded local images."""
import hashlib
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


def evidence(name):
    return json.loads((ROOT / "docs/evidence" / (name + ".json")).read_bytes())


def version(text):
    return tuple(map(int, text.split(".")))


def go_branch(text):
    major, minor, _ = version(text)
    return f"go_{major}_{minor}"


class MonitoringReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.review = evidence("fa79a57-monitoring-review")
        cls.compose = (ROOT / "compose.observability.yml").read_text(encoding="utf8")

    def test_review_applies_to_configured_and_observed_services(self):
        trial = evidence("fa79a57-financial")
        self.assertEqual(self.review["application"], trial["application"])
        self.assertEqual(self.review["verification"], trial["verification"]["browser_and_monitoring"])
        for key in ("prometheus", "grafana"):
            self.assertEqual(self.review["images"][key], trial["active_images"][key])
        for path, expected in self.review["inputs"].items():
            with self.subTest(path=path):
                data = (ROOT / path).read_bytes()
                if path == "infra/monitoring/verity-dashboard.json":
                    data = self.original_dashboard(data)
                self.assertEqual(hashlib.sha256(data).hexdigest(), expected)
        prom = self.compose.split("\n  prometheus:\n")[1].split("\n  grafana:\n")[0]
        self.assertIn("prom/prometheus:v" + self.review["prometheus"]["active"] +
                      "@" + self.review["images"]["prometheus"], prom)
        self.assertNotIn("ports:", prom)
        self.assertIn("127.0.0.1:", self.compose)
        self.assertIn("api:8080", (ROOT / "infra/monitoring/prometheus.yml").read_text())

    def original_dashboard(self, data):
        # Enforce both identities. Dashboard 3 adds only a second query and
        # labels to panels 2 and 3. The recorded V22-B bytes used CRLF.
        normalized = data.replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(normalized).hexdigest(),
                         "f8b51341ad1de596606b6f6a37384c68fc5307ff460840c5cf52e7955a0f4bcc")
        dashboard = json.loads(normalized)
        self.assertEqual(dashboard["version"], 3)
        dashboard["version"] = 2
        panels = {p["id"]: p for p in dashboard["panels"]}
        for index, title, metric in ((2, "Oldest eligible receipt", "verity_queue_oldest_pending_seconds"),
                                     (3, "Recorded retry attempts", "verity_queue_lock_deferred")):
            panel = panels[index]
            self.assertEqual(panel["targets"].pop()["expr"], metric)
            panel["targets"][0].pop("legendFormat")
            panel["title"] = title
        panels[2].pop("description")
        return (json.dumps(dashboard, indent=2, ensure_ascii=False) + "\n").replace("\n", "\r\n").encode()

    def test_unlisted_plugins_reconcile_both_grafana_profiles(self):
        graph = self.review["grafana"]
        pins = graph["version"] + "-ubuntu@" + graph["fallback_manifest"]
        self.assertIn("grafana/grafana:" + pins, self.compose)
        for name, value in graph["controls"].items():
            self.assertEqual(self.compose.count(f'{name}: "{value}"'), 1)
        self.assertNotIn("GF_PLUGINS_ENABLE_ALPHA", self.compose)
        manifests = evidence("89dbb39-manifests")
        self.assertEqual(sum(len(m["files"]) for m in manifests.values()), graph["manifest_files"])
        self.assertEqual(len(manifests), graph["distinct_ids"])
        fixtures = evidence("89dbb39-monitoring").values()
        self.assertEqual({f["images"]["grafana"] for f in fixtures},
                         {graph["fallback_image"], self.review["images"]["grafana"]})
        for f in fixtures:
            listed = {p["id"] for p in f["plugins"] if p["core"] and p["enabled"]}
            self.assertEqual(len(listed), len(f["plugins"]))
            self.assertEqual(len(listed), graph["enabled_core_listings"])
            self.assertEqual(listed, {key for key, m in manifests.items() if m["enabled"]})
            self.assertEqual(manifests.keys() - listed, graph["unlisted"].keys())
        for key, row in graph["unlisted"].items():
            self.assertRegex(row["sha256"], "^[a-f0-9]{64}$")
            self.assertEqual(manifests[key]["files"], [row["source"].removeprefix("public/app/plugins/")])
            self.assertEqual(row["classification"], "ALPHA" if "/panel/" in row["source"] else "BUILT_IN")
        panels = json.loads((ROOT / "infra/monitoring/verity-dashboard.json").read_bytes())["panels"]
        self.assertEqual({(p["type"], p["datasource"]["uid"]) for p in panels},
                         {("timeseries", "verity-prometheus")})
        advisory = evidence("monitoring-refresh")["grafana"]
        self.assertEqual(advisory["result"], graph["invitation"]["version_status"] + "_" + graph["version"])
        self.assertTrue(advisory["go_ranges"])  # Keep the contradictory feed visible.

    def test_both_supplier_archives_still_require_a_patch(self):
        prom = self.review["prometheus"]
        stable = prom["archives"][prom["active"]]
        source = evidence("f429cd5-prometheus")
        self.assertEqual((prom["active"], stable["go"], stable["binary_sha256"]),
                         (source["build"], source["go"], source["binary_sha256"]))
        names = evidence("prometheus-go-names")
        self.assertEqual(stable["binary_sha256"], names["binary_sha256"])
        self.assertEqual(prom["records"].keys(), names["observations"].keys())
        matches = evidence("monitoring-refresh")["prometheus"]["matches"]
        self.assertEqual(matches.keys() - prom["records"].keys(), {"GO-2026-6859"})
        previous = matches["GO-2026-6859"]["packages"][0]["ranges"][0]["events"]
        self.assertEqual(previous[-1]["fixed"], stable["go"])
        for key, record in prom["records"].items():
            self.assertIn(record["observed_name"], names["observations"][key]["names_found"])
            self.assertIn(record["cve"], matches[key]["aliases"])
            fixes = {}
            for pkg in matches[key]["packages"]:
                for affected in pkg["ranges"]:
                    for event in affected["events"]:
                        if "fixed" in event:
                            fix = event["fixed"]
                            name = pkg["package"]["name"]
                            self.assertIn(name, ("stdlib", "golang.org/x/net"))
                            field = "x_net" if name == "golang.org/x/net" else go_branch(fix)
                            fixes[field] = fix
            self.assertEqual(fixes, record["branch_fixes"])
            for channel in ("active", "lts_comparison"):
                release = prom["archives"][prom[channel]]
                go = release["go"]
                branch = go_branch(go)
                # These records have one fix per affected Go branch. 7038 starts at 1.27.
                if channel == "lts_comparison" and key == "GO-2026-7038":
                    self.assertNotIn(branch, fixes)
                    continue
                self.assertLess(version(go), version(fixes[branch]))
                if "x_net" in fixes:
                    self.assertLess(version(release["x_net"]), version(fixes["x_net"]))
        self.assertEqual(prom["upgrade"], "UPSTREAM_BLOCKED")
