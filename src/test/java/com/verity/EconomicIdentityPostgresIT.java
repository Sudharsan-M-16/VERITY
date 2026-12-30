package com.verity;

import static org.assertj.core.api.Assertions.assertThat;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

/** Distinguish transport identity, effect identity and lifecycle authorization. */
@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class EconomicIdentityPostgresIT extends PostgresFixture {
    private static final String OTHER = "demo-merchant-02";

    @Test
    void payoutReassignmentConflictsWithoutReplacingCapture() throws Exception {
        var original = ingest(event("original", "capture-a", "CAPTURE", "payment-a", "old", null, 700), 202);
        drain();
        var effect = posting("capture-a");
        assertThat(effect).contains(original.path("eventId").asString(), "old", "700");
        var change = ingest(event("redelivery", "capture-a", "CAPTURE", "payment-a", "new", null, 700), 202);
        drain();
        var state = receipt(change);
        assertThat(state.path("reason").asString()).as("payout reassignment").isEqualTo("ECONOMIC_CONFLICT");
        assertThat(state.path("processingStatus").asString()).isEqualTo("QUARANTINED");
        assertThat(posting("capture-a")).isEqualTo(effect);
        assertNoEffect(UUID.fromString(change.path("eventId").asString()));
    }

    private static String posting(String key) {
        return jdbc.queryForObject("""
                SELECT jsonb_build_array(f.event_id,e.payout_ref,j.journal_id,
                    jsonb_agg(to_jsonb(l) ORDER BY line_no))::text
                FROM economic_facts f JOIN source_events e USING (tenant_id,event_id)
                JOIN journals j USING (tenant_id,event_id)
                JOIN journal_lines l USING (tenant_id,journal_id)
                WHERE f.tenant_id=? AND f.source_record_id=? AND f.event_type='CAPTURE'
                GROUP BY f.event_id,e.payout_ref,j.journal_id
                """, String.class, TENANT, key);
    }

    @Test
    void refundCannotSpendAnotherPaymentsCapture() throws Exception {
        ingest(event("parent-b", "parent-b", "CAPTURE", "owner-b", null, null, 1000), 202);
        drain();
        var effect = posting("parent-b");
        var refund = ingest(event("alien", "alien", "REFUND", "other-b", null, "parent-b", 100), 202);
        drain();
        var state = receipt(refund);
        assertThat(state.path("processingStatus").asString() + "/" + journalCount("PROCESSOR:REFUND:alien"))
                .as("foreign payment parent").isEqualTo("QUARANTINED/0");
        assertThat(state.path("reason").asString()).isEqualTo("INVALID_LIFECYCLE");
        assertNoEffect(UUID.fromString(refund.path("eventId").asString()));
        assertThat(posting("parent-b")).isEqualTo(effect);
    }

    private static void assertNoEffect(UUID id) {
        assertThat(jdbc.queryForObject("""
                SELECT (SELECT count(*) FROM economic_facts WHERE tenant_id=? AND event_id=?) +
                       (SELECT count(*) FROM journals WHERE tenant_id=? AND event_id=?)
                """, Long.class, TENANT, id, TENANT, id)).isZero();
    }

    @Test
    void tenantLocalCapsOnSharedReferences() throws Exception {
        movement(TENANT, "cap", "CAPTURE", null, 1000);
        movement(OTHER, "cap", "CAPTURE", null, 1000);
        movement(TENANT, "refund", "REFUND", "cap", 650);
        movement(OTHER, "refund", "REFUND", "cap", 500);
        movement(OTHER, "debit", "CHARGEBACK_DEBIT", "cap", 600);
        movement(TENANT, "debit", "CHARGEBACK_DEBIT", "cap", 500);
        movement(TENANT, "return", "CHARGEBACK_REVERSAL", "debit", 200);
        movement(OTHER, "return", "CHARGEBACK_REVERSAL", "debit", 250);
        for (String tenant : new String[]{TENANT, OTHER}) {
            assertThat(jdbc.queryForObject("""
                    SELECT sum(CASE WHEN l.side='DEBIT' THEN l.amount_minor ELSE -l.amount_minor END)
                    FROM journals j JOIN journal_lines l USING (tenant_id,journal_id)
                    JOIN source_events e ON (e.tenant_id,e.event_id)=(j.tenant_id,j.event_id)
                    WHERE e.tenant_id=? AND e.payment_ref='shared' AND l.account_code='PROCESSOR_RECEIVABLE'
                    """, Long.class, tenant)).isEqualTo(tenant.equals(TENANT) ? 50 : 150);
            assertThat(jdbc.queryForObject("""
                    SELECT count(*) FROM source_events JOIN economic_facts USING (tenant_id,event_id)
                    JOIN journals USING (tenant_id,event_id) WHERE tenant_id=? AND payment_ref='shared'
                    """, Long.class, tenant)).isEqualTo(4);
        }
    }

    private static void movement(String tenant, String key, String type, String parent, int amount) throws Exception {
        String payload = event(key, key, type, "shared", "shared-out", parent, amount).replace(TENANT, tenant);
        String credentials = TENANT.equals(tenant) ? "ingestor:" + INGEST : "ingestor-two:" + SECOND_INGEST;
        var response = request("POST", "/api/v1/events", credentials, payload);
        assertThat(response.statusCode()).as(response.body()).isEqualTo(202);
        drain();
        assertThat(jdbc.queryForObject("""
                SELECT w.status FROM work_items w JOIN source_events e USING (tenant_id,event_id)
                WHERE e.tenant_id=? AND e.source_event_id=?
                """, String.class, tenant, key)).as("local cap %s %s", tenant, key).isEqualTo("DONE");
    }
}
