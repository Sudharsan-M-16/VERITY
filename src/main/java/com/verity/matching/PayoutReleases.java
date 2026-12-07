package com.verity.matching;

import com.verity.ingestion.EventCodec;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class PayoutReleases {
    public record Draft(UUID releaseId, UUID recommendationId, UUID evidenceId, int policyVersion, String reason) {}
    public record Entry(UUID releaseId, UUID recommendationId, UUID evidenceId, int policyVersion, String maker,
                        String reason, String reviewer, String reviewReason, OffsetDateTime releasedAt) {}
    private static final String SELECT = """
            SELECT p.release_id,p.recommendation_id,p.evidence_id,p.policy_version,p.maker,p.reason,
                   r.reviewer,r.reason,r.released_at
            FROM payout_release_proposals p LEFT JOIN payout_allocation_releases r USING (tenant_id,payout_ref,release_id)
            WHERE p.tenant_id=? AND p.payout_ref=?
            """;
    private final JdbcTemplate jdbc;
    private final Decisions decisions;

    public PayoutReleases(JdbcTemplate jdbc, Decisions decisions) {
        this.jdbc = jdbc;
        this.decisions = decisions;
    }

    @Transactional(timeout = 10)
    public Entry propose(String tenant, String payout, String actor, Draft draft) {
        String reason = reason(draft.reason());
        if (!EventCodec.validId(payout) || draft.releaseId() == null || draft.recommendationId() == null
                || draft.evidenceId() == null || draft.policyVersion() < 1) {
            throw problem(HttpStatus.BAD_REQUEST, "Provide ownership version, evidence and policy version");
        }
        lock(tenant, payout);
        var previous = rows(SELECT + " AND p.release_id=?", tenant, payout, draft.releaseId());
        if (!previous.isEmpty()) {
            var old = previous.getFirst();
            if (old.recommendationId().equals(draft.recommendationId()) && old.evidenceId().equals(draft.evidenceId())
                    && old.policyVersion() == draft.policyVersion() && old.maker().equals(actor) && old.reason().equals(reason)) {
                return old;
            }
            throw problem(HttpStatus.CONFLICT, "Release ID already binds another proposal");
        }
        if (jdbc.update("""
                INSERT INTO payout_release_proposals
                    (tenant_id,release_id,payout_ref,recommendation_id,maker,evidence_id,observation,policy_version,reason)
                SELECT a.tenant_id,?,a.payout_ref,a.recommendation_id,?,e.event_id,observation.value,p.version,?
                FROM active_manual_payouts a JOIN source_events e USING (tenant_id,payout_ref)
                JOIN payout_policies p USING (tenant_id)
                CROSS JOIN LATERAL (SELECT payout_release_observation(a.tenant_id,a.payout_ref) AS value) observation
                WHERE a.tenant_id=? AND a.payout_ref=? AND a.recommendation_id=? AND e.event_id=? AND p.version=?
                    AND p.version=(SELECT max(h.version) FROM payout_policies h WHERE h.tenant_id=a.tenant_id)
                    AND jsonb_array_length(observation.value)<=256
                ON CONFLICT DO NOTHING
                """, draft.releaseId(), actor, reason, tenant, payout, draft.recommendationId(), draft.evidenceId(),
                draft.policyVersion()) != 1) {
            throw problem(HttpStatus.CONFLICT, "Ownership, policy or supporting evidence is ineligible");
        }
        return get(tenant, payout, draft.releaseId());
    }

    @Transactional(timeout = 10)
    public Entry approve(String tenant, String payout, UUID id, String actor, String note) {
        String reason = reason(note);
        lock(tenant, payout);
        var draft = get(tenant, payout, id);
        if (draft.maker().equals(actor)) throw problem(HttpStatus.FORBIDDEN, "Maker cannot approve release");
        if (draft.releasedAt() != null) {
            if (actor.equals(draft.reviewer()) && reason.equals(draft.reviewReason())) return draft;
            throw problem(HttpStatus.CONFLICT, "Release has already been approved");
        }
        if (Boolean.TRUE.equals(jdbc.queryForObject("""
                SELECT EXISTS(SELECT 1 FROM payout_allocation_releases WHERE tenant_id=? AND payout_ref=?)
                """, Boolean.class, tenant, payout))) {
            throw problem(HttpStatus.CONFLICT, "Competing release already approved");
        }
        jdbc.update("""
                INSERT INTO payout_allocation_releases (tenant_id,payout_ref,release_id,reviewer,reason)
                VALUES (?,?,?,?,?)
                """, tenant, payout, id, actor, reason);
        decisions.update(tenant, null, payout);
        return get(tenant, payout, id);
    }

    @Transactional(readOnly = true)
    public Entry get(String tenant, String payout, UUID id) {
        return rows(SELECT + " AND p.release_id=?", tenant, payout, id).stream().findFirst()
                .orElseThrow(() -> problem(HttpStatus.NOT_FOUND, "Release proposal not found"));
    }

    private List<Entry> rows(String sql, Object... args) {
        return jdbc.query(sql, (rs, n) -> new Entry(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class),
                rs.getObject(3, UUID.class), rs.getInt(4), rs.getString(5), rs.getString(6), rs.getString(7),
                rs.getString(8), rs.getObject(9, OffsetDateTime.class)), args);
    }

    private void lock(String tenant, String payout) {
        jdbc.execute("SET LOCAL lock_timeout='2s'");
        ReconciliationLock.forTenant(jdbc, tenant);
        ReconciliationLock.forPayoutReceipts(jdbc, tenant, payout);
    }

    private static String reason(String text) {
        if (text == null || text.isBlank() || text.strip().length() > 500) {
            throw problem(HttpStatus.BAD_REQUEST, "Reason must contain 1 to 500 characters");
        }
        return text.strip();
    }

    private static ResponseStatusException problem(HttpStatus status, String text) {
        return new ResponseStatusException(status, text);
    }
}
