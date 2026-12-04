ALTER TABLE payout_recommendations ADD UNIQUE (tenant_id,payout_ref,recommendation_id);
CREATE TABLE payout_recommendation_approvals (
    tenant_id text NOT NULL,
    payout_ref text NOT NULL,
    recommendation_id uuid NOT NULL,
    maker text NOT NULL,
    reviewer text NOT NULL CHECK (reviewer<>maker),
    note text NOT NULL CHECK (length(btrim(note)) BETWEEN 1 AND 500),
    approved_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,payout_ref),
    UNIQUE (tenant_id,payout_ref,recommendation_id),
    FOREIGN KEY (tenant_id,payout_ref,recommendation_id)
        REFERENCES payout_recommendations (tenant_id,payout_ref,recommendation_id)
);

CREATE TABLE payout_movement_ownership (
    tenant_id text NOT NULL,
    payout_ref text NOT NULL,
    event_id uuid NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor <> 0),
    event_type text NOT NULL,
    automatic_decision_id bigint,
    recommendation_id uuid,
    PRIMARY KEY (tenant_id,event_id),
    CHECK ((automatic_decision_id IS NULL) <> (recommendation_id IS NULL)),
    FOREIGN KEY (tenant_id,payout_ref,event_id,amount_minor,event_type)
        REFERENCES source_events (tenant_id,payout_ref,event_id,amount_minor,event_type),
    FOREIGN KEY (tenant_id,event_id) REFERENCES economic_facts (tenant_id,event_id),
    FOREIGN KEY (tenant_id,payout_ref,automatic_decision_id,event_id)
        REFERENCES payout_allocations (tenant_id,payout_ref,decision_id,event_id),
    FOREIGN KEY (tenant_id,payout_ref,recommendation_id)
        REFERENCES payout_recommendation_approvals (tenant_id,payout_ref,recommendation_id)
);
CREATE INDEX payout_ownership_scope ON payout_movement_ownership (tenant_id,payout_ref);
INSERT INTO payout_movement_ownership
    (tenant_id,payout_ref,event_id,amount_minor,event_type,automatic_decision_id)
SELECT a.tenant_id,a.payout_ref,a.event_id,a.amount_minor,a.event_type,a.decision_id
FROM payout_allocations a JOIN (
    SELECT DISTINCT ON (tenant_id,payout_ref) tenant_id,payout_ref,decision_id
    FROM payout_decisions ORDER BY tenant_id,payout_ref,decision_id DESC
) latest USING (tenant_id,payout_ref,decision_id);

CREATE FUNCTION lock_payout_receipts(tenant text, payout text) RETURNS void
LANGUAGE sql SET search_path = pg_catalog, public AS $$
    SELECT pg_advisory_xact_lock(hashtextextended(tenant || ':' || payout, 108731));
$$;

CREATE FUNCTION serialize_payout_receipt() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    PERFORM public.lock_payout_receipts(NEW.tenant_id,NEW.payout_ref);
    RETURN NEW;
END
$$;
CREATE TRIGGER serialize_payout_receipt BEFORE INSERT ON source_events
    FOR EACH ROW WHEN (NEW.payout_ref IS NOT NULL) EXECUTE FUNCTION serialize_payout_receipt();

CREATE FUNCTION retire_automatic_owners() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant_id,923732));
    IF NEW.decision_id = (
        SELECT max(d.decision_id) FROM public.payout_decisions d
        WHERE d.tenant_id=NEW.tenant_id AND d.payout_ref=NEW.payout_ref
    ) THEN
        DELETE FROM public.payout_movement_ownership
        WHERE tenant_id=NEW.tenant_id AND payout_ref=NEW.payout_ref AND automatic_decision_id IS NOT NULL;
    END IF;
    RETURN NEW;
END
$$;
CREATE TRIGGER retire_automatic_owners AFTER INSERT ON payout_decisions
    FOR EACH ROW EXECUTE FUNCTION retire_automatic_owners();

CREATE FUNCTION claim_automatic_owner() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant_id,923732));
    IF EXISTS (SELECT 1 FROM public.payout_recommendation_approvals
               WHERE tenant_id=NEW.tenant_id AND payout_ref=NEW.payout_ref) THEN
        RAISE EXCEPTION 'the payout is already under manual ownership' USING ERRCODE='23514';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM public.payout_decisions d
        WHERE (d.tenant_id,d.payout_ref,d.decision_id)=(NEW.tenant_id,NEW.payout_ref,NEW.decision_id)
          AND d.decision_id=(SELECT max(head.decision_id) FROM public.payout_decisions head
                             WHERE head.tenant_id=NEW.tenant_id AND head.payout_ref=NEW.payout_ref)
          AND (d.details->'allocatedEventIds') ? NEW.event_id::text
    ) THEN
        RAISE EXCEPTION 'automatic allocation does not belong to the current decision' USING ERRCODE='23514';
    END IF;
    INSERT INTO public.payout_movement_ownership
        (tenant_id,payout_ref,event_id,amount_minor,event_type,automatic_decision_id)
    VALUES (NEW.tenant_id,NEW.payout_ref,NEW.event_id,NEW.amount_minor,NEW.event_type,NEW.decision_id);
    RETURN NEW;
END
$$;
CREATE TRIGGER claim_automatic_owner AFTER INSERT ON payout_allocations
    FOR EACH ROW EXECUTE FUNCTION claim_automatic_owner();

CREATE FUNCTION claim_approved_recommendation() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
DECLARE
    r public.payout_recommendations%ROWTYPE;
    movements uuid[];
    declared numeric;
    observed numeric;
    expected numeric;
    banks integer;
    declarations integer;
    captures integer;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant_id,923732));
    PERFORM public.lock_payout_receipts(NEW.tenant_id,NEW.payout_ref);
    SELECT * INTO STRICT r FROM public.payout_recommendations
    WHERE (tenant_id,payout_ref,recommendation_id)=(NEW.tenant_id,NEW.payout_ref,NEW.recommendation_id);
    IF r.created_by<>NEW.maker OR r.outcome->>'status' IS DISTINCT FROM 'UNIQUE'
       OR jsonb_array_length(r.snapshot)>256
       OR r.rule_version IS DISTINCT FROM (SELECT max(version) FROM public.payout_policies WHERE tenant_id=NEW.tenant_id)
       OR EXISTS (SELECT 1 FROM public.payout_shortfall_adjustments
                  WHERE tenant_id=NEW.tenant_id AND payout_ref=NEW.payout_ref)
       OR EXISTS (
           SELECT 1 FROM public.source_events e LEFT JOIN public.work_items w USING (tenant_id,event_id)
           WHERE e.tenant_id=NEW.tenant_id AND e.payout_ref=NEW.payout_ref
             AND (w.status IS DISTINCT FROM 'DONE' OR w.reason IS NOT NULL OR e.event_type='BANK_REVERSAL'
                OR NOT EXISTS (SELECT 1 FROM jsonb_array_elements(r.snapshot) s
                               WHERE s->>'id'=e.event_id::text AND s->>'state'='DONE' AND s->>'reason' IS NULL))
       ) THEN
        RAISE EXCEPTION 'recommendation is stale or ineligible' USING ERRCODE='23514';
    END IF;
    SELECT array_agg(m.id) INTO movements FROM (
        SELECT r.anchor_id AS id UNION
        SELECT j.id::uuid FROM jsonb_array_elements_text(r.outcome->'candidates') j(id)
    ) m;
    SELECT sum(amount_minor::numeric) FILTER (WHERE event_type='PAYOUT_DECLARED'),
           sum(amount_minor::numeric) FILTER (WHERE event_type='BANK_SETTLEMENT'),
           sum(CASE WHEN event_type IN ('CAPTURE','CHARGEBACK_REVERSAL') THEN abs(amount_minor::numeric)
                    WHEN event_type IN ('REFUND','PROCESSING_FEE','CHARGEBACK_DEBIT') THEN -abs(amount_minor::numeric)
                    ELSE 0 END),
           count(*) FILTER (WHERE event_type='BANK_SETTLEMENT'),
           count(*) FILTER (WHERE event_type='PAYOUT_DECLARED'),
           count(*) FILTER (WHERE event_type='CAPTURE' AND amount_minor>0)
    INTO declared, observed, expected, banks, declarations, captures
    FROM public.source_events
    WHERE tenant_id=NEW.tenant_id AND payout_ref=NEW.payout_ref;
    IF banks=0 OR declarations=0 OR captures=0 OR (banks<>1 AND declarations<>1)
       OR cardinality(movements)<>banks+declarations OR declared<=0
       OR declared IS DISTINCT FROM observed OR declared IS DISTINCT FROM expected
       OR EXISTS (
           SELECT 1 FROM public.source_events e
           WHERE e.tenant_id=NEW.tenant_id AND e.payout_ref=NEW.payout_ref
             AND e.event_type IN ('BANK_SETTLEMENT','PAYOUT_DECLARED')
             AND (e.event_id<>ALL(movements) OR e.amount_minor<=0)
       ) OR EXISTS (
           SELECT 1 FROM public.source_events bank
           WHERE bank.tenant_id=NEW.tenant_id AND bank.payout_ref=NEW.payout_ref AND bank.event_type='BANK_SETTLEMENT'
             AND bank.related_record_ref IS NOT NULL
             AND NOT EXISTS (SELECT 1 FROM public.source_events declaration
                             WHERE declaration.tenant_id=bank.tenant_id AND declaration.payout_ref=bank.payout_ref
                               AND declaration.event_type='PAYOUT_DECLARED'
                               AND declaration.source_record_id=bank.related_record_ref)
       ) THEN
        RAISE EXCEPTION 'approval requires a complete exact allocation' USING ERRCODE='23514';
    END IF;
    INSERT INTO public.payout_movement_ownership
        (tenant_id,payout_ref,event_id,amount_minor,event_type,recommendation_id)
    SELECT tenant_id,payout_ref,event_id,amount_minor,event_type,NEW.recommendation_id
    FROM public.source_events
    WHERE tenant_id=NEW.tenant_id AND payout_ref=NEW.payout_ref AND amount_minor<>0
      AND event_type IN ('PAYOUT_DECLARED','BANK_SETTLEMENT','CAPTURE','REFUND','PROCESSING_FEE',
                         'CHARGEBACK_DEBIT','CHARGEBACK_REVERSAL');
    RETURN NEW;
END
$$;
CREATE TRIGGER claim_approved_recommendation AFTER INSERT ON payout_recommendation_approvals
    FOR EACH ROW EXECUTE FUNCTION claim_approved_recommendation();

CREATE FUNCTION reject_manual_payout_writeoff() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant_id,923732));
    IF EXISTS (SELECT 1 FROM public.payout_recommendation_approvals
               WHERE tenant_id=NEW.tenant_id AND payout_ref=NEW.payout_ref) THEN
        RAISE EXCEPTION 'a manually allocated payout cannot be written off' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END
$$;
CREATE TRIGGER reject_manual_payout_writeoff BEFORE INSERT ON payout_shortfall_adjustments
    FOR EACH ROW EXECUTE FUNCTION reject_manual_payout_writeoff();

REVOKE EXECUTE ON FUNCTION serialize_payout_receipt(), retire_automatic_owners(), claim_automatic_owner(),
    claim_approved_recommendation(), reject_manual_payout_writeoff() FROM PUBLIC;
GRANT SELECT ON payout_movement_ownership TO verity_runtime;
GRANT SELECT, INSERT ON payout_recommendation_approvals TO verity_runtime;
