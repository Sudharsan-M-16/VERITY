# Contributing to VERITY

Start with [the developer reproduction guide](docs/EXTERNAL-REPRODUCTION.md) and [the V2.1 acceptance register](docs/v21/ACCEPTANCE.md). Use synthetic INR data and an isolated checkout. Keep changes within the agreed product scope.

Before proposing code, identify the affected contract, transaction and test. Reproduce a defect before fixing it. Preserve exact integer amounts, receipt identity, economic idempotency, tenant ownership, maker-checker separation and historical cutoffs. Keep a failed test result and its corrected outcome. A passing journal-balance check alone cannot prove the account direction or economic result.

Run `python -B scripts/check-portable.py` with Git, Python and Node before integration. After a JDK 21 build run `python -B -m verify.architecture` against the compiled classes. It checks direct domain and posting-policy dependencies, floating-point operations, manual JDBC transactions and controller writes through Spring JDBC. Integration tests remain responsible for actual commit, rollback and privilege semantics.

Use the established Maven/PostgreSQL harness for changes to financial writes or schema. Use the source-only financial comparison for lifecycle changes and the native Node suites for presentation logic. Run Python verification for operational tooling. Inspect actual test counts and skips. An integration test run without its database is insufficient.

Do not modify the original master PRD or historical evidence. Add evidence with an exact revision, command, exit code and scope. Keep private credentials, backups, databases, MFA material and local logs out of commits. Submit a focused pull request explaining the failure, correction, verification and remaining limits.

The owner has not selected a project license. This guide grants no license or contribution rights. Confirm distribution and contribution terms with the owner before submitting original code. Third-party materials retain their own terms. No contributor agreement or transfer of ownership is implied.

For a potential vulnerability follow [SECURITY.md](SECURITY.md).
