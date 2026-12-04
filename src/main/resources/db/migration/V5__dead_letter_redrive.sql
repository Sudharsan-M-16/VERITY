
ALTER TABLE work_items ADD COLUMN retry_cycle integer NOT NULL DEFAULT 0 CHECK (retry_cycle >= 0);
ALTER TABLE work_failures ADD COLUMN retry_cycle integer NOT NULL DEFAULT 0 CHECK (retry_cycle >= 0);
ALTER TABLE work_failures DROP CONSTRAINT work_failures_pkey;
ALTER TABLE work_failures ADD PRIMARY KEY (tenant_id,event_id,retry_cycle,attempt);
CREATE INDEX work_quarantined ON work_items (tenant_id,work_id) WHERE status='QUARANTINED';

CREATE TABLE redrive_requests (
    tenant_id text NOT NULL,
    event_id uuid NOT NULL,
    request_key text NOT NULL,
    retry_cycle integer NOT NULL CHECK (retry_cycle > 0),
    actor text NOT NULL,
    correlation_id uuid NOT NULL,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,event_id,request_key),
    UNIQUE (tenant_id,event_id,retry_cycle),
    FOREIGN KEY (tenant_id,event_id) REFERENCES work_items (tenant_id,event_id)
);
GRANT UPDATE (retry_cycle) ON work_items TO verity_runtime;
GRANT SELECT, INSERT ON redrive_requests TO verity_runtime;
