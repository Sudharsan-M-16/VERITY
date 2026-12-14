"""Read pinned public Action files as data. No code execution or workflow dispatch."""
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.request import urlopen


def fetch(url):
    with urlopen(url, timeout=20) as response:
        data = response.read(32 * 1024 * 1024)
    if not data or len(data) >= 32 * 1024 * 1024:
        raise ValueError("unexpected artifact size")
    return data


def inventory():
    result = {}
    for workflow in sorted(Path(".github/workflows").glob("*.yml")):
        for line in workflow.read_text().splitlines():
            if "uses:" not in line or "uses: ./" in line:
                continue
            match = re.fullmatch(r"\s*-?\s*uses: (actions/[\w-]+)@([\da-f]{40}) # (v[\d.]+)", line)
            if not match:
                raise ValueError("inspect workflow syntax")
            name, sha, release = match.groups()
            if sha not in result:
                tag = json.loads(fetch(f"https://api.github.com/repos/{name}/git/ref/tags/{release}"))
                if tag["object"]["type"] != "commit" or tag["object"]["sha"] != sha:
                    raise ValueError("tag and pin differ")
                url = f"https://raw.githubusercontent.com/{name}/{sha}/"
                action = fetch(url + "action.yml")
                scripts = re.findall(r"^\s*(?:main|post|pre): ['\"]?(dist/[\w/.-]+\.js)", action.decode(), re.M)
                if not scripts:
                    raise ValueError("no bundled scripts")
                files = {"action.yml": action}
                for filename in sorted({"package.json", "package-lock.json", "LICENSE", *scripts}):
                    files[filename] = fetch(url + filename)
                package = json.loads(files["package.json"])
                deps = json.loads(files["package-lock.json"])["packages"]
                result[sha] = dict(name=name, release=release, declared_version=package["version"],
                    license=package["license"], workflows=[], source=url,
                    hashes={k: hashlib.sha256(v).hexdigest() for k,v in files.items()},
                    runtime_lock_entries={k: {f:v.get(f) for f in ("version", "license", "integrity")}
                                          for k,v in deps.items() if k and not v.get("dev")})
            result[sha]["workflows"].append(workflow.name)
    return result


if __name__ == "__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(inventory(), sort_keys=True, indent=2) + "\n").encode())
