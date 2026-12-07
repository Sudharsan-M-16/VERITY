CREATE TABLE shortfall_reversal_proposals (
    tenant_id text NOT NULL,
    proposal_id uuid NOT NULL,
    payout_ref text NOT NULL,
    original_journal_id uuid NOT NULL,
    evidence_id uuid NOT NULL,
    maker text NOT NULL,
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 500),
    policy_version integer NOT NULL,
    observation jsonb NOT NULL,
    proposed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,proposal_id),
    UNIQUE (tenant_id,proposal_id,original_journal_id,maker),
    FOREIGN KEY (tenant_id,original_journal_id) REFERENCES journals,
    FOREIGN KEY (tenant_id,evidence_id) REFERENCES source_events,
    FOREIGN KEY (tenant_id,policy_version) REFERENCES payout_policies
);
CREATE TABLE shortfall_reversal_approvals (
    tenant_id text NOT NULL,
    proposal_id uuid NOT NULL,
    original_journal_id uuid NOT NULL,
    maker text NOT NULL,
    reviewer text NOT NULL CHECK (reviewer<>maker),
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 500),
    approved_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,proposal_id),
    UNIQUE (tenant_id,original_journal_id),
    UNIQUE (tenant_id,proposal_id,original_journal_id),
    FOREIGN KEY (tenant_id,proposal_id,original_journal_id,maker) REFERENCES shortfall_reversal_proposals
        (tenant_id,proposal_id,original_journal_id,maker)
);
ALTER TABLE journals ADD COLUMN shortfall_reversal_id uuid;
ALTER TABLE journals DROP CONSTRAINT one_journal_origin;
ALTER TABLE journals ADD CONSTRAINT one_journal_origin CHECK (
    (event_id IS NOT NULL AND adjustment_id IS NULL AND shortfall_reversal_id IS NULL)
    OR (event_id IS NULL AND adjustment_id IS NOT NULL AND shortfall_reversal_id IS NULL AND reversal_of IS NULL AND currency='INR')
    OR (event_id IS NULL AND adjustment_id IS NULL AND shortfall_reversal_id IS NOT NULL AND reversal_of IS NOT NULL AND currency='INR'));
ALTER TABLE journals ADD UNIQUE (tenant_id,shortfall_reversal_id);
ALTER TABLE journals ADD FOREIGN KEY (tenant_id,shortfall_reversal_id,reversal_of)
    REFERENCES shortfall_reversal_approvals (tenant_id,proposal_id,original_journal_id);

CREATE FUNCTION post_shortfall_reversal() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
DECLARE
    p public.shortfall_reversal_proposals%ROWTYPE;
    j uuid := gen_random_uuid();
    amount bigint;
BEGIN
    SELECT * INTO STRICT p FROM public.shortfall_reversal_proposals
    WHERE (tenant_id,proposal_id)=(NEW.tenant_id,NEW.proposal_id);
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant_id,923732));
    PERFORM public.lock_payout_receipts(NEW.tenant_id,p.payout_ref);
    IF p.policy_version IS DISTINCT FROM (SELECT max(version) FROM public.payout_policies WHERE tenant_id=NEW.tenant_id)
       OR p.observation IS DISTINCT FROM public.payout_release_observation(NEW.tenant_id,p.payout_ref)
       OR jsonb_array_length(p.observation)>256
       OR NOT EXISTS (SELECT 1 FROM public.source_events WHERE
           (tenant_id,payout_ref,event_id)=(NEW.tenant_id,p.payout_ref,p.evidence_id))
    THEN RAISE EXCEPTION 'reversal evidence is stale or invalid' USING ERRCODE='23514'; END IF;
    SELECT a.amount_minor INTO STRICT amount
    FROM public.journals original JOIN public.payout_shortfall_adjustments a
        ON (a.tenant_id,a.proposal_id)=(original.tenant_id,original.adjustment_id)
    WHERE (original.tenant_id,original.journal_id,a.payout_ref)=(NEW.tenant_id,NEW.original_journal_id,p.payout_ref);
    INSERT INTO public.journals (tenant_id,journal_id,economic_effect_key,currency,shortfall_reversal_id,reversal_of,effective_at)
    VALUES (NEW.tenant_id,j,'SHORTFALL_REVERSAL:'||NEW.original_journal_id,'INR',NEW.proposal_id,
            NEW.original_journal_id,NEW.approved_at);
    INSERT INTO public.journal_lines (tenant_id,journal_id,line_no,account_code,currency,side,amount_minor)
    VALUES (NEW.tenant_id,j,1,'PROCESSOR_RECEIVABLE','INR','DEBIT',amount),
           (NEW.tenant_id,j,2,'SETTLEMENT_SHORTFALL_EXPENSE','INR','CREDIT',amount);
    RETURN NEW;
END
$$;
CREATE TRIGGER post_shortfall_reversal AFTER INSERT ON shortfall_reversal_approvals
FOR EACH ROW EXECUTE FUNCTION post_shortfall_reversal();
REVOKE ALL ON FUNCTION post_shortfall_reversal() FROM PUBLIC;
GRANT SELECT,INSERT ON shortfall_reversal_proposals,shortfall_reversal_approvals TO verity_runtime;
