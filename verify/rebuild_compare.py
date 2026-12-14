"""Compare trusted local Spring Boot artifacts across the Maven pin change."""
from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inspect(path):
    content = path.read_bytes()
    with ZipFile(BytesIO(content)) as jar:
        names = [i.filename for i in jar.infolist() if not i.is_dir()]
        if len(set(names)) != len(names):
            raise ValueError("duplicate archive entry")
        index = [line.removeprefix("- ").strip('"') for line in
                 jar.read("BOOT-INF/classpath.idx").decode().splitlines()]
        libs = [n for n in names if n.startswith("BOOT-INF/lib/") and n.endswith(".jar")]
        if sorted(libs) != sorted(index):
            raise ValueError("index does not cover libraries once each")
        classes = Counter()
        for name in libs:
            with ZipFile(BytesIO(jar.read(name))) as lib:
                classes.update(k for k in lib.namelist() if k.endswith(".class") and not k.endswith("module-info.class"))
        return dict(sha256=digest(content), files={n: digest(jar.read(n)) for n in names},
                    class_paths=len(classes), duplicate_paths=sum(v > 1 for v in classes.values()))


def compare(old, new):
    left, right = inspect(old), inspect(new)
    a, b = left.pop("files"), right.pop("files")
    changes = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
    if set(changes) - {"BOOT-INF/classpath.idx"}:
        raise ValueError("runtime content changed beyond index")
    expected = json.loads(Path("docs/evidence/5debe80-licenses.json").read_bytes())
    libs = {"BOOT-INF/lib/" + row["name"]: row["sha256"] for row in expected["libraries"]}
    if libs != {k: v for k, v in b.items() if k.startswith("BOOT-INF/lib/")}:
        raise ValueError("runtime inventory mismatch")
    return dict(previous=left, rebuilt=right, entries=len(b), libraries=len(libs), changed=changes)


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
