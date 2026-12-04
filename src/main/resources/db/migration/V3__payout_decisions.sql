
CREATE TABLE payout_decisions (
    tenant_id text NOT NULL REFERENCES tenants,
    payout_ref text NOT NULL,
    decision_id bigint GENERATED ALWAYS AS IDENTITY,
    status text NOT NULL CHECK (status IN ('PENDING','MATCHED','AMOUNT_MISMATCH','MISSING_BANK',
        'AMBIGUOUS','INVALID_LIFECYCLE','ECONOMIC_CONFLICT')),
    details jsonb NOT NULL,
    decided_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, payout_ref, decision_id)
);
CREATE TABLE payout_evidence (
    tenant_id text NOT NULL,
    payout_ref text NOT NULL,
    decision_id bigint NOT NULL,
    event_id uuid NOT NULL,
    PRIMARY KEY (tenant_id, payout_ref, decision_id, event_id),
    FOREIGN KEY (tenant_id, payout_ref, decision_id) REFERENCES payout_decisions,
    FOREIGN KEY (tenant_id, event_id) REFERENCES source_events
);
GRANT SELECT, INSERT ON payout_decisions, payout_evidence TO verity_runtime;
GRANT USAGE ON SEQUENCE payout_decisions_decision_id_seq TO verity_runtime;
