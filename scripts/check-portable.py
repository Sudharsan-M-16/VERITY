"""Run the service-free VERITY gates with installed Python, Node and Git.

No installation, network call, private configuration, image build or database
mutation is performed. PostgreSQL and browser gates have separate entry points.
"""
import ast
import hashlib
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    print(" ".join(args),flush=True)
    subprocess.run(args,cwd=ROOT,check=True)


def main():
    if hashlib.sha256((ROOT/"docs/MASTER_PRD.md").read_bytes()).hexdigest() != \
            "b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378":
        raise ValueError("Original master PRD differs")
    run("git","diff","--check")
    tracked=subprocess.check_output(["git","ls-files","-z"],cwd=ROOT).decode().split("\0")
    python_files=[name for name in tracked if name.endswith(".py")]
    javascript=[name for name in tracked if name.endswith((".js",".cjs",".mjs"))]
    for filename in python_files:
        ast.parse((ROOT/filename).read_text("utf-8"),filename=filename)
    for filename in javascript:
        run("node","--check",filename)
    print(f"Python syntax checked in {len(python_files)} tracked files")
    for module, args in [
        ("verify.release_tree",["HEAD"]), ("verify.api_matrix",[]),("verify.generated_lifecycle",[]),
        ("verify.compare_lifecycle",["docs/v2/lifecycle-observed.json"]),
        ("verify.review_demo",["docs/v2/lifecycle-observed.json"]),
        ("verify.governance_mutations",["docs/v2"]),
        ("unittest",["discover","-s","verify","-p","test_*.py","-v"])]:
        run(sys.executable,"-B","-m",module,*args)
    run("node","--test","verify/test-console-pagination.cjs","verify/product/charts.test.mjs",
        "verify/product/contrast.test.mjs","verify/product/format.test.mjs")
    print("Portable verification passed. PostgreSQL, browser, deployment and independent review remain separate.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError,SyntaxError,subprocess.CalledProcessError) as error:
        print(type(error).__name__+": "+str(error),file=sys.stderr)
        raise SystemExit(1)
