"""Review the specific observed matches. Stop on any unreviewed package or change of range."""
import json
from pathlib import Path
from verify.action_inventory import fetch

BASE = Path("docs/evidence")


def review(row, advisory):
    name = row["name"]
    if name in {"org.keycloak:keycloak-model-storage-services", "org.keycloak:keycloak-quarkus-server"}:
        expected = {
            "GHSA-8hxp-qmph-w5gq": {"< 26.2.9", ">= 26.3.0, < 26.3.4"},
            "GHSA-jgwc-jh89-rpgq": {"< 24.0.9", ">= 25.0.0, < 26.0.6"},
        }
        if row["version"] != "26.8.2" or set(advisory["ranges"]) != expected[advisory["id"]]:
            raise ValueError("review updated Keycloak range")
        return "VERSION_EXCLUDED", "26.8.2 is above both bounded advisory ranges."
    if name == "org.mariadb.jdbc:mariadb-java-client" and row["version"] == "3.5.10":
        return ("CONFIGURATION_EXCLUDED", "Bundled affected version. Staging uses start-dev with no MariaDB datasource. "
                "Reassess before any datasource change. Do not replace the vendor JAR in isolation.")
    if name == "com.google.guava:guava" and row["version"] == "33.6.0-jre":
        if row["origins"] == ["identity"]:
            return "AFFECTED_VERSION", "Identity JAR present. Deserialization path unverified. Await compatible vendor image."
        if set(row["origins"]) != {"identity", "Maven distro"}:
            raise ValueError("unknown Guava origin")
        return "AFFECTED_VERSION", "JAR present in identity image and Maven distribution. Deserialization path unverified. Await compatible vendor image."
    if row["ecosystem"] == "npm" and all(s.endswith(" lock") for s in row["origins"]):
        return ("LOCK_MATCH_ONLY", "Non-development dependency in the pinned action lock. Bundled code path and "
                "runner reachability not established. Reassess before dispatch.")
    raise ValueError("Unreviewed component " + name)


def main():
    results = []
    for batch in json.loads((BASE / "osv-component-review.json").read_bytes())["batches"]:
        for row in batch["records"]:
            for key in row["advisories"]:
                raw = json.loads(fetch("https://api.github.com/advisories/" + key))
                matches = [v for v in raw["vulnerabilities"] if v["package"]["name"] == row["name"]]
                if not matches or raw["withdrawn_at"]:
                    raise ValueError("Review " + key)
                finding = dict(id=key, cve=raw["cve_id"], source=raw["html_url"], name=row["name"],
                               version=row["version"], origins=row["origins"],
                               ranges=[v["vulnerable_version_range"] for v in matches],
                               first_patched=[v["first_patched_version"] for v in matches])
                finding["status"], finding["context"] = review(row, finding)
                results.append(finding)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
