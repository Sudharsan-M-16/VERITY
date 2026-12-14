"""Authenticate PGDG index metadata and verify common-package source history. No installation."""
import base64
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from urllib.request import urlopen

ROOT = "https://apt.postgresql.org/pub/repos/apt/"
DIST = ROOT + "dists/trixie-pgdg/"
KEY = "https://www.postgresql.org/media/keys/ACCC4CF8.asc"
FINGERPRINT = "B97B0AFCAA1A47F044F244A07FCC7D46ACCC4CF8"


def fetch(url):
    with urlopen(url, timeout=30) as r:
        data = r.read(16000001)
    if len(data) > 16000000:
        raise ValueError("review download bound")
    return data


def checked(raw, listing, path):
    digest = sha256(raw).hexdigest()
    if not re.search(r"^ +" + digest + r" +" + str(len(raw)) + " +" + re.escape(path) + "$", listing, re.M):
        raise ValueError("unverified file " + path)
    return digest


def field(record, name):
    match = re.search("^" + name + ": (.+)$", record, re.M)
    if not match:
        raise ValueError("missing " + name)
    return match[1]


def release(gpgv):
    raw = fetch(DIST + "InRelease")
    armor = fetch(KEY).replace(b"\r", b"")
    with TemporaryDirectory() as folder:
        wd = Path(folder)
        (wd / "repo.gpg").write_bytes(base64.b64decode(armor.split(b"\n\n", 1)[1].split(b"\n=")[0]))
        (wd / "InRelease").write_bytes(raw)
        result = subprocess.run([gpgv, "--keyring", "./repo.gpg", "--status-fd", "1", "InRelease"],
                                cwd=wd, check=True, capture_output=True, text=True)
        if not re.search(r"^\[GNUPG:\] VALIDSIG " + FINGERPRINT + " ", result.stdout, re.M):
            raise ValueError("unexpected PGDG signer")
    text = raw.decode()
    date = parsedate_to_datetime(field(text, "Date"))
    if field(text, "Suite") != "trixie-pgdg" or not (
            timedelta(minutes=-10) <= datetime.now(timezone.utc) - date <= timedelta(days=7)):
        raise ValueError("review signed suite and freshness")
    return text, dict(index=DIST, date=date.isoformat(), sha256=sha256(raw).hexdigest(),
                      signer=FINGERPRINT, key=KEY, artifacts={})


def review(gpgv):
    listing, evidence = release(gpgv)
    hashes = evidence["artifacts"]

    def index(path):
        data = fetch(DIST + path)
        hashes[path] = checked(data, listing.split("\nSHA256:\n", 1)[1].split("\nSHA512:", 1)[0], path)
        return gzip.decompress(data).decode().split("\n\n")

    packages = index("main/binary-amd64/Packages.gz")
    sources = index("main/source/Sources.gz")
    baseline = json.loads(Path("docs/evidence/distribution-review.json").read_bytes())
    evidence["binaries"] = {}
    for row in baseline["pgdg"]:
        name = row["name"].split(":")[0]
        published = {field(p, "Version"): p for p in packages if p.startswith("Package: " + name + "\n")}
        record = published[row["version"]]
        path = field(record, "Filename")
        hashes[path] = field(record, "SHA256")
        evidence["binaries"][name] = dict(version=row["version"], listed=list(published), path=path)
        if row["source"] == "postgresql-common":
            data = fetch(ROOT + path.replace("+", "%2B"))
            if sha256(data).hexdigest() != hashes[path] or len(data) != int(field(record, "Size")):
                raise ValueError("binary mismatch")
    version = evidence["binaries"]["postgresql-common"]["version"]
    record, = [p for p in sources if p.startswith("Package: postgresql-common\n") and field(p, "Version") == version]
    name = f"postgresql-common_{version}.tar.xz"
    path = field(record, "Directory") + "/" + name
    data = fetch(ROOT + path.replace("+", "%2B"))
    hashes[path] = checked(data, record, name)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        entry, = [r for r in tar if r.name.endswith("/debian/changelog") and r.isfile()]
        text = tar.extractfile(entry).read().decode()
    if not text.startswith(f"postgresql-common ({version})") or "No source changes." not in text.split("\n -- ", 1)[0]:
        raise ValueError("rebuild declaration changed")
    history = {k: body for k, body in re.findall(r"^postgresql-common \(([^)]+)\)(.*?)(?=^postgresql-common |\Z)",
                                                 text, re.M | re.S)}
    evidence["fixes"] = {}
    for cve, fixed in baseline["common_sid"].items():
        if cve not in history[fixed] or list(history).index(version) >= list(history).index(fixed):
            raise ValueError("missing historical fix")
        evidence["fixes"][cve] = dict(fixed=fixed, mentioned=[v for v, s in history.items() if cve in s],
                                      disposition="FIX_RECORDED_IN_SOURCE_HISTORY")
    return evidence


if __name__ == "__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(review(sys.argv[2]), indent=2) + "\n").encode())
