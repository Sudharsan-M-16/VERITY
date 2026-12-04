\set ON_ERROR_STOP on
BEGIN READ ONLY;
SELECT DISTINCT ON (payment_ref) jsonb_build_object('paymentRef',payment_ref,'status',status,
    'expectedMinor',details->'expectedMinor','observedMinor',details->'observedMinor','deltaMinor',details->'deltaMinor')
FROM payment_decisions
WHERE tenant_id='demo-merchant-01' AND starts_with(payment_ref, :'prefix')
ORDER BY payment_ref,decision_id DESC;
COMMIT;
