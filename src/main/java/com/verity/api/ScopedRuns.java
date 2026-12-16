package com.verity.api;

import com.verity.ingestion.EventCodec;
import com.verity.matching.PayoutPolicies;
import com.verity.matching.Reconciliation;
import com.verity.domain.Event.Type;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

@Service
public class ScopedRuns {
    public record Scope(String kind, String reference, OffsetDateTime asOf, OffsetDateTime from, OffsetDateTime until,
                        String mode, Integer ruleVersion, Integer policyVersion) {}
    public record Run(UUID runId, JsonNode scope, String status, OffsetDateTime acceptedAt,
                      OffsetDateTime finishedAt, JsonNode summary, List<JsonNode> results, UUID recoveredFrom,
                      JsonNode attempts) {}
    private record Evidence(String reference, Reconciliation.Input input) {}
    private final JdbcTemplate jdbc;
    private final PayoutPolicies policies;
    private final JsonMapper json = JsonMapper.builder().build();

    public ScopedRuns(JdbcTemplate jdbc, PayoutPolicies policies) {
        this.jdbc = jdbc;
        this.policies = policies;
    }

    @Transactional(timeout = 15)
    public Run accept(String tenant, String actor, UUID id, Scope input) {
        Scope scope = validate(input, jdbc.queryForObject("SELECT clock_timestamp()", OffsetDateTime.class));
        String body = json.writeValueAsString(scope);
        // Serialize only submissions for this id. Worker claims lock persisted rows separately.
        lockKey(tenant, id);
        var prior = jdbc.queryForList("""
                SELECT recovered_from IS NULL AND jsonb_strip_nulls(scope)=jsonb_strip_nulls(?::jsonb)
                FROM reconciliation_runs WHERE tenant_id=? AND run_id=?
                """, Boolean.class, body, tenant, id);
        if (!prior.isEmpty()) {
            if (!prior.getFirst()) throw problem(HttpStatus.CONFLICT, "Run key already binds a different scope");
            return get(tenant, id, 0, 50);
        }

        var snapshot = json.createArrayNode();
        if ("RECOMPUTE".equals(scope.mode())) {
            recompute(tenant, scope).forEach(snapshot::add);
        } else {
            recorded(tenant, scope).forEach(snapshot::add);
        }
        if (snapshot.size() > 200 || json.writeValueAsBytes(snapshot).length > 512_000) {
            throw problem(HttpStatus.UNPROCESSABLE_CONTENT, "Scope exceeds the snapshot limit");
        }
        jdbc.update("""
                INSERT INTO reconciliation_runs (tenant_id,run_id,scope,snapshot,requested_by)
                VALUES (?,?,jsonb_strip_nulls(?::jsonb),?::jsonb,?)
                """, tenant, id, body, snapshot.toString(), actor);
        return get(tenant, id, 0, 50);
    }

    private List<JsonNode> recorded(String tenant, Scope scope) {
        String kind = scope.kind();
        String ref = kind + "_ref";
        var rows = jdbc.queryForList("""
                WITH refs AS (
                    SELECT DISTINCT %1$s AS reference FROM source_events
                    WHERE tenant_id=? AND %1$s IS NOT NULL AND received_at<=?
                      AND (?::text IS NULL OR %1$s=?)
                      AND (?::timestamptz IS NULL OR occurred_at>=?)
                      AND (?::timestamptz IS NULL OR occurred_at<?)
                    ORDER BY reference LIMIT 201
                )
                SELECT jsonb_build_object('reference',r.reference,'decisionId',d.decision_id,
                    'decidedAt',d.decided_at,'status',coalesce(d.status,'NO_DECISION'),
                    'ruleVersion',coalesce((d.details->>'ruleVersion')::integer,1),
                    'decision',d.details)::text
                FROM refs r LEFT JOIN LATERAL (
                    SELECT decision_id,decided_at,status,details FROM %2$s_decisions
                    WHERE tenant_id=? AND %1$s=r.reference AND decided_at<=?
                    ORDER BY decision_id DESC LIMIT 1
                ) d ON true ORDER BY r.reference
                """.formatted(ref, kind), String.class, tenant, scope.asOf(), scope.reference(), scope.reference(),
                scope.from(), scope.from(), scope.until(), scope.until(), tenant, scope.asOf());
        return rows.stream().map(json::readTree).toList();
    }

    private List<JsonNode> recompute(String tenant, Scope scope) {
        var policy = "payout".equals(scope.kind()) ? policies.get(tenant, scope.policyVersion()) : null;
        String ref = scope.kind() + "_ref";
        var evidence = jdbc.query("""
                WITH refs AS (
                    SELECT DISTINCT %1$s AS reference FROM source_events
                    WHERE tenant_id=? AND %1$s IS NOT NULL AND received_at<=?
                      AND (?::text IS NULL OR %1$s=?)
                      AND (?::timestamptz IS NULL OR occurred_at>=?)
                      AND (?::timestamptz IS NULL OR occurred_at<?)
                    ORDER BY reference LIMIT 201
                )
                SELECT e.event_id,e.source,e.event_type,e.source_record_id,e.order_ref,e.related_record_ref,
                       e.amount_minor,e.occurred_at,coalesce(transition.action,'ACCEPTED'),refs.reference
                FROM refs JOIN source_events e ON e.%1$s=refs.reference LEFT JOIN LATERAL (
                    SELECT a.action FROM audit_events a
                    WHERE (a.tenant_id,a.event_id)=(e.tenant_id,e.event_id) AND a.recorded_at<=?
                      AND split_part(a.action,':',1) IN ('ACCEPTED','DONE','WAITING','RETRY','QUARANTINED','REDRIVEN','DEFERRED')
                    ORDER BY a.recorded_at DESC,a.audit_id DESC LIMIT 1
                ) transition ON true
                WHERE e.tenant_id=? AND e.received_at<=?
                ORDER BY refs.reference COLLATE "C",e.source,e.event_type,e.source_record_id,e.source_event_id LIMIT 2001
                """.formatted(ref), (rs, row) -> {
                    String[] state = rs.getString(9).split(":", 2);
                    String status = switch (state[0]) {
                        case "ACCEPTED" -> "READY";
                        case "REDRIVEN", "DEFERRED" -> "RETRY";
                        default -> state[0];
                    };
                    return new Evidence(rs.getString(10), new Reconciliation.Input(rs.getObject(1, UUID.class), rs.getString(2),
                            Type.valueOf(rs.getString(3)), rs.getString(4), rs.getString(5), rs.getString(6),
                            rs.getLong(7), rs.getObject(8, OffsetDateTime.class), status,
                            state.length == 2 ? state[1] : null));
                }, tenant, scope.asOf(), scope.reference(), scope.reference(), scope.from(), scope.from(),
                scope.until(), scope.until(), scope.asOf(), tenant, scope.asOf());
        if (evidence.size() > 2000) {
            throw problem(HttpStatus.UNPROCESSABLE_CONTENT, "Scope exceeds the evidence limit");
        }
        var byReference = new java.util.LinkedHashMap<String, List<Reconciliation.Input>>();
        for (var row : evidence) {
            byReference.computeIfAbsent(row.reference(), key -> new java.util.ArrayList<>()).add(row.input());
        }
        if (byReference.size() > 200) {
            throw problem(HttpStatus.UNPROCESSABLE_CONTENT, "Scope exceeds the reference limit");
        }
        return byReference.entrySet().stream()
                .map(entry -> recomputedRow(scope, policy, entry.getKey(), entry.getValue())).toList();
    }

    private JsonNode recomputedRow(Scope scope, PayoutPolicies.Policy policy, String reference, List<Reconciliation.Input> evidence) {
        JsonNode decision = policy == null
                ? json.valueToTree(Reconciliation.payment(reference, evidence, scope.ruleVersion()))
                : json.valueToTree(Reconciliation.payout(reference, evidence, policy.version(), policy.maxBankCandidates()));
        var result = json.createObjectNode().put("reference", reference)
                .put("status", decision.path("status").asString()).put("ruleVersion", scope.ruleVersion())
                .put("policyVersion", scope.policyVersion());
        result.set("decision", decision);
        result.set("evidence", json.valueToTree(evidence));
        return result;
    }

    @Transactional(readOnly = true)
    public Run get(String tenant, UUID id, int after, int limit) {
        if (after < 0 || after > 200 || limit < 1 || limit > 50) {
            throw problem(HttpStatus.BAD_REQUEST, "Invalid run result page");
        }
        return jdbc.query("""
                SELECT r.scope::text,coalesce(o.status,'ACCEPTED'),r.accepted_at,o.recorded_at,o.summary::text,
                    coalesce((SELECT jsonb_agg(item ORDER BY ordinal) FROM (
                        SELECT item || jsonb_build_object('ordinal',ordinal) AS item,ordinal
                        FROM jsonb_array_elements(r.snapshot) WITH ORDINALITY AS s(item,ordinal)
                        WHERE ordinal>? AND o.status='COMPLETED' ORDER BY ordinal LIMIT ?
                    ) page),'[]'::jsonb)::text,r.recovered_from,
                    coalesce((SELECT jsonb_agg(jsonb_build_object('attempt',a.attempt,'disposition',a.disposition,
                        'sqlstate',a.sqlstate,'recordedAt',a.recorded_at,'availableAt',a.available_at) ORDER BY a.attempt)
                        FROM reconciliation_run_attempts a WHERE (a.tenant_id,a.run_id)=(r.tenant_id,r.run_id)),'[]')::text
                FROM reconciliation_runs r LEFT JOIN reconciliation_run_outcomes o USING (tenant_id,run_id)
                WHERE r.tenant_id=? AND r.run_id=?
                """, (rs, n) -> new Run(id, json.readTree(rs.getString(1)), rs.getString(2),
                        rs.getObject(3, OffsetDateTime.class), rs.getObject(4, OffsetDateTime.class),
                        rs.getString(5) == null ? null : json.readTree(rs.getString(5)),
                        List.copyOf(json.readTree(rs.getString(6)).values()), rs.getObject(7, UUID.class),
                        json.readTree(rs.getString(8))), after, limit, tenant, id)
                .stream().findFirst().orElseThrow(() -> problem(HttpStatus.NOT_FOUND, "Unknown reconciliation run"));
    }

    @Transactional(timeout = 15)
    public boolean processOne() {
        return Boolean.TRUE.equals(jdbc.queryForObject("SELECT execute_reconciliation_run()", Boolean.class));
    }

    @Transactional(timeout = 15)
    public Run redrive(String tenant, String actor, UUID original, UUID replacement) {
        if (original.equals(replacement)) throw problem(HttpStatus.BAD_REQUEST, "Recovery requires a new run key");
        lockKey(tenant, replacement);
        lockRun(tenant, original);
        var prior = jdbc.queryForList("""
                SELECT recovered_from IS NOT DISTINCT FROM ? FROM reconciliation_runs WHERE tenant_id=? AND run_id=?
                """, Boolean.class, original, tenant, replacement);
        if (!prior.isEmpty()) {
            if (!prior.getFirst()) throw problem(HttpStatus.CONFLICT, "Recovery key already in use");
            return get(tenant, replacement, 0, 50);
        }
        if (jdbc.update("""
                INSERT INTO reconciliation_runs (tenant_id,run_id,scope,snapshot,requested_by,recovered_from)
                SELECT r.tenant_id,?,r.scope,r.snapshot,?,r.run_id
                FROM reconciliation_runs r JOIN reconciliation_run_outcomes o USING (tenant_id,run_id)
                WHERE r.tenant_id=? AND r.run_id=? AND o.status='FAILED'
                ON CONFLICT DO NOTHING
                """, replacement, actor, tenant, original) != 1) {
            throw problem(HttpStatus.CONFLICT, "Run is not failed or has already been recovered");
        }
        return get(tenant, replacement, 0, 50);
    }

    private void lockKey(String tenant, UUID id) {
        jdbc.query("SELECT pg_advisory_xact_lock(hashtextextended(?,140011))", rs -> {}, tenant + ":" + id);
    }

    @Transactional(timeout = 15)
    public Run cancel(String tenant, String actor, UUID id) {
        lockRun(tenant, id);
        jdbc.update("""
                INSERT INTO reconciliation_run_outcomes (tenant_id,run_id,status,summary)
                VALUES (?,?,'CANCELLED',jsonb_build_object('actor',?::text)) ON CONFLICT DO NOTHING
                """, tenant, id, actor);
        var run = get(tenant, id, 0, 50);
        if (!run.status().equals("CANCELLED")) throw problem(HttpStatus.CONFLICT, "Run already has a terminal outcome");
        return run;
    }

    private void lockRun(String tenant, UUID id) {
        if (!Boolean.TRUE.equals(jdbc.queryForObject("SELECT lock_reconciliation_run(?,?)", Boolean.class, tenant, id))) {
            throw problem(HttpStatus.NOT_FOUND, "Unknown reconciliation run");
        }
    }

    private static Scope validate(Scope scope, OffsetDateTime now) {
        if (scope == null || (!"payment".equals(scope.kind()) && !"payout".equals(scope.kind()))
                || scope.asOf() == null || scope.asOf().isAfter(now)
                || (scope.reference() != null && !EventCodec.validId(scope.reference()))
                || (scope.from() == null) != (scope.until() == null)
                || (scope.reference() == null && scope.from() == null)
                || (scope.from() != null && (!scope.from().isBefore(scope.until())
                    || java.time.Duration.between(scope.from(), scope.until()).compareTo(java.time.Duration.ofDays(31)) > 0))) {
            throw problem(HttpStatus.BAD_REQUEST, "Provide a payment or payout scope, a past cutoff and a reference or bounded window");
        }
        String mode = scope.mode();
        if ("RECOMPUTE".equals(mode)) {
            boolean supportedRule = Integer.valueOf(1).equals(scope.ruleVersion())
                    || ("payment".equals(scope.kind()) && Integer.valueOf(2).equals(scope.ruleVersion()));
            if (!supportedRule
                    || scope.policyVersion() == null || scope.policyVersion() < 1
                    || ("payment".equals(scope.kind()) && scope.policyVersion() != 1)) {
                throw problem(HttpStatus.BAD_REQUEST, "Recomputation requires supported rule and policy versions");
            }
        } else if ((mode != null && !"REVIEW".equals(mode)) || scope.ruleVersion() != null || scope.policyVersion() != null) {
            throw problem(HttpStatus.BAD_REQUEST, "Invalid review mode or version fields");
        } else {
            mode = null;
        }
        return new Scope(scope.kind(), scope.reference(), utc(scope.asOf()), utc(scope.from()), utc(scope.until()),
                mode, scope.ruleVersion(), scope.policyVersion());
    }

    private static OffsetDateTime utc(OffsetDateTime time) {
        return time == null ? null : time.withOffsetSameInstant(ZoneOffset.UTC);
    }

    private static ResponseStatusException problem(HttpStatus status, String message) {
        return new ResponseStatusException(status, message);
    }
}
