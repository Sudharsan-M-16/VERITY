"""Match packaged Maven JARs to the local cache and query public OSV advisories."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from zipfile import ZipFile


def inventory(jar, repository):
    with ZipFile(jar) as archive:
        dependencies = {name.rsplit("/", 1)[-1]: name for name in archive.namelist()
                        if name.startswith("BOOT-INF/lib/") and name.endswith(".jar")}
        matches = defaultdict(set)
        hashes = {name: hashlib.sha256(archive.read(entry)).digest() for name, entry in dependencies.items()}
        for candidate in repository.rglob("*.jar"):
            if candidate.name not in hashes:
                continue
            parts = candidate.relative_to(repository).parts
            if len(parts) < 4 or hashlib.sha256(candidate.read_bytes()).digest() != hashes[candidate.name]:
                continue
            group, artifact, version = ".".join(parts[:-3]), parts[-3], parts[-2]
            matches[candidate.name].add((group + ":" + artifact, version))
    for name in dependencies:
        jar_mode = re.fullmatch(r"spring-boot-jarmode-tools-([0-9][A-Za-z0-9.\-]+)\.jar", name)
        if matches[name] or not jar_mode:
            continue
        version = jar_mode[1]
        url = ("https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-jarmode-tools/"
               f"{version}/{name}.sha256")
        with urlopen(url, timeout=15) as response:
            published_hash = response.read(256).decode("ascii").strip()
        if published_hash == hashes[name].hex():
            matches[name].add(("org.springframework.boot:spring-boot-jarmode-tools", version))
    coordinates = sorted({coordinate for names in matches.values() if len(names) == 1 for coordinate in names})
    gaps = sorted(name for name in dependencies if len(matches[name]) != 1)
    return coordinates, gaps


def audit(jar, repository):
    coordinates, gaps = inventory(jar, repository)
    queries = [{"package": {"ecosystem": "Maven", "name": name}, "version": version} for name, version in coordinates]
    request = Request("https://api.osv.dev/v1/querybatch", data=json.dumps({"queries": queries}).encode(),
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=20) as response:
        results = json.load(response)["results"]
    if len(results) != len(queries) or any("next_page_token" in result for result in results):
        raise ValueError("OSV returned an incomplete advisory result")
    return {"artifact_sha256": hashlib.sha256(jar.read_bytes()).hexdigest(),
            "queries": queries, "results": results, "unmapped": gaps}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jar", type=Path)
    parser.add_argument("--repository", type=Path, default=Path.home() / ".m2" / "repository")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = audit(args.jar, args.repository)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"queried": len(report["queries"]), "unmapped": report["unmapped"],
                      "advisories": [dict(package=query["package"]["name"], ids=[v["id"] for v in result["vulns"]])
                                     for query, result in zip(report["queries"], report["results"])
                                     if result.get("vulns")]}))
