"""Check narrowly scoped component exclusions against the exact database image."""
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "docs/evidence"
# Match the Debian record's named program, never exclude its library family.
PROGRAMS = {
    "CVE-2017-14159": ("openldap", "slapd"),
    "CVE-2017-17740": ("openldap", "slapd"),
    "CVE-2026-119586": ("sqlite3", "sqlite3"),
    "CVE-2026-15059": ("systemd", "systemd-oomd"),
    "CVE-2026-16742": ("systemd", "systemd-homed"),
    "CVE-2026-105712": ("gnupg2", "gpgtar"),
    "CVE-2026-24882": ("gnupg2", "tpm2daemon"),
}


def classify(paths, findings):
    names = {Path(p).name for p in paths}
    if not {"postgres", "gpgsm", "libsqlite3.so.0", "chsh"} <= names:
        raise ValueError("missing filesystem controls")
    result = {}
    for advisory, (source, program) in PROGRAMS.items():
        if sum(f["id"] == advisory and f["source"] == source for f in findings) != 1:
            raise ValueError("unexpected Debian mapping for " + advisory)
        result[advisory] = dict(source=source, program=program,
                                status="REVIEW_REQUIRED" if program in names else "NAMED_PROGRAM_ABSENT")
    return result


def main():
    image = json.loads((ROOT / "f429cd5-debian-policy.json").read_bytes())["image"]
    findings = json.loads((ROOT / "distribution-review.json").read_bytes())["findings"]
    raw = subprocess.check_output([
        "docker", "run", "--pull=never", "--network", "none", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--entrypoint",
        "/usr/bin/find", image, "/usr", "/opt", "/etc", "-print0"])
    if not raw.endswith(b"\0"):
        raise ValueError("incomplete path stream")
    paths = sorted(raw[:-1].decode().split("\0"))
    print(json.dumps(dict(image=image, roots=["/usr", "/opt", "/etc"], count=len(paths),
                          sha256=hashlib.sha256("\0".join(paths).encode()).hexdigest(),
                          checks=classify(paths, findings)), indent=2))


if __name__ == "__main__":
    main()
