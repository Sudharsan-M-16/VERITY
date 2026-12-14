"""Query public package identifiers only. No uploads of files, configuration or project data."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.request import Request, urlopen

BASE = Path("docs/evidence")


def components():
    app = json.loads((BASE / "5debe80-licenses.json").read_bytes())
    bom = json.loads((BASE / "5debe80-bom.json").read_bytes())
    hashes = {c["name"]: c["hashes"][0]["content"] for c in bom["components"] if c["name"].endswith(".jar")}
    for item in app["libraries"]:
        if hashes.pop(item["name"]) != item["sha256"]:
            raise ValueError("application digest mismatch")
        if item.get("pom_chain"):
            *group, artifact, version, _ = item["pom_chain"][0]["path"].split("/")
            yield "Maven", ".".join(group) + ":" + artifact, version, "application"
        elif item["name"] == "spring-boot-jarmode-tools-4.1.3.jar":
            yield "Maven", "org.springframework.boot:spring-boot-jarmode-tools", "4.1.3", "filename inference"
        else:
            raise ValueError("unknown application dependency")
    if hashes:
        raise ValueError("incomplete library coverage")
    identity = json.loads((BASE / "identity-libraries.json").read_bytes())
    for item in identity["libraries"].values():
        for coords in item["maven"]:
            yield ("Maven", coords["groupId"] + ":" + coords["artifactId"], coords["version"],
                   "identity" if len(item["maven"]) == 1 else "embedded")
    for workflow in Path(".github/workflows").glob("*.yml"):
        for name, version in re.findall(r"uses: (actions/[\w-]+)@[\da-f]{40} # v([\d.]+)", workflow.read_text()):
            yield "GitHub Actions", name, version, "workflow comment"
    actions = json.loads((BASE / "actions-inventory.json").read_bytes())
    for item in actions.values():
        for path, dependency in item["runtime_lock_entries"].items():
            yield "npm", path.split("node_modules/")[-1], dependency["version"], item["name"] + " lock"
    build = json.loads((BASE / "maven-3.10.3-toolchain.json").read_bytes())
    for jar in build["maven"]["libraries"].values():
        for coords in jar["maven"]:
            yield "Maven", coords["groupId"] + ":" + coords["artifactId"], coords["version"], "Maven distro"
    browser = json.loads(Path(".local/v20-browser/node_modules/playwright-core/package.json").read_bytes())
    if browser["name"] != "playwright-core":
        raise ValueError("unrecognized browser adapter")
    yield "npm", browser["name"], browser["version"], "local browser adapter"


def query(batch):
    endpoint = "https://api.osv.dev/v1/querybatch"
    payload = {"queries": [{"package": {"ecosystem": eco, "name": name}, "version": version}
                           for eco, name, version in batch]}
    req = Request(endpoint, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    with urlopen(req, timeout=25) as response:
        raw = response.read()
    results = json.loads(raw)["results"]
    if len(results) != len(batch) or any(set(r) - {"vulns"} for r in results):
        raise ValueError("unexpected, partial or paginated OSV response")
    return sha256(raw).hexdigest(), [[v["id"] for v in r.get("vulns", [])] for r in results]


def main(path):
    candidates = {}
    for eco, name, version, source in components():
        candidates.setdefault((eco, name, version), set()).add(source)
    entries = sorted(candidates)
    reports = []
    for start in range(0, len(entries), 100):
        batch = entries[start:start + 100]
        digest, hits = query(batch)
        reports.append(dict(response_sha256=digest, records=[
            dict(ecosystem=k[0], name=k[1], version=k[2], origins=sorted(candidates[k]), advisories=ids)
            for k, ids in zip(batch, hits, strict=True)]))
    path.write_bytes((json.dumps(dict(checked=datetime.now(timezone.utc).isoformat(),
        source="https://api.osv.dev/v1/querybatch", batches=reports), indent=2) + "\n").encode())


if __name__ == "__main__":
    main(Path(sys.argv[1]))
