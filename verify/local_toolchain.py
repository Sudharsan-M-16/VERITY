"""Check local build inputs against pinned Maven archives. Record only relative tool identities."""
import ast
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from zipfile import ZipFile

from verify.identity_inventory import inspect_jar


def digest(file):
    with file.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def tools():
    props = dict(line.split("=", 1) for line in Path(".mvn/wrapper/maven-wrapper.properties").read_text().splitlines()
                 if "=" in line and not line.startswith("#"))
    distro = props["distributionUrl"].rsplit("/", 1)[1].removesuffix("-bin.zip")
    prefix = Path(".local") / distro.removeprefix("apache-")
    archives = {}
    for suffix, field in [("zip", "distributionSha256Sum"), ("tar.gz", "distributionTarGzSha256Sum")]:
        checksum = digest(Path(f"{prefix}.{suffix}"))
        if checksum != props[field]:
            raise ValueError("wrapper archive changed")
        archives[suffix] = checksum
    home, = (Path.home() / ".m2/wrapper/dists" / distro).glob("*/lib")
    jars = {}
    with ZipFile(f"{prefix}.zip") as z:
        files = {str(f.relative_to(home.parent)).replace("\\", "/"): f for folder in (home, home.parent / "boot")
                 for f in folder.rglob("*.jar")}
        expected = {key.split("/", 1)[1] for key in z.namelist() if key.endswith(".jar")}
        if set(files) != expected:
            raise ValueError("Maven runtime files differ from distribution")
        for key, f in sorted(files.items()):
            data = f.read_bytes()
            if z.read(distro + "/" + key) != data:
                raise ValueError("Maven JAR drift")
            jars[key] = inspect_jar(data)
    browser = Path(".local/v20-browser/node_modules/playwright-core")
    jdk, = Path(".local/jdk21").glob("*/release")
    edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
    imports = set()
    local = {f.stem for folder in ("bench", "verify", "scripts") for f in Path(folder).glob("*.py")}
    tracked = subprocess.check_output(["git", "ls-files", "bench/*.py", "verify/*.py", "scripts/*.py", "simulator/*.py"], text=True)
    for filename in tracked.splitlines():
        for node in ast.walk(ast.parse(Path(filename).read_bytes())):
            if isinstance(node, ast.Import):
                imports.update(alias.name.split(".")[0] for alias in node.names)
            if isinstance(node, ast.ImportFrom) and node.module and not node.level:
                imports.add(node.module.split(".")[0])
    return dict(maven=dict(url=props["distributionUrl"], archives=archives, libraries=jars,
                          notices={f:digest(home.parent/f) for f in ("LICENSE", "NOTICE")}),
                java=dict(release=dict(l.split("=", 1) for l in jdk.read_text().splitlines()
                                       if l.startswith(("IMPLEMENTOR=", "JAVA_VERSION=", "JAVA_RUNTIME_VERSION="))),
                          executable=digest(jdk.parent/"bin/java.exe"), license=digest(jdk.parent/"legal/java.base/LICENSE")),
                python=dict(version=platform.python_version(), executable=digest(Path(sys.executable)),
                            static_imports_for_review=sorted(imports - sys.stdlib_module_names - local - {"bench","verify","scripts","simulator"})),
                node=dict(version=subprocess.check_output(["node","-v"], text=True).strip(), executable=digest(Path(shutil.which("node")))),
                edge=dict(executable=digest(edge), version=subprocess.check_output(
                    ["powershell.exe", "-NoProfile", "-Command", f"(Get-Item -LiteralPath '{edge}').VersionInfo.ProductVersion"], text=True).strip()),
                playwright=dict(version=json.loads((browser/"package.json").read_bytes())["version"],
                                license=digest(browser/"LICENSE"), entry=digest(browser/"index.js")))


if __name__ == "__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(tools(), indent=2, sort_keys=True) + "\n").encode())
