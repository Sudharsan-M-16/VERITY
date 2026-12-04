
\set ON_ERROR_STOP on
BEGIN READ ONLY;
SELECT 'unbalanced_journals', count(*) FROM (
    SELECT j.tenant_id, j.journal_id FROM journals j LEFT JOIN journal_lines l USING (tenant_id,journal_id,currency)
    GROUP BY j.tenant_id,j.journal_id
    HAVING count(l.line_no) <> 2 OR count(DISTINCT l.account_code) <> 2
       OR coalesce(sum(CASE l.side WHEN 'DEBIT' THEN l.amount_minor::numeric ELSE -l.amount_minor::numeric END),0) <> 0
) failed;
SELECT 'events_without_work', count(*) FROM source_events e LEFT JOIN work_items w USING (tenant_id,event_id)
WHERE w.work_id IS NULL;
SELECT 'duplicate_economic_effects', count(*) FROM (
    SELECT tenant_id,economic_effect_key FROM journals GROUP BY tenant_id,economic_effect_key HAVING count(*)>1
) failed;
SELECT 'work_not_done', count(*) FROM work_items WHERE status<>'DONE';
SELECT 'cross_payout_reuse', count(*) FROM (
    SELECT d.tenant_id, allocation.event_id FROM (
        SELECT DISTINCT ON (tenant_id,payout_ref) tenant_id,payout_ref,details FROM payout_decisions
        ORDER BY tenant_id,payout_ref,decision_id DESC
    ) d CROSS JOIN LATERAL jsonb_array_elements_text(d.details->'allocatedEventIds') allocation(event_id)
    GROUP BY d.tenant_id,allocation.event_id HAVING count(*)>1
) failed;
WITH latest AS (
    SELECT DISTINCT ON (tenant_id,payout_ref) tenant_id,payout_ref,decision_id,details
    FROM payout_decisions ORDER BY tenant_id,payout_ref,decision_id DESC
)
SELECT 'allocation_projection_disagreements', count(*) FROM latest d
WHERE ARRAY(SELECT a.event_id::text FROM payout_allocations a
            WHERE (a.tenant_id,a.payout_ref,a.decision_id)=(d.tenant_id,d.payout_ref,d.decision_id) ORDER BY a.event_id)
      IS DISTINCT FROM ARRAY(SELECT j.event_id FROM jsonb_array_elements_text(d.details->'allocatedEventIds') j(event_id)
                             ORDER BY j.event_id);
SELECT 'posted_without_economic_fact',count(*) FROM journals j LEFT JOIN economic_facts f USING (tenant_id,event_id)
WHERE f.event_id IS NULL;
SELECT 'payment_case_evidence_disagreements',count(*) FROM payment_decisions d
WHERE ARRAY(SELECT e.event_id::text FROM payment_evidence e
            WHERE (e.tenant_id,e.payment_ref,e.decision_id)=(d.tenant_id,d.payment_ref,d.decision_id) ORDER BY e.event_id)
      IS DISTINCT FROM ARRAY(SELECT j.event_id FROM jsonb_array_elements_text(d.details->'evidenceEventIds') j(event_id)
                             ORDER BY j.event_id);
COMMIT;
