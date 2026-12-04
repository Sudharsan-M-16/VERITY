
CREATE TABLE source_events (
    tenant_id text NOT NULL REFERENCES tenants,
    event_id uuid NOT NULL,
    source text NOT NULL CHECK (source IN ('MERCHANT','PROCESSOR','BANK')),
    source_event_id text NOT NULL,
    source_record_id text NOT NULL,
    schema_version integer NOT NULL CHECK (schema_version = 1),
    event_type text NOT NULL,
    payment_ref text,
    order_ref text,
    payout_ref text,
    related_record_ref text,
    occurred_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    amount_minor bigint NOT NULL,
    currency text NOT NULL CHECK (currency = 'INR'),
    canonical_payload jsonb NOT NULL,
    canonical_bytes bytea NOT NULL,
    raw_payload bytea NOT NULL CHECK (octet_length(raw_payload) BETWEEN 1 AND 65536),
    payload_hash text NOT NULL CHECK (payload_hash ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY (tenant_id, event_id),
    UNIQUE (tenant_id, source, source_event_id),
    UNIQUE (tenant_id, event_id, currency)
);
CREATE INDEX source_payment ON source_events (tenant_id, payment_ref, occurred_at, event_id);
CREATE INDEX source_payout ON source_events (tenant_id, payout_ref, occurred_at, event_id);
CREATE TABLE ingest_conflicts (
    tenant_id text NOT NULL,
    event_id uuid NOT NULL,
    original_hash text NOT NULL,
    conflicting_hash text NOT NULL,
    raw_payload bytea NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, event_id, conflicting_hash),
    FOREIGN KEY (tenant_id, event_id) REFERENCES source_events
);
CREATE TABLE work_items (
    work_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id text NOT NULL,
    event_id uuid NOT NULL,
    status text NOT NULL DEFAULT 'READY' CHECK (status IN ('READY','WAITING','DONE','QUARANTINED')),
    reason text,
    completed_at timestamptz,
    UNIQUE (tenant_id, event_id),
    FOREIGN KEY (tenant_id, event_id) REFERENCES source_events,
    CHECK ((status IN ('DONE','QUARANTINED')) = (completed_at IS NOT NULL))
);
CREATE INDEX work_ready ON work_items (work_id) WHERE status = 'READY';
CREATE INDEX work_tenant_waiting ON work_items (tenant_id, event_id) WHERE status = 'WAITING';
CREATE TABLE audit_events (
    audit_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id text NOT NULL,
    event_id uuid NOT NULL,
    action text NOT NULL,
    actor text NOT NULL,
    correlation_id uuid,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (tenant_id, event_id) REFERENCES source_events
);
CREATE TABLE economic_facts (
    tenant_id text NOT NULL,
    source text NOT NULL,
    event_type text NOT NULL,
    source_record_id text NOT NULL,
    event_id uuid NOT NULL,
    PRIMARY KEY (tenant_id, source, event_type, source_record_id),
    UNIQUE (tenant_id, event_id),
    FOREIGN KEY (tenant_id, event_id) REFERENCES source_events
);
CREATE INDEX source_related ON source_events (tenant_id, source, event_type, related_record_ref);
CREATE TABLE ledger_accounts (
    tenant_id text NOT NULL REFERENCES tenants,
    account_code text NOT NULL,
    currency text NOT NULL CHECK (currency = 'INR'),
    normal_side text NOT NULL CHECK (normal_side IN ('DEBIT','CREDIT')),
    PRIMARY KEY (tenant_id, account_code, currency)
);
INSERT INTO ledger_accounts
SELECT tenant_id, code, 'INR', side
FROM tenants CROSS JOIN (VALUES
    ('PROCESSOR_RECEIVABLE','DEBIT'), ('BANK_CASH','DEBIT'), ('SALES_REVENUE','CREDIT'),
    ('PROCESSING_FEE_EXPENSE','DEBIT'), ('SALES_RETURNS','DEBIT'), ('CHARGEBACK_EXPENSE','DEBIT')
) AS accounts(code, side);
CREATE TABLE journals (
    tenant_id text NOT NULL,
    journal_id uuid NOT NULL,
    economic_effect_key text NOT NULL,
    currency text NOT NULL,
    event_id uuid NOT NULL,
    reversal_of uuid,
    effective_at timestamptz NOT NULL,
    posted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    rule_version integer NOT NULL DEFAULT 1 CHECK (rule_version = 1),
    PRIMARY KEY (tenant_id, journal_id),
    UNIQUE (tenant_id, journal_id, currency),
    UNIQUE (tenant_id, economic_effect_key),
    UNIQUE (tenant_id, event_id),
    FOREIGN KEY (tenant_id, event_id, currency) REFERENCES source_events (tenant_id, event_id, currency),
    FOREIGN KEY (tenant_id, reversal_of, currency) REFERENCES journals (tenant_id, journal_id, currency),
    CHECK (reversal_of IS DISTINCT FROM journal_id)
);
CREATE TABLE journal_lines (
    tenant_id text NOT NULL,
    journal_id uuid NOT NULL,
    line_no smallint NOT NULL CHECK (line_no IN (1,2)),
    account_code text NOT NULL,
    currency text NOT NULL,
    side text NOT NULL CHECK (side IN ('DEBIT','CREDIT')),
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    PRIMARY KEY (tenant_id, journal_id, line_no),
    FOREIGN KEY (tenant_id, journal_id, currency) REFERENCES journals (tenant_id, journal_id, currency),
    FOREIGN KEY (tenant_id, account_code, currency) REFERENCES ledger_accounts
);
CREATE INDEX line_account ON journal_lines (tenant_id, account_code);
CREATE FUNCTION enforce_journal_balance() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.journal_lines
        WHERE tenant_id = NEW.tenant_id AND journal_id = NEW.journal_id
        GROUP BY tenant_id, journal_id
        HAVING count(*) = 2 AND count(DISTINCT account_code) = 2
           AND sum(CASE WHEN side = 'DEBIT' THEN amount_minor::numeric ELSE -amount_minor::numeric END) = 0
    ) THEN
        RAISE EXCEPTION 'journal must have two distinct accounts and balance' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END;
$$;
CREATE CONSTRAINT TRIGGER journal_balanced_at_commit AFTER INSERT ON journals
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION enforce_journal_balance();
GRANT SELECT, INSERT ON source_events, ingest_conflicts, audit_events, economic_facts, journals, journal_lines TO verity_runtime;
GRANT SELECT ON work_items, ledger_accounts TO verity_runtime;
GRANT INSERT (tenant_id, event_id), UPDATE (status, reason, completed_at) ON work_items TO verity_runtime;
GRANT USAGE ON SEQUENCE work_items_work_id_seq, audit_events_audit_id_seq TO verity_runtime;
