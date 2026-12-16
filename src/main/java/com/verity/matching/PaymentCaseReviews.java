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
public class PaymentCaseReviews {
    public record Draft(UUID proposalId, long expectedVersion, UUID evidenceEventId, String reason) {}
    public record Review(long expectedVersion, PayoutResolutions.Verdict verdict, String reason) {}
    public record Entry(UUID proposalId, long decisionVersion, UUID evidenceEventId, String maker, String reason,
                        OffsetDateTime proposedAt, String reviewer, String verdict, String reviewReason,
                        OffsetDateTime reviewedAt) {}
    private static final String SELECT = """
            SELECT p.proposal_id,p.decision_id,p.event_id,p.maker,p.reason,p.proposed_at,
                   r.reviewer,r.verdict,r.reason,r.reviewed_at
            FROM payment_case_proposals p LEFT JOIN payment_case_reviews r USING (tenant_id,proposal_id)
            WHERE p.tenant_id=? AND p.payment_ref=?
            """;
    private final JdbcTemplate jdbc;

    public PaymentCaseReviews(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(timeout = 5)
    public Entry propose(String tenant, String ref, String maker, Draft draft) {
        String reason = reason(draft.reason());
        if (!EventCodec.validId(ref) || draft.proposalId() == null || draft.evidenceEventId() == null || draft.expectedVersion() < 1) {
            throw problem(HttpStatus.BAD_REQUEST, "Proposal needs a valid scope, ID, version and evidence");
        }
        ReconciliationLock.forTenant(jdbc, tenant);
        var previous = entries(SELECT + " AND p.proposal_id=?", tenant, ref, draft.proposalId());
        if (!previous.isEmpty()) {
            var prior = previous.getFirst();
            if (prior.maker().equals(maker) && prior.reason().equals(reason)
                    && prior.decisionVersion() == draft.expectedVersion() && prior.evidenceEventId().equals(draft.evidenceEventId())) {
                return prior;
            }
            throw problem(HttpStatus.CONFLICT, "Proposal ID already binds different evidence");
        }
        requireOpen(tenant, ref, draft.expectedVersion());
        if (jdbc.update("""
                INSERT INTO payment_case_proposals (tenant_id,proposal_id,payment_ref,decision_id,event_id,maker,reason)
                SELECT tenant_id,?,payment_ref,decision_id,event_id,?,? FROM payment_evidence
                WHERE tenant_id=? AND payment_ref=? AND decision_id=? AND event_id=? ON CONFLICT DO NOTHING
                """, draft.proposalId(), maker, reason, tenant, ref, draft.expectedVersion(), draft.evidenceEventId()) != 1) {
            throw problem(HttpStatus.CONFLICT, "Evidence does not belong to the decision or the ID is already used");
        }
        return entry(tenant, ref, draft.proposalId());
    }

    @Transactional(timeout = 5)
    public Entry review(String tenant, String ref, String reviewer, UUID id, Review review) {
        String reason = reason(review.reason());
        if (review.expectedVersion() < 1 || review.verdict() == null) {
            throw problem(HttpStatus.BAD_REQUEST, "Review needs a valid version and verdict");
        }
        ReconciliationLock.forTenant(jdbc, tenant);
        var proposal = entry(tenant, ref, id);
        if (proposal.maker().equals(reviewer)) throw problem(HttpStatus.FORBIDDEN, "Maker cannot review their proposal");
        if (proposal.decisionVersion() != review.expectedVersion()) {
            throw problem(HttpStatus.CONFLICT, "Proposal binds a different decision version");
        }
        if (proposal.verdict() != null) {
            if (proposal.reviewer().equals(reviewer) && proposal.verdict().equals(review.verdict().name())
                    && proposal.reviewReason().equals(reason)) return proposal;
            throw problem(HttpStatus.CONFLICT, "Proposal already has a verdict");
        }
        requireOpen(tenant, ref, review.expectedVersion());
        jdbc.update("""
                INSERT INTO payment_case_reviews (tenant_id,proposal_id,payment_ref,decision_id,maker,reviewer,verdict,reason)
                VALUES (?,?,?,?,?,?,?,?)
                """, tenant, id, ref, proposal.decisionVersion(), proposal.maker(), reviewer, review.verdict().name(), reason);
        return entry(tenant, ref, id);
    }

    @Transactional(readOnly = true, timeout = 5)
    public List<Entry> history(String tenant, String ref, UUID after, int limit) {
        if (!EventCodec.validId(ref) || limit < 1 || limit > 200) throw problem(HttpStatus.BAD_REQUEST, "Invalid history page");
        return entries(SELECT + " AND (?::uuid IS NULL OR p.proposal_id>?) ORDER BY p.proposal_id LIMIT ?",
                tenant, ref, after, after, limit);
    }

    private void requireOpen(String tenant, String ref, long version) {
        var current = jdbc.queryForList("""
                SELECT d.decision_id=? AND d.status NOT IN ('PENDING','MATCHED') AND NOT EXISTS (
                    SELECT 1 FROM payment_case_reviews r
                    WHERE (r.tenant_id,r.payment_ref,r.decision_id)=(d.tenant_id,d.payment_ref,d.decision_id)
                      AND r.verdict='APPROVED')
                FROM payment_decisions d WHERE d.tenant_id=? AND d.payment_ref=?
                ORDER BY decision_id DESC LIMIT 1
                """, Boolean.class, version, tenant, ref);
        if (current.isEmpty()) throw problem(HttpStatus.NOT_FOUND, "Unknown payment");
        if (!current.getFirst()) throw problem(HttpStatus.CONFLICT, "Payment decision is stale or not open");
        if (!ReconciliationLock.evidenceCurrent(jdbc, ReconciliationLock.Scope.PAYMENT, tenant, ref, version)) {
            throw problem(HttpStatus.CONFLICT, "Payment evidence changed or is incomplete. Refresh after processing.");
        }
    }

    private Entry entry(String tenant, String ref, UUID id) {
        return entries(SELECT + " AND p.proposal_id=?", tenant, ref, id).stream().findFirst()
                .orElseThrow(() -> problem(HttpStatus.NOT_FOUND, "Unknown payment proposal"));
    }

    private List<Entry> entries(String sql, Object... args) {
        return jdbc.query(sql, (rs, n) -> new Entry(rs.getObject(1, UUID.class), rs.getLong(2),
                rs.getObject(3, UUID.class), rs.getString(4), rs.getString(5), rs.getObject(6, OffsetDateTime.class),
                rs.getString(7), rs.getString(8), rs.getString(9), rs.getObject(10, OffsetDateTime.class)), args);
    }

    private static String reason(String text) {
        if (text == null || text.isBlank() || text.strip().length() > 500) {
            throw problem(HttpStatus.BAD_REQUEST, "Reason must contain 1 to 500 characters");
        }
        return text.strip();
    }

    private static ResponseStatusException problem(HttpStatus status, String detail) {
        return new ResponseStatusException(status, detail);
    }
}
