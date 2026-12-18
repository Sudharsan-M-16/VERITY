# Source publication checkpoint

Branch `codex/verity-source-release` starts at `304adad4d36c9d50c5f436899e15ee090e032d5f`. Hosted baseline reconciliation and browser checks used `71c47dc`. The owner confirmed rights and authorized Apache-2.0, protected source publication and the static demo. [Decision and component review](../v21/LICENSING-DECISION.md). No binary, production or participant authorization.

## Published state

All four publication steps below are complete for [v2.1.1-rc.1](https://github.com/Sudharsan-M-16/VERITY/releases/tag/v2.1.1-rc.1). [PR #8](https://github.com/Sudharsan-M-16/VERITY/pull/8) merged `810880f70a956efaa22d87412034feb9fabad77b` as `553e131576f69163a460b78e69be114570bd5822`. Both have tree `2198604afebaaad182eb86f7813abdf58e655cda`. The [CI jobs and archive hashes](README.md) identify the delivered files.

The [Pages build](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50243952684) used `gh-pages` commit `1dcea46fc5c91feb80df4f6416c8de96cb8c4d1c`. The four [served resources](https://sudharsan-m-16.github.io/VERITY/) match the tag’s `demo` tree `d856216e666e4a819553308ebc0a4184291b3581`. The [README capture](settlement-review.png) is the unmodified 1440 px Chromium opening view, SHA-256 `5301f27d7c925939c7ec26a4f2146491cebca9ba1463a2ceae6a0be09507c341`.

The follow-up enables [private vulnerability reporting](../../SECURITY.md) and prepares [independent evaluation](ASSESSMENT.md). Preserve the tag, uploaded files and Pages branch. Do not repeat the publication steps for documentation changes. Continue from the open [acceptance requirements](../RESIDUAL-WORK.md#v21-release-holds).

## Original publication procedure

Inspect local Git status, PR and Actions records, tag and Pages state first. Retain logs privately. Never overwrite a published tag or replace a different branch.

1. Record `git rev-parse HEAD`. Run [portable checks](../EXTERNAL-REPRODUCTION.md#start-here) from a fresh clone and `python -B -m verify.outgoing 304adad4d36c9d50c5f436899e15ee090e032d5f`. Verify PRD and unchanged application, demo and workflows.
2. Push the reviewed branch to Sudharsan-M-16/VERITY. Open a PR to main. Dispatch only `ci.yml` with `claim_layout=joined` on that exact branch. Check the run SHA, job, counts, skips and financial comparisons. Require unchanged base and matching proposed merge tree. Merge normally through protections. Repeat the CI check on merged main and require matching trees. Never dispatch release approval.
3. Use [GitHub Pages branch publishing](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) on a dedicated gh-pages root. Copy only the four reviewed demo blobs plus LICENSE.txt, NOTICE.txt and a .nojekyll marker. Compare served bytes with the approved tree. Follow [Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits). Public documentation only, no commerce, analytics, forms or sensitive data.
4. Tag the verified merge `v2.1.1-rc.1`. Generate source with `git archive --format=zip --prefix=VERITY-2.1.1-rc.1/ v2.1.1-rc.1` using Git's output option. Package the demo folder with LICENSE and NOTICE. Verify entries against Git, compute SHA256SUMS, publish a GitHub prerelease with asset hashes and both CI links. Redownload and verify all assets, README, demo and tag. Keep the [production register](../RESIDUAL-WORK.md#v21-release-holds) open.
