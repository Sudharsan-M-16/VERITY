package com.verity.matching;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class PayoutResolutions {
    public enum Verdict { APPROVED, REJECTED }
    public record Proposal(UUID proposalId, long expectedVersion, UUID evidenceEventId, String reason,
                           Boolean writeOffShortfall) {}
    public record Review(long expectedVersion, Verdict verdict, String reason) {}
    public record Entry(String payoutRef, UUID proposalId, long decisionVersion, String maker, UUID evidenceEventId,
                        String reason, OffsetDateTime proposedAt, String reviewer, Verdict verdict, String reviewReason,
                        OffsetDateTime reviewedAt, Long shortfallMinor, UUID adjustmentJournalId) {}

    private static final String ENTRIES = """
            SELECT p.payout_ref,p.proposal_id,p.decision_id,p.maker,p.evidence_event_id,p.reason,p.proposed_at,
                   r.reviewer,r.verdict,r.reason,r.reviewed_at,p.shortfall_minor,j.journal_id
            FROM payout_resolution_proposals p LEFT JOIN payout_resolution_reviews r USING (tenant_id,proposal_id)
            LEFT JOIN journals j ON (j.tenant_id,j.adjustment_id)=(p.tenant_id,p.proposal_id)
            WHERE p.tenant_id=? AND p.payout_ref=?
            """;

    private final JdbcTemplate jdbc;

    public PayoutResolutions(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(readOnly = true)
    public List<Entry> history(String tenant, String payout, OffsetDateTime after, UUID cursor, int limit) {
        if ((after == null) != (cursor == null)) {
            throw problem(HttpStatus.BAD_REQUEST, "Provide both cursor fields");
        }
        if (after == null) {
            return entries(ENTRIES + " ORDER BY p.proposed_at,p.proposal_id LIMIT ?",
                    tenant, payout, limit);
        }
        return entries(ENTRIES + " AND (p.proposed_at,p.proposal_id)>(?,?) ORDER BY p.proposed_at,p.proposal_id LIMIT ?",
                tenant, payout, after, cursor, limit);
    }

    @Transactional
    public Entry propose(String tenant, String payout, String maker, Proposal proposal) {
        String reason = reason(proposal.reason());
        boolean writeOff = Boolean.TRUE.equals(proposal.writeOffShortfall());
        if (proposal.proposalId() == null || proposal.evidenceEventId() == null || proposal.expectedVersion() <= 0) {
            throw problem(HttpStatus.BAD_REQUEST, "Proposal id, decision version and evidence are required");
        }
        lock(tenant);
        var prior = entries(ENTRIES + " AND p.proposal_id=?", tenant, payout, proposal.proposalId());
        if (!prior.isEmpty()) {
            Entry entry = prior.getFirst();
            if (entry.maker().equals(maker) && entry.decisionVersion() == proposal.expectedVersion()
                    && entry.evidenceEventId().equals(proposal.evidenceEventId()) && entry.reason().equals(reason)
                    && (entry.shortfallMinor() != null) == writeOff) {
                return entry;
            }
            throw problem(HttpStatus.CONFLICT, "Proposal identity already exists with different evidence");
        }
        requireOpen(tenant, payout, proposal.expectedVersion());
        Long shortfall = null;
        if (writeOff) {
            shortfall = jdbc.queryForObject("SELECT confirmed_payout_shortfall(?,?,?,?)", Long.class,
                    tenant, payout, proposal.expectedVersion(), proposal.evidenceEventId());
            if (shortfall == null) {
                throw problem(HttpStatus.CONFLICT, "Payout or selected evidence is ineligible for a shortfall write-off");
            }
        }
        int inserted = jdbc.update("""
                INSERT INTO payout_resolution_proposals
                    (tenant_id,proposal_id,payout_ref,decision_id,maker,evidence_event_id,reason,shortfall_minor)
                SELECT tenant_id,?,payout_ref,decision_id,?,event_id,?,?::bigint
                FROM payout_evidence WHERE tenant_id=? AND payout_ref=? AND decision_id=? AND event_id=?
                ON CONFLICT (tenant_id,proposal_id) DO NOTHING
                """, proposal.proposalId(), maker, reason, shortfall, tenant, payout, proposal.expectedVersion(),
                proposal.evidenceEventId());
        if (inserted == 0) {
            throw problem(HttpStatus.CONFLICT, "Evidence must be linked to the decision and the proposal id must be unused");
        }
        return entry(tenant, payout, proposal.proposalId());
    }

    @Transactional
    public Entry review(String tenant, String payout, UUID proposalId, String reviewer, Review review) {
        String reason = reason(review.reason());
        if (review.expectedVersion() <= 0 || review.verdict() == null) {
            throw problem(HttpStatus.BAD_REQUEST, "Decision version and verdict are required");
        }
        lock(tenant);
        Entry proposal = entry(tenant, payout, proposalId);
        if (proposal.maker().equals(reviewer)) {
            throw problem(HttpStatus.FORBIDDEN, "The proposal maker cannot review it");
        }
        if (proposal.decisionVersion() != review.expectedVersion()) {
            throw problem(HttpStatus.CONFLICT, "Proposal references a different decision version");
        }
        if (proposal.verdict() != null) {
            if (proposal.verdict() == review.verdict() && proposal.reviewer().equals(reviewer)
                    && proposal.reviewReason().equals(reason)) {
                return proposal;
            }
            throw problem(HttpStatus.CONFLICT, "Proposal has already been reviewed");
        }
        requireOpen(tenant, payout, review.expectedVersion());
        jdbc.update("""
                INSERT INTO payout_resolution_reviews
                    (tenant_id,proposal_id,payout_ref,decision_id,maker,reviewer,verdict,reason)
                VALUES (?,?,?,?,?,?,?,?)
                """, tenant, proposalId, payout, review.expectedVersion(), proposal.maker(), reviewer,
                review.verdict().name(), reason);
        return entry(tenant, payout, proposalId);
    }

    private void lock(String tenant) {
        jdbc.execute("SET LOCAL lock_timeout = '2s'");
        ReconciliationLock.forTenant(jdbc, tenant);
    }

    private void requireOpen(String tenant, String payout, long expectedVersion) {
        record Head(long version, String status, boolean approved) {}
        var head = jdbc.query("""
                SELECT d.decision_id,d.status,EXISTS (
                    SELECT 1 FROM payout_resolution_reviews r
                    WHERE r.tenant_id=d.tenant_id AND r.payout_ref=d.payout_ref
                        AND r.decision_id=d.decision_id AND r.verdict='APPROVED')
                FROM payout_decisions d WHERE d.tenant_id=? AND d.payout_ref=?
                ORDER BY decision_id DESC LIMIT 1
                """, (rs, n) -> new Head(rs.getLong(1), rs.getString(2), rs.getBoolean(3)), tenant, payout);
        if (head.isEmpty()) {
            throw problem(HttpStatus.NOT_FOUND, "Unknown payout");
        }
        Head current = head.getFirst();
        if (current.version() != expectedVersion || current.approved()
                || current.status().equals("PENDING") || current.status().equals("MATCHED")) {
            throw problem(HttpStatus.CONFLICT, "Payout case has changed or is not open");
        }
        if (!ReconciliationLock.evidenceCurrent(jdbc, ReconciliationLock.Scope.PAYOUT, tenant, payout, expectedVersion)) {
            throw problem(HttpStatus.CONFLICT, "Payout evidence changed or is incomplete. Refresh after processing.");
        }
    }

    private Entry entry(String tenant, String payout, UUID id) {
        return entries(ENTRIES + " AND p.proposal_id=?", tenant, payout, id).stream().findFirst()
                .orElseThrow(() -> problem(HttpStatus.NOT_FOUND, "Unknown proposal"));
    }

    private List<Entry> entries(String sql, Object... params) {
        return jdbc.query(sql, (rs, n) -> {
            String verdict = rs.getString(9);
            return new Entry(rs.getString(1), rs.getObject(2, UUID.class), rs.getLong(3), rs.getString(4),
                    rs.getObject(5, UUID.class), rs.getString(6), rs.getObject(7, OffsetDateTime.class),
                    rs.getString(8), verdict == null ? null : Verdict.valueOf(verdict), rs.getString(10),
                    rs.getObject(11, OffsetDateTime.class), rs.getObject(12, Long.class), rs.getObject(13, UUID.class));
        }, params);
    }

    private static String reason(String value) {
        if (value == null || value.isBlank() || value.strip().length() > 500) {
            throw problem(HttpStatus.BAD_REQUEST, "Provide a reason of 1 to 500 characters");
        }
        return value.strip();
    }

    private static ResponseStatusException problem(HttpStatus status, String reason) {
        return new ResponseStatusException(status, reason);
    }
}
