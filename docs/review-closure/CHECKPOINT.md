# Final V2.1 review closure

The isolated branch `codex/verity-review-closure` starts at published main `eab9fd7726ae032352e1ec24fe73a2306450eb65`. The [results](RESULTS.md) and [machine-readable evidence](evidence.json) identify the exact tested inputs, failed attempts and limits. Only documentation and evidence follow the clean regression. No publication, license choice or production authorization.

| ID | Verified change or disposition | Evidence revision |
|---|---|---|
| A | Managed admission, late tenants, bootstrap, upgrade, restart and warnings. Explicit disabled, absent and custom settings retained. | Baseline probe `3be054e`, site `119169b`, final integration `eabc5ef` |
| G | Preserve four mirrored bodies and add eight independently seeded structures. All 51 live comparisons and historical reports agreed. | `ddab68f`, final `eabc5ef` |
| M | Four targeted application faults rejected. Original source bytes restored. | Harness `b915e63`, controls and mutations `eabc5ef` |
| J | Recognized signed 429 only, two-second floor plus 1–500 ms, deterministic test offsets. No automatic 503 retry. | `119169b`, `eabc5ef` |
| T | Ten foreign writes denied without financial or governance changes. Explicit same-maker denial. | `1a5b281`, `eabc5ef` |
| E | Reconciled two hosted runs, fixture counts and benchmark interpretation. Existing concurrent test exercised both limits. | Hosted `1197f1c` and `eab9fd7`, paced trials `4406f14`, concurrent check `3be054e` and `eabc5ef` |
| F | Clean regression and all eight follow-up checks exited 0. 242 distinct passes. | `eabc5efebb975e4e7c753792ea5502bf60a854ce` |

## Final audit

Use a clean checkout of the handoff. Run `git rev-parse HEAD`, `git diff --check eab9fd7726ae032352e1ec24fe73a2306450eb65 HEAD` and `python -B -m verify.outgoing eab9fd7726ae032352e1ec24fe73a2306450eb65`. Keep the audit log outside the measured tree. Check the exact handoff with the [fresh-copy procedure](../EXTERNAL-REPRODUCTION.md#v21-local-checkout). No additional database run is needed for documentation-only changes.

Private evidence stays under `.local/review/` and `.local/mutant-*/`. The eleven isolated verification databases and nine Linden containers are stopped. Preserve them. The [remaining requirements](../RESIDUAL-WORK.md#v21-release-holds) belong to the owner, suppliers, independent reviewers and external operators.
