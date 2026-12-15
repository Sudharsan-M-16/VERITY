# Commercial product checkpoint

## Current phase and next exact action

Phase 0 inspected the qualified build. Next implement the static shell and the first-request session fix, then run the product browser gate through the genuine OIDC entry page. Use the separate `codex/commercial-product` worktree only.

## Completed acceptance IDs

P0, P1 at `daa0174023f8fea43979ee098caa12fc2a670443` (matrix only over published `eb001ec7a5958740f5b260e0be0432352d35ad1c`, application `3630245de3f773c0ed251a48c5421bb66f04a205`). The capture driver is committed alongside this checkpoint. See [route inventory](ROUTES.md).

## Pending acceptance IDs

A1–A4, B1–B12, C1–C2, D2, E1–E2, F1–F2, G1, H1–H2, I1–I6, J1–J2, K1, L1 and Z1. Protect D1 and H3. Revisit G2. Keep X1–X4 outside local evidence. [Frozen scope](ACCEPTANCE_MATRIX.md).

## Last verification commands and their literal results

- `git ls-remote --heads verity refs/heads/main` returned `eb001ec7a5958740f5b260e0be0432352d35ad1c`. The PRD SHA-256 was `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.
- Windows 11 Home 10.0.26300, i7-13620H, 16 logical CPUs, 33,172,468 KiB RAM, 7,428,880 KiB free on initial inspection. 159,002,288,128 bytes free on C. Fedora 42 WSL 6.6.87.2, 15,806 MiB memory, 14,814 MiB available, 785 GiB guest disk free, Docker 29.5.3 with Compose 5.1.4. No running containers initially. Windows Node 24.15.0, Python 3.12.4, Edge 159.0.4402.55, Chrome 159.0.8154.58. Fedora Node 22.22.0, Python 3.13.13, Chromium 148.0.7778.96, Firefox 151.0 and FFmpeg 7.1.4.
- Fedora with the explicit test enrollment in the persistent guide. `python3 -Bu scripts/site.py verity-maple install --port 58920 --subnet 101` exited 0. `serve` reported `Ready https://127.0.0.1:58920/console/index.html Grafana https://127.0.0.1:58923`. `smoke` reported `"new": 5`, `"verified_replays": 5`, `"zero_checks": 8`. `governance` reported `Verified separate operators, release, linked compensation and idempotent approvals`. Both actions exited 0. See private `.local/product/` files.
- `node verify/product/baseline.cjs verity-maple .local/product/baseline` returned 0. Twelve captures reported `overflow: 0`. The initial interactive sign-in check timed out with exit 1, tracked as D2. Evidence details in [discrepancies](DISCREPANCIES.md).

## Running environments

Maple only, loopback ports 58920–58923, subnet block 101. In PowerShell stop with `.\scripts\site.ps1 verity-maple stop`. Preserve other projects and storage.

## Known defects and open decisions

See [decisions](DECISIONS.md). Source and financial operations remain synthetic INR. No push or hosted run.

## Exact recovery instructions for a fresh agent

From the isolated worktree check `git status -sb`, `git log -3 --oneline`, `Get-FileHash docs/MASTER_PRD.md`, and `.\scripts\site.ps1 verity-maple status`. Use `serve -Rehearsal` only if stopped. Keep the existing site and the private rehearsal directory intact. Do not repeat governance to obtain the same reference data. Browser setup is in [references](REFERENCES.md).
