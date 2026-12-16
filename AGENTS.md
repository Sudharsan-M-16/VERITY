# Working on VERITY

- Read [the current acceptance register](docs/v21/ACCEPTANCE.md) and [checkpoint](docs/v21/CHECKPOINT.md) before changing code.
- Preserve `docs/MASTER_PRD.md` and historical evidence. Use synthetic INR only.
- Run `python -B scripts/check-portable.py` for service-free syntax, contracts, comparisons and tests.
- Use the existing `scripts/verify-local.ps1` for real PostgreSQL tests with an unused port, verified image and subnet. Read actual failures and skips.
- Inspect source, transaction boundaries and tests before changing financial behavior. Reproduce a defect first.
- Keep integer minor units, tenant keys, economic idempotency, maker-checker separation and historical evidence intact.
- Run demanding Docker, database, browser and recovery work sequentially after a resource preflight.
- Preserve retained databases, volumes, backups and private owner files. Keep secrets and raw local evidence out of commits.
- No publication, dependency installation, license selection or remote administration without the applicable authorization.
- Checkpoint exact revisions, commands, results and unfinished work. A passing local test does not grant independent or production approval.
