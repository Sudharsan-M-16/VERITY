CREATE TABLE payment_case_proposals (
    tenant_id text NOT NULL,
    proposal_id uuid NOT NULL,
    payment_ref text NOT NULL,
    decision_id bigint NOT NULL,
    event_id uuid NOT NULL,
    maker text NOT NULL,
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 500),
    proposed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,proposal_id),
    UNIQUE (tenant_id,proposal_id,payment_ref,decision_id,maker),
    FOREIGN KEY (tenant_id,payment_ref,decision_id,event_id) REFERENCES payment_evidence
);
CREATE INDEX payment_proposal_history ON payment_case_proposals (tenant_id,payment_ref,proposal_id);

CREATE TABLE payment_case_reviews (
    tenant_id text NOT NULL,
    proposal_id uuid NOT NULL,
    payment_ref text NOT NULL,
    decision_id bigint NOT NULL,
    maker text NOT NULL,
    reviewer text NOT NULL CHECK (reviewer<>maker),
    verdict text NOT NULL CHECK (verdict IN ('APPROVED','REJECTED')),
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 500),
    reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,proposal_id),
    FOREIGN KEY (tenant_id,proposal_id,payment_ref,decision_id,maker) REFERENCES payment_case_proposals
        (tenant_id,proposal_id,payment_ref,decision_id,maker)
);
CREATE UNIQUE INDEX one_payment_approval_per_version ON payment_case_reviews (tenant_id,payment_ref,decision_id)
    WHERE verdict='APPROVED';
GRANT SELECT,INSERT ON payment_case_proposals,payment_case_reviews TO verity_runtime;
