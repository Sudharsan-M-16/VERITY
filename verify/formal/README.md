# Bounded receipt and worker model

`ReceiptWorker.tla` represents three accepted deliveries, two economic identities, two workers, and a budget of two pre-commit crashes. One delivery replays the same capture under a different delivery identity. A worker atomically finishes its item and posts its effect if the economic identity has not posted. Lost response handling is represented by the separation of durable receipt and acknowledgement. The liveness assertion uses weak fairness for claiming and finishing, with a finite crash budget.

Run with Java 21 and [TLC 1.8.0](https://github.com/tlaplus/tlaplus/releases/tag/v1.8.0). The verified `tla2tools.jar` SHA-256 is `05d7411488abe0abaa2a9f6c8cbb2a1cfa5003e25775b3b8e4c80999bb32f63e`. Put the jar in `.local` at the repository root.

```powershell
Push-Location verify/formal
try {
    & "$env:JAVA_HOME/bin/java.exe" -XX:+UseParallelGC -cp ../../.local/tla2tools-1.8.0.jar tlc2.TLC -workers 2 -metadir ../../.local/tlc-receipt ReceiptWorker
    & "$env:JAVA_HOME/bin/java.exe" -XX:+UseParallelGC -cp ../../.local/tla2tools-1.8.0.jar tlc2.TLC -workers 2 -metadir ../../.local/tlc-partial -config PartialCommit.cfg ReceiptWorker
} finally { Pop-Location }
```

The first run must exit `0`. The second must fail with exit `12` and report `PostedFromTerminalEvent`: enabling the mutation lets a worker post without marking its delivery terminal. The model explores a bounded state space. Ledger arithmetic, SQL lock behavior, authorizations, and retry timing are covered separately by the implementation and integration tests.

Run `ShortfallPosting` with the same TLC Java command and `-config PartialShortfall.cfg ShortfallPosting` for the mutation. The model has one payout, two proposal identities and two decision versions. It explores atomic approval and posting, one write-off, and durable effect retention. The mutation bypasses journal insertion. The PostgreSQL test injects a journal-line failure inside the approval transaction and checks that the decision can be approved again without duplication.

## Payout review

Run `PayoutReview` with the same TLC Java command. Use `-config StalePayoutReview.cfg PayoutReview` for the mutation, which must exit `12` under `ReviewWasCurrent`. The model covers one case with two decision versions, two proposals, and two actors. It abstracts a locked database transaction into one transition. It checks current-version review, distinct actors, one approval per version, and append-only history. `VerityPostgresIT.payoutResolutionRequiresDistinctReviewerAndCurrentCaseVersion` checks the concrete HTTP, authorization, and persistence boundaries. The model has no ledger posting actions or liveness requirement.

## Movement ownership (V13)

`MovementOwnership.tla` models one shared movement, automatic allocation, two competing recommendations, and bounded evidence or policy advances. It checks exclusive ownership, approval/ownership atomicity, permanent approved claims, and freshness at approval. Stuttering abstracts retry and transactions that roll back before commit. It omits PostgreSQL implementation, amounts, scheduling, and liveness. Run `MovementOwnership.cfg` and then `DuplicateOwnership.cfg` with TLC. The fault permits approval of an automatically owned movement and violates `Exclusive`.
## Allocation release and economic reversal

`AllocationRelease` checks current evidence, permanent historical approval and exclusivity through release and automatic reacquisition. `StaleActiveClaim.cfg` leaves the manual claim active and reaches dual ownership. `CompensatingReversal` models one original and two competing proposals. `MissingReversalCredit.cfg` omits a reversing line. These bounded models abstract transaction commit and rollback.
