"""Reconcile the pinned application with its verified inventory and console sources.

Use the existing signed inventory format for the operator. This supplemental
report enumerates the self-hosted web files and isolates lab-only packages.
Run in Fedora from the repository root. Never reads signing keys or site data.
"""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from operator_sign import archive, output, require
from site_config import APPS, CURRENT, OLD

FONT = "693b77d4f32ee9b8bfc995589b5fad5e99adf2832738661f5402f9978429a8e3"
LICENSE = "262481e844521b326f5ecd053e59b98c8b2da78c8ee1bdbb6e8174305e54935a"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def console(jar, source):
    base = "src/main/resources/static/console/"
    with tarfile.open(fileobj=BytesIO(source)) as tree:
        files = {item.name[len(base):]: sha(tree.extractfile(item).read()) for item in tree
                 if item.isfile() and item.name.startswith(base)}
    require(files.get("InterVariable.woff2") == FONT and files.get("Inter-OFL.txt") == LICENSE,
            "Recheck and attribute the typeface before accepting it")
    base = "BOOT-INF/classes/static/console/"
    with ZipFile(BytesIO(jar)) as package:
        entries = [it for it in package.infolist() if not it.is_dir() and it.filename.startswith(base)]
        actual = {it.filename[len(base):]: sha(package.read(it)) for it in entries}
        require(actual == files and len(entries) == len(actual), "Console differs from source")
        libs = {it.filename.rsplit("/", 1)[1]: sha(package.read(it)) for it in package.infolist()
                if it.filename.startswith("BOOT-INF/lib/") and it.filename.endswith(".jar")}
    return files, libs


def dev_tools(install):
    raw = Path(__file__).with_name("package-lock.json").read_bytes()
    packages = json.loads(raw)["packages"]
    components = []
    for path, entry in packages.items():
        if not path:
            continue
        require(path.startswith("node_modules/") and ".." not in Path(path).parts, "Invalid lock path")
        package = (install / path / "package.json").read_bytes()
        meta = json.loads(package)
        name = path.split("node_modules/")[-1]
        require(meta["name"] == name and entry["version"] == meta["version"]
                and entry["license"] == meta["license"] and entry.get("integrity"),
                "Lockfile differs from installed metadata for " + name)
        components.append(dict(name=name, version=entry["version"], license=entry["license"],
                               manifest_sha256=sha(package)))
    return {"lock_sha256": sha(raw), "resolved_manifests": components}


def collect(inventory, install):
    bom = json.loads(inventory)
    old = json.loads((ROOT / f"docs/evidence/{OLD[:7]}-bom.json").read_bytes())
    metadata = bom["metadata"]
    image = APPS[CURRENT]
    source = archive(CURRENT)
    require(metadata["component"]["version"] == CURRENT and metadata["properties"] == [
        {"name": "verity:image", "value": image},
        {"name": "verity:archive_sha256", "value": sha(source)}], "Build identity mismatch")
    require(bom["components"] == old["components"], "Existing dependencies changed, reassess them")
    jar = output("docker", "run", "--pull=never", "--rm", "--network=none", "--read-only",
                 "--cap-drop=ALL", "--security-opt=no-new-privileges", "--entrypoint=cat", image, "/app/app.jar")
    require(metadata["component"]["hashes"] == [{"alg":"SHA-256", "content":sha(jar)}],
            "JAR differs from inventory")
    files, libs = console(jar, source)
    require(libs == {c["name"]: c["hashes"][0]["content"] for c in bom["components"]
                     if c["name"].endswith(".jar")}, "Nested JAR mismatch")
    return {"revision": CURRENT, "image": image, "archive_sha256": sha(source),
            "bom_sha256": sha(inventory), "jar_sha256": sha(jar),
            "comparison": OLD, "unchanged_inventory": len(bom["components"]),
            "nested_jars": len(libs), "console_sha256": files,
            "additional_runtime": [{"file": "InterVariable.woff2","version": "4.1",
                                    "license": "OFL-1.1", "notice": "Inter-OFL.txt"}],
            "verification_only": dev_tools(install)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bom", type=Path)
    parser.add_argument("install", type=Path, help="parent of the lab node_modules directory")
    args = parser.parse_args()
    print(json.dumps(collect(args.bom.read_bytes(), args.install), sort_keys=True, indent=2))
