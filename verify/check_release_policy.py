"""Exercise the actual Bash steps offline with synthetic GitHub responses."""
import json
import os
from pathlib import Path
import subprocess
import textwrap


workflow = Path(".github/workflows/release.yml").read_text()
steps = [textwrap.dedent(block.split("\n\n")[0].split("\n      - name:")[0])
         for block in workflow.split("        run: |\n")[1:]]
if len(steps) != 2:
    raise RuntimeError("Review the release workflow steps before running this check")

fixture = """
gh() {
    case "$2" in
        repos/fixture/verity/branches/main)
            case "$4" in
                .protected) echo "$PROTECTED" ;;
                'select(.protected == true) | .commit.sha')
                    if [ "$PROTECTED" = true ]; then echo "$HEAD_SHA"; fi ;;
                *) return 2 ;;
            esac ;;
        repos/fixture/verity/environments/verity-release) echo "$ENVIRONMENT" ;;
        *) return 2 ;;
    esac
}
"""


def check(index, allowed, protected="true", head="approved", branches=True, prevent=True, reviewers=True):
    response = {"deployment_branch_policy": {"protected_branches": branches},
                "protection_rules": [{"type": "required_reviewers", "prevent_self_review": prevent,
                                      "reviewers": [{"id": 1}] if reviewers else []}]}
    result = subprocess.run(["bash", "-c", fixture + steps[index]], capture_output=True, text=True,
                            env={**os.environ, "GITHUB_REPOSITORY": "fixture/verity", "PROTECTED": protected,
                                 "GITHUB_SHA": "approved", "HEAD_SHA": head, "ENVIRONMENT": json.dumps(response)})
    if (result.returncode == 0) != allowed:
        raise RuntimeError(f"Unexpected release decision for step {index}: {result.stderr}")


if __name__ == "__main__":
    check(0, True)
    check(0, False, protected="false")
    check(0, False, branches=False)
    check(0, False, prevent=False)
    check(0, False, reviewers=False)
    check(1, True)
    check(1, False, protected="false")
    check(1, False, head="superseded")
    print("PASS release checks: 2 accepted, 6 rejected")
