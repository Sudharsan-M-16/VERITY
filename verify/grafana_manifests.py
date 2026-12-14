"""Relate bundled Grafana manifests to the observed plugin API on a pinned image."""
import json
from pathlib import Path
import re
import subprocess

BASE = Path(__file__).resolve().parents[1] / "docs/evidence"


def reconcile(image, observed, paths):
    root = "/usr/share/grafana/public/app/plugins/"
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise ValueError("expected immutable Grafana image")
    if not paths or any(not p.startswith(root) or ".." in Path(p).parts
                        or not p.endswith("/plugin.json") for p in paths):
        raise ValueError("unexpected manifest path")
    raw = subprocess.check_output([
        "docker", "run", "--network", "none", "--pull=never", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--entrypoint", "/bin/cat", image, *paths]).decode()
    plugins = {p["id"]: p for p in observed}
    if len(plugins) != len(observed) or not plugins:
        raise ValueError("empty or duplicate plugin response")
    decoder = json.JSONDecoder()
    matches = {}
    for path in paths:
        obj, end = decoder.raw_decode(raw.lstrip())
        raw = raw.lstrip()[end:]
        identifier = obj["id"]
        if identifier in plugins and obj["type"] != plugins[identifier]["type"]:
            raise ValueError("different live plugin type for " + identifier)
        matches.setdefault(identifier, []).append(path[len(root):])
    if raw.strip() or plugins.keys() - matches.keys():
        raise ValueError("unmatched API entries or extra data: " + str(plugins.keys() - matches.keys()))
    return {name: dict(files=files, enabled=plugins[name]["enabled"] if name in plugins else None)
            for name, files in sorted(matches.items())}


if __name__ == "__main__":
    fixtures = json.loads((BASE / "89dbb39-monitoring.json").read_bytes())
    paths = json.loads((BASE / "distribution-review.json").read_bytes())["grafana_plugin_manifests"]
    reports = [reconcile(row["images"]["grafana"], row["plugins"], paths) for row in fixtures.values()]
    if len(reports) != 2 or reports[0] != reports[1]:
        raise ValueError("monitoring profiles differ")
    print(json.dumps(reports[0], indent=2))
