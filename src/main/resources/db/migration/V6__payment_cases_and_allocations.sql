CREATE TABLE payment_decisions (
    tenant_id text NOT NULL REFERENCES tenants,
    payment_ref text NOT NULL,
    decision_id bigint GENERATED ALWAYS AS IDENTITY,
    status text NOT NULL CHECK (status IN ('PENDING','MATCHED','AMOUNT_MISMATCH','STATUS_MISMATCH',
        'AMBIGUOUS','INVALID_LIFECYCLE','ECONOMIC_CONFLICT','MISSING_MERCHANT','MISSING_PROCESSOR')),
    details jsonb NOT NULL,
    decided_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,payment_ref,decision_id)
);
ALTER TABLE source_events ADD UNIQUE (tenant_id,payment_ref,event_id);
ALTER TABLE source_events ADD UNIQUE (tenant_id,payout_ref,event_id,amount_minor);
CREATE TABLE payment_evidence (
    tenant_id text NOT NULL,
    payment_ref text NOT NULL,
    decision_id bigint NOT NULL,
    event_id uuid NOT NULL,
    PRIMARY KEY (tenant_id,payment_ref,decision_id,event_id),
    FOREIGN KEY (tenant_id,payment_ref,decision_id) REFERENCES payment_decisions,
    FOREIGN KEY (tenant_id,payment_ref,event_id) REFERENCES source_events (tenant_id,payment_ref,event_id)
);

ALTER TABLE payout_decisions ADD UNIQUE (tenant_id,payout_ref,decision_id,status);
CREATE TABLE payout_allocations (
    tenant_id text NOT NULL,
    payout_ref text NOT NULL,
    decision_id bigint NOT NULL,
    event_id uuid NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor <> 0),
    status text GENERATED ALWAYS AS ('MATCHED') STORED,
    PRIMARY KEY (tenant_id,payout_ref,decision_id,event_id),
    FOREIGN KEY (tenant_id,payout_ref,decision_id,event_id) REFERENCES payout_evidence,
    FOREIGN KEY (tenant_id,payout_ref,event_id,amount_minor) REFERENCES source_events (tenant_id,payout_ref,event_id,amount_minor),
    FOREIGN KEY (tenant_id,payout_ref,decision_id,status) REFERENCES payout_decisions (tenant_id,payout_ref,decision_id,status)
);
-- Preserve and validate historical allocations produced by earlier versions.
INSERT INTO payout_allocations (tenant_id,payout_ref,decision_id,event_id,amount_minor)
SELECT d.tenant_id,d.payout_ref,d.decision_id,e.event_id,e.amount_minor
FROM payout_decisions d
CROSS JOIN LATERAL jsonb_array_elements_text(d.details->'allocatedEventIds') a(event_id)
JOIN source_events e ON e.tenant_id=d.tenant_id AND e.event_id=a.event_id::uuid;

GRANT SELECT, INSERT ON payment_decisions, payment_evidence, payout_allocations TO verity_runtime;
GRANT USAGE ON SEQUENCE payment_decisions_decision_id_seq TO verity_runtime;
