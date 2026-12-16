package com.verity;

import static org.assertj.core.api.Assertions.*;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class V2PostgresIT extends PostgresFixture {
    @Test
    void reviewsCannotCloseAnOutdatedPaymentOrPayoutBeforeTheWorkerDrains() throws Exception {
        String payment = "v2-stale-pay";
        String payout = "v2-stale-settle";
        ingest(event("v2-st-order", "v2-st-order", "ORDER_CREATED", payment, null, null, 100), 202);
        UUID capture = UUID.fromString(ingest(event("v2-st-cap", "v2-st-cap", "CAPTURE",
                payment, payout, null, 90), 202).path("eventId").asString());
        ingest(event("v2-st-decl", "v2-st-decl", "PAYOUT_DECLARED", null, payout, null, 90), 202);
        ingest(event("v2-st-bank", "v2-st-bank", "BANK_SETTLEMENT", null, payout, null, 80), 202);
        drain();
        var paymentKey = UUID.randomUUID();
        var payoutKey = UUID.randomUUID();
        String[] paths = {"/api/v1/payments/" + payment + "/investigation/proposals",
                "/api/v1/payouts/" + payout + "/resolutions"};
        var keys = List.of(paymentKey, payoutKey);
        var versions = List.of(latestVersion("payment:" + payment), latestVersion(payout));
        for (int i = 0; i < 2; i++) {
            assertThat(request("POST", paths[i], "analyst:" + ANALYST_PASSWORD,
                    proposal(keys.get(i), versions.get(i), capture)).statusCode()).isEqualTo(200);
        }
        var late = ingest(event("v2-st-late", "v2-st-late", "CAPTURE", payment, payout, null, 10), 202);
        try {
            assertThat(late.path("processingStatus").asString()).isEqualTo("READY");
            var results = new java.util.ArrayList<Integer>();
            for (int i = 0; i < 2; i++) {
                results.add(request("POST", paths[i] + "/" + keys.get(i) + "/review",
                        "reviewer:" + REVIEWER_PASSWORD, review(versions.get(i), "APPROVED")).statusCode());
            }
            assertThat(results).as("accepted but unprocessed evidence must fence both reviews").containsExactly(409, 409);
            assertThat(jdbc.queryForObject("""
                    SELECT (SELECT count(*) FROM payment_case_reviews WHERE proposal_id=?) +
                           (SELECT count(*) FROM payout_resolution_reviews WHERE proposal_id=?)
                    """, Long.class, paymentKey, payoutKey)).isZero();
        } finally {
            drain();
        }
        for (int i = 0; i < 2; i++) {
            assertThat(request("POST", paths[i] + "/" + keys.get(i) + "/review",
                    "reviewer:" + REVIEWER_PASSWORD, review(versions.get(i), "APPROVED")).statusCode()).isEqualTo(409);
        }
    }

    static long latestVersion(String ref) throws Exception {
        var history = view("cases/" + ref).path("history");
        return history.get(history.size() - 1).path("version").asLong();
    }

    @Test
    void doubleDebitIsVisibleAndOnlyALinkedReversalClearsTheExposure() throws Exception {
        String pay = "v2-overlap";
        String group = "v2-gross";
        ingest(event("v2-order", "v2-order", "ORDER_CREATED", pay, null, null, 100_000), 202);
        ingest(event("v2-cap", "v2-cap", "CAPTURE", pay, group, null, 100_000), 202);
        ingest(event("v2-ref-a", "v2-ref-a", "REFUND", pay, group, "v2-cap", 40_000), 202);
        ingest(event("v2-ref-b", "v2-ref-b", "REFUND", pay, group, "v2-cap", 60_000), 202);
        drain();
        assertThat(view("payments/" + pay).path("status").asString()).isEqualTo("MATCHED");
        String debit = event("v2-cb", "v2-cb", "CHARGEBACK_DEBIT", pay, group, "v2-cap", 100_000);
        var original = ingest(debit, 202);
        drain();
        var cutoff = jdbc.queryForObject("SELECT clock_timestamp()", java.time.OffsetDateTime.class);
        assertThat(ingest(debit, 200).path("eventId")).isEqualTo(original.path("eventId"));
        assertThat(balance(group, "PROCESSOR_RECEIVABLE")).isEqualByComparingTo("-100000");
        assertThat(balance(group, "SALES_RETURNS")).isEqualByComparingTo("100000");
        assertThat(balance(group, "CHARGEBACK_EXPENSE")).isEqualByComparingTo("100000");
        assertThat(view("payouts/" + group).path("expectedNetMinor").asLong()).isEqualTo(-100_000);
        var flagged = view("payments/" + pay);
        assertThat(flagged.path("status").asString()).isEqualTo("STATUS_MISMATCH");
        assertThat(flagged.path("reason").asString()).isEqualTo("REFUND_AND_DISPUTE_EXCEED_CAPTURE");
        assertThat(flagged.path("excessDebitMinor").asLong()).isEqualTo(100_000);
        assertThat(flagged.path("deltaMinor").asLong()).isZero();
        assertThat(flagged.path("ruleVersion").asInt()).isEqualTo(2);
        ingest(event("v2-rev-a", "v2-rev-a", "CHARGEBACK_REVERSAL", pay, group, "v2-cb", 99_999), 202);
        drain();
        assertThat(view("payments/" + pay).path("excessDebitMinor").asLong()).isOne();
        ingest(event("v2-rev-b", "v2-rev-b", "CHARGEBACK_REVERSAL", pay, group, "v2-cb", 1), 202);
        drain();
        var latest = view("payments/" + pay);
        assertThat(latest.path("status").asString()).isEqualTo("MATCHED");
        assertThat(latest.path("excessDebitMinor").asLong()).isZero();
        assertThat(balance(group, "PROCESSOR_RECEIVABLE")).isEqualByComparingTo("0");
        assertThat(balance(group, "CHARGEBACK_EXPENSE")).isEqualByComparingTo("0");
        var history = view("cases/payment:" + pay).path("history");
        assertThat(history.get(0).path("caseStatus").asString()).isEqualTo("OPEN");
        assertThat(history.get(history.size() - 1).path("caseStatus").asString()).isEqualTo("RESOLVED");
        var runs = app.getBean(com.verity.api.ScopedRuns.class);
        for (int version : List.of(1, 2)) {
            UUID run = UUID.randomUUID();
            runs.accept(TENANT, "analyst", run, new com.verity.api.ScopedRuns.Scope(
                    "payment", pay, cutoff, null, null, "RECOMPUTE", version, 1));
            assertThat(runs.processOne()).isTrue();
            var snapshot = runs.get(TENANT, run, 0, 1).results().getFirst().path("decision");
            assertThat(snapshot.path("status").asString()).isEqualTo(version == 1 ? "MATCHED" : "STATUS_MISMATCH");
            assertThat(snapshot.path("ruleVersion").asInt()).isEqualTo(version);
            if (version == 2) {
                assertThat(snapshot.path("excessDebitMinor").asLong()).isEqualTo(100_000);
            }
        }
        var invalid = ingest(event("v2-rev-c", "v2-rev-c", "CHARGEBACK_REVERSAL", pay, group, "v2-cb", 1), 202);
        drain();
        assertThat(reason(invalid)).isEqualTo("INVALID_LIFECYCLE");
        assertThat(journalCount("PROCESSOR:CHARGEBACK_REVERSAL:v2-rev-c")).isZero();
        assertThat(journalCount("PROCESSOR:CHARGEBACK_DEBIT:v2-cb")).isOne();
    }

    @Test
    void v2PersistentRecordErrorCannotBlockValidReceiptsAndRedriveIsAudited() throws Exception {
        String broken = event("v2-row", "v2-row", "CAPTURE", "v2-row-pay", null, null, 115);
        ingest(event("v2-good", "v2-good", "CAPTURE", "v2-good-pay", null, null, 110), 202);
        var row = ingest(broken, 202);
        UUID id = UUID.fromString(row.path("eventId").asString());
        ingest(event("v2-next", "v2-next", "CAPTURE", "v2-next-pay", null, null, 120), 202);
        var other = event("v2-other", "v2-other", "CAPTURE", "v2-other-pay", null, null, 135)
                .replace(TENANT, "demo-merchant-02");
        assertThat(request("POST", "/api/v1/events", "ingestor-two:" + SECOND_INGEST, other).statusCode()).isEqualTo(202);
        ownerSql("""
                CREATE FUNCTION v2_reject_row() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    RAISE EXCEPTION 'test record does not fit' USING ERRCODE='22003';
                END $$;
                CREATE TRIGGER v2_reject_row AFTER INSERT ON journals FOR EACH ROW
                    WHEN (NEW.economic_effect_key='PROCESSOR:CAPTURE:v2-row') EXECUTE FUNCTION v2_reject_row();
                """);
        try {
            int aborted = 0;
            for (int poll = 0; poll < 6; poll++) {
                try {
                    worker.processBatch(4);
                } catch (org.springframework.dao.DataAccessException failed) {
                    assertThat(failed.getMostSpecificCause()).isInstanceOf(SQLException.class);
                    assertThat(((SQLException) failed.getMostSpecificCause()).getSQLState()).isEqualTo("22003");
                    aborted++;
                }
            }
            assertThat(List.of(aborted, journalCount("PROCESSOR:CAPTURE:v2-good"), journalCount("PROCESSOR:CAPTURE:v2-next"),
                    journalCount("PROCESSOR:CAPTURE:v2-other"), reason(row)))
                    .as("aborted batches, preceding, following, other tenant journals, fault reason")
                    .containsExactly(0, 1L, 1L, 1L, "PROCESSING_DATA_ERROR");
            assertThat(receipt(row).path("processingStatus").asString()).isEqualTo("QUARANTINED");
            assertThat(view("payments/v2-row-pay").path("reason").asString()).isEqualTo("PROCESSING_DATA_ERROR");
            assertThat(journalCount("PROCESSOR:CAPTURE:v2-row")).isZero();
            assertThat(jdbc.queryForObject("SELECT count(*) FROM economic_facts WHERE event_id=?", Long.class, id)).isZero();
            assertThat(jdbc.queryForList("SELECT sqlstate FROM work_failures WHERE event_id=?", String.class, id))
                    .containsExactly("22003");
            assertThat(jdbc.queryForList("SELECT action FROM audit_events WHERE event_id=?", String.class, id))
                    .contains("QUARANTINED:PROCESSING_DATA_ERROR");
            var list = request("GET", "/api/v1/admin/dead-letter", "administrator:" + ADMIN_PASSWORD, null);
            assertThat(JSON.readTree(list.body()).valueStream().map(e -> e.path("eventId").asString()).toList())
                    .contains(id.toString());
        } finally {
            ownerSql("DROP TRIGGER v2_reject_row ON journals");
            drain();
        }
        String path = "/api/v1/admin/dead-letter/" + id + "/redrive";
        assertThat(request("POST", path, "administrator:" + ADMIN_PASSWORD, null, "v2-repair").statusCode()).isEqualTo(202);
        drain();
        assertThat(request("POST", path, "administrator:" + ADMIN_PASSWORD, null, "v2-repair").statusCode()).isEqualTo(200);
        assertThat(ingest(broken, 200).path("eventId")).isEqualTo(row.path("eventId"));
        assertThat(receipt(row).path("processingStatus").asString()).isEqualTo("DONE");
        assertThat(journalCount("PROCESSOR:CAPTURE:v2-row")).isEqualTo(1);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM work_failures WHERE event_id=?", Long.class, id)).isOne();
    }

    @Test
    void v2TenantContentionOutlastsFailureBudgetWithoutLosingWork() throws Exception {
        String body = event("v2-busy", "v2-busy", "CAPTURE", "v2-busy-pay", null, null, 301);
        var busy = ingest(body, 202);
        UUID id = UUID.fromString(busy.path("eventId").asString());
        String other = event("v2-free", "v2-free", "CAPTURE", "v2-free-pay", null, null, 302)
                .replace(TENANT, "demo-merchant-02");
        assertThat(request("POST", "/api/v1/events", "ingestor-two:" + SECOND_INGEST, other).statusCode()).isEqualTo(202);
        try (var lock = DriverManager.getConnection(dbUrl, "verity_runtime", RUNTIME_PASSWORD)) {
            lock.setAutoCommit(false);
            try (var stmt = lock.prepareStatement("SELECT pg_advisory_xact_lock(hashtextextended(?,923732))")) {
                stmt.setString(1, TENANT);
                stmt.execute();
            }
            assertThat(worker.processOne()).isTrue();
            assertThat(worker.processOne()).isTrue();
            assertThat(journalCount("PROCESSOR:CAPTURE:v2-free")).isOne();
            for (int i = 1; i < 5; i++) {
                await(Duration.ofSeconds(8), worker::processOne);
            }
            assertThat(receipt(busy).path("processingStatus").asString()).isEqualTo("RETRY");
            assertThat(reason(busy)).isEqualTo("LOCK_CONTENTION");
            assertThat(jdbc.queryForObject("SELECT attempt_count FROM work_items WHERE event_id=?", Integer.class, id)).isZero();
            assertThat(jdbc.queryForObject("SELECT count(*) FROM work_failures WHERE event_id=?", Long.class, id)).isZero();
            assertThat(journalCount("PROCESSOR:CAPTURE:v2-busy")).isZero();
            lock.rollback();
        }
        await(Duration.ofSeconds(8), () -> {
            drain();
            return "DONE".equals(receipt(busy).path("processingStatus").asString());
        });
        assertThat(ingest(body, 200).path("eventId")).isEqualTo(busy.path("eventId"));
        assertThat(journalCount("PROCESSOR:CAPTURE:v2-busy")).isOne();
    }
}
