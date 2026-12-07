# Payment investigations

The notes endpoint at `/api/v1/payments/{ref}/investigation/notes` allows an analyst or reviewer to append observations and an auditor to read them. Each note records the principal, decision version, evidence event UUID and recording time. A composite foreign key binds the evidence to the same tenant, payment and decision. The runtime can insert and read notes. PostgreSQL denies update and deletion.

Notes can refer to a prior decision whose evidence remains valid for historical investigation. A late event may produce a new decision while the old note remains attached to its original evidence. Notes never resolve the case or alter the ledger. Reuse the same note UUID and identical content for retries. Use the last UUID as the optional `after` cursor.

An analyst can propose a classification through `/api/v1/payments/{ref}/investigation/proposals`. The reviewer records an independent verdict at `/proposals/{id}/review`. Proposals bind a current discrepancy and its evidence. The case feed reports `MANUALLY_RESOLVED` for the approved decision version. A newer unresolved decision reopens the case and preserves the older verdict. Approval resolves the investigation classification only.

Tenant serialization coordinates worker changes and reviews. Composite foreign keys bind maker and scope, while a partial unique index limits approved verdicts to one per version. An exact retry of a stored verdict returns the original result.

Ownership release and compensating journal workflows remain separate controls.
