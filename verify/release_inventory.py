"""Generate deterministic local release inventory from an immutable Docker ID."""
import hashlib
import io
import json
import re
import subprocess
import sys
from email.parser import Parser
from zipfile import ZipFile


def output(*cmd):
    return subprocess.check_output(cmd, timeout=120)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inventory(revision, image):
    if not re.fullmatch("[a-f0-9]{40}", revision) or not re.fullmatch("sha256:[a-f0-9]{64}", image):
        raise ValueError("full commit and image IDs required")
    meta, = json.loads(output("docker", "image", "inspect", image))
    if meta["Id"] != image or meta["Config"]["Labels"]["org.opencontainers.image.revision"] != revision:
        raise ValueError("revision/image mismatch")
    source = output("git", "archive", "--format=tar", revision, "Dockerfile", ".mvn", "mvnw", "pom.xml", "src")
    read = ["docker", "run", "--pull=never", "--rm", "--network=none", "--read-only",
            "--cap-drop=ALL", "--security-opt=no-new-privileges", "--entrypoint=cat", image]
    jar = output(*read, "/app/app.jar")
    components = []
    with ZipFile(io.BytesIO(jar)) as archive:
        for entry in archive.infolist():
            if entry.filename.startswith("BOOT-INF/lib/") and entry.filename.endswith(".jar"):
                components.append({"type": "library", "name": entry.filename.split("/")[-1],
                                   "hashes": [{"alg": "SHA-256", "content": digest(archive.read(entry))}]})
    libraries = len(components)
    for block in output(*read, "/var/lib/dpkg/status").decode().split("\n\n"):
        pkg = Parser().parsestr(block)
        if pkg["Status"] == "install ok installed":
            components.append({"type": "library", "name": "deb/" + pkg["Package"] + "/" + pkg["Architecture"],
                               "version": pkg["Version"]})
    if not libraries or libraries == len(components):
        raise ValueError("incomplete package inventory")
    return {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
            "metadata": {"component": {"type": "application", "name": "verity", "version": revision,
                                       "hashes": [{"alg": "SHA-256", "content": digest(jar)}]},
                         "properties": [{"name": "verity:image", "value": image},
                                        {"name": "verity:archive_sha256", "value": digest(source)}]},
            "components": sorted(components, key=lambda c: c["name"])}


if __name__ == "__main__":
    print(json.dumps(inventory(*sys.argv[1:]), sort_keys=True, indent=2))
