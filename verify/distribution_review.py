"""Join signed-image package inventory with Debian and PostgreSQL security records offline."""
from collections import defaultdict
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1] / "docs/evidence"
PAIR = ROOT / "2026-12-14-service-pair"
SOURCES = {
    "deb": "https://security-tracker.debian.org/tracker/data/json",
    "18": "https://www.postgresql.org/support/security/18/",
    "19": "https://www.postgresql.org/support/security/19/",
}
# Exposure contexts are deliberately limited to the deployment under test.
CONTEXT = {
    "acl attr": "File metadata libraries. No financial API accepts file attributes.",
    "apt dpkg gnupg2": "Package installation and signing tools. No runtime package upload or install route.",
    "bzip2 tar": "Archive utilities and libraries. Review backup handling separately from API ingestion.",
    "coreutils dash diffutils util-linux shadow": "Operating system utilities. Container entry and maintenance can invoke utilities.",
    "cyrus-sasl2 openldap krb5 pam": "Authentication libraries. Local JDBC uses password authentication, not LDAP, GSS or PAM.",
    "gcc-14": "Compiler runtimes present. No compiler service in the deployment.",
    "glibc": "Process runtime and locale data used by PostgreSQL. Retain collation regression gate.",
    "gnutls28 libgcrypt20 openssl p11-kit": "Crypto or trust libraries. Library presence alone does not select a protocol or parser.",
    "libxml2 libxslt": "XML processing libraries. Source contracts are JSON and bounded CSV. SQL and tools are separate surfaces.",
    "llvm-toolchain-19": "PostgreSQL JIT package installed. Runtime loading cannot be excluded by a link inventory.",
    "ncurses": "Terminal and client tools. Include administrator sessions in review.",
    "perl": "Interpreter and modules present. Distribution wrapper and maintenance scripts remain in scope.",
    "sqlite3": "Library installed. Authoritative storage is PostgreSQL. Check indirect library consumers.",
    "systemd sysvinit": "Database container runs PostgreSQL, not a general host init service. Shared libraries still apply.",
    "bash": "Shell used by image initialization. No shell input provided through the financial contract.",
    "xz-utils": "Compression tools and libraries. Check archive provenance before restoration.",
    "libseccomp": "Container syscall policy and host runtime require independent assessment.",
}


def pg_rows(text, major):
    if "Security Information" not in text or "Affected" not in text or "Fixed" not in text:
        raise ValueError("unrecognized PostgreSQL security page")
    records = {}
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", text, re.S):
        if "CVE-" not in row:
            continue
        cells = [" ".join(unescape(re.sub("<[^>]*>", " ", cell)).split())
                 for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(cells) != 5:
            raise ValueError("review upstream table format")
        number = re.search(r"CVE-\d+-\d+", cells[0])[0]
        fixed = re.findall(r"\b" + major + r"\.\d+\b", cells[2])
        if len(fixed) != 1 or number in records:
            raise ValueError("review branch threshold " + number)
        records[number] = fixed[0]
    if major == "18" and not records:
        raise ValueError("missing security data")
    return records


def review(folder):
    raw = {k: (folder / ("qual-" + k)).read_bytes() for k in SOURCES}
    data = json.loads(raw["deb"])
    old = json.loads((ROOT / "debian-advisory-disposition.json").read_bytes())
    installed = {}
    links = defaultdict(set)
    plugins = []
    for line in (folder / "qual-inventory.tsv").read_text().splitlines():
        kind, *fields = line.split("\t")
        if kind == "package":
            if fields[0] in installed:
                raise ValueError("duplicate package")
            installed[fields[0]] = fields[1]
        elif kind == "link":
            links[fields[1].split(": ")[0]].add(fields[0])
        elif kind == "plugin":
            plugins.append(fields[0])
        elif kind != "absent":
            raise ValueError("unexpected inventory row")
    binaries = defaultdict(list)
    pgdg = []
    for line in (PAIR / "postgres.tsv").read_text().splitlines():
        name, version, source, revision = line.split("\t")
        if installed.pop(name, None) != version:
            raise ValueError("installed version drift " + name)
        item = dict(name=name, version=version, linked_from=sorted(links[name]))
        if "pgdg" in revision:
            pgdg.append(dict(**item, source=source, revision=revision))
        else:
            binaries[source, revision].append(item)
    if installed or len(pgdg) != 6 or not links or not plugins:
        raise ValueError("incomplete or changed inventory")
    known = {(r["source"], r["id"]): r["installed"] for r in old["records"] if not r["removed"]}
    records = []
    missing = []
    for (source, version), items in sorted(binaries.items()):
        if source not in data:
            missing.append(source)
        for identifier, issue in sorted(data.get(source, {}).items()):
            release = issue.get("releases", {}).get("trixie", {})
            key = (source, identifier)
            if key not in known and release.get("status") not in ("open", "undetermined"):
                continue
            if known.pop(key, version) != version:
                raise ValueError("source version drift")
            if release.get("status") not in ("open", "undetermined") or release.get("fixed_version"):
                raise ValueError("reassess changed advisory " + identifier)
            linked = sorted({exe for item in items for exe in item["linked_from"]})
            records.append(dict(source=source, installed=version, id=identifier,
                vendor="https://security-tracker.debian.org/tracker/" + identifier,
                suite=release["status"], urgency=release["urgency"],
                listed_versions=release["repositories"], next_point_update=release.get("next_point_update", False),
                disposition="INSUFFICIENT_EVIDENCE" if release["status"] == "undetermined" else "NO_TRIXIE_FIX_LISTED",
                linkage=linked, function_reachability="UNRESOLVED",
                reason=next(v for k, v in CONTEXT.items() if source in k.split())))
    if known:
        raise ValueError("missing previous records")
    upstream = {n: pg_rows(raw[n].decode(), n) for n in ("18", "19")}
    for package in pgdg:
        source = package["source"]
        if source == "postgresql-common":
            package["reference"] = "Debian sid fixed thresholds only. PGDG packaging equivalence unverified."
            package["status"] = "INSUFFICIENT_EVIDENCE"
            continue
        branch = source.split("-")[-1]
        minor = int(package["version"].split("-")[0].split(".")[1])
        if any(int(v.split(".")[1]) > minor for v in upstream[branch].values()):
            raise ValueError("newer upstream fix requires triage")
        package["status"] = "AT_OR_ABOVE_LISTED_FIXES" if upstream[branch] else "NO_BRANCH_ENTRIES"
    return dict(inputs={k: dict(url=v, sha256=sha256(raw[k]).hexdigest()) for k,v in SOURCES.items()},
                scope="No upstream affected lower bound inferred. Linkage is from ldd for five executables only. "
                      "Absent linkage does not exclude modules, scripts or tools. No runtime reachability claim.",
                pgdg=pgdg, fixed_by_branch=upstream,
                common_sid={k:v["releases"]["sid"].get("fixed_version") for k,v in data["postgresql-common"].items()},
                missing_tracker_sources=missing, binary_map={s:items for (s,_),items in binaries.items()},
                findings=records, grafana_plugin_manifests=sorted(plugins))


if __name__ == "__main__":
    output = review(Path(sys.argv[1]))
    Path(sys.argv[2]).write_bytes((json.dumps(output, indent=2, sort_keys=True) + "\n").encode())
