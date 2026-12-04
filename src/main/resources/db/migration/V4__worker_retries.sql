
ALTER TABLE work_items DROP CONSTRAINT work_items_status_check;
ALTER TABLE work_items ADD CHECK (status IN ('READY','WAITING','RETRY','DONE','QUARANTINED'));
ALTER TABLE work_items ADD COLUMN attempt_count integer NOT NULL DEFAULT 0 CHECK (attempt_count BETWEEN 0 AND 20);
ALTER TABLE work_items ADD COLUMN available_at timestamptz NOT NULL DEFAULT clock_timestamp();
CREATE INDEX work_retry ON work_items (available_at,work_id) WHERE status='RETRY';
CREATE TABLE work_failures (
    tenant_id text NOT NULL,
    event_id uuid NOT NULL,
    attempt integer NOT NULL CHECK (attempt BETWEEN 1 AND 20),
    sqlstate text NOT NULL CHECK (sqlstate ~ '^[0-9A-Z]{5}$'),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,event_id,attempt),
    FOREIGN KEY (tenant_id,event_id) REFERENCES work_items (tenant_id,event_id)
);
GRANT UPDATE (attempt_count, available_at) ON work_items TO verity_runtime;
GRANT SELECT, INSERT ON work_failures TO verity_runtime;
