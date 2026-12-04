\set ON_ERROR_STOP on
BEGIN READ ONLY;
WITH latest AS (
    SELECT DISTINCT ON (tenant_id,payout_ref) tenant_id,payout_ref,status,decided_at
    FROM payout_decisions WHERE starts_with(payout_ref, :'prefix')
    ORDER BY tenant_id,payout_ref,decision_id DESC
), receipts AS (
    SELECT tenant_id,payout_ref,min(received_at) AS first_received,max(received_at) AS last_received
    FROM source_events WHERE starts_with(payout_ref, :'prefix') GROUP BY tenant_id,payout_ref
), elapsed AS (
    SELECT extract(epoch FROM (decided_at-first_received))*1000 AS first_ms,
           extract(epoch FROM (decided_at-last_received))*1000 AS last_ms
    FROM latest JOIN receipts USING (tenant_id,payout_ref)
    WHERE status IN ('MATCHED','AMOUNT_MISMATCH')
)
SELECT jsonb_build_object(
    'payout_samples',count(*),
    'first_receipt_to_final_decision_ms', percentile_cont(ARRAY[0.5,0.95,0.99]) WITHIN GROUP (ORDER BY first_ms),
    'last_receipt_to_final_decision_ms', percentile_cont(ARRAY[0.5,0.95,0.99]) WITHIN GROUP (ORDER BY last_ms),
    'negative_last_receipt_samples',count(*) FILTER (WHERE last_ms<0),
    'postgres_version',current_setting('server_version'),
    'fsync',current_setting('fsync'),
    'synchronous_commit',current_setting('synchronous_commit'),
    'default_transaction_isolation',current_setting('default_transaction_isolation')
) FROM elapsed;
COMMIT;
