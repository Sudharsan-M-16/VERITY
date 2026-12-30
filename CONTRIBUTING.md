# Contributing to VERITY

Start with [the synthetic walkthrough](https://sudharsan-m-16.github.io/VERITY/) or [a clean reproduction](docs/EXTERNAL-REPRODUCTION.md#start-here). Use an isolated checkout and synthetic INR records. [Report suspected vulnerabilities privately](SECURITY.md).

## Make a useful first contribution

- Follow the evaluator guide unaided. [Report the first confusing or failing step](https://github.com/Sudharsan-M-16/VERITY/issues/new/choose), your platform and how you checked the result.
- Reduce a keyboard, focus or small-screen issue to the shortest sequence in the [demo](demo/). Give the browser version, viewport and expected focus target.
- Trace a sample event from the [fixture](src/test/resources/settlement-lifecycle.json) to its [contract](docs/design/contracts.md). Flag any mismatch with the documented decision or CSV field.

For ordinary bugs, include the exact SHA, environment, minimal synthetic input, commands, expected and actual behavior, exit status and skipped checks. Share only the relevant sanitized lines. Keep local paths, personal information, private system names, credentials, MFA material, raw logs and backups out of GitHub.

## Prepare a pull request

1. Discuss scope before changing financial policy, schemas, deployment or dependencies. Fork the repository and branch from current `main`. The release guide uses a detached tag for reproduction.
2. For a fix, reproduce the failure first. Identify the affected contract, transaction and test. Keep the patch focused and include the result before and after.
3. Protect integer paise, tenant boundaries, receipt identity and one posting per economic fact. Preserve separate maker and reviewer identities, linked corrections and historical cutoffs. Balanced totals alone cannot establish account direction or reconciliation. See [design decisions](docs/adr/) and [security boundaries](docs/design/security-and-boundaries.md).
4. Leave [the original PRD](docs/MASTER_PRD.md) and retained evidence intact. Add new observations with the revision, command, exit status and scope. Open a PR to `main` with the issue, evidence and remaining limits.

## Choose checks that cover the change

Start with `python -B scripts/check-portable.py` using Git, Python 3.12 and Node 24. It checks source contracts, fixtures and the Python and Node suites without a service. For prose, also follow the changed links and commands from a fresh checkout.

| Area | Additional checks |
| --- | --- |
| Demo or presentation | Run the [browser walkthrough](docs/source-release/README.md#browser-checks) for changed views. Check keyboard navigation and exported values. |
| Java or SQL | Use the [PostgreSQL procedure](docs/EXTERNAL-REPRODUCTION.md#reproduce-integration-and-financial-checks) on a disposable database. After a JDK 21 build, run `python -B -m verify.architecture`. Inspect Surefire and Failsafe counts, errors and skips. |
| Financial behavior | Compare the **fresh** lifecycle and generated exports with Python as shown in the procedure. Include the expected postings, tenant scope, replay and concurrency effects. |
| Deployment or recovery | Run the relevant isolated Python tests. Record the affected profile, resources and shutdown result. Never experiment on an existing installation. |

A green Maven build can include skipped database tests. For full qualification start clean and run `python -B -m verify.suite_reports` after Maven verification. See [fault selection and seed replay](docs/qualification/RESULTS.md). Export generation alone does not compare outcomes. List any unrun steps and prerequisites in the PR. See [the verification workflow](.github/workflows/ci.yml) for the hosted sequence.

## Rights and attribution

Submit only material you have the right to contribute. Intentional submissions follow [Apache-2.0 section 5](LICENSE) unless explicitly stated otherwise. Identify third-party sources, licenses, notices and modifications. Discuss different terms with the maintainer before submission.
