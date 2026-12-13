"""Triage Ubuntu USN version predicates. This is not a full OVAL interpreter."""
import argparse
import bz2
import hashlib
import json
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree


def check(bom, feed):
    return evaluate(json.loads(bom.read_text()), feed, "resolute")


def grafana(image, feed):
    if not re.fullmatch("sha256:[a-f0-9]{64}", image):
        raise ValueError("immutable image ID required")
    def read(entry, *args):
        return subprocess.check_output(["docker", "run", "--rm", "--pull=never", "--network=none",
            "--read-only", "--cap-drop=ALL", "--memory=224m", "--entrypoint", entry, image, *args],
            text=True, timeout=60).strip()
    version = read("/usr/share/grafana/bin/grafana", "--version")
    rows = read("dpkg-query", "-W", r"-f=${db:Status-Status}\t${Package}\t${Version}\n")
    packages = [{"name": "deb/" + n, "version": v} for status,n,v in
                (r.split("\t") for r in rows.splitlines()) if status == "installed"]
    data = {"metadata": {"properties": [{"name": "verity:image", "value": image}],
                         "component": {"version": version}}, "components": packages}
    result = evaluate(data, feed, "noble")
    result["inventory"] = packages
    return result


def evaluate(data, feed, suite):
    platform = {"resolute": "Ubuntu 26.04", "noble": "Ubuntu 24.04"}[suite]
    meta = data["metadata"]
    image, = [p["value"] for p in meta["properties"] if p["name"] == "verity:image"]
    if not re.fullmatch("sha256:[0-9a-f]{64}", image):
        raise ValueError("immutable local image ID required")
    versions = {c["name"].split("/")[1]: c["version"] for c in data["components"]
                if c["name"].startswith("deb/")}
    if not versions or len(versions) != sum(c["name"].startswith("deb/") for c in data["components"]):
        raise ValueError("empty or multiarch inventory")
    with bz2.open(feed) as stream:
        xml = stream.read(64 * 1024 * 1024 + 1)
    if len(xml) > 64 * 1024 * 1024 or b"<!DOCTYPE" in xml:
        raise ValueError("unexpected feed")
    root = ElementTree.fromstring(xml)
    for node in root.iter():
        node.tag = node.tag.split("}")[-1]
    if not any(platform in p.text for p in root.iter("platform")):
        raise ValueError(f"expected {platform} definitions")
    items = {n.get("id"): n for n in root.iter() if n.get("id")}
    checks = set()
    for definition in root.find("definitions"):
        notice = definition.find("metadata/reference[@source='USN']")
        if notice is None:
            continue
        for criterion in definition.iter("criterion"):
            test = items[criterion.get("test_ref")]
            if test.tag != "dpkginfo_test":
                continue
            obj = items[test.find("object").get("object_ref")]
            state = items[test.find("state").get("state_ref")]
            evr = state.find("evr")
            if evr is None or evr.get("operation") != "less than":
                raise ValueError("unsupported version predicate")
            for name in items[obj.find("name").get("var_ref")].findall("value"):
                if name.text in versions:
                    checks.add((name.text, versions[name.text], evr.text, notice.get("ref_id")))
    if len(items) != sum("id" in node.attrib for node in root.iter()):
        raise ValueError("duplicate OVAL identifier")
    if not checks:
        raise ValueError("no applicable version predicates")
    rows = sorted(checks)
    # Neither package names nor advisory data are evaluated as shell source.
    pairs = [(a, b) for _, a, b, _ in rows] + [("1.0-1", "1.0-2"), ("2:1", "1:2")]
    if not all(re.fullmatch(r"[0-9][A-Za-z0-9.+:~-]*", v) for pair in pairs for v in pair):
        raise ValueError("invalid package version")
    script = """set -eu
    . /etc/os-release
    test "$ID:$VERSION_CODENAME" = "ubuntu:$1"
    while read -r installed fixed; do
        if dpkg --compare-versions "$installed" lt "$fixed"; then echo older
        else test "$?" = 1; echo current; fi
    done"""
    result = subprocess.check_output(["docker", "run", "--pull=never", "--rm", "-i", "--network=none",
        "--read-only", "--cap-drop=ALL", "--memory=64m", "--entrypoint=sh", image, "-c", script, "sh", suite],
        input="".join(f"{a} {b}\n" for a, b in pairs), text=True, timeout=60).splitlines()
    if (len(result) != len(pairs) or result[-2:] != ["older", "current"]
            or not set(result) <= {"older", "current"}):
        raise ValueError("incomplete version checks")
    return dict(image=image, revision=meta["component"]["version"], feed_time=root.findtext("generator/timestamp"),
                feed_sha256=hashlib.sha256(feed.read_bytes()).hexdigest(), packages=len(versions),
                compared_packages=len({row[0] for row in rows}), predicates=len(rows),
                columns=["package", "installed", "fixed", "notice"],
                potential_matches=[r for r, v in zip(rows, result[:-2], strict=True) if v == "older"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", help="application BOM path or Grafana image ID")
    parser.add_argument("--grafana", action="store_true")
    parser.add_argument("oval_bz2", type=Path)
    args = parser.parse_args()
    result = grafana(args.inventory, args.oval_bz2) if args.grafana else check(Path(args.inventory), args.oval_bz2)
    print(json.dumps(result, indent=2))
