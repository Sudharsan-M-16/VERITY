# ADR 0010 · Exclusive payout movement ownership

Accepted for V13.

PostgreSQL enforces one active owner per tenant and canonical event. V13 backfills ownership from the latest decision for each payout. Each subsequent automatic decision retires the prior automatic projection and writes the new claims in its decision transaction. Historical decisions and their allocation rows are append-only.

Recommendation approval records the maker, reviewer, reason, approval time, and ownership rows in one transaction. The reviewer supplies the evidenced rule version and digest. The service evaluates the stored request against the current evidence under lock. The database checks distinct principals, canonical terminal evidence, full movement coverage, and exact agreement among declaration, bank total, and net posted movement. A prior shortfall write-off blocks approval. The same approval with the same reviewer and normalized note returns the original result. A competing recommendation conflicts.

Tenant advisory locking orders projection writes, policy changes, and approvals. Approval then acquires a payout-specific receipt lock. Source insertion acquires only the payout lock for one receipt per transaction. Workers do not wait for that lock while processing. Late receipts therefore either precede the approval check or arrive after it commits. The schema prevents automatic claims and shortfall posting against a manually owned payout.

Manual ownership is durable after later evidence. The recommendation becomes stale and the automatic case still reflects new evidence. A future release or reversal of a manual allocation requires its own approval protocol. The first release limits approval to complete exact one-to-many or many-to-one scopes and abstains on ambiguous, partial, noncanonical, or reversal-containing evidence.

The local HTTP identities provide maker-checker authorization. The database runtime is a trusted service principal with constrained table privileges. The movement projection contains economic source references and has no journal-writing path.
