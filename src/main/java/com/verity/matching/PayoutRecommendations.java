package com.verity.matching;

import com.verity.ingestion.EventCodec;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.OffsetDateTime;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.json.JsonMapper;

@Service
public class PayoutRecommendations {
    private static final int MAX_PER_SCOPE = 128;
    public record Request(UUID recommendationId, UUID anchorId, Integer expectedRuleVersion, Integer candidateLimit,
                          Integer amountToleranceMinor, Integer timeToleranceMinutes) {}
    public record ApprovalRequest(Integer expectedRuleVersion, String scopeDigest, String note) {}
    public record Movement(UUID eventId, long amountMinor, String eventType) {}
    public record Approval(UUID recommendationId, String maker, String reviewer, String note,
                           OffsetDateTime approvedAt, List<Movement> movements) {}
    private record ApprovalRow(UUID id, String maker, String reviewer, String note, OffsetDateTime approvedAt) {}
    private record RecordedRequest(Request request, SubsetRecommendation.Settings settings) {}
    private record Stored(UUID id, String payoutRef, int ruleVersion, String scopeDigest, RecordedRequest request,
                          List<SubsetRecommendation.Evidence> evidence, SubsetRecommendation.Outcome outcome,
                          String createdBy, OffsetDateTime createdAt) {}
    private record Scope(PayoutPolicies.Policy policy, List<SubsetRecommendation.Evidence> evidence, String digest) {}

    public record View(UUID recommendationId, String payoutRef, int ruleVersion, String scopeDigest, Request request,
                       SubsetRecommendation.Settings settings, List<SubsetRecommendation.Evidence> evidence,
                       SubsetRecommendation.Outcome outcome, String createdBy, OffsetDateTime createdAt,
                       boolean current, List<UUID> overlaps) {}

    private final JdbcTemplate jdbc;
    private final PayoutPolicies policies;
    private final JsonMapper json = JsonMapper.builder().build();

    public PayoutRecommendations(JdbcTemplate jdbc, PayoutPolicies policies) {
        this.jdbc = jdbc;
        this.policies = policies;
    }

    @Transactional
    public View create(String tenant, String payout, String actor, Request request) {
        validate(payout, request);
        jdbc.execute("SET LOCAL lock_timeout = '2s'");
        ReconciliationLock.forTenant(jdbc, tenant);
        var existing = select(tenant, request.recommendationId());
        if (!existing.isEmpty()) {
            var previous = existing.getFirst();
            if (!previous.payoutRef().equals(payout) || !previous.request().request().equals(request)) {
                throw problem(HttpStatus.CONFLICT, "Recommendation ID already binds a different request");
            }
            return view(tenant, previous, scope(tenant, payout));
        }
        Scope scope = scope(tenant, payout);
        if (scope.policy().version() != request.expectedRuleVersion()) {
            throw problem(HttpStatus.CONFLICT, "Payout policy version has changed");
        }
        boolean anchorPresent = scope.evidence().stream().anyMatch(ev -> ev.id().equals(request.anchorId()));
        if (!anchorPresent && (scope.evidence().size() <= SubsetRecommendation.EVIDENCE_LIMIT
                || !Boolean.TRUE.equals(jdbc.queryForObject("""
                SELECT EXISTS(SELECT 1 FROM source_events WHERE tenant_id=? AND payout_ref=? AND event_id=?)
                """, Boolean.class, tenant, payout, request.anchorId())))) {
            throw problem(HttpStatus.NOT_FOUND, "Anchor does not exist in the payout");
        }
        if (jdbc.queryForObject("""
                SELECT count(*) FROM payout_recommendations WHERE tenant_id=? AND payout_ref=? AND scope_digest=?
                """, Integer.class, tenant, payout, scope.digest()) >= MAX_PER_SCOPE) {
            throw problem(HttpStatus.CONFLICT, "Recommendation limit reached for the evidence snapshot");
        }
        int limit = request.candidateLimit();
        if (scope.policy().maxBankCandidates() != null) {
            limit = Math.min(limit, scope.policy().maxBankCandidates());
        }
        var settings = new SubsetRecommendation.Settings(SubsetRecommendation.VERSION, limit,
                request.amountToleranceMinor(), request.timeToleranceMinutes());
        var result = SubsetRecommendation.evaluate(request.anchorId(), scope.evidence(), settings);
        jdbc.update("""
                INSERT INTO payout_recommendations
                    (tenant_id,recommendation_id,payout_ref,anchor_id,rule_version,scope_digest,request,snapshot,outcome,created_by)
                VALUES (?,?,?,?,?,?,?::jsonb,?::jsonb,?::jsonb,?)
                """, tenant, request.recommendationId(), payout, request.anchorId(), scope.policy().version(), scope.digest(),
                json.writeValueAsString(new RecordedRequest(request, settings)), json.writeValueAsString(scope.evidence()),
                json.writeValueAsString(result), actor);
        return view(tenant, select(tenant, request.recommendationId()).getFirst(), scope);
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public View get(String tenant, String payout, UUID id, boolean replay) {
        var stored = select(tenant, id).stream().filter(row -> row.payoutRef().equals(payout)).findFirst()
                .orElseThrow(() -> problem(HttpStatus.NOT_FOUND, "Recommendation not found"));
        if (replay && !stored.outcome().equals(SubsetRecommendation.evaluate(
                stored.request().request().anchorId(), stored.evidence(), stored.request().settings()))) {
            throw problem(HttpStatus.CONFLICT, "Stored result differs from historical replay");
        }
        return view(tenant, stored, scope(tenant, payout));
    }

    @Transactional
    public Approval approve(String tenant, String payout, UUID id, String reviewer, ApprovalRequest request) {
        if (!EventCodec.validId(payout) || !inRange(request.expectedRuleVersion(), 1, Integer.MAX_VALUE)
                || request.scopeDigest() == null || !request.scopeDigest().matches("[a-f0-9]{64}")
                || request.note() == null || request.note().isBlank() || request.note().strip().length() > 500) {
            throw problem(HttpStatus.BAD_REQUEST, "Invalid approval request");
        }
        String note = request.note().strip();
        jdbc.execute("SET LOCAL lock_timeout = '2s'");
        ReconciliationLock.forTenant(jdbc, tenant);
        ReconciliationLock.forPayoutReceipts(jdbc, tenant, payout);
        var original = select(tenant, id).stream().filter(row -> row.payoutRef().equals(payout)).findFirst()
                .orElseThrow(() -> problem(HttpStatus.NOT_FOUND, "Recommendation not found"));
        if (reviewer.equals(original.createdBy())) {
            throw problem(HttpStatus.FORBIDDEN, "Recommendation maker cannot approve it");
        }
        if (original.ruleVersion() != request.expectedRuleVersion() || !original.scopeDigest().equals(request.scopeDigest())) {
            throw problem(HttpStatus.CONFLICT, "Approval does not identify the stored recommendation evidence");
        }
        var existing = approvalRows(tenant, payout);
        if (!existing.isEmpty()) {
            var row = existing.getFirst();
            if (row.id().equals(id) && row.reviewer().equals(reviewer) && row.note().equals(note)) {
                return approvalView(tenant, payout, row);
            }
            throw problem(HttpStatus.CONFLICT, "Payout already has an approved recommendation");
        }
        var scope = scope(tenant, payout);
        if (!scope.digest().equals(original.scopeDigest()) || scope.evidence().size() > SubsetRecommendation.EVIDENCE_LIMIT
                || !original.outcome().status().equals("UNIQUE")
                || !original.outcome().equals(SubsetRecommendation.evaluate(original.request().request().anchorId(),
                        scope.evidence(), original.request().settings()))) {
            throw problem(HttpStatus.CONFLICT, "Recommendation is stale or does not have a unique reproducible outcome");
        }
        jdbc.update("""
                INSERT INTO payout_recommendation_approvals (tenant_id,payout_ref,recommendation_id,maker,reviewer,note)
                VALUES (?,?,?,?,?,?)
                """, tenant, payout, id, original.createdBy(), reviewer, note);
        return approvalView(tenant, payout, approvalRows(tenant, payout).getFirst());
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Approval approval(String tenant, String payout, UUID id) {
        var row = approvalRows(tenant, payout).stream().filter(entry -> entry.id().equals(id)).findFirst()
                .orElseThrow(() -> problem(HttpStatus.NOT_FOUND, "Approval not found"));
        return approvalView(tenant, payout, row);
    }

    private List<ApprovalRow> approvalRows(String tenant, String payout) {
        return jdbc.query("""
                SELECT recommendation_id,maker,reviewer,note,approved_at FROM payout_recommendation_approvals
                WHERE tenant_id=? AND payout_ref=?
                """, (rs, row) -> new ApprovalRow(rs.getObject(1, UUID.class), rs.getString(2), rs.getString(3),
                        rs.getString(4), rs.getObject(5, OffsetDateTime.class)), tenant, payout);
    }

    private Approval approvalView(String tenant, String payout, ApprovalRow row) {
        var movements = jdbc.query("""
                SELECT event_id,amount_minor,event_type FROM payout_movement_ownership
                WHERE tenant_id=? AND payout_ref=? AND recommendation_id=? ORDER BY event_id
                """, (rs, index) -> new Movement(rs.getObject(1, UUID.class), rs.getLong(2), rs.getString(3)),
                tenant, payout, row.id());
        return new Approval(row.id(), row.maker(), row.reviewer(), row.note(), row.approvedAt(), movements);
    }

    private Scope scope(String tenant, String payout) {
        var policy = policies.current(tenant);
        var evidence = jdbc.query("""
                SELECT e.event_id,e.event_type,e.source_record_id,e.related_record_ref,e.amount_minor,
                       e.currency,e.occurred_at,coalesce(w.status,'UNKNOWN'),w.reason
                FROM source_events e LEFT JOIN work_items w USING (tenant_id,event_id)
                WHERE e.tenant_id=? AND e.payout_ref=?
                ORDER BY e.received_at,e.event_id LIMIT ?
                """, (rs, row) -> new SubsetRecommendation.Evidence(rs.getObject(1, UUID.class), rs.getString(2),
                rs.getString(3), rs.getString(4), rs.getLong(5), rs.getString(6),
                rs.getObject(7, OffsetDateTime.class), rs.getString(8), rs.getString(9)),
                tenant, payout, SubsetRecommendation.EVIDENCE_LIMIT + 1);
        return new Scope(policy, evidence, digest(List.of(policy.version(), evidence)));
    }

    private View view(String tenant, Stored stored, Scope scope) {
        boolean current = stored.scopeDigest().equals(scope.digest()) && scope.evidence().size() <= SubsetRecommendation.EVIDENCE_LIMIT;
        List<UUID> overlaps = current && stored.outcome().status().equals("UNIQUE") ? overlaps(tenant, stored) : List.of();
        return new View(stored.id(), stored.payoutRef(), stored.ruleVersion(), stored.scopeDigest(),
                stored.request().request(), stored.request().settings(), stored.evidence(), stored.outcome(), stored.createdBy(),
                stored.createdAt(), current, overlaps);
    }

    private List<UUID> overlaps(String tenant, Stored stored) {
        var movementIds = new HashSet<>(stored.outcome().candidates());
        movementIds.add(stored.request().request().anchorId());
        return jdbc.query("""
                SELECT recommendation_id,anchor_id,outcome::text FROM payout_recommendations r
                WHERE r.tenant_id=? AND r.payout_ref=? AND r.scope_digest=? AND r.recommendation_id<>?
                    AND outcome->>'status'='UNIQUE'
                ORDER BY recommendation_id LIMIT ?
                """, (rs, row) -> {
                    UUID anchor = rs.getObject(2, UUID.class);
                    var outcome = json.readValue(rs.getString(3), SubsetRecommendation.Outcome.class);
                    return movementIds.contains(anchor) || outcome.candidates().stream().anyMatch(movementIds::contains)
                            ? rs.getObject(1, UUID.class) : null;
                }, tenant, stored.payoutRef(), stored.scopeDigest(), stored.id(), MAX_PER_SCOPE)
                .stream().filter(java.util.Objects::nonNull).toList();
    }

    private List<Stored> select(String tenant, UUID id) {
        return jdbc.query("""
                SELECT recommendation_id,payout_ref,rule_version,scope_digest,request::text,snapshot::text,outcome::text,
                       created_by,created_at
                FROM payout_recommendations WHERE tenant_id=? AND recommendation_id=?
                """, (rs, row) -> new Stored(rs.getObject(1, UUID.class), rs.getString(2), rs.getInt(3), rs.getString(4),
                json.readValue(rs.getString(5), RecordedRequest.class),
                List.of(json.readValue(rs.getString(6), SubsetRecommendation.Evidence[].class)),
                json.readValue(rs.getString(7), SubsetRecommendation.Outcome.class), rs.getString(8),
                rs.getObject(9, OffsetDateTime.class)), tenant, id);
    }

    private String digest(Object value) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(json.writeValueAsBytes(value)));
        } catch (NoSuchAlgorithmException failure) {
            throw new IllegalStateException("SHA-256 unavailable", failure);
        }
    }

    private static void validate(String payout, Request request) {
        if (!EventCodec.validId(payout) || request.recommendationId() == null || request.anchorId() == null
                || !inRange(request.expectedRuleVersion(), 1, Integer.MAX_VALUE)
                || !inRange(request.candidateLimit(), 1, 12) || !inRange(request.amountToleranceMinor(), 0, 100)
                || !inRange(request.timeToleranceMinutes(), 0, 1440)) {
            throw problem(HttpStatus.BAD_REQUEST, "Invalid recommendation request");
        }
    }

    private static boolean inRange(Integer value, int minimum, int maximum) {
        return value != null && value >= minimum && value <= maximum;
    }

    private static ResponseStatusException problem(HttpStatus status, String message) {
        return new ResponseStatusException(status, message);
    }
}
