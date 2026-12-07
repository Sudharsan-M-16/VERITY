package com.verity.matching;

import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class ShortfallReversals {
    public record Draft(UUID proposalId, UUID originalJournalId, UUID evidenceId, int policyVersion, String reason) {}
    public record Entry(Draft draft, String maker, String reviewer, String reviewReason, UUID reversingJournalId) {}
    private final JdbcTemplate jdbc;

    public ShortfallReversals(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(timeout = 10)
    public Entry propose(String tenant, String payout, String actor, Draft input) {
        if (input.proposalId() == null || input.originalJournalId() == null || input.evidenceId() == null
                || input.policyVersion() < 1 || !com.verity.ingestion.EventCodec.validId(payout)) {
            throw problem(HttpStatus.BAD_REQUEST, "Provide original journal, evidence and policy version");
        }
        var draft = new Draft(input.proposalId(), input.originalJournalId(), input.evidenceId(),
                input.policyVersion(), reason(input.reason()));
        lock(tenant, payout);
        var prior = find(tenant, payout, draft.proposalId());
        if (prior != null) {
            if (prior.draft().equals(draft) && prior.maker().equals(actor)) return prior;
            throw problem(HttpStatus.CONFLICT, "Proposal ID already in use");
        }
        if (jdbc.update("""
                INSERT INTO shortfall_reversal_proposals
                    (tenant_id,proposal_id,payout_ref,original_journal_id,evidence_id,maker,reason,policy_version,observation)
                SELECT j.tenant_id,?,a.payout_ref,j.journal_id,e.event_id,?,?,p.version,s.observation
                FROM journals j JOIN payout_shortfall_adjustments a
                    ON (a.tenant_id,a.proposal_id)=(j.tenant_id,j.adjustment_id)
                JOIN source_events e ON (e.tenant_id,e.payout_ref)=(a.tenant_id,a.payout_ref)
                JOIN payout_policies p ON p.tenant_id=j.tenant_id
                CROSS JOIN LATERAL (SELECT payout_release_observation(j.tenant_id,a.payout_ref) AS observation) s
                WHERE j.tenant_id=? AND a.payout_ref=? AND j.journal_id=? AND e.event_id=? AND p.version=?
                    AND p.version=(SELECT max(h.version) FROM payout_policies h WHERE h.tenant_id=j.tenant_id)
                    AND jsonb_array_length(s.observation)<=256
                    AND NOT EXISTS (SELECT 1 FROM shortfall_reversal_approvals r
                        WHERE (r.tenant_id,r.original_journal_id)=(j.tenant_id,j.journal_id))
                ON CONFLICT DO NOTHING
                """, draft.proposalId(), actor, draft.reason(), tenant, payout, draft.originalJournalId(), draft.evidenceId(),
                draft.policyVersion()) != 1) {
            throw problem(HttpStatus.CONFLICT, "Journal, evidence or policy is ineligible for reversal");
        }
        return get(tenant, payout, draft.proposalId());
    }

    @Transactional(timeout = 10)
    public Entry approve(String tenant, String payout, UUID proposal, String actor, String text) {
        String reason = reason(text);
        lock(tenant, payout);
        var entry = get(tenant, payout, proposal);
        if (entry.maker().equals(actor)) throw problem(HttpStatus.FORBIDDEN, "Maker cannot approve a reversal");
        if (entry.reviewer() != null) {
            if (actor.equals(entry.reviewer()) && reason.equals(entry.reviewReason())) return entry;
            throw problem(HttpStatus.CONFLICT, "Proposal is already approved");
        }
        jdbc.update("""
                INSERT INTO shortfall_reversal_approvals
                    (tenant_id,proposal_id,original_journal_id,maker,reviewer,reason) VALUES (?,?,?,?,?,?)
                """, tenant, proposal, entry.draft().originalJournalId(), entry.maker(), actor, reason);
        return get(tenant, payout, proposal);
    }

    @Transactional(readOnly = true)
    public Entry get(String tenant, String payout, UUID id) {
        var entry = find(tenant, payout, id);
        if (entry == null) throw problem(HttpStatus.NOT_FOUND, "Reversal proposal not found");
        return entry;
    }

    private Entry find(String tenant, String payout, UUID id) {
        return jdbc.query("""
                SELECT p.proposal_id,p.original_journal_id,p.evidence_id,p.policy_version,p.reason,p.maker,
                       a.reviewer,a.reason,j.journal_id
                FROM shortfall_reversal_proposals p LEFT JOIN shortfall_reversal_approvals a USING (tenant_id,proposal_id)
                LEFT JOIN journals j ON (j.tenant_id,j.shortfall_reversal_id)=(p.tenant_id,p.proposal_id)
                WHERE p.tenant_id=? AND p.payout_ref=? AND p.proposal_id=?
                """, (rs, n) -> new Entry(new Draft(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class),
                rs.getObject(3, UUID.class), rs.getInt(4), rs.getString(5)), rs.getString(6), rs.getString(7),
                rs.getString(8), rs.getObject(9, UUID.class)), tenant, payout, id).stream().findFirst().orElse(null);
    }

    private void lock(String tenant, String payout) {
        jdbc.execute("SET LOCAL lock_timeout='2s'");
        ReconciliationLock.forTenant(jdbc, tenant);
        ReconciliationLock.forPayoutReceipts(jdbc, tenant, payout);
    }

    private static String reason(String input) {
        if (input == null || input.isBlank() || input.strip().length() > 500) {
            throw problem(HttpStatus.BAD_REQUEST, "Reason must contain 1 to 500 characters");
        }
        return input.strip();
    }

    private static ResponseStatusException problem(HttpStatus status, String text) {
        return new ResponseStatusException(status, text);
    }
}
