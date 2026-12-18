# Contributing to VERITY

Start with [the developer reproduction guide](docs/EXTERNAL-REPRODUCTION.md) and [the V2.1 acceptance register](docs/v21/ACCEPTANCE.md). Use synthetic INR data and an isolated checkout. Keep changes within the agreed product scope.

Before proposing code, identify the affected contract, transaction and test. Reproduce a defect before fixing it. Preserve exact integer amounts, receipt identity, economic idempotency, tenant ownership, maker-checker separation and historical cutoffs. Keep a failed test result and its corrected outcome. A passing journal-balance check alone cannot prove the account direction or economic result.

Run `python -B scripts/check-portable.py` with Git, Python and Node before integration. After a JDK 21 build run `python -B -m verify.architecture` against the compiled classes. It checks direct domain and posting-policy dependencies, floating-point operations, manual JDBC transactions and controller writes through Spring JDBC. Integration tests remain responsible for actual commit, rollback and privilege semantics.

Use the established Maven/PostgreSQL harness for changes to financial writes or schema. Use the source-only financial comparison for lifecycle changes and the native Node suites for presentation logic. Run Python verification for operational tooling. Inspect actual test counts and skips. An integration test run without its database is insufficient.

Do not modify the original master PRD or historical evidence. Add evidence with an exact revision, command, exit code and scope. Keep private credentials, backups, databases, MFA material and local logs out of commits. Submit a focused pull request explaining the failure, correction, verification and remaining limits.

Only submit work you have the right to contribute. Intentional submissions follow [Apache-2.0 section 5](LICENSE) unless explicitly stated otherwise. Identify third-party sources, licenses, notices and modifications. Discuss any different terms with the maintainer before submission.

For a potential vulnerability follow [SECURITY.md](SECURITY.md).

## Report or propose a change

Use [Issues](https://github.com/Sudharsan-M-16/VERITY/issues) for non-sensitive bugs or [evaluation feedback](docs/EXTERNAL-REPRODUCTION.md#start-here). Include commit, OS and versions, synthetic fixture, minimal steps, expected and actual results, relevant exit codes and skips. Remove names, local paths and all private logs. Route vulnerabilities through [SECURITY.md](SECURITY.md).

Good first contributions include documenting a verified clean-platform reproduction or reducing a reproducible keyboard issue to a failing demo check. Discuss scope first. Fork, branch from current main, run the applicable checks above, then open a PR linking the issue. For financial changes explain why competing arrivals preserve the [trust boundaries](docs/design/security-and-boundaries.md). The master PRD and retained evidence are protected.
