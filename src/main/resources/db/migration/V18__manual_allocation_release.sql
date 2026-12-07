CREATE TABLE payout_manual_movements (
    tenant_id text NOT NULL,
    payout_ref text NOT NULL,
    recommendation_id uuid NOT NULL,
    event_id uuid NOT NULL,
    amount_minor bigint NOT NULL,
    event_type text NOT NULL,
    PRIMARY KEY (tenant_id,payout_ref,recommendation_id,event_id),
    FOREIGN KEY (tenant_id,payout_ref,recommendation_id) REFERENCES payout_recommendation_approvals
        (tenant_id,payout_ref,recommendation_id),
    FOREIGN KEY (tenant_id,payout_ref,event_id,amount_minor,event_type) REFERENCES source_events
        (tenant_id,payout_ref,event_id,amount_minor,event_type)
);
INSERT INTO payout_manual_movements
SELECT tenant_id,payout_ref,recommendation_id,event_id,amount_minor,event_type
FROM payout_movement_ownership WHERE recommendation_id IS NOT NULL;
CREATE FUNCTION preserve_manual_movement() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
BEGIN
    INSERT INTO public.payout_manual_movements
    VALUES (NEW.tenant_id,NEW.payout_ref,NEW.recommendation_id,NEW.event_id,NEW.amount_minor,NEW.event_type);
    RETURN NEW;
END
$$;
CREATE TRIGGER preserve_manual_movement AFTER INSERT ON payout_movement_ownership
FOR EACH ROW WHEN (NEW.recommendation_id IS NOT NULL) EXECUTE FUNCTION preserve_manual_movement();

CREATE TABLE payout_release_proposals (
    tenant_id text NOT NULL,
    release_id uuid NOT NULL,
    payout_ref text NOT NULL,
    recommendation_id uuid NOT NULL,
    maker text NOT NULL,
    evidence_id uuid NOT NULL,
    observation jsonb NOT NULL,
    policy_version integer NOT NULL,
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 500),
    proposed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,release_id),
    FOREIGN KEY (tenant_id,payout_ref,recommendation_id) REFERENCES payout_recommendation_approvals
        (tenant_id,payout_ref,recommendation_id),
    FOREIGN KEY (tenant_id,evidence_id) REFERENCES source_events,
    FOREIGN KEY (tenant_id,policy_version) REFERENCES payout_policies
);
CREATE TABLE payout_allocation_releases (
    tenant_id text NOT NULL,
    payout_ref text NOT NULL,
    release_id uuid NOT NULL,
    reviewer text NOT NULL,
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 500),
    released_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,payout_ref),
    FOREIGN KEY (tenant_id,release_id) REFERENCES payout_release_proposals
);
CREATE VIEW active_manual_payouts AS
SELECT a.* FROM payout_recommendation_approvals a
WHERE NOT EXISTS (SELECT 1 FROM payout_allocation_releases r
                  WHERE (r.tenant_id,r.payout_ref)=(a.tenant_id,a.payout_ref));

CREATE FUNCTION payout_release_observation(t text, p text) RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog,public AS $$
    SELECT coalesce(jsonb_agg(jsonb_build_array(event_id,status,reason) ORDER BY event_id),'[]'::jsonb)
    FROM (
        SELECT e.event_id,w.status,w.reason
        FROM public.source_events e LEFT JOIN public.work_items w USING (tenant_id,event_id)
        WHERE e.tenant_id=t AND e.payout_ref=p ORDER BY e.event_id LIMIT 257
    ) observed
$$;

CREATE FUNCTION apply_payout_release() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
DECLARE
    draft public.payout_release_proposals%ROWTYPE;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant_id,923732));
    PERFORM public.lock_payout_receipts(NEW.tenant_id,NEW.payout_ref);
    SELECT * INTO STRICT draft FROM public.payout_release_proposals
    WHERE tenant_id=NEW.tenant_id AND release_id=NEW.release_id;
    IF draft.payout_ref<>NEW.payout_ref OR draft.maker=NEW.reviewer
       OR draft.policy_version IS DISTINCT FROM (SELECT max(version) FROM public.payout_policies WHERE tenant_id=NEW.tenant_id)
       OR draft.observation IS DISTINCT FROM public.payout_release_observation(NEW.tenant_id,NEW.payout_ref)
       OR jsonb_array_length(draft.observation)>256
       OR NOT EXISTS (SELECT 1 FROM public.source_events e WHERE
           (e.tenant_id,e.payout_ref,e.event_id)=(NEW.tenant_id,NEW.payout_ref,draft.evidence_id))
    THEN RAISE EXCEPTION 'stale or unauthorized allocation release' USING ERRCODE='23514'; END IF;
    DELETE FROM public.payout_movement_ownership
    WHERE tenant_id=NEW.tenant_id AND payout_ref=NEW.payout_ref AND recommendation_id=draft.recommendation_id;
    IF NOT FOUND THEN RAISE EXCEPTION 'allocation is not active' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END
$$;
CREATE TRIGGER apply_payout_release BEFORE INSERT ON payout_allocation_releases
FOR EACH ROW EXECUTE FUNCTION apply_payout_release();

CREATE OR REPLACE FUNCTION claim_automatic_owner() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant_id,923732));
    IF EXISTS (SELECT 1 FROM public.active_manual_payouts WHERE tenant_id=NEW.tenant_id AND payout_ref=NEW.payout_ref)
    THEN RAISE EXCEPTION 'the payout is already under manual ownership' USING ERRCODE='23514'; END IF;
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
REVOKE ALL ON FUNCTION preserve_manual_movement(), apply_payout_release(), payout_release_observation(text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION payout_release_observation(text,text) TO verity_runtime;
GRANT SELECT ON payout_manual_movements,active_manual_payouts TO verity_runtime;
GRANT SELECT,INSERT ON payout_release_proposals,payout_allocation_releases TO verity_runtime;
