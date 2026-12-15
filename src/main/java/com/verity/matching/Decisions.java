package com.verity.matching;

import com.verity.domain.Event.Type;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

@Service
public class Decisions {
    private enum Scope {
        PAYOUT("payout"), PAYMENT("payment");
        final String name;
        Scope(String name) { this.name = name; }
    }

    private final JdbcTemplate jdbc;
    private final PayoutPolicies policies;
    private final JsonMapper json = JsonMapper.builder().build();

    public Decisions(JdbcTemplate jdbc, PayoutPolicies policies) {
        this.jdbc = jdbc;
        this.policies = policies;
    }

    public void update(String tenant, String payment, String payout) {
        if (payment != null) {
            var decision = Reconciliation.payment(payment, inputs(tenant, payment, Scope.PAYMENT));
            append(tenant, payment, Scope.PAYMENT, decision.status(), decision, decision.evidenceEventIds());
        }
        if (payout != null) {
            var inputs = inputs(tenant, payout, Scope.PAYOUT);
            var policy = policies.current(tenant);
            record Ownership(boolean manual, boolean released) {}
            var ownership = jdbc.query("""
                    SELECT EXISTS(SELECT 1 FROM active_manual_payouts WHERE tenant_id=? AND payout_ref=?),
                           EXISTS(SELECT 1 FROM payout_allocation_releases WHERE tenant_id=? AND payout_ref=?)
                    """, (rs, row) -> new Ownership(rs.getBoolean(1), rs.getBoolean(2)),
                    tenant, payout, tenant, payout).getFirst();
            var decision = Reconciliation.payout(payout, inputs, policy.version(), policy.maxBankCandidates(),
                    ownership.manual(), ownership.released());
            var version = append(tenant, payout, Scope.PAYOUT, decision.status(), decision, decision.evidenceEventIds());
            if (version.isPresent() && !decision.allocatedEventIds().isEmpty()) {
                var allocated = java.util.Set.copyOf(decision.allocatedEventIds());
                jdbc.batchUpdate("""
                        INSERT INTO payout_allocations (tenant_id,payout_ref,decision_id,event_id,amount_minor,event_type)
                        VALUES (?,?,?,?,?,?)
                        """, inputs.stream().filter(i -> allocated.contains(i.eventId()))
                        .map(i -> new Object[] {tenant, payout, version.get(), i.eventId(), i.amount(), i.type().name()}).toList());
            }
        }
    }

    private Optional<Long> append(String tenant, String ref, Scope scope, String status, Object decision, List<UUID> evidence) {
        String details = json.writeValueAsString(decision);
        String table = scope.name;
        var inserted = jdbc.query("""
                INSERT INTO %1$s_decisions (tenant_id,%1$s_ref,status,details)
                SELECT ?,?,?,?::jsonb
                WHERE (SELECT details FROM %1$s_decisions WHERE tenant_id=? AND %1$s_ref=?
                        ORDER BY decision_id DESC LIMIT 1) IS DISTINCT FROM ?::jsonb
                RETURNING decision_id
                """.formatted(table), (rs, n) -> rs.getLong(1), tenant, ref, status, details, tenant, ref, details);
        if (inserted.isEmpty()) {
            return Optional.empty();
        }
        long version = inserted.getFirst();
        jdbc.batchUpdate("INSERT INTO %1$s_evidence (tenant_id,%1$s_ref,decision_id,event_id) VALUES (?,?,?,?)".formatted(table),
                evidence.stream().map(id -> new Object[] {tenant, ref, version, id}).toList());
        return Optional.of(version);
    }

    public Optional<JsonNode> payout(String tenant, String ref) {
        return latest(tenant, ref, Scope.PAYOUT);
    }

    public Optional<JsonNode> payment(String tenant, String ref) {
        return latest(tenant, ref, Scope.PAYMENT).or(() -> {
            // A pre-V6 payment keeps its read contract until the worker observes new evidence.
            var inputs = inputs(tenant, ref, Scope.PAYMENT);
            return inputs.isEmpty() ? Optional.empty() : Optional.of(json.valueToTree(Reconciliation.payment(ref, inputs)));
        });
    }

    private Optional<JsonNode> latest(String tenant, String ref, Scope scope) {
        return jdbc.query("""
                SELECT details::text FROM %1$s_decisions WHERE tenant_id=? AND %1$s_ref=?
                ORDER BY decision_id DESC LIMIT 1
                """.formatted(scope.name), (rs, n) -> json.readTree(rs.getString(1)), tenant, ref).stream().findFirst();
    }

    public List<JsonNode> cases(String tenant, String after, int limit, String status, String reason,
                                String prefix, String attention) {
        return jdbc.query("""
                WITH combined AS (
                    SELECT tenant_id,payout_ref AS case_id, 'PAYOUT' AS scope, status, details, decision_id, decided_at
                    FROM payout_decisions WHERE tenant_id=? AND payout_ref>? AND starts_with(payout_ref,?)
                    UNION ALL
                    SELECT tenant_id,'payment:' || payment_ref, 'PAYMENT', status, details, decision_id, decided_at
                    FROM payment_decisions WHERE tenant_id=? AND 'payment:' || payment_ref>?
                        AND (starts_with(payment_ref,?) OR starts_with('payment:' || payment_ref,?))
                ), current_cases AS (
                    SELECT DISTINCT ON (case_id) case_id,scope,details,decision_id,decided_at,
                        CASE WHEN status='MATCHED' THEN 'RESOLVED'
                            WHEN scope='PAYOUT' AND EXISTS (
                                SELECT 1 FROM payout_resolution_reviews r WHERE r.tenant_id=combined.tenant_id
                                    AND r.payout_ref=combined.case_id AND r.decision_id=combined.decision_id AND r.verdict='APPROVED'
                            ) THEN 'MANUALLY_RESOLVED'
                            WHEN scope='PAYMENT' AND EXISTS (
                                SELECT 1 FROM payment_case_reviews r WHERE r.tenant_id=combined.tenant_id
                                    AND 'payment:' || r.payment_ref=combined.case_id
                                    AND r.decision_id=combined.decision_id AND r.verdict='APPROVED'
                            ) THEN 'MANUALLY_RESOLVED'
                            ELSE 'OPEN' END AS case_status
                    FROM combined
                    WHERE EXISTS (SELECT 1 FROM combined origin WHERE origin.case_id=combined.case_id
                        AND origin.status NOT IN ('PENDING','MATCHED'))
                    ORDER BY case_id,decision_id DESC
                )
                SELECT details || jsonb_build_object('caseId',case_id,'scope',scope,'caseStatus',case_status,
                        'version',decision_id,'decidedAt',decided_at)
                FROM current_cases WHERE (?='' OR case_status=?) AND (?='' OR details->>'reason'=?)
                    AND CASE ? WHEN 'shortfall' THEN (details->>'deltaMinor')::numeric<0
                               WHEN 'excess' THEN (details->>'deltaMinor')::numeric>0
                               WHEN 'unknown' THEN details->>'deltaMinor' IS NULL
                               WHEN 'ambiguous' THEN details->>'status'='AMBIGUOUS'
                               ELSE true END
                ORDER BY case_id LIMIT ?
                """, (rs, n) -> json.readTree(rs.getString(1)), tenant, after, prefix, tenant, after, prefix, prefix,
                status, status, reason, reason, attention, limit);
    }

    public Optional<JsonNode> caseDetail(String tenant, String caseId, long after, int limit) {
        boolean isPayment = caseId.startsWith("payment:");
        String ref = isPayment ? caseId.substring("payment:".length()) : caseId;
        Scope scope = isPayment ? Scope.PAYMENT : Scope.PAYOUT;
        var history = jdbc.query("""
                WITH origin AS (
                    SELECT min(decision_id) AS version FROM %1$s_decisions
                    WHERE tenant_id=? AND %1$s_ref=? AND status NOT IN ('PENDING','MATCHED')
                )
                SELECT CASE WHEN d.decision_id IS NULL THEN NULL ELSE
                    d.details || jsonb_build_object('caseId',?::text,'version',d.decision_id,
                    'decidedAt',d.decided_at,'caseStatus',
                    CASE WHEN d.status='MATCHED' THEN 'RESOLVED'
                        WHEN '%1$s'='payout' AND EXISTS (
                            SELECT 1 FROM payout_resolution_reviews r WHERE r.tenant_id=d.tenant_id
                                AND r.payout_ref=d.%1$s_ref AND r.decision_id=d.decision_id AND r.verdict='APPROVED'
                        ) THEN 'MANUALLY_RESOLVED'
                        WHEN '%1$s'='payment' AND EXISTS (
                            SELECT 1 FROM payment_case_reviews r WHERE r.tenant_id=d.tenant_id
                                AND r.payment_ref=d.%1$s_ref AND r.decision_id=d.decision_id AND r.verdict='APPROVED'
                        ) THEN 'MANUALLY_RESOLVED'
                        ELSE 'OPEN' END,
                    'sourceEvidence', coalesce((
                        SELECT jsonb_agg(e.canonical_payload ORDER BY e.source,e.source_event_id)
                        FROM %1$s_evidence p JOIN source_events e USING (tenant_id,event_id)
                        WHERE (p.tenant_id,p.%1$s_ref,p.decision_id)=(d.tenant_id,d.%1$s_ref,d.decision_id)
                    ), '[]'::jsonb)) END
                FROM origin LEFT JOIN LATERAL (
                    SELECT * FROM %1$s_decisions WHERE tenant_id=? AND %1$s_ref=?
                        AND decision_id>=origin.version AND decision_id>?
                    ORDER BY decision_id LIMIT ?
                ) d ON true WHERE origin.version IS NOT NULL ORDER BY d.decision_id
                """.formatted(scope.name), (rs, n) -> rs.getString(1), tenant, ref, caseId, tenant, ref, after, limit);
        if (history.isEmpty()) {
            return Optional.empty();
        }
        var result = json.createObjectNode().put("caseId", caseId).put("scope", scope.toString());
        var array = result.putArray("history");
        history.stream().filter(java.util.Objects::nonNull).map(json::readTree).forEach(array::add);
        return Optional.of(result);
    }

    private List<Reconciliation.Input> inputs(String tenant, String ref, Scope scope) {
        return jdbc.query("""
                SELECT e.event_id,e.source,e.event_type,e.source_record_id,e.order_ref,e.related_record_ref,e.amount_minor,e.occurred_at,
                    w.status,w.reason
                FROM source_events e JOIN work_items w USING (tenant_id,event_id)
                WHERE e.tenant_id=? AND e.%s_ref=?
                ORDER BY e.source,e.event_type,e.source_record_id,e.source_event_id
                """.formatted(scope.name), (rs, row) -> new Reconciliation.Input(rs.getObject(1, UUID.class),
                rs.getString(2), Type.valueOf(rs.getString(3)), rs.getString(4), rs.getString(5),
                rs.getString(6), rs.getLong(7), rs.getObject(8, OffsetDateTime.class), rs.getString(9), rs.getString(10)), tenant, ref);
    }
}
