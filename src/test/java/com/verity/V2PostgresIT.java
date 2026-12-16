package com.verity;

import static org.assertj.core.api.Assertions.*;
import static java.util.concurrent.TimeUnit.SECONDS;
import com.verity.matching.PaymentCaseReviews;
import com.verity.matching.PayoutPolicies;
import com.verity.matching.PayoutResolutions;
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
    void upgradeQueuesOneReassessmentWithoutChangingOldDecisionsOrReposting() throws Exception {
        String url = freshDatabase(23);
        try (var prior = api(url)) {
            var db = prior.getBean(org.springframework.jdbc.core.JdbcTemplate.class);
            var processor = prior.getBean(com.verity.ledger.LedgerWorker.class);
            String pay = "upgrade-v2-pay";
            String payout = "upgrade-v2-payout";
            for (String body : List.of(
                    event("up-order", "up-order", "ORDER_CREATED", pay, null, null, 900),
                    event("up-cap", "up-cap", "CAPTURE", pay, payout, null, 900),
                    event("up-ref-a", "up-ref-a", "REFUND", pay, payout, "up-cap", 100),
                    event("up-ref-b", "up-ref-b", "REFUND", pay, payout, "up-cap", 800),
                    event("up-decl", "up-decl", "PAYOUT_DECLARED", null, payout, null, 0),
                    event("up-dispute", "up-dispute", "CHARGEBACK_DEBIT", pay, null, "up-cap", 100))) {
                var raw = body.getBytes(java.nio.charset.StandardCharsets.UTF_8);
                prior.getBean(com.verity.ingestion.Receipts.class).accept(
                        prior.getBean(com.verity.ingestion.EventCodec.class).decode(raw), raw, "fixture", UUID.randomUUID());
            }
            drain(processor);
            // Supply a version-one head using the actual historical replay, not an edited journal.
            var runs = prior.getBean(com.verity.api.ScopedRuns.class);
            UUID snapshot = UUID.randomUUID();
            runs.accept(TENANT, "analyst", snapshot, new com.verity.api.ScopedRuns.Scope("payment", pay,
                    db.queryForObject("SELECT clock_timestamp()", java.time.OffsetDateTime.class), null, null,
                    "RECOMPUTE", 1, 1));
            assertThat(runs.processOne()).isTrue();
            var legacy = runs.get(TENANT, snapshot, 0, 1).results().getFirst().path("decision");
            assertThat(legacy.path("status").asString()).isEqualTo("MATCHED");
            long old = db.queryForObject("""
                    INSERT INTO payment_decisions (tenant_id,payment_ref,status,details)
                    VALUES (?,?,'MATCHED',?::jsonb) RETURNING decision_id
                    """, Long.class, TENANT, pay, legacy.toString());
            db.update("""
                    INSERT INTO payment_evidence (tenant_id,payment_ref,decision_id,event_id)
                    SELECT tenant_id,payment_ref,?,event_id FROM source_events WHERE payment_ref IS NOT NULL
                    """, old);
            String journalSql = "SELECT row_to_json(j)::text FROM journals j ORDER BY journal_id";
            var before = db.queryForList(journalSql, String.class);
            assertThat(before).hasSize(4);
            // The payment-only upgrade is not evidence for a new payout decision.
            var policies = prior.getBean(PayoutPolicies.class);
            var preview = policies.preview(TENANT, new PayoutPolicies.Draft(1, 2, payout,
                    db.queryForObject("SELECT clock_timestamp()", java.time.OffsetDateTime.class)));
            policies.publish(TENANT, "administrator", preview.draft(), preview.digest());
            String payoutSql = "SELECT row_to_json(d)::text FROM payout_decisions d ORDER BY decision_id";
            var payoutBefore = db.queryForList(payoutSql, String.class);
            assertThat(payoutBefore).isNotEmpty();
            var flyway = org.flywaydb.core.Flyway.configure().dataSource(url, "verity_owner", OWNER_PASSWORD).load();
            assertThat(flyway.migrate().migrationsExecuted).isEqualTo(SCHEMA_VERSION - 23);
            assertThat(db.queryForObject("SELECT count(*) FROM projection_refreshes WHERE pending", Long.class)).isOne();
            try (var holder = DriverManager.getConnection(url, "verity_runtime", RUNTIME_PASSWORD);
                 var command = holder.createStatement()) {
                command.execute("SELECT pg_advisory_lock(hashtextextended('demo-merchant-01',923732))");
                assertThat(processor.refreshOne()).isFalse();
                assertThat(db.queryForObject("SELECT count(*) FROM projection_refreshes WHERE pending", Long.class)).isOne();
            }
            assertThat(processor.refreshOne()).isTrue();
            assertThat(processor.processOne()).isFalse();
            assertThat(db.queryForList("SELECT details->>'status' FROM payment_decisions WHERE decision_id>=? ORDER BY decision_id",
                    String.class, old)).containsExactly("MATCHED", "STATUS_MISMATCH");
            assertThat(db.queryForList(journalSql, String.class)).isEqualTo(before);
            assertThat(db.queryForList(payoutSql, String.class)).isEqualTo(payoutBefore);
            assertThat(flyway.migrate().migrationsExecuted).isZero();
            assertThat(processor.processOne()).isFalse();
        }
    }

    private static void queue(String body) {
        byte[] bytes = body.getBytes(java.nio.charset.StandardCharsets.UTF_8);
        var codec = app.getBean(com.verity.ingestion.EventCodec.class);
        var receipts = app.getBean(com.verity.ingestion.Receipts.class);
        assertThat(receipts.accept(codec.decode(bytes), bytes, "fixture-ingestor", UUID.randomUUID()).disposition())
                .isEqualTo("ACCEPTED");
    }

    @Test
    void workersReviewerAndPolicyPublisherSerializeWithoutDroppingUnrelatedWork() throws Exception {
        String pay = "v2-under-load";
        String payout = "v2-load-group";
        queue(event("v2-load-order", "v2-load-order", "ORDER_CREATED", pay, null, null, 200));
        var first = ingest(event("v2-load-cap", "v2-load-cap", "CAPTURE", pay, payout, null, 190), 202);
        drain();
        var id = UUID.randomUUID();
        long version = latestVersion("payment:" + pay);
        String path = "/api/v1/payments/" + pay + "/investigation/proposals";
        assertThat(request("POST", path, "analyst:" + ANALYST_PASSWORD,
                proposal(id, version, UUID.fromString(first.path("eventId").asString()))).statusCode()).isEqualTo(200);
        var service = app.getBean(PaymentCaseReviews.class);
        var policies = app.getBean(PayoutPolicies.class);
        int prior = jdbc.queryForObject("SELECT max(version) FROM payout_policies WHERE tenant_id=?", Integer.class, TENANT);
        var preview = policies.preview(TENANT, new PayoutPolicies.Draft(prior, 2, payout,
                jdbc.queryForObject("SELECT clock_timestamp()", java.time.OffsetDateTime.class)));
        assertThatThrownBy(() -> policies.preview(TENANT, new PayoutPolicies.Draft(prior, 2, payout,
                preview.draft().asOf().plusDays(1)))).isInstanceOf(org.springframework.web.server.ResponseStatusException.class)
                .hasMessageContaining("400 BAD_REQUEST");
        for (int n = 0; n < 48; n++) {
            String key = "v2-parallel-" + n;
            queue(event(key, key, "CAPTURE", key, null, null, 100 + n));
        }
        var approval = new PaymentCaseReviews.Review(version, PayoutResolutions.Verdict.APPROVED, "Checked capture");
        try (var pool = java.util.concurrent.Executors.newFixedThreadPool(4);
             var holder = DriverManager.getConnection(dbUrl, "verity_runtime", RUNTIME_PASSWORD);
             var statement = holder.createStatement()) {
            statement.execute("SELECT pg_advisory_lock(hashtextextended('demo-merchant-01',923732))");
            var w1 = pool.submit(() -> worker.processBatch(4));
            var w2 = pool.submit(() -> worker.processBatch(4));
            var review = pool.submit(() -> service.review(TENANT, pay, "reviewer", id, approval));
            var policy = pool.submit(() -> policies.publish(TENANT, "administrator", preview.draft(), preview.digest()));
            try {
                await(Duration.ofSeconds(2), () -> jdbc.queryForObject("""
                        SELECT count(*) FROM pg_stat_activity
                        WHERE datname=current_database() AND wait_event='advisory'
                        """, Integer.class) >= 4);
            } finally {
                statement.execute("SELECT pg_advisory_unlock(hashtextextended('demo-merchant-01',923732))");
            }
            assertThat(review.get(10, SECONDS).verdict()).isEqualTo("APPROVED");
            assertThat(policy.get(10, SECONDS).version()).isEqualTo(prior + 1);
            assertThat(w1.get(10, SECONDS) + w2.get(10, SECONDS)).isEqualTo(8);
        }
        assertThat(request("POST", path + "/" + id + "/review", "reviewer:" + REVIEWER_PASSWORD,
                JSON.createObjectNode().put("expectedVersion", version).put("verdict", "APPROVED")
                        .put("reason", "Checked capture").toString()).statusCode()).isEqualTo(200);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM payment_case_reviews WHERE proposal_id=?", Long.class, id)).isOne();
        assertThat(view("cases/payment:" + pay).path("history").get(0).path("caseStatus").asString())
                .isEqualTo("MANUALLY_RESOLVED");
        drain();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM journals WHERE economic_effect_key LIKE 'PROCESSOR:CAPTURE:v2-parallel-%'",
                Long.class)).isEqualTo(48);
        assertThat(jdbc.queryForObject("""
                SELECT count(*) FROM work_items w JOIN source_events e USING (tenant_id,event_id)
                WHERE e.source_event_id LIKE 'v2-parallel-%' AND w.status='DONE' AND w.attempt_count=0
                """, Long.class)).isEqualTo(48);
    }

    @Test
    void sameReferenceNeverGrantsAccessToAnotherTenantsEvidenceOrReview() throws Exception {
        String other = "demo-merchant-02";
        String pay = "v2-same-pay";
        String payout = "v2-same-payout";
        for (String tenant : List.of(TENANT, other)) {
            for (String body : List.of(
                    event("v2-same-order", "v2-same-order", "ORDER_CREATED", pay, null, null, 400),
                    event("v2-same-capture", "v2-same-capture", "CAPTURE", pay, payout, null, 350),
                    event("v2-same-payout", "v2-same-payout", "PAYOUT_DECLARED", null, payout, null, 350),
                    event("v2-same-bank", "v2-same-bank", "BANK_SETTLEMENT", null, payout, null, 320))) {
                queue(body.replace(TENANT, tenant));
            }
        }
        drain();
        UUID foreign = jdbc.queryForObject("SELECT event_id FROM source_events WHERE tenant_id=? AND source_event_id='v2-same-capture'",
                UUID.class, other);
        long otherPayment = jdbc.queryForObject("SELECT max(decision_id) FROM payment_decisions WHERE tenant_id=? AND payment_ref=?",
                Long.class, other, pay);
        long otherPayout = jdbc.queryForObject("SELECT max(decision_id) FROM payout_decisions WHERE tenant_id=? AND payout_ref=?",
                Long.class, other, payout);
        var foreignPayment = UUID.randomUUID();
        var foreignPayout = UUID.randomUUID();
        app.getBean(PaymentCaseReviews.class).propose(other, pay, "fixture-maker-two",
                new PaymentCaseReviews.Draft(foreignPayment, otherPayment, foreign, "Private payment review"));
        app.getBean(PayoutResolutions.class).propose(other, payout, "fixture-maker-two",
                new PayoutResolutions.Proposal(foreignPayout, otherPayout, foreign, "Private payout review", false));
        for (boolean payment : List.of(true, false)) {
            String path = payment ? "/api/v1/payments/" + pay + "/investigation/proposals"
                    : "/api/v1/payouts/" + payout + "/resolutions";
            long local = latestVersion(payment ? "payment:" + pay : payout);
            UUID target = payment ? foreignPayment : foreignPayout;
            var insert = request("POST", path, "analyst:" + ANALYST_PASSWORD, proposal(UUID.randomUUID(), local, foreign));
            assertThat(insert.statusCode()).isEqualTo(409);
            var reply = request("POST", path + "/" + target + "/review", "reviewer:" + REVIEWER_PASSWORD,
                    review(payment ? otherPayment : otherPayout, "APPROVED"));
            assertThat(reply.statusCode()).isEqualTo(404);
            assertThat(reply.body()).doesNotContain("fixture-maker-two", foreign.toString());
        }
        assertThat(jdbc.queryForObject("""
                SELECT (SELECT count(*) FROM payment_case_reviews WHERE payment_ref=?) +
                       (SELECT count(*) FROM payout_resolution_reviews WHERE payout_ref=?) +
                       (SELECT count(*) FROM payment_case_proposals WHERE payment_ref=? AND tenant_id=?) +
                       (SELECT count(*) FROM payout_resolution_proposals WHERE payout_ref=? AND tenant_id=?)
                """, Long.class, pay, payout, pay, TENANT, payout, TENANT)).isZero();
        assertThat(jdbc.queryForObject("""
                SELECT count(*) FROM journals j JOIN source_events e USING (tenant_id,event_id)
                WHERE e.payout_ref=?
                """, Long.class, payout)).isEqualTo(4);
    }

    @Test
    void finiteBurstCanOutrunTheWorkerWithAdmissionDisabled() throws Exception {
        long begin = System.nanoTime();
        for (int n = 0; n < 64; n++) {
            String ref = "v2-burst-" + n;
            String body = event(ref, ref, "CAPTURE", ref, null, null, n + 1);
            queue(n >= 60 ? body.replace(TENANT, "demo-merchant-02") : body);
        }
        long admitted = System.nanoTime();
        assertThat(jdbc.queryForObject("""
                SELECT count(*) FROM work_items w JOIN source_events e USING (tenant_id,event_id)
                WHERE e.source_event_id LIKE 'v2-burst-%' AND w.status='READY'
                """, Long.class)).isEqualTo(64);
        for (int n = 0; n < 15; n++) assertThat(worker.processBatch(4)).isEqualTo(4);
        assertThat(journalCount("PROCESSOR:CAPTURE:v2-burst-60")).isZero();
        assertThat(worker.processBatch(4)).isEqualTo(4);
        long done = System.nanoTime();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM journals WHERE economic_effect_key LIKE 'PROCESSOR:CAPTURE:v2-burst-%'",
                Long.class)).isEqualTo(64);
        System.out.printf("BURST unrestricted accepted=64 ready=64 bulkBeforeSmall=60 admissionMs=%d drainMs=%d%n",
                (admitted - begin) / 1_000_000, (done - admitted) / 1_000_000);
    }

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
            assertThat(jdbc.queryForObject("""
                    SELECT count(*) FROM audit_events WHERE event_id=? AND action='RETRY:LOCK_CONTENTION'
                    """, Long.class, id)).isOne();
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
