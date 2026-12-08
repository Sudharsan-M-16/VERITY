\set ON_ERROR_STOP on
\if :{?tenant}
\else
\set tenant demo-merchant-01
\endif
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT jsonb_build_object('kind','receipt','eventId',e.event_id,'source',e.source,'sourceEventId',e.source_event_id,'status',w.status)
FROM source_events e LEFT JOIN work_items w USING (tenant_id,event_id)
WHERE e.tenant_id=:'tenant' AND starts_with(e.source_event_id,:'prefix');

SELECT DISTINCT ON (payout_ref) jsonb_build_object('kind','payout','ref',payout_ref,'details',details)
FROM payout_decisions
WHERE tenant_id=:'tenant' AND starts_with(payout_ref,:'prefix')
ORDER BY payout_ref,decision_id DESC;

SELECT jsonb_build_object('kind','journal','economicEffectKey',j.economic_effect_key,'eventId',j.event_id,
    'currency',j.currency,'amountMinor',max(l.amount_minor),
    'debit',max(l.account_code) FILTER (WHERE l.side='DEBIT'),
    'credit',max(l.account_code) FILTER (WHERE l.side='CREDIT'))
FROM source_events e JOIN journals j USING (tenant_id,event_id)
JOIN journal_lines l USING (tenant_id,journal_id)
WHERE e.tenant_id=:'tenant' AND starts_with(e.source_event_id,:'prefix')
GROUP BY j.tenant_id,j.journal_id;
COMMIT;
