# Commercial product checkpoint

## Current phase and next exact action

The core and supporting surfaces are implemented. Phase 4 verification is in progress. Next measure the published dashboard with the anchored product fixture using the real Maple browser, then complete the keyboard, role and error-state pass before packaging.

## Completed acceptance IDs

P0, P1 at `daa0174023f8fea43979ee098caa12fc2a670443` (matrix only over published `eb001ec7a5958740f5b260e0be0432352d35ad1c`, application `3630245de3f773c0ed251a48c5421bb66f04a205`). Capture driver and genuine before screenshots at `a7009c3b85f1772f1b89bf88bceb5291adad2020`. See [route inventory](ROUTES.md).

A1–A3, D2, B12 and E1 implemented in part at `4365893a341a84cd14b2e4bf414a073bcb414c8a`. Read contracts at `f876e38413ba57cba4c012e874b8f3441a903a28` and problem response correction at `192f8f2dfae3332989fdd99df757aae04c7bbfb4`. A1–A4, B1–B12 and D2 have candidate implementation in `815e456eb212707ecab80d61df7f824e73c678c0` and `f910a9d655b6b42f7e5b105521d0459ac7130d5a`. I3 and J1 have a repeatable signed fixture at `9ac7b877b9a0365ed4a125ef734eb640bbe666ea`. Final packaged acceptance is pending.

## Pending acceptance IDs

A1–A4, B1–B12, C1–C2, D2, E1–E2, F1–F2, G1, H1–H2, I1–I6, J1–J2, K1, L1 and Z1. Protect D1 and H3. Revisit G2. Keep X1–X4 outside local evidence. [Frozen scope](ACCEPTANCE_MATRIX.md).

## Last verification commands and their literal results

- `python3 -Bu scripts/site.py verity-maple product-demo` with the original image at `9ac7b877b9a0365ed4a125ef734eb640bbe666ea` exited 0. Private `.local/product/verity-maple-product-demo-1797333163.log` shows `"done": 186`, `"verified_replays": 186`, `"exact_lines": 218`, `"journals": 109`, `"zero_checks": 8`. Through 2026-12-14. Check for identical receipt digest on the signed upgrade.
- `python -B -m unittest discover -s verify -p 'test_site*.py'` returned `Ran 18 tests`, `OK`. `python -B -m verify.api_matrix` returned `Matched 63 HTTP operations`. `node --test verify/product/*.test.mjs` returned `tests 6`, `pass 6`, `fail 0`, `skipped 0`. Initial lab captures in private `.local/product/verity-design-2aa412fc8/` are exploratory. Validate role labels after rebuild.
- `$env:MAVEN_ARGS='-o -Dit.test=VerityPostgresIT#consoleWorkspace*'` and `pwsh -NoProfile -File scripts/verify-local.ps1 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97 -NetworkSubnet 10.111.107.0/24 -DbPort 58932` at `192f8f2` passed 12 unit and 2 selected ITs. See `.local/verity-check-6fc863067e/maven-verify.log`. Earlier run at `f876e38` returned 403 for an invalid sort, expected 400. See `.local/verity-check-415df2b9a7/maven-verify.log`. Registered the new validation exceptions and verified 400.
- `node --test verify/product/format.test.mjs` returned `tests 3`, `pass 3`, `fail 0`, `skipped 0`. Node syntax checks on the four static JS modules and `git diff --check` exited 0.
- `git ls-remote --heads verity refs/heads/main` returned `eb001ec7a5958740f5b260e0be0432352d35ad1c`. The PRD SHA-256 was `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.
- Windows 11 Home 10.0.26300, i7-13620H, 16 logical CPUs, 33,172,468 KiB RAM, 7,428,880 KiB free on initial inspection. 159,002,288,128 bytes free on C. Fedora 42 WSL 6.6.87.2, 15,806 MiB memory, 14,814 MiB available, 785 GiB guest disk free, Docker 29.5.3 with Compose 5.1.4. No running containers initially. Windows Node 24.15.0, Python 3.12.4, Edge 159.0.4402.55, Chrome 159.0.8154.58. Fedora Node 22.22.0, Python 3.13.13, Chromium 148.0.7778.96, Firefox 151.0 and FFmpeg 7.1.4.
- Fedora with the explicit test enrollment in the persistent guide. `python3 -Bu scripts/site.py verity-maple install --port 58920 --subnet 101` exited 0. `serve` reported `Ready https://127.0.0.1:58920/console/index.html Grafana https://127.0.0.1:58923`. `smoke` reported `"new": 5`, `"verified_replays": 5`, `"zero_checks": 8`. `governance` reported `Verified separate operators, release, linked compensation and idempotent approvals`. Both actions exited 0. See private `.local/product/` files.
- `node verify/product/baseline.cjs verity-maple .local/product/baseline` returned 0. Twelve captures reported `overflow: 0`. The initial interactive sign-in check timed out with exit 1, tracked as D2. Evidence details in [discrepancies](DISCREPANCIES.md).

## Running environments

Only Maple is serving, loopback ports 58920–58923, subnet block 101. In PowerShell stop with `.\scripts\site.ps1 verity-maple stop`. The private design lab stopped with its volume intact. Preserve other projects and storage.

## Known defects and open decisions

See [decisions](DECISIONS.md). Source and financial operations remain synthetic INR. No push or hosted run.

## Exact recovery instructions for a fresh agent

From the isolated worktree check `git status -sb`, `git log -3 --oneline`, `Get-FileHash docs/MASTER_PRD.md`, and `.\scripts\site.ps1 verity-maple status`. Use `serve -Rehearsal` only if stopped. Keep the existing site and the private rehearsal directory intact. Do not repeat governance to obtain the same reference data. Browser setup is in [references](REFERENCES.md).
