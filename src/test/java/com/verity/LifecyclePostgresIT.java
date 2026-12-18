package com.verity;

import static org.assertj.core.api.Assertions.assertThat;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import tools.jackson.databind.JsonNode;

/** Exports observations only. Expected results come from verify.lifecycle, independently of these queries. */
@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class LifecyclePostgresIT extends PostgresFixture {
    @Test
    void exportActualReceiptsJournalsAndDecisionsAtEachBoundary() throws Exception {
        var stages = JSON.readTree(Files.readString(Path.of("src/test/resources/settlement-lifecycle.json")));
        var output = observe(stages, TENANT, "ingestor:" + INGEST);
        assertThat(output.size()).isEqualTo(3);
        Files.writeString(Path.of("target/lifecycle-observed.json"), output.toString());
    }

    static JsonNode observe(JsonNode stages, String tenant, String credential) throws Exception {
        var output = JSON.createArrayNode();
        for (var stage : stages) {
            var snapshot = output.addObject().put("name", stage.path("name").asString());
            var observations = snapshot.putArray("deliveries");
            for (var delivery : stage.path("deliveries")) {
                var response = request("POST", "/api/v1/events", credential, delivery.toString());
                assertThat(response.statusCode()).isIn(202, 200, 409);
                var body = JSON.readTree(response.body());
                observations.addObject().put("http", response.statusCode())
                        .put("id", body.path("eventId").asString())
                        .put("result", body.path(response.statusCode() == 409 ? "code" : "disposition").asString());
            }
            drain();
            snapshot.put("cutoff", jdbc.queryForObject("SELECT clock_timestamp()", java.time.OffsetDateTime.class)
                    .toInstant().toString());
            snapshot.set("receipts", rows("""
                    SELECT e.event_id AS id,e.canonical_payload AS payload, w.status, w.reason,
                           f.event_id IS NOT NULL AS recognized,
                           (SELECT count(*) FROM ingest_conflicts c
                            WHERE (c.tenant_id,c.event_id)=(e.tenant_id,e.event_id)) AS conflicts
                    FROM source_events e LEFT JOIN work_items w USING (tenant_id,event_id)
                    LEFT JOIN economic_facts f USING (tenant_id,event_id)
                    WHERE e.tenant_id=?
                    ORDER BY e.source,e.source_event_id
                    """, tenant));
            snapshot.set("journals", rows("""
                    SELECT j.economic_effect_key AS effect,j.currency,j.event_id AS receipt,
                           j.effective_at AS effective, parent.economic_effect_key AS reverses,
                           (SELECT jsonb_agg(jsonb_build_array(l.account_code,l.side,l.amount_minor,l.currency)
                                             ORDER BY l.line_no)
                            FROM journal_lines l WHERE (l.tenant_id,l.journal_id)=(j.tenant_id,j.journal_id)) AS lines
                    FROM journals j LEFT JOIN journals parent
                        ON (j.tenant_id,j.reversal_of)=(parent.tenant_id,parent.journal_id)
                    WHERE j.tenant_id=?
                    ORDER BY j.economic_effect_key
                    """, tenant));
            snapshot.set("payments", decisions("payment", tenant));
            snapshot.set("payouts", decisions("payout", tenant));
            snapshot.set("owners", rows("""
                    SELECT payout_ref AS payout, event_id AS receipt, amount_minor AS amount, event_type AS kind,
                           automatic_decision_id AS version
                    FROM payout_movement_ownership WHERE tenant_id=? ORDER BY payout_ref,event_id
                    """, tenant));
            snapshot.set("balances", rows("""
                    SELECT account_code AS account, currency,
                           sum(CASE side WHEN 'DEBIT' THEN amount_minor ELSE -amount_minor END) AS net
                    FROM journal_lines WHERE tenant_id=? GROUP BY account_code,currency ORDER BY account_code,currency
                    """, tenant));
        }
        return output;
    }

    private static JsonNode decisions(String kind, String tenant) {
        return rows("""
                SELECT DISTINCT ON (d.tenant_id,d.%1$s_ref) d.%1$s_ref AS reference,d.decision_id AS version,d.status,
                       d.details, (SELECT jsonb_agg(p.event_id ORDER BY p.event_id)
                         FROM %1$s_evidence p WHERE (p.tenant_id,p.%1$s_ref,p.decision_id)
                            =(d.tenant_id,d.%1$s_ref,d.decision_id)) AS proof
                FROM %1$s_decisions d WHERE d.tenant_id=? ORDER BY d.tenant_id,d.%1$s_ref,d.decision_id DESC
                """.formatted(kind), tenant);
    }

    private static JsonNode rows(String query, Object... args) {
        return JSON.readTree(jdbc.queryForObject("SELECT coalesce(jsonb_agg(row_data),'[]')::text FROM ("
                + query + ") row_data", String.class, args));
    }
}
