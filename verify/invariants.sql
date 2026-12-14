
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
SELECT 'allocation_projection_disagreements', count(*) FROM (
SELECT d.tenant_id,d.payout_ref FROM latest d
WHERE (ARRAY(SELECT a.event_id::text FROM payout_allocations a
            WHERE (a.tenant_id,a.payout_ref,a.decision_id)=(d.tenant_id,d.payout_ref,d.decision_id) ORDER BY a.event_id)
      IS DISTINCT FROM ARRAY(SELECT j.event_id FROM jsonb_array_elements_text(d.details->'allocatedEventIds') j(event_id)
                             ORDER BY j.event_id))
   OR (ARRAY(SELECT o.event_id::text FROM payout_movement_ownership o
             WHERE o.tenant_id=d.tenant_id AND o.payout_ref=d.payout_ref AND o.automatic_decision_id=d.decision_id
             ORDER BY o.event_id)
       IS DISTINCT FROM ARRAY(SELECT j.event_id FROM jsonb_array_elements_text(d.details->'allocatedEventIds') j(event_id)
                              ORDER BY j.event_id))
UNION ALL
SELECT o.tenant_id,o.payout_ref FROM payout_movement_ownership o
WHERE o.automatic_decision_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM latest d WHERE (d.tenant_id,d.payout_ref,d.decision_id)=
                   (o.tenant_id,o.payout_ref,o.automatic_decision_id))
UNION ALL
SELECT r.tenant_id,r.payout_ref FROM payout_recommendation_approvals r
JOIN payout_recommendations s USING (tenant_id,payout_ref,recommendation_id)
WHERE r.maker<>s.created_by OR r.maker=r.reviewer
   OR ARRAY(SELECT o.event_id::text FROM payout_manual_movements o
            WHERE o.tenant_id=r.tenant_id AND o.payout_ref=r.payout_ref AND o.recommendation_id=r.recommendation_id
            ORDER BY o.event_id::text) IS DISTINCT FROM
      ARRAY(SELECT e->>'id' FROM jsonb_array_elements(s.snapshot) e
            WHERE (e->>'amount')::numeric<>0 AND e->>'type' IN
                ('PAYOUT_DECLARED','BANK_SETTLEMENT','CAPTURE','REFUND','PROCESSING_FEE','CHARGEBACK_DEBIT','CHARGEBACK_REVERSAL')
            ORDER BY e->>'id')
   OR EXISTS (SELECT 1 FROM active_manual_payouts a JOIN payout_movement_ownership o USING (tenant_id,payout_ref)
              WHERE a.tenant_id=r.tenant_id AND a.payout_ref=r.payout_ref
                                                    AND o.automatic_decision_id IS NOT NULL)
   OR ARRAY(SELECT o.event_id FROM payout_movement_ownership o
            WHERE (o.tenant_id,o.payout_ref,o.recommendation_id)=(r.tenant_id,r.payout_ref,r.recommendation_id)
            ORDER BY o.event_id) IS DISTINCT FROM
      ARRAY(SELECT h.event_id FROM payout_manual_movements h JOIN active_manual_payouts a
            USING (tenant_id,payout_ref,recommendation_id)
            WHERE (h.tenant_id,h.payout_ref,h.recommendation_id)=(r.tenant_id,r.payout_ref,r.recommendation_id)
            ORDER BY h.event_id)
) failed;
-- A reversal must reference the journal of the specific parent named on the
-- source receipt. Two balanced journals with interchanged parents are wrong.
SELECT 'posted_without_economic_fact',count(*) FROM journals j LEFT JOIN economic_facts f USING (tenant_id,event_id)
WHERE (j.event_id IS NOT NULL AND (f.event_id IS NULL OR
    CASE WHEN f.event_type IN ('BANK_REVERSAL','CHARGEBACK_REVERSAL') THEN NOT EXISTS (
        SELECT 1 FROM source_events e
        JOIN economic_facts parent ON (parent.tenant_id,parent.source,parent.source_record_id)
            =(e.tenant_id,e.source,e.related_record_ref)
          AND parent.event_type=CASE e.event_type
              WHEN 'BANK_REVERSAL' THEN 'BANK_SETTLEMENT'
              WHEN 'CHARGEBACK_REVERSAL' THEN 'CHARGEBACK_DEBIT' END
        JOIN journals original ON (original.tenant_id,original.event_id)=(parent.tenant_id,parent.event_id)
        WHERE (e.tenant_id,e.event_id)=(j.tenant_id,j.event_id)
          AND original.journal_id=j.reversal_of AND original.currency=j.currency
    ) ELSE j.reversal_of IS NOT NULL END)) OR (
    j.adjustment_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM payout_shortfall_adjustments a
        JOIN payout_resolution_reviews r USING (tenant_id,proposal_id)
        JOIN payout_resolution_proposals p USING (tenant_id,proposal_id)
        JOIN journal_lines debit ON (debit.tenant_id,debit.journal_id,debit.line_no)=(j.tenant_id,j.journal_id,1)
        JOIN journal_lines credit ON (credit.tenant_id,credit.journal_id,credit.line_no)=(j.tenant_id,j.journal_id,2)
        WHERE (a.tenant_id,a.proposal_id)=(j.tenant_id,j.adjustment_id)
          AND r.verdict='APPROVED' AND r.maker<>r.reviewer AND a.payout_ref=r.payout_ref
          AND a.amount_minor=p.shortfall_minor AND j.economic_effect_key='PAYOUT_SHORTFALL:' || a.payout_ref
          AND debit.side='DEBIT' AND debit.account_code='SETTLEMENT_SHORTFALL_EXPENSE' AND debit.amount_minor=a.amount_minor
          AND credit.side='CREDIT' AND credit.account_code='PROCESSOR_RECEIVABLE' AND credit.amount_minor=a.amount_minor
    )) OR (j.shortfall_reversal_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM shortfall_reversal_approvals r
        JOIN journals o ON (o.tenant_id,o.journal_id)=(r.tenant_id,r.original_journal_id)
        JOIN payout_shortfall_adjustments a ON (a.tenant_id,a.proposal_id)=(o.tenant_id,o.adjustment_id)
        JOIN journal_lines d ON (d.tenant_id,d.journal_id,d.line_no)=(j.tenant_id,j.journal_id,1)
        JOIN journal_lines c ON (c.tenant_id,c.journal_id,c.line_no)=(j.tenant_id,j.journal_id,2)
        WHERE (r.tenant_id,r.proposal_id,r.original_journal_id)=(j.tenant_id,j.shortfall_reversal_id,j.reversal_of)
          AND r.maker<>r.reviewer AND d.side='DEBIT' AND d.account_code='PROCESSOR_RECEIVABLE'
          AND c.side='CREDIT' AND c.account_code='SETTLEMENT_SHORTFALL_EXPENSE'
          AND d.amount_minor=a.amount_minor AND c.amount_minor=a.amount_minor
    ));
SELECT 'payment_case_evidence_disagreements',count(*) FROM payment_decisions d
WHERE ARRAY(SELECT e.event_id::text FROM payment_evidence e
            WHERE (e.tenant_id,e.payment_ref,e.decision_id)=(d.tenant_id,d.payment_ref,d.decision_id) ORDER BY e.event_id)
      IS DISTINCT FROM ARRAY(SELECT j.event_id FROM jsonb_array_elements_text(d.details->'evidenceEventIds') j(event_id)
                             ORDER BY j.event_id);
COMMIT;
