CREATE TABLE payment_investigation_notes (
    tenant_id text NOT NULL,
    note_id uuid NOT NULL,
    payment_ref text NOT NULL,
    decision_id bigint NOT NULL,
    event_id uuid NOT NULL,
    actor text NOT NULL,
    note text NOT NULL CHECK (length(btrim(note)) BETWEEN 1 AND 500),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,note_id),
    FOREIGN KEY (tenant_id,payment_ref,decision_id,event_id) REFERENCES payment_evidence
);
CREATE INDEX payment_note_history ON payment_investigation_notes (tenant_id,payment_ref,note_id);
GRANT SELECT,INSERT ON payment_investigation_notes TO verity_runtime;
