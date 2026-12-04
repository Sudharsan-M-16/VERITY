CREATE TABLE payout_recommendations (
    tenant_id text NOT NULL REFERENCES tenants,
    recommendation_id uuid NOT NULL,
    payout_ref text NOT NULL,
    anchor_id uuid NOT NULL,
    rule_version integer NOT NULL,
    scope_digest text NOT NULL CHECK (scope_digest ~ '^[a-f0-9]{64}$'),
    request jsonb NOT NULL CHECK (jsonb_typeof(request)='object'),
    snapshot jsonb NOT NULL CHECK (jsonb_typeof(snapshot)='array' AND jsonb_array_length(snapshot)<=257),
    outcome jsonb NOT NULL CHECK (jsonb_typeof(outcome)='object'),
    created_by text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,recommendation_id),
    FOREIGN KEY (tenant_id,rule_version) REFERENCES payout_policies (tenant_id,version),
    FOREIGN KEY (tenant_id,anchor_id) REFERENCES source_events (tenant_id,event_id)
);
CREATE INDEX payout_recommendation_scope ON payout_recommendations (tenant_id,payout_ref,scope_digest);
GRANT SELECT, INSERT ON payout_recommendations TO verity_runtime;
