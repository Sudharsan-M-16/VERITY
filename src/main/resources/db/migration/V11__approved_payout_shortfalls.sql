INSERT INTO ledger_accounts (tenant_id,account_code,currency,normal_side)
SELECT tenant_id,'SETTLEMENT_SHORTFALL_EXPENSE','INR','DEBIT' FROM tenants;

ALTER TABLE payout_resolution_proposals ADD COLUMN shortfall_minor bigint CHECK (shortfall_minor > 0);
CREATE TABLE payout_shortfall_adjustments (
    tenant_id text NOT NULL,
    proposal_id uuid NOT NULL,
    payout_ref text NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    PRIMARY KEY (tenant_id,proposal_id),
    UNIQUE (tenant_id,payout_ref),
    FOREIGN KEY (tenant_id,proposal_id) REFERENCES payout_resolution_reviews (tenant_id,proposal_id)
);
GRANT SELECT ON payout_shortfall_adjustments TO verity_runtime;

ALTER TABLE journals ALTER COLUMN event_id DROP NOT NULL;
ALTER TABLE journals ADD COLUMN adjustment_id uuid;
ALTER TABLE journals ADD CONSTRAINT one_journal_origin CHECK (
    (event_id IS NOT NULL AND adjustment_id IS NULL)
    OR (event_id IS NULL AND adjustment_id IS NOT NULL AND reversal_of IS NULL AND currency='INR'));
ALTER TABLE journals ADD UNIQUE (tenant_id,adjustment_id);
ALTER TABLE journals ADD FOREIGN KEY (tenant_id,adjustment_id)
    REFERENCES payout_shortfall_adjustments (tenant_id,proposal_id);
REVOKE INSERT ON journals FROM verity_runtime;
GRANT INSERT (tenant_id,journal_id,economic_effect_key,currency,event_id,reversal_of,effective_at,posted_at,rule_version)
    ON journals TO verity_runtime;

CREATE FUNCTION confirmed_payout_shortfall(t text, ref text, version_id bigint, bank_id uuid) RETURNS bigint
LANGUAGE sql STABLE SET search_path = pg_catalog, public AS $$
    SELECT CASE WHEN -(d.details->>'deltaMinor')::numeric BETWEEN 1 AND 9223372036854775807
                THEN (-(d.details->>'deltaMinor')::numeric)::bigint END
    FROM public.payout_decisions d
    JOIN public.payout_evidence pe USING (tenant_id,payout_ref,decision_id)
    JOIN public.source_events bank ON (bank.tenant_id,bank.event_id)=(pe.tenant_id,pe.event_id)
    WHERE d.tenant_id=t AND d.payout_ref=ref AND d.decision_id=version_id AND bank.event_id=bank_id
      AND d.decision_id=(SELECT max(h.decision_id) FROM public.payout_decisions h WHERE h.tenant_id=t AND h.payout_ref=ref)
      AND d.rule_version=(SELECT max(p.version) FROM public.payout_policies p WHERE p.tenant_id=t)
      AND d.status='AMOUNT_MISMATCH' AND d.details->>'reason'='BANK_NET_DIFFERS'
      AND (d.details->>'declaredNetMinor')::numeric=(d.details->>'expectedNetMinor')::numeric
      AND (d.details->>'observedNetMinor')::numeric=bank.amount_minor
      AND (d.details->>'deltaMinor')::numeric=bank.amount_minor-(d.details->>'expectedNetMinor')::numeric
      AND bank.event_type='BANK_SETTLEMENT' AND bank.currency='INR' AND bank.amount_minor>0
      AND NOT EXISTS (SELECT 1 FROM public.payout_shortfall_adjustments a WHERE a.tenant_id=t AND a.payout_ref=ref)
      AND NOT EXISTS (
          SELECT 1 FROM public.source_events e LEFT JOIN public.work_items w USING (tenant_id,event_id)
          WHERE e.tenant_id=t AND e.payout_ref=ref AND (
              w.status IS DISTINCT FROM 'DONE'
              OR (e.event_type IN ('BANK_SETTLEMENT','BANK_REVERSAL') AND e.event_id<>bank_id)
              OR NOT EXISTS (SELECT 1 FROM public.payout_evidence p
                  WHERE (p.tenant_id,p.payout_ref,p.decision_id,p.event_id)=(e.tenant_id,e.payout_ref,version_id,e.event_id))
          )
      );
$$;
REVOKE EXECUTE ON FUNCTION confirmed_payout_shortfall(text,text,bigint,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION confirmed_payout_shortfall(text,text,bigint,uuid) TO verity_runtime;

CREATE FUNCTION post_approved_payout_shortfall() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
DECLARE
    proposal public.payout_resolution_proposals%ROWTYPE;
    journal uuid;
BEGIN
    SELECT * INTO STRICT proposal FROM public.payout_resolution_proposals p
        WHERE (p.tenant_id,p.proposal_id)=(NEW.tenant_id,NEW.proposal_id);
    IF NEW.verdict <> 'APPROVED' OR proposal.shortfall_minor IS NULL THEN
        RETURN NEW;
    END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant_id,923732));
    IF public.confirmed_payout_shortfall(NEW.tenant_id,NEW.payout_ref,NEW.decision_id,proposal.evidence_event_id)
        IS DISTINCT FROM proposal.shortfall_minor THEN
        RAISE EXCEPTION 'payout shortfall is stale or ineligible' USING ERRCODE='23514';
    END IF;
    journal := gen_random_uuid();
    INSERT INTO public.payout_shortfall_adjustments (tenant_id,proposal_id,payout_ref,amount_minor)
        VALUES (NEW.tenant_id,NEW.proposal_id,NEW.payout_ref,proposal.shortfall_minor);
    INSERT INTO public.journals (tenant_id,journal_id,economic_effect_key,currency,adjustment_id,effective_at)
        VALUES (NEW.tenant_id,journal,'PAYOUT_SHORTFALL:' || NEW.payout_ref,'INR',NEW.proposal_id,NEW.reviewed_at);
    INSERT INTO public.journal_lines (tenant_id,journal_id,line_no,account_code,currency,side,amount_minor)
        VALUES (NEW.tenant_id,journal,1,'SETTLEMENT_SHORTFALL_EXPENSE','INR','DEBIT',proposal.shortfall_minor),
               (NEW.tenant_id,journal,2,'PROCESSOR_RECEIVABLE','INR','CREDIT',proposal.shortfall_minor);
    RETURN NEW;
END
$$;
REVOKE EXECUTE ON FUNCTION post_approved_payout_shortfall() FROM PUBLIC;
CREATE TRIGGER post_approved_payout_shortfall AFTER INSERT ON payout_resolution_reviews
    FOR EACH ROW EXECUTE FUNCTION post_approved_payout_shortfall();
