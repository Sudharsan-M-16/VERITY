package com.verity.api;

import com.verity.ingestion.EventCodec;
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
    public record Scope(String kind, String reference, OffsetDateTime asOf, OffsetDateTime from, OffsetDateTime until) {}
    public record Run(UUID runId, JsonNode scope, String status, OffsetDateTime acceptedAt,
                      OffsetDateTime finishedAt, JsonNode summary, List<JsonNode> results) {}
    private record Key(String tenant, UUID id) {}
    private final JdbcTemplate jdbc;
    private final JsonMapper json = JsonMapper.builder().build();

    public ScopedRuns(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(timeout = 15)
    public Run accept(String tenant, String actor, UUID id, Scope input) {
        Scope scope = validate(input);
        String body = json.writeValueAsString(scope);
        // Serialize only submissions for this id. Worker claims lock persisted rows separately.
        jdbc.query("SELECT pg_advisory_xact_lock(hashtextextended(?,140011))",
                rs -> {}, tenant + ":" + id);
        var prior = jdbc.queryForList("""
                SELECT scope=?::jsonb FROM reconciliation_runs WHERE tenant_id=? AND run_id=?
                """, Boolean.class, body, tenant, id);
        if (!prior.isEmpty()) {
            if (!prior.getFirst()) throw problem(HttpStatus.CONFLICT, "Run key already binds a different scope");
            return get(tenant, id, 0, 50);
        }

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
        var snapshot = json.createArrayNode();
        int characters = 0;
        for (String row : rows) {
            characters += row.length();
            if (rows.size() > 200 || characters > 512_000) {
                throw problem(HttpStatus.UNPROCESSABLE_CONTENT, "Scope exceeds the snapshot limit");
            }
            snapshot.add(json.readTree(row));
        }
        jdbc.update("""
                INSERT INTO reconciliation_runs (tenant_id,run_id,scope,snapshot,requested_by)
                VALUES (?,?,?::jsonb,?::jsonb,?)
                """, tenant, id, body, snapshot.toString(), actor);
        return get(tenant, id, 0, 50);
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
                    ) page),'[]'::jsonb)::text
                FROM reconciliation_runs r LEFT JOIN reconciliation_run_outcomes o USING (tenant_id,run_id)
                WHERE r.tenant_id=? AND r.run_id=?
                """, (rs, n) -> new Run(id, json.readTree(rs.getString(1)), rs.getString(2),
                        rs.getObject(3, OffsetDateTime.class), rs.getObject(4, OffsetDateTime.class),
                        rs.getString(5) == null ? null : json.readTree(rs.getString(5)),
                        List.copyOf(json.readTree(rs.getString(6)).values())), after, limit, tenant, id)
                .stream().findFirst().orElseThrow(() -> problem(HttpStatus.NOT_FOUND, "Unknown reconciliation run"));
    }

    @Transactional(timeout = 15)
    public boolean processOne() {
        var keys = jdbc.query("SELECT tenant_id,run_id FROM claim_reconciliation_run()",
                (rs, n) -> new Key(rs.getString(1), rs.getObject(2, UUID.class)));
        if (keys.isEmpty()) return false;
        var key = keys.getFirst();
        return jdbc.update("""
                INSERT INTO reconciliation_run_outcomes (tenant_id,run_id,status,summary)
                SELECT tenant_id,run_id,'COMPLETED',jsonb_build_object('resultCount',jsonb_array_length(snapshot),
                    'statuses',coalesce((SELECT jsonb_object_agg(status,count) FROM (
                        SELECT item->>'status' AS status,count(*) FROM jsonb_array_elements(snapshot) AS s(item)
                        GROUP BY 1
                    ) counts),'{}'::jsonb))
                FROM reconciliation_runs WHERE tenant_id=? AND run_id=? ON CONFLICT DO NOTHING
                """, key.tenant(), key.id()) == 1;
    }

    @Transactional(timeout = 15)
    public Run cancel(String tenant, String actor, UUID id) {
        if (!Boolean.TRUE.equals(jdbc.queryForObject("SELECT lock_reconciliation_run(?,?)", Boolean.class, tenant, id))) {
            throw problem(HttpStatus.NOT_FOUND, "Unknown reconciliation run");
        }
        jdbc.update("""
                INSERT INTO reconciliation_run_outcomes (tenant_id,run_id,status,summary)
                VALUES (?,?,'CANCELLED',jsonb_build_object('actor',?::text)) ON CONFLICT DO NOTHING
                """, tenant, id, actor);
        var run = get(tenant, id, 0, 50);
        if (!run.status().equals("CANCELLED")) throw problem(HttpStatus.CONFLICT, "Run already completed");
        return run;
    }

    private static Scope validate(Scope scope) {
        if (scope == null || (!"payment".equals(scope.kind()) && !"payout".equals(scope.kind()))
                || scope.asOf() == null || scope.asOf().isAfter(OffsetDateTime.now())
                || (scope.reference() != null && !EventCodec.validId(scope.reference()))
                || (scope.from() == null) != (scope.until() == null)
                || (scope.reference() == null && scope.from() == null)
                || (scope.from() != null && (!scope.from().isBefore(scope.until())
                    || java.time.Duration.between(scope.from(), scope.until()).compareTo(java.time.Duration.ofDays(31)) > 0))) {
            throw problem(HttpStatus.BAD_REQUEST, "Provide a payment or payout scope, a past cutoff and a reference or bounded window");
        }
        return new Scope(scope.kind(), scope.reference(), utc(scope.asOf()), utc(scope.from()), utc(scope.until()));
    }

    private static OffsetDateTime utc(OffsetDateTime time) {
        return time == null ? null : time.withOffsetSameInstant(ZoneOffset.UTC);
    }

    private static ResponseStatusException problem(HttpStatus status, String message) {
        return new ResponseStatusException(status, message);
    }
}
