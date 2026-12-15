"""Offline consistency check of commercial evidence in a source checkout.

This compares local bytes with recorded hashes. It does not authenticate a
publisher, rerun an experiment, or replace the signed release verification.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from site_config import APPS, CURRENT, OLD

DOCS = ROOT / "docs/product"
EVIDENCE = DOCS / "evidence"


def require(condition, item):
    if not condition:
        raise ValueError(f"Product evidence mismatch: {item}")


def record(name):
    return json.loads((EVIDENCE / (name + ".json")).read_text(encoding="utf-8"))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_gallery(browser):
    names = {item["name"]: item["sha256"] for item in browser["screenshots"]}
    require(len(names) == len(browser["screenshots"]), "duplicate screenshot name")
    files = {p.name: p for p in (DOCS / "screens").glob("*.png")}
    design = (DOCS / "DESIGN.md").read_text(encoding="utf-8")
    linked = set(re.findall(r"\]\(screens/([^)]*\.png)\)", design))
    require(files and linked == files.keys(), "gallery index")
    for name, path in files.items():
        require(names.get(name) == digest(path), name)
    tour = record("walkthrough")
    require(tour["sha256"] == digest(DOCS / "walkthrough.webm"), "tour")
    require(tour["revision"] in (DOCS / "verification.md").read_text(encoding="utf-8"),
            "tour source attribution")
    return len(files)


def check():
    prefix = CURRENT[:7] + "-"
    reports = {}
    for name in ("assets", "browser", "accessibility", "timing", "reads",
                 "keyboard", "regression", "site", "suppliers", "queries"):
        data = reports[name] = record(prefix + name)
        key = "revision"
        if name in ("keyboard", "regression", "site", "suppliers"):
            key = "application"
        if name == "queries":
            key = "candidate"
        require(data[key] == CURRENT, name + " application")
        if name in ("assets", "reads", "site", "regression", "suppliers"):
            require(data["image"] == APPS[CURRENT], name + " image")
    assets = reports["assets"]
    require(assets["comparison"] == reports["site"]["peerRevision"] == OLD, "rollback revision")
    directory = ROOT / "src/main/resources/static/console"
    actual = {p.relative_to(directory).as_posix(): digest(p)
              for p in directory.rglob("*") if p.is_file()}
    require(actual == assets["console_sha256"], "console inventory")
    require(assets["verification_only"]["lock_sha256"] ==
            digest(Path(__file__).with_name("package-lock.json")), "tool lock")
    require(assets["bom_sha256"] == digest(EVIDENCE / (prefix + "bom.json")), "BOM")
    components = len(record(prefix + "bom")["components"])
    require(components == assets["unchanged_inventory"], "component count")
    require(reports["suppliers"]["databaseReportSha256"] ==
            digest(EVIDENCE / (prefix + "database.json")), "database snapshot")
    count = check_gallery(reports["browser"])
    print(f"{CURRENT}: {len(actual)} console files, {components} components, "
          f"{count} screenshots, tour, tool lock and report identities agree")


if __name__ == "__main__":
    check()
