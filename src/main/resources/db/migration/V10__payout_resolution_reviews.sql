CREATE TABLE payout_resolution_proposals (
    tenant_id text NOT NULL,
    proposal_id uuid NOT NULL,
    payout_ref text NOT NULL,
    decision_id bigint NOT NULL,
    maker text NOT NULL,
    evidence_event_id uuid NOT NULL,
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 500),
    proposed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, proposal_id),
    UNIQUE (tenant_id, proposal_id, payout_ref, decision_id, maker),
    FOREIGN KEY (tenant_id, payout_ref, decision_id, evidence_event_id) REFERENCES payout_evidence
);
CREATE TABLE payout_resolution_reviews (
    tenant_id text NOT NULL,
    proposal_id uuid NOT NULL,
    payout_ref text NOT NULL,
    decision_id bigint NOT NULL,
    maker text NOT NULL,
    reviewer text NOT NULL CHECK (reviewer <> maker),
    verdict text NOT NULL CHECK (verdict IN ('APPROVED', 'REJECTED')),
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 500),
    reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, proposal_id),
    FOREIGN KEY (tenant_id, proposal_id, payout_ref, decision_id, maker)
        REFERENCES payout_resolution_proposals (tenant_id, proposal_id, payout_ref, decision_id, maker)
);
CREATE UNIQUE INDEX approved_payout_resolution ON payout_resolution_reviews (tenant_id, payout_ref, decision_id)
    WHERE verdict='APPROVED';
CREATE INDEX payout_resolution_history ON payout_resolution_proposals (tenant_id, payout_ref, proposed_at, proposal_id);
GRANT SELECT, INSERT ON payout_resolution_proposals, payout_resolution_reviews TO verity_runtime;
