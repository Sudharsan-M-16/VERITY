"""Reconcile the patched PostgreSQL inventory with signed package policy and vendor releases.

Run verify/debian_candidates.sh once, capturing stdout and stderr separately. Then run
python -m verify.database_review <stdout> <stderr> --gpgv <path> > fresh.json
from the root. Append --v21 to both commands for the new persistent image.
Keep the old result. A changed package or advisory requires a new review.
"""
import argparse
import base64
from collections import Counter
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import gzip
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from verify import distribution_review as distribution
from verify import pgdg_review as pgdg

ROOT = distribution.ROOT
INVENTORY = distribution.PAIR / "postgres.tsv"
V21 = Path("docs/v21/postgres/postgres.tsv")
SHADOW = "1:4.17.5-0+deb13u1"
V21_RECORDS = {("sqlite3", "CVE-2026-152923"): "SQLite library"}
TRACKER = "https://security-tracker.debian.org/tracker/"
EVIDENCE = ROOT / "fa79a57-database-review.json"


def require(value, message):
    if not value:
        raise ValueError(message)


def record(name):
    return json.loads((ROOT / (name + ".json")).read_bytes())


def inventory(path=INVENTORY):
    rows = [line.split("\t") for line in path.read_text().splitlines()]
    require(len(rows) == len({r[0] for r in rows}), "duplicate database package")
    actual = {name: (binary, source, version) for name, binary, source, version in rows}
    if path == V21:
        expected = inventory()
        for name in ("login.defs", "passwd"):
            expected[name] = (SHADOW, "shadow", SHADOW)
        require(actual == expected, "review database inventory delta")
    return actual


def apt_policy(stdout, stderr, path=INVENTORY):
    # Compare all four dpkg fields with the selected image. apt-cache may fall
    # back to the installed revision when a package is no longer published.
    expected = {name: row for name, row in inventory(path).items() if "pgdg" not in row[2]}
    slots = {}
    for line in stdout.splitlines():
        name, binary, source, version, candidate, result = line.split("\t")
        require(expected.pop(name, None) == (binary, source, version), "image inventory drift: " + name)
        require(result == "SAME" and candidate == binary, "candidate needs assessment: " + name)
        slots[name] = candidate
    require(not expected and slots, "missing native policy rows")
    prior = record("f429cd5-debian-policy")
    candidates = prior["candidate_by_binary"]
    if path == V21:
        candidates.update({"login.defs": SHADOW, "passwd": SHADOW})
    require(slots == candidates, "policy or version changed")
    matches = re.findall(r"^([0-9a-f]{64})\s+/var/lib/apt/lists/(\S+_InRelease)$", stderr, re.M)
    indexes = {name: digest for digest, name in matches}
    require(len(matches) == len(indexes) and indexes.keys() == prior["indexes"].keys(), "index set differs")
    return dict(binaries=len(slots), newer=[], in_release=indexes,
                command="sh verify/debian_candidates.sh" + (" --v21" if path == V21 else ""),
                candidates="postgres.tsv (non-PGDG rows)" if path == V21 else "f429cd5-debian-policy.json#candidate_by_binary",
                note="Native APT and dpkg. SAME can include an installed-only version.")


def fetch(url):
    # No input from the application or its local configuration is transmitted.
    require(url in distribution.SOURCES.values() or url in {
        pgdg.KEY, pgdg.DIST + "InRelease", pgdg.DIST + "main/binary-amd64/Packages.gz",
        pgdg.DIST + "main/source/Sources.gz"},
            "unexpected metadata location")
    return subprocess.run(["curl", "-fsS", "--proto", "=https", "--max-time", "150",
                           "--max-filesize", "160000000", "--retry", "2", url],
                          stdout=subprocess.PIPE, check=True, timeout=480).stdout


def published_rank(version):
    # Only the forms shipped for these particular PGDG packages. Refuse
    # epochs, prereleases, other suites and future formats instead of guessing.
    match = re.fullmatch(r"(?:(\d+)\.(\d+)-)?(\d+)\.pgdg13\+(\d+)", version)
    require(match, "review PGDG version format " + version)
    return tuple(int(i) for i in match.groups() if i is not None)


PG_SCOPE = {
    "postgresql-18": "Server used by the API, workers, migration, restore and replication.",
    "postgresql-18-jit": "JIT module installed. Execution depends on PostgreSQL plans and settings.",
    "postgresql-client-18": "Command line clients and backup utilities used in administration and drills.",
    "libpq5": "Branch 19 client library linked by psql, pg_dump, pg_restore and pg_basebackup. The server remains 18.",
    "postgresql-client-common": "Client wrappers present. Common source history applies to packaging.",
    "postgresql-common": "Cluster management helpers present. Common source history applies to packaging.",
}


def signed_index(gpgv):
    key = fetch(pgdg.KEY).replace(b"\r", b"")
    raw = fetch(pgdg.DIST + "InRelease")
    with TemporaryDirectory(prefix="verity-pgdg-") as work:
        directory = Path(work)
        directory.joinpath("archive.gpg").write_bytes(base64.b64decode(key.split(b"\n\n", 1)[1].split(b"\n=")[0]))
        directory.joinpath("InRelease").write_bytes(raw)
        signed = subprocess.run([gpgv, "--keyring", "./archive.gpg", "--status-fd", "1", "InRelease"],
                                cwd=work, capture_output=True, check=True, text=True).stdout
    require(re.search(r"^\[GNUPG:\] VALIDSIG " + pgdg.FINGERPRINT + " ", signed, re.M), "unexpected PGDG signer")
    text = raw.decode()
    issued = parsedate_to_datetime(pgdg.field(text, "Date"))
    require(pgdg.field(text, "Suite") == "trixie-pgdg" and
            timedelta(minutes=-10) <= datetime.now(timezone.utc) - issued <= timedelta(days=7),
            "unexpected PGDG suite or date")
    listing = text.split("\nSHA256:\n", 1)[1].split("\nSHA512:", 1)[0]
    return listing, dict(url=pgdg.DIST + "InRelease", date=issued.isoformat(), sha256=sha256(raw).hexdigest(),
                         signer=pgdg.FINGERPRINT, key=pgdg.KEY, artifacts={})


def pg_release(gpgv, baseline):
    prior = record("pgdg-review")
    # The prior review authenticated the common source changelog and the two
    # common binary packages. Require the same source and binaries today.
    listing, meta = signed_index(gpgv)
    relative = "main/binary-amd64/Packages.gz"
    raw = fetch(pgdg.DIST + relative)
    meta["artifacts"][relative] = pgdg.checked(raw, listing, relative)
    sources = "main/source/Sources.gz"
    source_raw = fetch(pgdg.DIST + sources)
    meta["artifacts"][sources] = pgdg.checked(source_raw, listing, sources)
    common = prior["binaries"]["postgresql-common"]["version"]
    source, = [s for s in gzip.decompress(source_raw).decode().split("\n\n")
               if s.startswith("Package: postgresql-common\n") and pgdg.field(s, "Version") == common]
    path = pgdg.field(source, "Directory") + "/postgresql-common_" + common + ".tar.xz"
    digest = prior["artifacts"][path]
    require(re.search(r"^ +" + digest + r" +\d+ +" + re.escape(path.split("/")[-1]) + "$", source, re.M),
            "PGDG common tarball changed, rerun verify.pgdg_review")
    meta["artifacts"][path] = digest
    packages = gzip.decompress(raw).decode().split("\n\n")
    rows = {}
    for binary, (installed, source, revision) in inventory().items():
        if "pgdg" not in revision:
            continue
        name = binary.split(":")[0]
        available = {pgdg.field(p, "Version"): p for p in packages if p.startswith("Package: " + name + "\n")}
        rank = published_rank(installed)
        require(installed in available and all(len(published_rank(v)) == len(rank) and published_rank(v) <= rank
                                              for v in available), "review new PGDG candidate: " + binary)
        entry = available[installed]
        filename = pgdg.field(entry, "Filename")
        digest = pgdg.field(entry, "SHA256")
        require(prior["artifacts"].get(filename) == digest, "review PGDG binary: " + binary)
        require(pgdg.field(entry, "Architecture") in ("amd64", "all"), "unexpected PGDG architecture")
        rows[name] = dict(binary=binary, source=source, installed=installed, revision=revision,
                          available=sorted(available, key=published_rank), sha256=digest,
                          status=baseline_status(source), usage=PG_SCOPE[name])
    require(rows.keys() == PG_SCOPE.keys(), "incomplete PGDG inventory")
    branches = {}
    for major in ("18", "19"):
        url = distribution.SOURCES[major]
        page = fetch(url)
        thresholds = distribution.pg_rows(page.decode(), major)
        require(thresholds == baseline["fixed_by_branch"][major], "upstream branch table changed: " + major)
        latest = max((int(v.split(".")[1]) for v in thresholds.values()), default=None)
        for row in rows.values():
            if row["source"] == "postgresql-" + major and latest is not None:
                require(int(row["revision"].split("-")[0].split(".")[1]) >= latest,
                        "upstream PGDG fix not yet present")
        branches[major] = dict(url=url, sha256=sha256(page).hexdigest(), records=len(thresholds),
                               highest_listed_fix=major + "." + str(latest) if latest is not None else None)
    return dict(index=meta, packages=rows, fixes=prior["fixes"], upstream=branches)


def baseline_status(source):
    return {"postgresql-18": "LISTED_FIX_THRESHOLDS_MET",
            "postgresql-19": "NO_BRANCH_ENTRIES_UNRESOLVED",
            "postgresql-common": "THREE_FIXES_IN_SIGNED_HISTORY"}[source]


# Short reviewer annotations keyed by vendor ID. Reordering the feed cannot
# relabel findings. Descriptions can cover other builds of the source package.
FEATURES = {
    "2010-4756": "glob", "2011-3374": "apt-key", "2011-3389": "legacy TLS",
    "2011-4116": "File::Temp", "2013-4392": "file permissions", "2015-3276": "LDAP TLS options",
    "2015-9019": "EXSLT random", "2017-14159": "slapd", "2017-17740": "slapd modules",
    "2017-18018": "chown and chgrp", "2018-20796": "regex", "2018-5709": "Kerberos database",
    "2018-6829": "ElGamal", "2019-1010022": "stack guard", "2019-1010023": "ELF remapping",
    "2019-1010024": "runtime layout", "2019-1010025": "heap layout", "2019-9192": "regex",
    "2020-15719": "LDAP certificates", "2021-45346": "SQL engine", "2022-0563": "chfn/chsh",
    "2022-3219": "public key handling", "2023-31437": "sealed journal", "2023-31438": "sealed journal",
    "2023-31439": "sealed journal", "2024-2236": "RSA", "2024-26458": "RPC",
    "2024-26461": "GSSAPI", "2024-56433": "subordinate IDs", "2024-7883": "ARM Cortex-M CMSE",
    "2025-10911": "XSL node handling", "2025-11731": "EXSLT functions", "2025-5278": "sort",
    "2025-6141": "ncurses utilities", "2025-68972": "cleartext signatures", "2025-69720": "infocmp",
    "2025-70873": "ZIP extension", "2025-8941": "PAM namespace",
    "2005-2541": "archive permissions", "2007-5686": "login history",
    "2026-102010": "C++ priority queue", "2026-102473": "shell glob", "2026-102474": "shell printf",
    "2026-105712": "gpgtar", "2026-107161": "SASL DIGEST", "2026-107708": "Kerberos KDC",
    "2026-107778": "Kerberos credentials", "2026-114690": "parallel algorithms",
    "2026-114691": "C++ element storage", "2026-115455": "wide bitset input",
    "2026-115456": "C++ string processing", "2026-11979": "xmlcatalog",
    "2026-119371": "SQL expression depth", "2026-119372": "FTS3/4", "2026-119373": "FTS5 merge",
    "2026-119374": "FTS5 deletion", "2026-119375": "SQLite memory", "2026-119376": "SQL collation",
    "2026-119377": "SQL name lookup", "2026-119378": "R-tree", "2026-119379": "session extension",
    "2026-119586": "SQLite shell", "2026-119591": "view optimizer", "2026-121481": "EVP encoding",
    "2026-125709": "C++ file streams", "2026-127039": "TLS certificate state",
    "2026-127040": "RSA-PSK", "2026-127231": "certificate constraints", "2026-129483": "SASL SRP",
    "2026-13573": "LLVM StringMap", "2026-13574": "LLVM relocation", "2026-13757": "token RPC",
    "2026-137067": "XML validation", "2026-137068": "XML parsing", "2026-137069": "XML reader setup",
    "2026-137072": "XML parsing", "2026-137073": "XML walker", "2026-137074": "XML reader",
    "2026-137075": "XML buffer", "2026-137082": "XML start tag", "2026-137898": "PAM econf",
    "2026-145112": "regex", "2026-145576": "ZIP extension", "2026-145577": "SQL transfer",
    "2026-145754": "less terminal output, upstream before 713", "2026-146837": "locale catalog",
    "2026-146838": "CP1255 conversion", "2026-148636": "CPAN YAML", "2026-148716": "resolver",
    "2026-15059": "systemd-oomd", "2026-151128": "Perl Module::Load before 0.40",
    "2026-151129": "Perl Module::Load 0.22 to before 0.40", "2026-15534": "Perl regex",
    "2026-16742": "systemd-homed", "2026-18477": "incremental tar", "2026-18508": "tar extraction",
    "2026-18938": "token RPC", "2026-22185": "LMDB", "2026-24882": "tpm2daemon",
    "2026-3184": "login", "2026-40558": "Net::FTP", "2026-42250": "bzip2recover",
    "2026-50812": "session extension", "2026-50813": "SQLite library", "2026-53910": "diff3",
    "2026-54369": "path ACL", "2026-54370": "ACL updates", "2026-54371": "getfattr and setfattr",
    "2026-54411": "PAM userdb", "2026-56391": "uniq", "2026-56392": "unexpand",
    "2026-5704": "tar extraction", "2026-57062": "GPG CMS", "2026-67693": "X.509 extensions",
    "2026-74860": "XML Python bindings", "2026-76642": "mount helper", "2026-76781": "XML catalog",
    "2026-78408": "nsenter", "2026-78409": "mount subdirectory", "2026-78410": "bind mounts",
    "2026-82560": "Pod::Text", "2026-86138": "XML qualified names", "2026-86140": "XML validation",
    "2026-86141": "XML regex", "2026-86142": "XPointer", "2026-86143": "XML output",
    "2026-86144": "XInclude", "2026-88647": "X.509 names", "2026-88648": "X.509 otherName",
    "2026-91094": "source unpack", "2026-95184": "certificate subtrees", "2026-95210": "X.509 key usage",
    "2026-9538": "Perl Archive::Tar", "2026-95619": "aligned allocation", "2026-95690": "DTLS",
    "2026-6653": "XML internal subset",
}

# A mitigation for every source, limited to the supported paths.
PRECAUTIONS = {
    "apt dpkg gnupg2": "Install only through signed repositories in an isolated build. Keep the deployed image fixed.",
    "acl attr bash coreutils dash diffutils shadow util-linux systemd sysvinit":
        "Keep the data and setup paths under operator control. Allow no unrelated files or shell work in the database container.",
    "cyrus-sasl2 krb5 openldap pam": "Restrict database login to the configured methods. Reassess any directory or PAM integration.",
    "glibc gcc-14 llvm-toolchain-19": "Keep database settings and locale fixed. Requalify indexing, JIT and recovery after updates.",
    "gnutls28 libgcrypt20 openssl p11-kit": "Restrict trust stores and protocol settings to deployment inputs. Review indirect library users.",
    "libxml2 libxslt sqlite3": "Restrict SQL and extension loading to the reviewed database workflows. Keep alternate file importers disabled.",
    "libseccomp": "Keep runtime isolation enabled. Check the host runtime and its policy independently.",
    "bzip2 tar xz-utils": "Validate backup origin and digest before restoring into an isolated cluster.",
    "less ncurses": "Disable interactive paging for database diagnostics. Keep raw terminal control sequences out of reports.",
    "perl": "Use only fixed, packaged maintenance scripts and modules. Do not load modules from operator data.",
}

# Directly rechecked on the stopped database from the full regression.
DIRECT = {
    "CVE-2026-145754": "/usr/bin/less",
    "CVE-2026-151128": "/usr/share/perl/5.40.1/Module/Load.pm",
    "CVE-2026-151129": "/usr/share/perl/5.40.1/Module/Load.pm",
}


# New source records after the retained fa79a57 comparison. Keep the old
# registry intact. Only the explicitly reviewed source/ID pairs may enter.
# These are package observations on the pinned database image, never a
# conclusion that a function is invoked or that a package is unaffected.
PRODUCT_RECORDS = {
    ("krb5", "CVE-2026-131917"): "kadmind password service",
    ("krb5", "CVE-2026-131918"): "KDC ticket-granting policy",
    ("krb5", "CVE-2026-137717"): "KDC request processing",
    ("krb5", "CVE-2026-138338"): "KDC lockout accounting",
    ("krb5", "CVE-2026-144713"): "cross-realm authentication",
    ("krb5", "CVE-2026-144714"): "KDC principal handling",
    ("krb5", "CVE-2026-144716"): "kadmind incremental propagation",
    ("perl", "CVE-2026-139841"): "File::Path make_path",
    ("perl", "CVE-2026-139842"): "File::Path make_path",
    ("perl", "CVE-2026-139843"): "File::Path remove_tree",
    ("perl", "CVE-2026-139845"): "File::Path remove_tree",
}


def exposure(identifier, source, linked, programs):
    if identifier in programs:
        require(programs[identifier]["source"] == source, "program identity differs")
        return "NAMED_PROGRAM_ABSENT"
    if (source, identifier) in PRODUCT_RECORDS and source == "perl":
        return "FILE_PRESENT_USE_UNCONFIRMED"
    if identifier in DIRECT:
        return "FILE_PRESENT_USE_UNCONFIRMED"
    if identifier == "CVE-2024-7883":
        return "NO_ARM_TARGET_IN_AMD64_FIXTURE"
    if identifier in ("CVE-2026-107161", "CVE-2026-129483", "CVE-2026-95690", "CVE-2026-107708"):
        return "PROTOCOL_OR_SERVICE_NOT_CONFIGURED"
    return "LINKED_SOURCE_ONLY" if linked else "INDIRECT_USE_UNVERIFIED"


def debian(raw, baseline, path=INVENTORY):
    tracker = json.loads(raw)
    old = {(r["source"], r["id"]) for r in baseline["findings"]}
    reviewed = PRODUCT_RECORDS | V21_RECORDS if path == V21 else PRODUCT_RECORDS
    expected = old | {("less" if "145754" in i else "perl", i) for i in DIRECT} | reviewed.keys()
    available = {(s, v) for binary, s, v in inventory(path).values() if "pgdg" not in v}
    if path == V21:
        fixed = tracker["shadow"]["CVE-2026-150246"]["releases"]["trixie"]
        require(fixed["status"] == "resolved" and fixed["fixed_version"] == SHADOW, "review shadow update")
    programs = record("database-programs")["checks"]
    absent, groups, examined = [], {}, set()
    for source, version in sorted(available):
        if source not in tracker:
            absent.append(source)
        issues = {}
        items = baseline["binary_map"][source]
        linked = sorted({exe for item in items for exe in item["linked_from"]})
        for key, issue in sorted(tracker.get(source, {}).items()):
            release = issue.get("releases", {}).get("trixie", {})
            if release.get("status") not in ("open", "undetermined"):
                continue
            require(not release.get("fixed_version"), "new fixed threshold: " + key)
            require(version in release["repositories"].values(), "review distribution revision: " + source)
            require((source, key) in expected, f"new tracker record for review: {source} {key}")
            if (source, key) in reviewed:
                feature = reviewed[source, key]
            elif key.startswith("TEMP-"):
                require((source, key) in old, "new temporary record: " + key)
                feature = "Debian temporary record, no upstream CVE label"
            else:
                feature = FEATURES[key.removeprefix("CVE-")]
            row = dict(feature=feature, trixie=release["status"], evidence=exposure(key, source, linked, programs))
            if release.get("next_point_update"):
                row["next_point_update"] = True
            sid = issue["releases"].get("sid", {}).get("fixed_version")
            if sid:
                row["sid_only"] = sid
            if key in programs:
                row["absent"] = programs[key]["program"]
            if key in DIRECT:
                row["path"] = DIRECT[key]
            issues[key] = row
            examined.add((source, key))
        if issues:
            context = next((s for sources, s in distribution.CONTEXT.items() if source in sources.split()),
                           "Pager installed. Noninteractive JDBC and batch psql have no intended interactive page display.")
            mitigation, = [m for names, m in PRECAUTIONS.items() if source in names.split()]
            binaries = {item["name"]: item["version"] for item in items}
            if path == V21 and source == "shadow":
                binaries = {name: SHADOW for name in binaries}
            groups[source] = dict(revision=version, binaries=binaries,
                                  linked_from=linked, context=context, mitigation=mitigation, findings=issues)
    require(expected == examined, "tracker coverage changed")
    require(absent == baseline["missing_tracker_sources"], "absent sources changed")
    return groups, absent


def review(raw, pg, policy, path=INVENTORY):
    groups, absent = debian(raw, record("distribution-review"), path)
    issues = [i for g in groups.values() for i in g["findings"].values()]
    return dict(checked=datetime.now(timezone.utc).isoformat(),
                image=path.with_suffix(".id").read_text().strip(),
                inventory_sha256=sha256(path.read_bytes()).hexdigest(),
                tracker=dict(url=distribution.SOURCES["deb"], sha256=sha256(raw).hexdigest()),
                policy=policy, pgdg=pg, sources=groups, absent_tracker_sources=absent,
                status_counts=dict(Counter(i["trixie"] for i in issues)),
                coverage=dict(Counter(i["evidence"] for i in issues)),
                disposition="UPSTREAM_BLOCKED for newer signed packages. No fixed trixie threshold in these rows. "
                            "A missing source, undetermined row or unmatched branch remains unresolved. "
                            "Source matches, file presence and linkage do not establish runtime execution. "
                            "Keep the isolated synthetic fixture and reassess before deployment.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stdout", type=Path)
    cli.add_argument("stderr", type=Path)
    cli.add_argument("--gpgv", default="gpgv")
    cli.add_argument("--v21", action="store_true")
    args = cli.parse_args()
    path = V21 if args.v21 else INVENTORY
    policy = apt_policy(args.stdout.read_text(), args.stderr.read_bytes().decode(errors="replace"), path)
    result = review(fetch(distribution.SOURCES["deb"]), pg_release(args.gpgv, record("distribution-review")), policy, path)
    print(json.dumps(result, indent=2, sort_keys=True))
