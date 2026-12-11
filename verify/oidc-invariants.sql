WITH checks(name, passed) AS (
    VALUES
      ('oidc_review_and_distinct_actors', (SELECT count(*)=1 FROM payment_case_reviews
          WHERE tenant_id='demo-merchant-01' AND payment_ref='oidc-payment' AND verdict='APPROVED'
          AND maker LIKE 'oidc:%' AND reviewer LIKE 'oidc:%' AND maker<>reviewer)),
      ('fixture_journal', (SELECT count(*)=2 AND sum(amount_minor)=180 FROM journal_lines)),
      ('managed_keys_and_lineage', (SELECT count(*)=2 AND bool_and(octet_length(wrapped_secret)=60)
          AND count(*) FILTER (WHERE key_id='replacement-console-bank' AND replaces_key_id='managed-console-bank')=1
          FROM provisioned_source_keys WHERE tenant_id='demo-merchant-01' AND source='BANK')),
      ('managed_key_retired', EXISTS (SELECT 1 FROM signed_ingest_revocations
          WHERE tenant_id='demo-merchant-01' AND key_id='managed-console-bank')),
      ('one_operator_revocation', (SELECT count(*)=1 FROM operator_revocations)),
      ('rejected_delivery_not_persisted', NOT EXISTS (SELECT 1 FROM source_events
          WHERE source_event_id IN ('oidc-bank-retired','oidc-bank-foreign')))
)
SELECT name || '|' || CASE WHEN passed THEN '0' ELSE '1' END FROM checks;
