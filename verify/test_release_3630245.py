"""Offline consistency checks for the pinned release observations."""
import hashlib
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/evidence"


def read(name):
    return json.loads((EVIDENCE / (name + ".json")).read_bytes())


class ReleaseEvidence(unittest.TestCase):
    def test_runtime_chain(self):
        gate = read("3630245-local")
        record = read("3630245-components")
        bom = read("3630245-bom")
        self.assertEqual(record["bom_sha256"], hashlib.sha256(
            (EVIDENCE / record["inventory"]).read_bytes()).hexdigest())
        self.assertEqual(record["application"], gate["revision"])
        self.assertEqual(bom["metadata"]["component"]["version"], gate["revision"])
        properties = {p["name"]: p["value"] for p in bom["metadata"]["properties"]}
        for role in ("api", "worker", "migrate"):
            self.assertEqual(gate["images"][role], properties["verity:image"])
        components = bom["components"]
        self.assertEqual(len(components), 219)
        jars = {row["name"]: row["hashes"][0]["content"] for row in components
                if row["name"].endswith(".jar")}
        self.assertEqual(len(jars), 79)
        self.assertEqual(jars, {row["name"]: row["sha256"]
                                for row in read("5debe80-licenses")["libraries"]})
        old = read("89dbb39-bom")["components"]
        changes = {row["name"]: row["version"] for row in components if row not in old}
        self.assertEqual(changes, {"deb/" + name + "/amd64": fixed
                                   for name, _, fixed, _ in record["before"][0]["potential_matches"]})
        for i, role in enumerate(("api", "grafana")):
            before, after = record["before"][i], record["after"][i]
            self.assertEqual(after["image"], gate["images"][role])
            for field in ("feed_sha256", "packages", "compared_packages", "predicates"):
                self.assertEqual(before[field], after[field])
            self.assertEqual(len(before["potential_matches"]), 3)
            self.assertEqual(after["potential_matches"], [])
        plugins = read("fa79a57-monitoring-review")["grafana"]["unlisted"]
        self.assertEqual(len(plugins), 6)
        for plugin in plugins.values():
            self.assertEqual(gate["grafana_files"][plugin["source"]], plugin["sha256"])

    def test_contract_observations(self):
        gate = read("3630245-local")
        paths = json.loads((ROOT / "specs/openapi.json").read_bytes())["paths"]
        operations = gate["operations"]
        self.assertCountEqual([(row["method"], row["template"]) for row in operations],
                              [(verb.upper(), path) for path, entry in paths.items()
                               for verb in entry if verb in ("get", "post", "put", "delete", "patch")])
        self.assertEqual(len(operations), 63)
        self.assertEqual(sum(row["anonymous"] == 401 for row in operations), 61)
        self.assertEqual(sum(row.get("malformed") == 401 for row in operations), 61)
        self.assertEqual(sum(row.get("denial") == 403 for row in operations), 59)
        self.assertEqual(len(gate["tenant_reads"]), 55)
        for row in gate["tenant_reads"]:
            self.assertEqual(row["expected"], row["status"])
        self.assertEqual(len(gate["writes"]), 24)
        self.assertTrue(all(400 <= row["status"] < 500 for row in gate["writes"]))
        self.assertEqual(gate["browser"]["unchangedTables"], 21)
        grants = gate["operator"]
        self.assertTrue(grants["unchanged"])
        self.assertCountEqual([grants["grantRace0"], grants["grantRace1"]], [201, 409])
        self.assertEqual([grants["revokeRetry0"], grants["revokeRetry1"]], [204, 204])
        self.assertEqual(sum(map(len, gate["sql"].values())), 40)
        self.assertTrue(all(result["code"] == 0 for result in gate["results"].values()))
