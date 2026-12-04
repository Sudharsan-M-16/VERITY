CREATE TABLE payout_policies (
    tenant_id text NOT NULL REFERENCES tenants,
    version integer NOT NULL,
    max_bank_candidates integer,
    published_by text NOT NULL,
    published_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    preview_digest text,
    preview_payout_ref text,
    preview_as_of timestamptz,
    PRIMARY KEY (tenant_id, version),
    CHECK ((version = 1 AND max_bank_candidates IS NULL AND preview_digest IS NULL
            AND preview_payout_ref IS NULL AND preview_as_of IS NULL)
        OR (version > 1 AND max_bank_candidates IS NOT NULL AND max_bank_candidates BETWEEN 1 AND 100
            AND preview_digest IS NOT NULL AND preview_digest ~ '^[a-f0-9]{64}$'
            AND preview_payout_ref IS NOT NULL AND preview_as_of IS NOT NULL))
);
INSERT INTO payout_policies (tenant_id, version, published_by)
SELECT tenant_id, 1, 'migration' FROM tenants;

CREATE FUNCTION seed_payout_policy() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO payout_policies (tenant_id, version, published_by) VALUES (NEW.tenant_id, 1, 'provisioning');
    RETURN NEW;
END
$$;
CREATE TRIGGER seed_payout_policy AFTER INSERT ON tenants
    FOR EACH ROW EXECUTE FUNCTION seed_payout_policy();
GRANT SELECT, INSERT ON payout_policies TO verity_runtime;

ALTER TABLE payout_decisions ADD COLUMN rule_version integer
    GENERATED ALWAYS AS ((details->>'ruleVersion')::integer) STORED NOT NULL;
ALTER TABLE payout_decisions ADD FOREIGN KEY (tenant_id, rule_version) REFERENCES payout_policies;
CREATE INDEX audit_event_cutoff ON audit_events (tenant_id, event_id, recorded_at DESC, audit_id DESC);
