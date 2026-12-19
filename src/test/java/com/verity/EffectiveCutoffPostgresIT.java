package com.verity;

import static org.assertj.core.api.Assertions.assertThat;
import com.verity.matching.PayoutResolutions;
import java.time.OffsetDateTime;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import tools.jackson.databind.JsonNode;

/** All totals are integer paise on a dedicated migrated database. */
@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class EffectiveCutoffPostgresIT extends PostgresFixture {
    @Test
    void reportSeparatesPostingFromEffectiveTimeAndApproval() throws Exception {
        String payout = "cutoff-payout";
        ingest(dated("c", "CAPTURE", "p", payout, 100, "2001-01-01T00:00:00Z"), 202);
        ingest(dated("d", "PAYOUT_DECLARED", null, payout, 100, "2001-01-02T00:00:00Z"), 202);
        var bank = ingest(dated("b", "BANK_SETTLEMENT", null, payout, 90, "2001-01-03T00:00:00Z"), 202);
        drain();
        var future = ingest(dated("f", "CAPTURE", "future", null, 37, "2199-01-01T00:00:00Z"), 202);
        var received = OffsetDateTime.parse(future.path("receivedAt").asString());
        drain();
        assertThat(journalCount("PROCESSOR:CAPTURE:f")).isOne();
        assertThat(source(report(received), "PROCESSOR").path("pending").asInt()).isOne();
        var cutoff = jdbc.queryForObject("SELECT clock_timestamp()", OffsetDateTime.class);
        var first = report(cutoff);
        assertThat(source(first, "PROCESSOR").path("completed").asInt()).isEqualTo(3);
        assertThat(amount(first, "SALES_REVENUE")).as("future capture excluded").isEqualTo(100L);
        assertThat(amount(first, "PROCESSOR_RECEIVABLE")).isEqualTo(10L);
        assertThat(first.path("payouts").get(0).path("status").asString()).isEqualTo("AMOUNT_MISMATCH");
        assertThat(first.path("adjustments").size()).isZero();

        long version = jdbc.queryForObject("""
                SELECT max(decision_id) FROM payout_decisions WHERE tenant_id=? AND payout_ref=?
                """, Long.class, TENANT, payout);
        UUID proposal = UUID.randomUUID();
        var service = app.getBean(PayoutResolutions.class);
        service.propose(TENANT, payout, "analyst", new PayoutResolutions.Proposal(proposal, version,
                UUID.fromString(bank.path("eventId").asString()), "Verified shortfall", true));
        service.review(TENANT, payout, proposal, "reviewer",
                new PayoutResolutions.Review(version, PayoutResolutions.Verdict.APPROVED, "Agreed"));
        var posted = jdbc.queryForObject("SELECT posted_at FROM journals WHERE tenant_id=? AND adjustment_id=?",
                OffsetDateTime.class, TENANT, proposal);
        var before = report(posted.minusNanos(1000));
        assertThat(before.path("adjustments").size()).isZero();
        assertThat(amount(before, "PROCESSOR_RECEIVABLE")).isEqualTo(10L);
        var inclusive = report(posted);
        assertThat(inclusive.path("adjustments").size()).isOne();
        assertThat(inclusive.path("adjustments").get(0).path("amountMinor").asLong()).isEqualTo(10L);
        assertThat(amount(inclusive, "SETTLEMENT_SHORTFALL_EXPENSE")).isEqualTo(10L);
        assertThat(amount(inclusive, "PROCESSOR_RECEIVABLE")).isZero();

        ingest(dated("late", "CAPTURE", "backdated", null, 15, "2000-12-15T23:59:59.999999Z"), 202);
        drain();
        var current = view("reports/integrity");
        assertThat(amount(current, "SALES_REVENUE")).isEqualTo(115L);
        assertThat(amount(current, "BANK_CASH")).isEqualTo(90L);
        assertThat(amount(current, "PROCESSOR_RECEIVABLE")).isEqualTo(15L);
        assertThat(report(cutoff)).isEqualTo(first);
        assertThat(report(posted)).isEqualTo(inclusive);
    }

    private static String dated(String id, String type, String payment, String payout, long amount, String effective) {
        return event(id, id, type, payment, payout, null, amount).replace("2026-12-03T10:00:00Z", effective);
    }

    private static JsonNode report(OffsetDateTime time) throws Exception {
        return view("reports/integrity?asOf=" + time.toInstant());
    }

    private static JsonNode source(JsonNode report, String name) {
        for (var row : report.path("sources")) if (name.equals(row.path("source").asString())) return row;
        throw new AssertionError("Missing source " + name);
    }

    private static long amount(JsonNode report, String code) {
        for (var row : report.path("balances")) {
            if (code.equals(row.path("accountCode").asString())) {
                assertThat(row.path("balanceMinor").isIntegralNumber()).isTrue();
                return row.path("balanceMinor").asLong();
            }
        }
        throw new AssertionError("Missing account " + code);
    }
}
