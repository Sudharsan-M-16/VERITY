CREATE TABLE projection_refreshes (
    tenant_id text NOT NULL,
    event_id uuid NOT NULL,
    pending boolean NOT NULL DEFAULT true,
    PRIMARY KEY (tenant_id,event_id),
    FOREIGN KEY (tenant_id,event_id) REFERENCES source_events
);
CREATE INDEX projection_pending ON projection_refreshes (tenant_id,event_id) WHERE pending;

-- Materialize the current view once for each legacy payment. This does not infer past decisions.
INSERT INTO projection_refreshes (tenant_id,event_id)
SELECT DISTINCT ON (e.tenant_id,e.payment_ref) e.tenant_id,e.event_id
FROM source_events e LEFT JOIN payment_decisions d USING (tenant_id,payment_ref)
WHERE e.payment_ref IS NOT NULL AND d.decision_id IS NULL
ORDER BY e.tenant_id,e.payment_ref,e.received_at,e.event_id;

ALTER TABLE source_events ADD UNIQUE (tenant_id,payout_ref,event_id,amount_minor,event_type);
ALTER TABLE payout_allocations ADD COLUMN event_type text;
UPDATE payout_allocations a SET event_type=e.event_type
FROM source_events e WHERE (a.tenant_id,a.event_id)=(e.tenant_id,e.event_id);
ALTER TABLE payout_allocations ALTER COLUMN event_type SET NOT NULL;
ALTER TABLE payout_allocations ADD CHECK (event_type IN ('CAPTURE','PROCESSING_FEE','REFUND','CHARGEBACK_DEBIT',
    'CHARGEBACK_REVERSAL','BANK_SETTLEMENT','BANK_REVERSAL'));
ALTER TABLE payout_allocations ADD FOREIGN KEY (tenant_id,payout_ref,event_id,amount_minor,event_type)
    REFERENCES source_events (tenant_id,payout_ref,event_id,amount_minor,event_type);
ALTER TABLE payout_allocations ADD FOREIGN KEY (tenant_id,event_id) REFERENCES economic_facts (tenant_id,event_id);

GRANT SELECT, INSERT ON projection_refreshes TO verity_runtime;
GRANT UPDATE (pending) ON projection_refreshes TO verity_runtime;

CREATE INDEX work_recent_done ON work_items (completed_at DESC) WHERE status='DONE';
