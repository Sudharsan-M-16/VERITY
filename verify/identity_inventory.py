"""Inspect packaged identity libraries without unpacking configuration or starting the service."""
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from zipfile import ZipFile


def inspect_jar(data):
    with ZipFile(io.BytesIO(data)) as archive:
        metadata = []
        notices = {}
        for member in archive.namelist():
            if member.startswith("META-INF/maven/") and member.endswith("/pom.properties"):
                fields = dict(re.findall(r"^(groupId|artifactId|version)=(.+)$",
                                         archive.read(member).decode("latin1").replace("\r", ""), re.M))
                if len(fields) == 3:
                    metadata.append(fields)
            if re.fullmatch(r"(META-INF/)?(NOTICE|LICENSE|COPYING)(\.[^/]*)?", member, re.I):
                notices[member] = sha256(archive.read(member)).hexdigest()
        return dict(sha256=sha256(data).hexdigest(), maven=metadata, notices=notices)


def inventory(node):
    if not re.fullmatch("verity-console-[0-9a-f]{10}-idp-1", node):
        raise ValueError("expected staging fixture")
    image = subprocess.check_output(["docker", "inspect", "--format", "{{.Config.Image}}", node], text=True).strip()
    if not re.fullmatch(r"quay.io/keycloak/keycloak:[0-9.]+@sha256:[a-f0-9]{64}", image) or (
            "image: " + image) not in Path("scripts/verify-console.ps1").read_text():
        raise ValueError("fixture does not match the image pin")
    # A stopped staging container may have stale bind mounts. Inspect a fresh,
    # never-started container of its exact image instead, without any mounts.
    pinned = subprocess.check_output(["docker", "inspect", "--format", "{{.Image}}", node], text=True).strip()
    return inventory_image(image, pinned)


def inventory_image(image, pinned):
    if (not re.fullmatch(r"quay\.io/keycloak/keycloak:[0-9.]+@sha256:[a-f0-9]{64}", image)
            or pinned != image.split("@")[1]):
        raise ValueError("unexpected running image identity")
    clean = subprocess.check_output(["docker", "create", "--pull=never", "--network=none",
                                     "--read-only", "--label", "verity.audit=identity", pinned], text=True).strip()
    print("Retained unstarted inventory container", clean, file=sys.stderr)
    libraries = {}
    with subprocess.Popen(["docker", "cp", clean + ":/opt/keycloak/lib", "-"], stdout=subprocess.PIPE) as proc:
        with tarfile.open(fileobj=proc.stdout, mode="r|*") as files:
            for member in files:
                if not member.isfile() or not member.name.endswith(".jar"):
                    continue
                if member.name in libraries or member.size > 128 * 1024 * 1024:
                    raise ValueError("unexpected library entry")
                libraries[member.name] = inspect_jar(files.extractfile(member).read())
        proc.stdout.read()
    if proc.returncode or not libraries:
        raise ValueError("incomplete library export")
    return dict(image=image, scope="Regular JAR files under /opt/keycloak/lib only. Embedded metadata may include shaded artifacts.",
                libraries=libraries)


if __name__ == "__main__":
    if sys.argv[1] == "--v21":
        from scripts.site_config import KC21
        digest = subprocess.check_output(
            ["docker", "image", "inspect", "--format", "{{.Id}}", KC21], text=True).strip()
        report = inventory_image(KC21, digest)
    else:
        report = inventory(sys.argv[1])
    with Path(sys.argv[2]).open("xb") as output:
        output.write((json.dumps(report, sort_keys=True, indent=2) + "\n").encode())
