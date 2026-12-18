package com.verity;

import static org.assertj.core.api.Assertions.*;
import com.verity.ingestion.EventCodec;
import com.verity.ingestion.Receipts;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.DriverManager;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.web.server.context.WebServerApplicationContext;

@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class AdmissionPostgresIT extends PostgresFixture {
    private static final String LOCAL = "ingestor:" + INGEST;
    private static final String OTHER = "ingestor-two:" + SECOND_INGEST;

    @AfterEach
    void resetOnlyFixtureLimits() throws Exception {
        ownerSql("""
                SELECT configure_queue_limit(null,0,0);
                SELECT configure_queue_limit('demo-merchant-01',0,0);
                """);
        drain();
    }

    private static String capture(String key) {
        return event(key, key, "CAPTURE", key, null, null, 123);
    }

    private static HttpResponse<String> offer(int target, String account, String key) throws Exception {
        String body = capture(key);
        if (account.equals(OTHER)) body = body.replace(TENANT, "demo-merchant-02");
        return requestAt(target, "POST", "/api/v1/events", account, body, null);
    }

    private static void pressure(HttpResponse<String> response) {
        assertThat(response.statusCode()).as(response.body()).isEqualTo(429);
        assertThat(response.headers().firstValue("Retry-After")).contains("2");
        var problem = JSON.readTree(response.body());
        assertThat(problem.path("code").asString()).isEqualTo("QUEUE_PRESSURE");
        assertThat(UUID.fromString(problem.path("correlationId").asString())).isNotNull();
        assertThat(response.body()).doesNotContain(TENANT, "PV429", "INSERT", "verity_runtime");
    }

    @Test
    void managedTenantRuleSurvivesUpgradeAndReapplicationWithoutBackfillingExistingPolicies() throws Exception {
        String url = freshDatabase(25);
        String startup = Files.readString(Path.of("src/main/resources/db/migration/afterMigrate.sql"));
        String managed = Files.readString(Path.of("infra/managed-tenant-admission.sql"));
        try (var owner = DriverManager.getConnection(url, "verity_owner", OWNER_PASSWORD);
             var sql = owner.createStatement()) {
            sql.execute("""
                    SELECT configure_queue_limit(NULL,0,0);
                    SELECT configure_queue_limit('demo-merchant-01',0,0);
                    SELECT configure_queue_limit('demo-merchant-02',40,16);
                    UPDATE queue_admission_limits SET paused=true WHERE tenant_id='demo-merchant-02';
                    INSERT INTO tenants VALUES ('before-upgrade');
                    """);
            var flyway = Flyway.configure().dataSource(url, "verity_owner", OWNER_PASSWORD).load();
            assertThat(flyway.migrate().migrationsExecuted).isEqualTo(SCHEMA_VERSION - 25);
            sql.execute(startup);
            assertThat(sql.getWarnings().getMessage()).contains("unbounded").doesNotContain("demo-merchant");
            sql.execute(managed);
            sql.execute("INSERT INTO tenants VALUES ('later'), ('overridden')");
            sql.execute("SELECT configure_queue_limit('overridden',7,3)");
            assertThat(flyway.migrate().migrationsExecuted).isZero();
            sql.execute(managed);
            sql.execute("INSERT INTO tenants VALUES ('after-restart')");
            try (var rows = sql.executeQuery("""
                    SELECT coalesce(tenant_id,'global'),stop_at,resume_at,paused
                    FROM queue_admission_limits ORDER BY tenant_id NULLS LAST
                    """)) {
                var actual = new ArrayList<String>();
                while (rows.next()) actual.add(rows.getString(1) + ":" + rows.getInt(2) + ":"
                        + rows.getInt(3) + ":" + rows.getBoolean(4));
                assertThat(actual).containsExactly("after-restart:64:32:false", "demo-merchant-01:0:0:false",
                        "demo-merchant-02:40:16:true", "later:64:32:false", "overridden:7:3:false", "global:0:0:false");
            }
            sql.execute("SELECT configure_queue_limit(NULL,256,128)");
            sql.execute(startup);
            assertThat((Throwable) sql.getWarnings()).isNull();
        }
        try (var runtime = DriverManager.getConnection(url, "verity_runtime", RUNTIME_PASSWORD);
             var sql = runtime.createStatement()) {
            assertThatThrownBy(() -> sql.execute("INSERT INTO tenants VALUES ('unauthorized')"))
                    .isInstanceOfSatisfying(java.sql.SQLException.class,
                            denied -> assertThat(denied.getSQLState()).isEqualTo("42501"));
        }
    }

    @Test
    void globalGateSurvivesPeerStartupAndPreservesReplaysAndConflicts() throws Exception {
        assertThatThrownBy(() -> ownerSql("SELECT configure_queue_limit(null,3,3)"))
                .isInstanceOf(java.sql.SQLException.class);
        assertThatThrownBy(() -> jdbc.execute("SELECT configure_queue_limit(null,3,1)"))
                .isInstanceOf(org.springframework.dao.DataAccessException.class);
        var original = ingest(capture("frozen-one"), 202);
        ingest(capture("frozen-two"), 202);
        ingest(capture("frozen-three"), 202);
        ownerSql("SELECT configure_queue_limit(null,3,1)");
        pressure(offer(port, LOCAL, "frozen-four"));
        assertThat(ingest(capture("frozen-one"), 200).path("eventId")).isEqualTo(original.path("eventId"));
        assertThat(ingest(capture("frozen-one").replace("123", "124"), 409).path("code").asString())
                .isEqualTo("IDENTITY_CONFLICT");
        assertThat(worker.processOne()).isTrue();
        // Retrying the same owner command after losing its acknowledgement
        // cannot reopen admission while depth is still above the low mark.
        ownerSql("SELECT configure_queue_limit(null,3,1)");
        pressure(offer(port, OTHER, "frozen-four"));
        try (var peer = api(dbUrl)) {
            int target = ((WebServerApplicationContext) peer).getWebServer().getPort();
            pressure(offer(target, OTHER, "frozen-four"));
            assertThat(jdbc.queryForObject("SELECT count(*) FROM source_events WHERE source_event_id='frozen-four'",
                    Long.class)).isZero();
            assertThat(worker.processOne()).isTrue();
            assertThat(offer(target, OTHER, "frozen-four").statusCode()).isEqualTo(202);
        }
        drain();
        assertThat(jdbc.queryForObject("""
                SELECT count(*) FROM journals WHERE economic_effect_key LIKE 'PROCESSOR:CAPTURE:frozen-%'
                """, Long.class)).isEqualTo(4);
    }

    @Test
    void simultaneousApiInstancesDoNotOversubscribeOrConsumeOtherTenantCapacity() throws Exception {
        ownerSql("""
                SELECT configure_queue_limit(null,5,2);
                SELECT configure_queue_limit('demo-merchant-01',3,1);
                """);
        try (var peer = api(dbUrl); var writers = Executors.newFixedThreadPool(6)) {
            int target = ((WebServerApplicationContext) peer).getWebServer().getPort();
            var gate = new CountDownLatch(1);
            var responses = new ArrayList<Future<HttpResponse<String>>>();
            for (int n = 0; n < 12; n++) {
                int index = n;
                responses.add(writers.submit(() -> {
                    gate.await();
                    return offer(index % 2 == 0 ? port : target, LOCAL, "rush-" + index);
                }));
            }
            gate.countDown();
            int accepted = 0;
            for (var task : responses) {
                var result = task.get(30, TimeUnit.SECONDS);
                if (result.statusCode() == 202) accepted++;
                else pressure(result);
            }
            assertThat(accepted).isEqualTo(3);
            assertThat(offer(port, OTHER, "rush-small-a").statusCode()).isEqualTo(202);
            assertThat(offer(target, OTHER, "rush-small-b").statusCode()).isEqualTo(202);
            pressure(offer(target, OTHER, "rush-small-c"));
            assertThat(worker.processOne()).isTrue();
            pressure(offer(port, LOCAL, "rush-later"));
            assertThat(worker.processOne()).isTrue();
            pressure(offer(port, LOCAL, "rush-later"));
            assertThat(worker.processOne()).isTrue();
            assertThat(offer(port, LOCAL, "rush-later").statusCode()).isEqualTo(202);
            drain();
            assertThat(jdbc.queryForObject("SELECT count(*) FROM source_events WHERE source_event_id LIKE 'rush-%'",
                    Long.class)).isEqualTo(6);
            assertThat(jdbc.queryForObject("SELECT count(*) FROM journals WHERE economic_effect_key LIKE 'PROCESSOR:CAPTURE:rush-%'",
                    Long.class)).isEqualTo(6);
        }
    }

    @Test
    void aBlockedBatchCanReplayAndWaitingChildrenDoNotExcludeTheirParent() throws Exception {
        ownerSql("SELECT configure_queue_limit(null,1,0)");
        String batch = event("waiting-child", "waiting-child", "REFUND", "late-parent", null, "late-parent", 23)
                + "\n" + capture("late-parent");
        pressure(postNdjson(batch, LOCAL));
        assertThat(worker.processOne()).isTrue();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM work_items WHERE status='WAITING'", Long.class)).isOne();
        var retry = postNdjson(batch, LOCAL);
        assertThat(retry.statusCode()).isEqualTo(200);
        assertThat(JSON.readTree(retry.body()).valueStream().map(node -> node.path("disposition").asString()).toList())
                .containsExactly("DUPLICATE", "ACCEPTED");
        drain();
        assertThat(journalCount("PROCESSOR:REFUND:waiting-child")).isOne();
        assertThat(journalCount("PROCESSOR:CAPTURE:late-parent")).isOne();
    }

    @Test
    void signedAdmissionRollsBackNonceWhenOverloaded() throws Exception {
        ownerSql("SELECT configure_queue_limit(null,1,0)");
        ingest(capture("signed-occupied"), 202);
        byte[] secret = "q".repeat(32).getBytes(StandardCharsets.UTF_8);
        String key = "signed-lab";
        try (var signedApi = api(dbUrl, "read_committed", key + ":" + TENANT + ":PROCESSOR:"
                + Base64.getEncoder().encodeToString(secret))) {
            int target = ((WebServerApplicationContext) signedApi).getWebServer().getPort();
            String body = capture("signed-wait");
            UUID nonce = UUID.randomUUID();
            long now = jdbc.queryForObject("SELECT floor(extract(epoch FROM clock_timestamp()))::bigint", Long.class);
            var attempt = signed(target, key, secret, now, nonce, body, body);
            pressure(HTTP.send(attempt, HttpResponse.BodyHandlers.ofString()));
            assertThat(jdbc.queryForObject("SELECT count(*) FROM signed_ingest_nonces WHERE nonce=?", Long.class, nonce)).isZero();
            drain();
            assertThat(HTTP.send(attempt, HttpResponse.BodyHandlers.ofString()).statusCode()).isEqualTo(202);
            assertThat(HTTP.send(attempt, HttpResponse.BodyHandlers.ofString()).statusCode()).isEqualTo(409);
            assertThat(HTTP.send(signed(target, key, secret, now, UUID.randomUUID(), body, body),
                    HttpResponse.BodyHandlers.ofString()).statusCode()).isEqualTo(200);
            drain();
            assertThat(journalCount("PROCESSOR:CAPTURE:signed-wait")).isOne();
        }
    }

    @Test
    void boundedBurstLowersSmallTenantWaitAndReplayedTailConservesEffects() throws Exception {
        ownerSql("""
                SELECT configure_queue_limit(null,20,8);
                SELECT configure_queue_limit('demo-merchant-01',16,8);
                """);
        var receipts = app.getBean(Receipts.class);
        var codec = app.getBean(EventCodec.class);
        var delayed = new ArrayList<byte[]>();
        long begin = System.nanoTime();
        for (int n = 0; n < 64; n++) {
            String ref = "v2-limited-" + n;
            String body = event(ref, ref, "CAPTURE", ref, null, null, n + 1);
            byte[] raw = (n >= 60 ? body.replace(TENANT, "demo-merchant-02") : body).getBytes(StandardCharsets.UTF_8);
            try {
                assertThat(receipts.accept(codec.decode(raw), raw, "fixture-ingestor", UUID.randomUUID()).disposition())
                        .isEqualTo("ACCEPTED");
            } catch (Receipts.QueueFull busy) {
                assertThat(n).isBetween(16, 59);
                delayed.add(raw);
            }
        }
        long admitted = System.nanoTime();
        assertThat(delayed).hasSize(44);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM work_items WHERE status='READY'", Long.class)).isEqualTo(20);
        for (int n = 0; n < 4; n++) assertThat(worker.processBatch(4)).isEqualTo(4);
        assertThat(journalCount("PROCESSOR:CAPTURE:v2-limited-60")).isZero();
        assertThat(worker.processBatch(4)).isEqualTo(4);
        assertThat(journalCount("PROCESSOR:CAPTURE:v2-limited-60")).isOne();
        long firstDrain = System.nanoTime();
        for (int n = 0; n < delayed.size(); n++) {
            if (n % 16 == 0) drain();
            var raw = delayed.get(n);
            receipts.accept(codec.decode(raw), raw, "fixture-ingestor", UUID.randomUUID());
        }
        drain();
        long done = System.nanoTime();
        assertThat(jdbc.queryForObject("""
                SELECT count(*) FROM journals WHERE economic_effect_key LIKE 'PROCESSOR:CAPTURE:v2-limited-%'
                """, Long.class)).isEqualTo(64);
        assertThat(jdbc.queryForObject("""
                SELECT sum(l.amount_minor) FROM journals j JOIN journal_lines l USING (tenant_id,journal_id)
                WHERE economic_effect_key LIKE 'PROCESSOR:CAPTURE:v2-limited-%' AND l.account_code='PROCESSOR_RECEIVABLE'
                """, Long.class)).isEqualTo(2080);
        System.out.printf("BURST limited accepted=20 rejected=44 ready=20 bulkBeforeSmall=16 final=64 " +
                "admissionMs=%d initialDrainMs=%d retryAndDrainMs=%d%n", (admitted-begin)/1_000_000,
                (firstDrain-admitted)/1_000_000, (done-firstDrain)/1_000_000);
    }
}
