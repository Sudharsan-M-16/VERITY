# ADR 0012 · Allocation release and shortfall reversal

Allocation release and accounting reversal have separate proposals, evidence, reviewer actions, and effects.

A release proposal pins the original recommendation approval UUID, the tenant's current payout policy version, and a bounded snapshot of receipt identities and work states. A maker points to a supporting event belonging to the same payout. A reviewer approves under the tenant lock followed by the payout receipt lock. PostgreSQL checks the pinned observation and removes active claims in the verdict transaction. The original recommendation, approval, and movement rows remain queryable. Automatic reconciliation re-evaluates the payout under the same locks and may claim only if the usual rules permit it. The original manual approval remains a one-time decision. The initial release scope does not permit a second manual approval for the same payout.

Historical matches show manual ownership from approval up to, and excluding, release. A release does not post a journal. Existing shortfall eligibility rules continue to apply independently.

Automatic reconciliation after a recorded release ignores fully returned bank receipts when deciding which receipts compete for attribution. It keeps the original receipt and its linked reversal in the cash net and allocation evidence. Partially returned receipts still compete. Historical payout policy replay and raw-evidence recomputation retain the existing policy evaluation.

Shortfall reversal supports an original VERITY shortfall write-off. Its proposal pins that journal, current policy, supporting event, and receipt observation. A distinct reviewer approves at most one reversal per original journal. A database trigger posts both lines and links the new journal to the original through `reversal_of`. It debits processor receivable and credits settlement shortfall expense for the original write-off amount. Cash and revenue are unaffected. The original journal remains immutable. The reversing journal's effective date is approval time.

These workflows do not authorize reversing any arbitrary capture, refund, or bank movement. Existing source-linked lifecycle reversals retain their normal controls. Both governance actions assume trusted database runtime credentials and tenant-scoped local API identities.
