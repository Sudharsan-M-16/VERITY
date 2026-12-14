"""Compare published action bundles with integrity-checked npm sources without running either."""
import base64
from hashlib import sha256, sha512
import io
import json
from pathlib import Path
import re
import sys
import tarfile
from urllib.request import urlopen


BASE = Path("docs/evidence")


def download(url):
    with urlopen(url, timeout=25) as resp:
        data = resp.read(16_000_001)
    if len(data) > 16_000_000:
        raise ValueError("review artifact size")
    return data


def windows(data):
    lines = [line.strip() for line in data.splitlines() if line.strip() and
             not line.strip().startswith((b"//", b"/*", b"*"))]
    for i in range(len(lines) - 3):
        block = b"\n".join(lines[i:i+4])
        if len(block) >= 160:
            yield sha256(block).hexdigest()


def literals(data):
    # Long diagnostics can survive transformations of identifiers and whitespace.
    for token in re.findall(rb"""["'`]([^"'`\r\n]{48,300})["'`]""", data):
        if token.count(b" ") >= 4 and token.strip() == token:
            yield sha256(token).hexdigest()


def sources(name, lock):
    version = lock["version"]
    if not re.fullmatch("[a-z0-9-]+", name) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("review package identifier")
    url = f"https://registry.npmjs.org/{name}/-/{name}-{version}.tgz"
    data = download(url)
    if "sha512-" + base64.b64encode(sha512(data).digest()).decode() != lock["integrity"]:
        raise ValueError("npm integrity mismatch")
    fingerprints = {}
    strings = {}
    notices = {}
    size = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r|gz") as archive:
        for member in archive:
            if not member.isfile():
                continue
            size += member.size
            if size > 32_000_000:
                raise ValueError("review expanded size")
            content = archive.extractfile(member).read()
            if member.name.endswith((".js", ".cjs", ".mjs")):
                for token in literals(content):
                    strings.setdefault(token, member.name)
                for token in windows(content):
                    fingerprints.setdefault(token, member.name)
            if Path(member.name).name.lower().startswith(("license", "notice")):
                notices[member.name] = sha256(content).hexdigest()
    return url, notices, fingerprints, strings


def run():
    actions = json.loads((BASE / "actions-inventory.json").read_bytes())
    findings = json.loads((BASE / "component-dispositions.json").read_bytes())
    report = []
    for revision, action in actions.items():
        bundles = {}
        for path, expected in action["hashes"].items():
            if path.startswith("dist/") and path.endswith(".js"):
                data = download(action["source"] + path)
                if sha256(data).hexdigest() != expected:
                    raise ValueError("action bundle changed")
                bundles[path] = set(windows(data)), set(literals(data))
        for path, lock in action["runtime_lock_entries"].items():
            name = path.split("node_modules/")[-1]
            ids = [r["id"] for r in findings if (r["name"], r["version"]) == (name, lock["version"])]
            if not ids:
                continue
            url, notices, fingerprints, strings = sources(name, lock)
            evidence = {}
            for entry, (tokens, texts) in bundles.items():
                shared = sorted(texts.intersection(strings))
                common = sorted(tokens.intersection(fingerprints))
                evidence[entry] = dict(count=len(common), files=sorted({fingerprints[k] for k in common}),
                                       examples=common[:3], shared_strings=len(shared),
                                       string_examples=shared[:3])
            report.append(dict(revision=revision, npm=url, license=lock["license"], notices=notices,
                               advisories=ids, source_windows=len(fingerprints), matches=evidence))
    return report


if __name__ == "__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(run(), indent=2) + "\n").encode())
