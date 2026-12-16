package com.verity;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

/** A valid history has the same economics after reordering, even with dependency waits and retries. */
@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class ArrivalPostgresIT extends PostgresFixture {
    @Test
    void randomArrivalAndReplayAcrossTenantsPreservePostedEffectsAndAttribution() throws Exception {
        var random = new Random(20261216L);
        for (int round = 0; round < 6; round++) {
            String payment = "pay-" + round, payout = "out-" + round;
            long gross = 10_000 + random.nextInt(900_000);
            long fee = random.nextInt(500) + 1, returned = random.nextInt(500) + 1;
            long net = gross - fee - returned;
            long split = 1L + random.nextInt((int) net - 1);
            String capture = "capture-" + round, debit = "dispute-" + round, declaration = "decl-" + round;
            var history = new ArrayList<>(List.of(
                    event("order-" + round, "order-" + round, "ORDER_CREATED", payment, null, null, gross),
                    event(capture, capture, "CAPTURE", payment, payout, null, gross),
                    event("fee-" + round, "fee-" + round, "PROCESSING_FEE", payment, payout, capture, fee),
                    event("ref-" + round, "ref-" + round, "REFUND", payment, payout, capture, returned),
                    event(debit, debit, "CHARGEBACK_DEBIT", payment, payout, capture, gross),
                    event("credit-" + round, "credit-" + round, "CHARGEBACK_REVERSAL", payment, payout, debit, gross),
                    event(declaration, declaration, "PAYOUT_DECLARED", null, payout, null, net),
                    event("first-" + round, "first-" + round, "BANK_SETTLEMENT", null, payout, declaration, split),
                    event("last-" + round, "last-" + round, "BANK_SETTLEMENT", null, payout, declaration, net - split)));
            for (var row : history) {
                ingest(row, 202);
            }
            drain();
            if (round == 0) {
                Collections.reverse(history);
            } else {
                Collections.shuffle(history, random);
            }
            for (var row : history) {
                String body = row.replace(TENANT, "demo-merchant-02");
                var accepted = request("POST", "/api/v1/events", "ingestor-two:" + SECOND_INGEST, body);
                assertThat(accepted.statusCode()).isEqualTo(202);
                drain();
                var replay = request("POST", "/api/v1/events", "ingestor-two:" + SECOND_INGEST, body);
                assertThat(replay.statusCode()).isEqualTo(200);
                assertThat(JSON.readTree(replay.body()).path("eventId"))
                        .isEqualTo(JSON.readTree(accepted.body()).path("eventId"));
            }
            for (String tenant : List.of(TENANT, "demo-merchant-02")) {
                var head = JSON.readTree(jdbc.queryForObject("""
                        SELECT details::text FROM payout_decisions WHERE tenant_id=? AND payout_ref=?
                         ORDER BY decision_id DESC LIMIT 1
                        """, String.class, tenant, payout));
                assertThat(head.path("status").asString()).isEqualTo("MATCHED");
                assertThat(head.path("observedNetMinor").asLong()).isEqualTo(net);
                assertThat(jdbc.queryForObject("""
                        SELECT count(*) FROM payout_movement_ownership
                         WHERE tenant_id=? AND payout_ref=? AND automatic_decision_id IS NOT NULL
                        """, Integer.class, tenant, payout)).isEqualTo(7);
                assertThat(jdbc.queryForObject("""
                        SELECT status FROM payment_decisions WHERE tenant_id=? AND payment_ref=?
                         ORDER BY decision_id DESC LIMIT 1
                        """, String.class, tenant, payment)).isEqualTo("MATCHED");
                assertThat(jdbc.queryForObject("""
                        SELECT count(*) FROM work_items w JOIN source_events e USING(tenant_id,event_id)
                         WHERE w.tenant_id=? AND (e.payment_ref=? OR e.payout_ref=?) AND w.status='DONE'
                        """, Integer.class, tenant, payment, payout)).isEqualTo(9);
            }
            assertThat(lines(TENANT, payout)).hasSize(14).isEqualTo(lines("demo-merchant-02", payout));
        }
    }

    private static List<String> lines(String tenant, String payout) {
        return jdbc.queryForList("""
                SELECT concat_ws(':',j.economic_effect_key,l.account_code,l.side,l.amount_minor,l.currency,
                                 coalesce(parent.economic_effect_key,'-'))
                  FROM journals j JOIN journal_lines l USING (tenant_id,journal_id)
                  JOIN source_events e USING (tenant_id,event_id)
                  LEFT JOIN journals parent ON (parent.tenant_id,parent.journal_id)=(j.tenant_id,j.reversal_of)
                 WHERE e.tenant_id=? AND e.payout_ref=? ORDER BY j.economic_effect_key,l.line_no
                """, String.class, tenant, payout);
    }
}
