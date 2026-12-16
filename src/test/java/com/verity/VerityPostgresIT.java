
package com.verity;

import static org.assertj.core.api.Assertions.*;
import com.verity.ingestion.EventCodec;
import com.verity.ingestion.Receipts;
import com.verity.ledger.LedgerWorker;
import java.math.BigDecimal;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.time.Duration;
import java.time.OffsetDateTime;
import java.util.Base64;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.server.context.WebServerApplicationContext;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class VerityPostgresIT {
    private static final int SCHEMA_VERSION = 23;
    private static final String TENANT = "demo-merchant-01";
    private static final String ADMIN = System.getenv().getOrDefault("VERITY_IT_ADMIN_USER", "verity_bootstrap");
    private static final String OWNER_PASSWORD = System.getenv("VERITY_MIGRATION_PASSWORD");
    private static final String RUNTIME_PASSWORD = System.getenv("VERITY_DB_PASSWORD");
    private static final String INGEST = "synthetic-ingestion-local";
    private static final String AUDIT = "synthetic-audit-local";
    private static final String SECOND = "synthetic-second-audit-local";
    private static final String SECOND_INGEST = "synthetic-second-ingestion-local";
    private static final String ADMIN_PASSWORD = "synthetic-admin-local";
    private static final String ANALYST_PASSWORD = "synthetic-analyst-local";
    private static final String REVIEWER_PASSWORD = "synthetic-reviewer-local";
    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final HttpClient HTTP = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
    private static ConfigurableApplicationContext app;
    private static JdbcTemplate jdbc;
    private static LedgerWorker worker;
    private static String dbUrl;
    private static int port;

    @BeforeAll
    static void createFreshDatabaseAndMigrate() throws Exception {
        java.util.TimeZone.setDefault(java.util.TimeZone.getTimeZone("UTC"));
        dbUrl = freshDatabase();
        app = api(dbUrl);
        port = ((WebServerApplicationContext) app).getWebServer().getPort();
        jdbc = app.getBean(JdbcTemplate.class);
        worker = app.getBean(LedgerWorker.class);
    }

    private static String freshDatabase() throws SQLException {
        return freshDatabase(SCHEMA_VERSION);
    }

    private static String freshDatabase(int version) throws SQLException {
        String adminUrl = System.getenv("VERITY_IT_ADMIN_JDBC_URL");
        String database = "verity_it_" + UUID.randomUUID().toString().replace("-", "");
        try (var connection = DriverManager.getConnection(adminUrl, ADMIN, System.getenv("VERITY_BOOTSTRAP_PASSWORD"));
             var statement = connection.createStatement()) {
            statement.execute("CREATE DATABASE " + database + " OWNER verity_owner");
            statement.execute("REVOKE CONNECT, TEMPORARY ON DATABASE " + database + " FROM PUBLIC");
            statement.execute("GRANT CONNECT ON DATABASE " + database + " TO verity_runtime");
        }
        String freshUrl = adminUrl.substring(0, adminUrl.lastIndexOf('/') + 1) + database;
        assertThat(Flyway.configure().dataSource(freshUrl, "verity_owner", OWNER_PASSWORD).target(Integer.toString(version)).load().migrate().migrationsExecuted)
                .isEqualTo(version);
        return freshUrl;
    }

    private static ConfigurableApplicationContext api(String url) {
        return api(url, "read_committed");
    }

    private static ConfigurableApplicationContext api(String url, String isolation) {
        return api(url, isolation, "");
    }

    private static ConfigurableApplicationContext api(String url, String isolation, String signingKeys) {
        return api(url, isolation, signingKeys, false);
    }

    private static ConfigurableApplicationContext api(String url, String isolation, String signingKeys, boolean console) {
        return new SpringApplicationBuilder(VerityApplication.class).profiles("api").run(
                "--server.address=127.0.0.1", "--VERITY_CONSOLE_ENABLED=" + console,
                "--server.port=0", "--spring.datasource.url=" + url, "--spring.datasource.password=" + RUNTIME_PASSWORD,
                "--VERITY_INGEST_PASSWORD=" + INGEST, "--VERITY_AUDIT_PASSWORD=" + AUDIT,
                "--VERITY_SECOND_AUDIT_PASSWORD=" + SECOND, "--VERITY_ADMIN_PASSWORD=" + ADMIN_PASSWORD,
                "--VERITY_SECOND_INGEST_PASSWORD=" + SECOND_INGEST,
                "--VERITY_ANALYST_PASSWORD=" + ANALYST_PASSWORD, "--VERITY_REVIEWER_PASSWORD=" + REVIEWER_PASSWORD,
                "--VERITY_WORKER_ISOLATION=" + isolation, "--VERITY_SIGNING_KEYS=" + signingKeys,
                "--VERITY_REQUIRE_SIGNED_INGEST=" + !signingKeys.isEmpty());
    }

    private static JsonNode workspace(int localPort, String resource) throws Exception {
        var response = requestAt(localPort, "GET", "/api/v1/" + resource, "auditor:" + AUDIT, null, null);
        assertThat(response.statusCode()).as("%s response %s", resource, response.body()).isEqualTo(200);
        return JSON.readTree(response.body());
    }

    @Test
    void consoleWorkspaceFiltersCurrentHeadsAndLinksPostedEvidence() throws Exception {
        try (var application = api(freshDatabase(), "read_committed", "", true)) {
            int localPort = ((WebServerApplicationContext) application).getWebServer().getPort();
            var db = application.getBean(JdbcTemplate.class);
            String today = db.queryForObject("SELECT (now() AT TIME ZONE 'UTC')::date::text", String.class);
            String tomorrow = java.time.LocalDate.parse(today).plusDays(1).toString();
            for (String id : List.of("a", "b", "c")) {
                String pay = "order-" + id;
                String out = "batch-" + id;
                for (String row : List.of(event(pay, pay, "ORDER_CREATED", pay, null, null, 120),
                        event("cap-" + id, "cap-" + id, "CAPTURE", pay, out, null, 100),
                        event(out, out, "PAYOUT_DECLARED", null, out, null, 100),
                        event("bank-" + id, "bank-" + id, "BANK_SETTLEMENT", null, out, out, 100))) {
                    assertThat(requestAt(localPort, "POST", "/api/v1/events", "ingestor:" + INGEST,
                            row, null).statusCode()).isEqualTo(202);
                }
                drain(application.getBean(LedgerWorker.class));
            }
            assertThat(workspace(localPort, "console/identity").path("roles").values())
                    .extracting(role -> role.asString()).containsExactly("AUDITOR");
            String collection = "console/payments?";
            var rows = workspace(localPort, collection + "prefix=order-&sort=reference_desc&from=" + today +
                    "&to=" + tomorrow + "&status=AMOUNT_MISMATCH&limit=2");
            assertThat(rows.values()).extracting(r -> r.path("reference").asString()).containsExactly("order-c", "order-b");
            assertThat(rows.get(0).path("caseId").asString()).isEqualTo("payment:order-c");
            assertThat(rows.get(0).path("deltaMinor").asString()).isEqualTo("-20");
            assertThat(workspace(localPort, collection + "sort=reference_desc&after=order-b").size()).isEqualTo(1);
            assertThat(workspace(localPort, collection + "to=" + today).size()).isZero();
            assertThat(workspace(localPort, collection + "from=" + tomorrow).size()).isZero();
            assertThat(workspace(localPort, collection + "status=PENDING").size()).isZero();
            var first = workspace(localPort, "console/payouts?sort=newest&limit=1").get(0);
            assertThat(first.path("reference").asString()).isEqualTo("batch-c");
            assertThat(first.path("observedMinor").asString()).isEqualTo("100");
            assertThat(first.path("caseId").isNull()).isTrue();
            var rest = workspace(localPort, "console/payouts?sort=newest&before=" +
                    first.path("decidedAt").asString() + "&after=batch-c");
            assertThat(rest.values()).extracting(r -> r.path("reference").asString()).containsExactly("batch-b","batch-a");
            assertThat(workspace(localPort,"cases?attention=shortfall&prefix=order-c").get(0)
                    .path("caseId").asString()).isEqualTo("payment:order-c");
            assertThat(workspace(localPort, "cases?attention=excess").size()).isZero();
            assertThat(workspace(localPort, "console/payments/order-c/lifecycle").values())
                    .anyMatch(row -> "batch-c".equals(row.path("payoutRef").asString("")));
            assertThat(workspace(localPort,"console/audit").values())
                    .anyMatch(row -> "order-c".equals(row.path("paymentRef").asString("")));
            var journals = workspace(localPort, "ledger/journals");
            assertThat(journals.size()).isEqualTo(6);
            assertThat(journals.values()).allMatch(row -> row.path("balanced").asBoolean()
                    && row.path("debitMinor").asString().equals("100")
                    && row.path("creditMinor").asString().equals("100"));
            var one = journals.get(0);
            assertThat(workspace(localPort,"ledger/journals?eventId=" + one.path("eventId").asString()).get(0))
                    .isEqualTo(one);
            assertThat(workspace(localPort,"ledger/journals?journalId=" + one.path("journalId").asString()).get(0))
                    .isEqualTo(one);
            assertThat(workspace(localPort,"console/operator-audit").size()).isZero();
            for (var path : List.of("console/payments?sort=newest","console/payouts?prefix=batch-",
                    "cases?attention=shortfall","ledger/journals?eventId=" + one.path("eventId").asString())) {
                assertThat(requestAt(localPort, "GET", "/api/v1/" + path, "auditor-two:" + SECOND, null, null).body())
                        .as(path).isEqualTo("[]");
            }
            for (var path : List.of("console/payments?sort=other", "console/payouts?sort=newest&after=batch-c",
                    "console/payments?before=2025-01-01T00:00:00Z", "console/payments?from=" + today + "&to=" + today,
                    "console/payouts?to=2026-02-30", "cases?attention=other", "reports/integrity?activityDays=365",
                    "ledger/journals?journalId=invalid")) {
                assertThat(requestAt(localPort, "GET", "/api/v1/" + path, "auditor:" + AUDIT, null, null)
                        .statusCode()).as(path).isEqualTo(400);
            }
        }
    }

    @Test
    void consoleWorkspaceActivityUsesPostedAndEffectiveCutoffsWithoutChangingCsv() throws Exception {
        try (var application = api(freshDatabase())) {
            int localPort = ((WebServerApplicationContext) application).getWebServer().getPort();
            var db = application.getBean(JdbcTemplate.class);
            String today = db.queryForObject("SELECT (now() AT TIME ZONE 'UTC')::date::text", String.class);
            String previous = java.time.LocalDate.parse(today).minusDays(1).toString();
            for (String row : List.of(event("act-cap","act-cap","CAPTURE","a-pay","payout",null,12345),
                    event("act-bank","act-bank","BANK_SETTLEMENT",null,"payout",null,12100))) {
                assertThat(requestAt(localPort, "POST", "/api/v1/events", "ingestor:" + INGEST,
                        row.replace("2026-12-03",previous), null).statusCode()).isEqualTo(202);
            }
            String report = "reports/integrity?asOf=";
            String pending = reportCutoff(db);
            drain(application.getBean(LedgerWorker.class));
            String ready = reportCutoff(db);
            assertThat(workspace(localPort, report + pending + "&activityDays=7").path("activity").values())
                    .allMatch(row -> row.path("capturedMinor").isNull() && row.path("receiptsMinor").isNull());
            var core = workspace(localPort, report + ready);
            assertThat(core.has("activity")).isFalse();
            for (int n : List.of(7,14,30)) {
                var data = workspace(localPort, report + ready + "&activityDays=" + n);
                assertThat(data.path("csvSha256")).isEqualTo(core.path("csvSha256"));
                var days = data.path("activity");
                assertThat(days.size()).isEqualTo(n);
                assertThat(days.get(n-2).path("day").asString()).isEqualTo(previous);
                assertThat(days.get(n-2).path("capturedMinor").asString()).isEqualTo("12345");
                assertThat(days.get(n-2).path("receiptsMinor").asString()).isEqualTo("12100");
                assertThat(days.get(n-1).path("day").asString()).isEqualTo(today);
                assertThat(days.get(n-1).path("capturedMinor").isNull()).isTrue();
            }
        }
    }

    @AfterAll
    static void stopApi() {
        if (app != null) {
            app.close();
        }
    }

    @Test
    void signedSourceIngressRejectsTamperingAndConcurrentReplayAndEnforcesRevocation() throws Exception {
        String url = freshDatabase();
        byte[] oldSecret = "x".repeat(32).getBytes(StandardCharsets.UTF_8);
        byte[] newSecret = "y".repeat(32).getBytes(StandardCharsets.UTF_8);
        String signingKeys = "processor-prev:" + TENANT + ":PROCESSOR:" + Base64.getEncoder().encodeToString(oldSecret)
                + ";processor-next:" + TENANT + ":PROCESSOR:" + Base64.getEncoder().encodeToString(newSecret);
        String payment = event("signed-cap", "signed-cap", "CAPTURE", "signed-pay", null, null, 100);
        long time;
        UUID nonce = UUID.randomUUID();
        try (var application = api(url, "read_committed", signingKeys); var pool = Executors.newFixedThreadPool(2)) {
            int port = ((WebServerApplicationContext) application).getWebServer().getPort();
            var db = application.getBean(JdbcTemplate.class);
            time = db.queryForObject("SELECT floor(extract(epoch FROM clock_timestamp()))::bigint", Long.class);
            assertThat(requestAt(port, "POST", "/api/v1/events", "auditor:" + AUDIT, payment, null).statusCode())
                    .isEqualTo(403);
            assertThat(requestAt(port, "POST", "/api/v1/events", "ingestor:" + INGEST, payment, null).statusCode())
                    .isEqualTo(401);
            assertThat(HTTP.send(signed(port, "processor-prev", oldSecret, time-301, UUID.randomUUID(), payment, payment),
                    HttpResponse.BodyHandlers.ofString()).statusCode()).isEqualTo(401);
            assertThat(HTTP.send(signed(port, "processor-prev", oldSecret, time, UUID.randomUUID(), payment,
                    payment.replace("100", "101")), HttpResponse.BodyHandlers.ofString()).statusCode()).isEqualTo(401);
            String otherTenant = payment.replace(TENANT, "demo-merchant-02");
            assertThat(HTTP.send(signed(port, "processor-prev", oldSecret, time, UUID.randomUUID(), otherTenant, otherTenant),
                    HttpResponse.BodyHandlers.ofString()).statusCode()).isEqualTo(403);
            String bank = event("signed-bank", "signed-bank", "BANK_SETTLEMENT", null, "signed-payout", null, 100);
            assertThat(HTTP.send(signed(port, "processor-prev", oldSecret, time, UUID.randomUUID(), bank, bank),
                    HttpResponse.BodyHandlers.ofString()).statusCode()).isEqualTo(403);
            String currency = payment.replace("INR", "USD");
            var unsupported = HTTP.send(signed(port, "processor-prev", oldSecret, time, UUID.randomUUID(), currency, currency),
                    HttpResponse.BodyHandlers.ofString());
            assertThat(unsupported.statusCode()).isEqualTo(422);
            assertThat(unsupported.body()).contains("UNSUPPORTED_CURRENCY");
            var same = signed(port, "processor-prev", oldSecret, time, nonce, payment, payment);
            var gate = new CountDownLatch(1);
            java.util.concurrent.Callable<Integer> deliver = () -> {
                gate.await();
                return HTTP.send(same, HttpResponse.BodyHandlers.ofString()).statusCode();
            };
            var a = pool.submit(deliver);
            var b = pool.submit(deliver);
            gate.countDown();
            assertThat(List.of(a.get(10, TimeUnit.SECONDS), b.get(10, TimeUnit.SECONDS))).containsExactlyInAnyOrder(202, 409);
            assertThat(db.queryForObject("SELECT count(*) FROM source_events", Long.class)).isEqualTo(1);
            assertThat(db.queryForObject("SELECT count(*) FROM signed_ingest_nonces", Long.class)).isEqualTo(1);
            String revoke = "/api/v1/admin/signing-keys/processor-prev/revoke";
            assertThat(requestAt(port, "POST", revoke, "analyst:" + ANALYST_PASSWORD, null, null).statusCode()).isEqualTo(403);
            assertThat(requestAt(port, "POST", revoke, "administrator:" + ADMIN_PASSWORD, null, null).statusCode()).isEqualTo(204);
            assertThat(db.queryForObject("SELECT count(*) FROM signed_ingest_revocations", Long.class)).isEqualTo(1);
        }
        try (var restarted = api(url, "read_committed", signingKeys)) {
            int port = ((WebServerApplicationContext) restarted).getWebServer().getPort();
            assertThat(HTTP.send(signed(port, "processor-prev", oldSecret, time, UUID.randomUUID(), payment, payment),
                    HttpResponse.BodyHandlers.ofString()).statusCode()).isEqualTo(401);
            var rotated = HTTP.send(signed(port, "processor-next", newSecret, time, nonce, payment, payment),
                    HttpResponse.BodyHandlers.ofString());
            assertThat(rotated.statusCode()).as(rotated.body()).isEqualTo(200);
            var db = restarted.getBean(JdbcTemplate.class);
            assertThat(db.queryForObject("SELECT count(*) FROM source_events", Long.class)).isEqualTo(1);
            assertThat(db.queryForObject("SELECT count(*) FROM signed_ingest_nonces", Long.class)).isEqualTo(2);
            assertThatThrownBy(() -> db.update("DELETE FROM signed_ingest_nonces"))
                    .rootCause().isInstanceOfSatisfying(SQLException.class,
                            error -> assertThat(error.getSQLState()).isEqualTo("42501"));
        }
    }

    private static HttpRequest signed(int port, String key, byte[] secret, long time, UUID nonce, String signed, String sent)
            throws Exception {
        var mac = javax.crypto.Mac.getInstance("HmacSHA256");
        mac.init(new javax.crypto.spec.SecretKeySpec(secret, "HmacSHA256"));
        byte[] digest = mac.doFinal(("verity-ingest-v1\n" + key + "\n" + TENANT + "\nPROCESSOR\n" + time
                + "\n" + nonce + "\n" + signed).getBytes(StandardCharsets.UTF_8));
        return HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/v1/signed-events"))
                .timeout(Duration.ofSeconds(15)).header("Content-Type", "application/json")
                .header("X-Verity-Key", key).header("X-Verity-Timestamp", Long.toString(time))
                .header("X-Verity-Nonce", nonce.toString()).header("X-Verity-Signature", java.util.HexFormat.of().formatHex(digest))
                .POST(HttpRequest.BodyPublishers.ofString(sent)).build();
    }

    @Test
    void cleanMigrationHasTenantCurrencyForeignKeyAndApiIsHealthy() throws Exception {
        assertThat(request("GET", "/actuator/health", null, null).statusCode()).isEqualTo(200);
        assertThat(jdbc.queryForObject("SELECT current_user", String.class)).isEqualTo("verity_runtime");
        assertThat(jdbc.queryForObject("SELECT current_setting('server_version')", String.class)).startsWith("18.7");
        assertThat(jdbc.queryForObject("""
                SELECT pg_get_constraintdef(oid) FROM pg_constraint
                WHERE conrelid='journals'::regclass AND confrelid='source_events'::regclass
                """, String.class)).contains("REFERENCES source_events(tenant_id, event_id, currency)");
        assertThat(jdbc.queryForObject("""
                SELECT rolsuper FROM pg_roles WHERE rolname=current_user
                """, Boolean.class)).isFalse();
        assertThat(request("GET", "/api/v1/ledger/accounts", null, null).statusCode()).isEqualTo(401);
        assertThat(request("GET", "/api/v1/ledger/accounts", "ingestor:" + INGEST, null).statusCode()).isEqualTo(403);
    }

    @Test
    void integrityReportSeparatesReceiptProcessingAndDecisionCutoffs() throws Exception {
        try (var application = api(freshDatabase())) {
            int localPort = ((WebServerApplicationContext) application).getWebServer().getPort();
            var database = application.getBean(JdbcTemplate.class);
            String auditor = "auditor:" + AUDIT;
            String ingestor = "ingestor:" + INGEST;
            String report = "/api/v1/reports/integrity";
            for (String body : List.of(
                    event("report-cap", "report-cap", "CAPTURE", "report-pay", "report-a", null, 100),
                    event("report-decl", "report-decl", "PAYOUT_DECLARED", null, "report-a", null, 100),
                    event("report-bank", "report-bank", "BANK_SETTLEMENT", null, "report-a", "report-decl", 100))) {
                assertThat(requestAt(localPort, "POST", "/api/v1/events", ingestor, body, null).statusCode()).isEqualTo(202);
            }
            String pendingCutoff = reportCutoff(database);
            drain(application.getBean(LedgerWorker.class));
            String completeCutoff = reportCutoff(database);
            var before = requestAt(localPort, "GET", report + "?asOf=" + pendingCutoff, auditor, null, null);
            assertThat(before.statusCode()).as(before.body()).isEqualTo(200);
            var pending = JSON.readTree(before.body());
            assertThat(pending.path("sources").values()).extracting(row -> row.path("pending").asInt())
                    .containsExactly(1, 2);
            assertThat(pending.path("balances").size()).isZero();
            assertThat(pending.path("payouts").size()).isZero();
            var after = requestAt(localPort, "GET", report + "?asOf=" + completeCutoff, auditor, null, null);
            assertThat(after.statusCode()).as(after.body()).isEqualTo(200);
            var completed = JSON.readTree(after.body());
            var exported = JSON.createObjectNode();
            exported.set("before", pending);
            exported.set("after", completed);
            java.nio.file.Files.writeString(Path.of("target", "historical-integrity-fixture.json"), exported.toString());
            assertThat(completed.path("payouts").get(0).path("expectedMinor").asLong()).isEqualTo(100);
            assertThat(completed.path("payouts").get(0).path("observedMinor").asLong()).isEqualTo(100);
            assertThat(completed.path("balances").values())
                    .extracting(row -> row.path("accountCode").asString() + ":" + row.path("balanceMinor").asLong())
                    .contains("BANK_CASH:100", "PROCESSOR_RECEIVABLE:0");
            String matches = "/api/v1/matches?asOf=" + completeCutoff;
            var page = requestAt(localPort, "GET", matches + "&limit=1", auditor, null, null);
            assertThat(page.statusCode()).as(page.body()).isEqualTo(200);
            assertThat(JSON.readTree(page.body()).get(0).path("eventIds").size()).isEqualTo(2);
            assertThat(requestAt(localPort, "GET", matches + "&after=report-a", auditor, null, null).body()).isEqualTo("[]");
            assertThat(requestAt(localPort, "GET", matches, "auditor-two:" + SECOND, null, null).body()).isEqualTo("[]");
            assertThat(requestAt(localPort, "GET", report, ingestor, null, null).statusCode()).isEqualTo(403);
            var csv = requestAt(localPort, "GET", report + ".csv?asOf=" + completeCutoff, auditor, null, null);
            assertThat(csv.statusCode()).as(csv.body()).isEqualTo(200);
            assertThat(csv.body()).contains("\"ledger\",\"BANK_CASH\",\"INR\",\"balanceMinor\",\"100\"");
            assertThat(requestAt(localPort, "POST", "/api/v1/events", ingestor,
                    event("report-late", "report-late", "BANK_SETTLEMENT", null, "report-a", "report-decl", 1), null)
                    .statusCode()).isEqualTo(202);
            drain(application.getBean(LedgerWorker.class));
            assertThat(requestAt(localPort, "GET", report + "?asOf=" + completeCutoff, auditor, null, null).body())
                    .isEqualTo(after.body());
        }
    }

    private static String reportCutoff(JdbcTemplate database) {
        return database.queryForObject("SELECT clock_timestamp()", OffsetDateTime.class)
                .toInstant().toString();
    }

    @Test
    void reportKeepsItsSnapshotWhenARecordedDecisionCommitsMidRequest() throws Exception {
        String url = freshDatabase();
        try (var application = api(url);
             var owner = DriverManager.getConnection(url, "verity_owner", OWNER_PASSWORD);
             var sql = owner.createStatement();
             var pool = Executors.newSingleThreadExecutor()) {
            int port = ((WebServerApplicationContext) application).getWebServer().getPort();
            var db = application.getBean(JdbcTemplate.class);
            String auditor = "auditor:" + AUDIT;
            var staged = requestAt(port, "POST", "/api/v1/events", "ingestor:" + INGEST,
                    event("staged-journal", "staged-journal", "CAPTURE", "staged-pay", null, null, 25), null);
            assertThat(staged.statusCode()).isEqualTo(202);
            UUID stagedEvent = UUID.fromString(JSON.readTree(staged.body()).path("eventId").asString());
            UUID journal = UUID.randomUUID();
            owner.setAutoCommit(false);
            sql.execute("LOCK TABLE payout_decisions IN ACCESS EXCLUSIVE MODE");
            sql.execute("""
                    INSERT INTO payout_decisions (tenant_id,payout_ref,status,details)
                    VALUES ('demo-merchant-01','snapshot-payout','PENDING',
                        '{"currency":"INR","ruleVersion":1,"expectedNetMinor":100}')
                    """);
            try (var insert = owner.prepareStatement("""
                    INSERT INTO journals (tenant_id,journal_id,economic_effect_key,currency,event_id,effective_at)
                    VALUES (?,?,'CAPTURE:staged-journal','INR',?,clock_timestamp())
                    """);
                 var lines = owner.prepareStatement("""
                    INSERT INTO journal_lines (tenant_id,journal_id,line_no,account_code,currency,side,amount_minor)
                    VALUES (?, ?,1,'PROCESSOR_RECEIVABLE','INR','DEBIT',25),
                           (?, ?,2,'SALES_REVENUE','INR','CREDIT',25)
                    """)) {
                insert.setString(1, TENANT);
                insert.setObject(2, journal);
                insert.setObject(3, stagedEvent);
                insert.executeUpdate();
                lines.setString(1, TENANT);
                lines.setObject(2, journal);
                lines.setString(3, TENANT);
                lines.setObject(4, journal);
                lines.executeUpdate();
            }
            String path = "/api/v1/reports/integrity?asOf=" + reportCutoff(db);
            var inFlight = pool.submit(() -> requestAt(port, "GET", path, auditor, null, null));
            try {
                await(Duration.ofSeconds(10), () -> db.queryForObject("""
                        SELECT EXISTS (
                            SELECT 1 FROM pg_locks l JOIN pg_stat_activity a USING (pid)
                            WHERE a.datname=current_database() AND a.usename='verity_runtime'
                              AND l.relation='payout_decisions'::regclass AND NOT l.granted
                        )
                        """, Boolean.class));
                assertThat(requestAt(port, "POST", "/api/v1/events", "ingestor:" + INGEST,
                        event("snapshot-cap", "snapshot-cap", "CAPTURE", "snapshot-payment", null, null, 10), null)
                        .statusCode()).isEqualTo(202);
            } finally {
                owner.commit();
            }
            var earlier = inFlight.get(10, TimeUnit.SECONDS);
            assertThat(earlier.statusCode()).as(earlier.body()).isEqualTo(200);
            assertThat(JSON.readTree(earlier.body()).path("payouts").size()).isZero();
            assertThat(JSON.readTree(earlier.body()).path("balances").size()).isZero();
            var later = requestAt(port, "GET", path, auditor, null, null);
            assertThat(later.statusCode()).as(later.body()).isEqualTo(200);
            assertThat(JSON.readTree(later.body()).path("payouts").get(0).path("expectedMinor").asLong()).isEqualTo(100);
            assertThat(JSON.readTree(later.body()).path("balances").values())
                    .extracting(row -> row.path("balanceMinor").asLong()).containsExactly(25L, 25L);
            // A fixed timestamp alone cannot pin the data seen before a concurrent commit.
            var csv = requestAt(port, "GET", path.replace("integrity?", "integrity.csv?"), auditor, null, null);
            assertThat(csv.statusCode()).as(csv.body()).isEqualTo(200);
            var digest = java.security.MessageDigest.getInstance("SHA-256").digest(csv.body().getBytes(StandardCharsets.UTF_8));
            String earlierDigest = JSON.readTree(earlier.body()).path("csvSha256").asString();
            assertThat(earlierDigest).matches("[a-f0-9]{64}");
            assertThat(JSON.readTree(later.body()).path("csvSha256").asString())
                    .isEqualTo(java.util.HexFormat.of().formatHex(digest)).isNotEqualTo(earlierDigest);
        }
    }

    @Test
    void scopedRunRetainsDecisionAcrossLateEvidenceAndCompetingWorkers() throws Exception {
        String url = freshDatabase(13);
        String collection = "/api/v1/reconciliation/runs";
        String analyst = "analyst:" + ANALYST_PASSWORD;
        String auditor = "auditor:" + AUDIT;
        String key = UUID.randomUUID().toString();
        String body;
        try (var application = api(url)) {
            int localPort = ((WebServerApplicationContext) application).getWebServer().getPort();
            assertThat(requestAt(localPort, "POST", "/api/v1/events", "ingestor:" + INGEST,
                    event("run-cap", "run-cap", "CAPTURE", "run-pay", null, null, 100), null).statusCode()).isEqualTo(202);
            drain(application.getBean(LedgerWorker.class));
            assertThat(Flyway.configure().dataSource(url, "verity_owner", OWNER_PASSWORD).load().migrate().migrationsExecuted)
                    .isEqualTo(SCHEMA_VERSION - 13);
            body = JSON.createObjectNode().put("kind", "payment").put("reference", "run-pay")
                    .put("asOf", reportCutoff(application.getBean(JdbcTemplate.class))).toString();
            // Missing required headers must fail binding before a durable run or redrive.
            assertThat(requestAt(localPort, "POST", collection, analyst, body, null).statusCode()).isEqualTo(400);
            assertThat(requestAt(localPort, "POST", collection + "/" + UUID.randomUUID() + "/redrive",
                    "administrator:" + ADMIN_PASSWORD, null, null).statusCode()).isEqualTo(400);
            try (var pool = Executors.newFixedThreadPool(2)) {
                var gate = new CountDownLatch(1);
                java.util.concurrent.Callable<HttpResponse<String>> submit = () -> {
                    gate.await();
                    return runRequest(localPort, collection, analyst, key, body);
                };
                var first = pool.submit(submit);
                var second = pool.submit(submit);
                gate.countDown();
                var a = first.get(10, TimeUnit.SECONDS);
                var b = second.get(10, TimeUnit.SECONDS);
                assertThat(a.statusCode()).as(a.body()).isEqualTo(202);
                assertThat(b.statusCode()).as(b.body()).isEqualTo(202);
                assertThat(a.body()).isEqualTo(b.body());
            }
            assertThat(runRequest(localPort, collection, analyst, key, body.replace("run-pay", "another-pay")).statusCode())
                    .isEqualTo(409);
        }
        try (var restarted = api(url); var pool = Executors.newFixedThreadPool(2)) {
            int localPort = ((WebServerApplicationContext) restarted).getWebServer().getPort();
            var worker = restarted.getBean(com.verity.api.ScopedRuns.class);
            assertThat(requestAt(localPort, "GET", collection + "/" + key, "auditor-two:" + SECOND, null, null)
                    .statusCode()).isEqualTo(404);
            var first = pool.submit(worker::processOne);
            var second = pool.submit(worker::processOne);
            assertThat(List.of(first.get(10, TimeUnit.SECONDS), second.get(10, TimeUnit.SECONDS)))
                    .containsExactlyInAnyOrder(true, false);
            var response = requestAt(localPort, "GET", collection + "/" + key, auditor, null, null);
            assertThat(response.statusCode()).as(response.body()).isEqualTo(200);
            var run = JSON.readTree(response.body());
            assertThat(run.path("status").asString()).isEqualTo("COMPLETED");
            assertThat(run.path("results").get(0).path("reference").asString()).isEqualTo("run-pay");
            assertThat(run.path("results").get(0).path("ruleVersion").asInt()).isEqualTo(1);
            assertThat(JSON.readTree(requestAt(localPort, "GET", collection + "/" + key + "?after=1",
                    auditor, null, null).body()).path("results").size()).isZero();
            assertThat(requestAt(localPort, "POST", "/api/v1/events", "ingestor:" + INGEST,
                    event("run-late", "run-late", "CAPTURE", "run-pay", null, null, 200), null).statusCode()).isEqualTo(202);
            drain(restarted.getBean(LedgerWorker.class));
            assertThat(requestAt(localPort, "GET", collection + "/" + key, auditor, null, null).body())
                    .isEqualTo(response.body());
            assertThat(restarted.getBean(JdbcTemplate.class).queryForObject("SELECT count(*) FROM journals", Long.class))
                    .isEqualTo(2);
            String cancel = UUID.randomUUID().toString();
            assertThat(runRequest(localPort, collection, analyst, cancel, body.replace("run-pay", "empty-pay")).statusCode())
                    .isEqualTo(202);
            var cancelled = requestAt(localPort, "POST", collection + "/" + cancel + "/cancel", analyst, null, null);
            assertThat(cancelled.statusCode()).as(cancelled.body()).isEqualTo(200);
            assertThat(JSON.readTree(cancelled.body()).path("status").asString()).isEqualTo("CANCELLED");
            assertThat(worker.processOne()).isFalse();
        }
    }

    private static HttpResponse<String> runRequest(int port, String path, String auth, String key, String body)
            throws Exception {
        return requestAt(port, "POST", path, auth, body, key);
    }

    @Test
    void runBackoffExhaustionAndIdempotentRecoveryPreserveWindowSnapshot() throws Exception {
        String url = freshDatabase(14);
        String path = "/api/v1/reconciliation/runs";
        String analyst = "analyst:" + ANALYST_PASSWORD;
        String administrator = "administrator:" + ADMIN_PASSWORD;
        UUID original = UUID.randomUUID();
        UUID independent = UUID.randomUUID();
        UUID replacement = UUID.randomUUID();
        try (var application = api(url);
             var owner = DriverManager.getConnection(url, "verity_owner", OWNER_PASSWORD);
             var sql = owner.createStatement()) {
            UUID legacy = UUID.randomUUID();
            sql.execute("""
                    INSERT INTO reconciliation_runs (tenant_id,run_id,scope,snapshot,requested_by)
                    VALUES ('demo-merchant-01','%s','{}','[]','analyst');
                    INSERT INTO reconciliation_run_outcomes (tenant_id,run_id,status,summary)
                    VALUES ('demo-merchant-01','%s','COMPLETED','{"resultCount":0}');
                    """.formatted(legacy, legacy));
            assertThat(Flyway.configure().dataSource(url, "verity_owner", OWNER_PASSWORD).load().migrate().migrationsExecuted)
                    .isEqualTo(SCHEMA_VERSION - 14);
            int port = ((WebServerApplicationContext) application).getWebServer().getPort();
            var db = application.getBean(JdbcTemplate.class);
            var runs = application.getBean(com.verity.api.ScopedRuns.class);
            assertThat(runs.get(TENANT, legacy, 0, 1).status()).isEqualTo("COMPLETED");
            assertThat(runs.get(TENANT, legacy, 0, 1).attempts().size()).isZero();
            for (String ref : List.of("window-b", "window-a")) {
                assertThat(requestAt(port, "POST", "/api/v1/events", "ingestor:" + INGEST,
                        event(ref, ref, "CAPTURE", ref, ref, null, 137), null).statusCode()).isEqualTo(202);
            }
            drain(application.getBean(LedgerWorker.class));
            assertThat(requestAt(port, "POST", "/api/v1/events", "ingestor:" + INGEST,
                    event("window-later-status", "window-later-status", "CAPTURE", "window-c", "window-c", null, 8), null)
                    .statusCode()).isEqualTo(202);
            var scope = new com.verity.api.ScopedRuns.Scope("payout", null, OffsetDateTime.parse(reportCutoff(db)),
                    OffsetDateTime.parse("2026-12-01T00:00:00Z"), OffsetDateTime.parse("2026-12-10T00:00:00Z"),
                    "RECOMPUTE", 1, 1);
            runs.accept(TENANT, "analyst", original, scope);
            runs.accept(TENANT, "analyst", independent, new com.verity.api.ScopedRuns.Scope(
                    "payment", "absent-payment", scope.asOf(), null, null, null, null, null));
            sql.execute("""
                    CREATE FUNCTION fail_scoped_run() RETURNS trigger LANGUAGE plpgsql AS $$
                    BEGIN
                        IF NEW.run_id='%s'::uuid AND NEW.status='COMPLETED' THEN
                            RAISE EXCEPTION USING ERRCODE='40001', MESSAGE='synthetic retryable outcome failure';
                        END IF;
                        RETURN NEW;
                    END $$;
                    CREATE TRIGGER fail_scoped_run BEFORE INSERT ON reconciliation_run_outcomes
                    FOR EACH ROW EXECUTE FUNCTION fail_scoped_run();
                    """.formatted(original));
            assertThat(runs.processOne()).isTrue();
            assertThat(runs.get(TENANT, original, 0, 1).attempts().get(0).path("disposition").asString()).isEqualTo("RETRY");
            assertThat(runs.processOne()).isTrue();
            assertThat(runs.get(TENANT, independent, 0, 1).status()).isEqualTo("COMPLETED");
            for (int attempt = 1; attempt <= 2; attempt++) {
                int expected = attempt;
                await(Duration.ofSeconds(5), () -> db.queryForObject("""
                        SELECT available_at<=clock_timestamp() FROM reconciliation_run_attempts
                        WHERE tenant_id=? AND run_id=? AND attempt=?
                        """, Boolean.class, TENANT, original, expected));
                assertThat(runs.processOne()).isTrue();
            }
            var failed = runs.get(TENANT, original, 0, 1);
            assertThat(failed.status()).isEqualTo("FAILED");
            assertThat(failed.attempts().values()).extracting(a -> a.path("disposition").asString())
                    .containsExactly("RETRY", "RETRY", "FAILED");
            String redrive = path + "/" + original + "/redrive";
            assertThat(requestAt(port, "POST", redrive, analyst, null, replacement.toString()).statusCode()).isEqualTo(403);
            HttpResponse<String> recovered;
            try (var racing = Executors.newFixedThreadPool(2)) {
                var start = new CountDownLatch(1);
                var recover = racing.submit(() -> {
                    start.await();
                    return requestAt(port, "POST", redrive, administrator, null, replacement.toString());
                });
                var cancel = racing.submit(() -> {
                    start.await();
                    return requestAt(port, "POST", path + "/" + original + "/cancel", analyst, null, null);
                });
                start.countDown();
                recovered = recover.get(10, TimeUnit.SECONDS);
                assertThat(cancel.get(10, TimeUnit.SECONDS).statusCode()).isEqualTo(409);
            }
            assertThat(recovered.statusCode()).as(recovered.body()).isEqualTo(202);
            assertThat(requestAt(port, "POST", redrive, administrator, null, replacement.toString()).body()).isEqualTo(recovered.body());
            assertThat(requestAt(port, "POST", redrive, administrator, null, UUID.randomUUID().toString()).statusCode())
                    .isEqualTo(409);
            assertThat(requestAt(port, "POST", path + "/" + original + "/cancel", analyst, null, null).statusCode())
                    .isEqualTo(409);
            drain(application.getBean(LedgerWorker.class));
            assertThat(runs.processOne()).isTrue();
            var completed = runs.get(TENANT, replacement, 0, 50);
            assertThat(completed.status()).isEqualTo("COMPLETED");
            assertThat(completed.recoveredFrom()).isEqualTo(original);
            assertThat(completed.results()).extracting(row -> row.path("reference").asString())
                    .containsExactly("window-a", "window-b", "window-c");
            assertThat(completed.results().getLast().path("evidence").get(0).path("state").asString()).isEqualTo("READY");
            java.nio.file.Files.writeString(Path.of("target", "historical-window-fixture.json"), JSON.writeValueAsString(completed));
            sql.execute("""
                    CREATE OR REPLACE FUNCTION fail_scoped_run() RETURNS trigger LANGUAGE plpgsql AS $$
                    BEGIN
                        IF NEW.status='COMPLETED' THEN
                            RAISE EXCEPTION USING ERRCODE='23514', MESSAGE='synthetic permanent outcome failure';
                        END IF;
                        RETURN NEW;
                    END $$;
                    """);
            UUID permanent = UUID.randomUUID();
            runs.accept(TENANT, "analyst", permanent, scope);
            assertThat(runs.processOne()).isTrue();
            var rejected = runs.get(TENANT, permanent, 0, 1);
            assertThat(rejected.status()).isEqualTo("FAILED");
            assertThat(rejected.attempts().size()).isEqualTo(1);
            assertThat(rejected.attempts().get(0).path("sqlstate").asString()).isEqualTo("23514");
            assertThat(runs.processOne()).isFalse();
            sql.execute("""
                    INSERT INTO source_events (tenant_id,event_id,source,source_event_id,source_record_id,schema_version,
                        event_type,payment_ref,occurred_at,amount_minor,currency,canonical_payload,canonical_bytes,raw_payload,payload_hash)
                    SELECT tenant_id,gen_random_uuid(),source,'bounded-'||n,'bounded-'||n,schema_version,
                        event_type,'bounded-'||n,occurred_at,amount_minor,currency,canonical_payload,canonical_bytes,raw_payload,payload_hash
                    FROM source_events CROSS JOIN generate_series(1,201) n WHERE source_event_id='window-a'
                    """);
            var oversized = new com.verity.api.ScopedRuns.Scope("payment", null, OffsetDateTime.parse(reportCutoff(db)),
                    scope.from(), scope.until(), "RECOMPUTE", 1, 1);
            UUID oversizedId = UUID.randomUUID();
            assertThatThrownBy(() -> runs.accept(TENANT, "analyst", oversizedId, oversized))
                    .isInstanceOf(org.springframework.web.server.ResponseStatusException.class)
                    .hasMessageContaining("422");
            assertThat(db.queryForObject("SELECT count(*) FROM reconciliation_runs WHERE run_id=?", Long.class, oversizedId))
                    .isZero();
        }
    }

    @Test
    void cancellationWaitsForInFlightCompletionAndCannotOverwriteIt() throws Exception {
        String url = freshDatabase();
        UUID id = UUID.randomUUID();
        try (var application = api(url);
             var owner = DriverManager.getConnection(url, "verity_owner", OWNER_PASSWORD);
             var sql = owner.createStatement();
             var pool = Executors.newFixedThreadPool(2)) {
            int port = ((WebServerApplicationContext) application).getWebServer().getPort();
            var db = application.getBean(JdbcTemplate.class);
            var runs = application.getBean(com.verity.api.ScopedRuns.class);
            runs.accept(TENANT, "analyst", id, new com.verity.api.ScopedRuns.Scope("payment", "empty",
                    OffsetDateTime.parse(reportCutoff(db)), null, null, null, null, null));
            sql.execute("""
                    CREATE FUNCTION wait_for_cancel() RETURNS trigger LANGUAGE plpgsql AS $$
                    BEGIN PERFORM pg_advisory_xact_lock(918751); RETURN NEW; END $$;
                    CREATE TRIGGER wait_for_cancel BEFORE INSERT ON reconciliation_run_outcomes
                    FOR EACH ROW EXECUTE FUNCTION wait_for_cancel();
                    SELECT pg_advisory_lock(918751);
                    """);
            var outcome = pool.submit(runs::processOne);
            java.util.concurrent.Future<HttpResponse<String>> cancelled;
            try {
                await(Duration.ofSeconds(5), () -> db.queryForObject("""
                        SELECT EXISTS(SELECT 1 FROM pg_locks WHERE locktype='advisory'
                                      AND classid=0 AND objid=918751 AND NOT granted)
                        """, Boolean.class));
                cancelled = pool.submit(() -> requestAt(port, "POST", "/api/v1/reconciliation/runs/" + id + "/cancel",
                        "analyst:" + ANALYST_PASSWORD, null, null));
                await(Duration.ofSeconds(5), () -> db.queryForObject("""
                        SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE datname=current_database()
                            AND usename='verity_runtime' AND wait_event_type='Lock' AND query LIKE '%lock_reconciliation_run%')
                        """, Boolean.class));
            } finally {
                sql.execute("SELECT pg_advisory_unlock(918751)");
            }
            assertThat(outcome.get(10, TimeUnit.SECONDS)).isTrue();
            assertThat(cancelled.get(10, TimeUnit.SECONDS).statusCode()).isEqualTo(409);
            assertThat(runs.get(TENANT, id, 0, 1).status()).isEqualTo("COMPLETED");
            assertThat(db.queryForObject("SELECT count(*) FROM reconciliation_run_outcomes", Long.class)).isEqualTo(1);
        }
    }

    @Test
    void processDeathDuringScopedOutcomeLeavesRunForAnotherProcess() throws Exception {
        String url = freshDatabase();
        UUID id = UUID.randomUUID();
        try (var application = api(url);
             var owner = DriverManager.getConnection(url, ADMIN, System.getenv("VERITY_BOOTSTRAP_PASSWORD"));
             var sql = owner.createStatement()) {
            var runs = application.getBean(com.verity.api.ScopedRuns.class);
            var db = application.getBean(JdbcTemplate.class);
            runs.accept(TENANT, "analyst", id, new com.verity.api.ScopedRuns.Scope("payment", "empty-pay",
                    OffsetDateTime.parse(reportCutoff(db)), null, null, null, null, null));
            sql.execute("""
                    CREATE FUNCTION block_run_process() RETURNS trigger LANGUAGE plpgsql AS $$
                    BEGIN PERFORM pg_advisory_xact_lock(918750); RETURN NEW; END $$;
                    CREATE TRIGGER block_run_process BEFORE INSERT ON reconciliation_run_outcomes
                    FOR EACH ROW EXECUTE FUNCTION block_run_process();
                    SELECT pg_advisory_lock(918750);
                    """);
            Process first = startWorker("run-crash-first", url);
            try {
                await(Duration.ofSeconds(25), () -> db.queryForObject("""
                        SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND classid=0 AND objid=918750 AND NOT granted
                        """, Long.class) == 1);
                assertThat(first.destroyForcibly().waitFor(10, TimeUnit.SECONDS)).isTrue();
                // A socket close may not interrupt an advisory wait until PostgreSQL checks the connection.
                sql.execute("""
                        SELECT pg_terminate_backend(a.pid,5000)
                        FROM pg_locks l JOIN pg_stat_activity a USING (pid)
                        WHERE l.locktype='advisory' AND l.classid=0 AND l.objid=918750 AND NOT l.granted
                          AND a.datname=current_database() AND a.usename='verity_runtime';
                        """);
                assertThat(runs.get(TENANT, id, 0, 1).status()).isEqualTo("ACCEPTED");
            } finally {
                stopWorker(first);
                sql.execute("SELECT pg_advisory_unlock(918750)");
                sql.execute("DROP TRIGGER block_run_process ON reconciliation_run_outcomes");
            }
            Process second = startWorker("run-crash-second", url);
            try {
                await(Duration.ofSeconds(25), () -> runs.get(TENANT, id, 0, 1).status().equals("COMPLETED"));
                assertThat(db.queryForObject("SELECT count(*) FROM reconciliation_run_outcomes", Long.class)).isEqualTo(1);
            } finally {
                stopWorker(second);
            }
        }
    }

    @Test
    void interruptedRecomputationClaimRecoversWithoutFinancialWrites() throws Exception {
        String url = freshDatabase();
        String path = "/api/v1/reconciliation/runs";
        String key = UUID.randomUUID().toString();
        String analyst = "analyst:" + ANALYST_PASSWORD;
        try (var application = api(url);
             var admin = DriverManager.getConnection(url, ADMIN, System.getenv("VERITY_BOOTSTRAP_PASSWORD"));
             var sql = admin.createStatement();
             var pool = Executors.newSingleThreadExecutor()) {
            int localPort = ((WebServerApplicationContext) application).getWebServer().getPort();
            var db = application.getBean(JdbcTemplate.class);
            var worker = application.getBean(com.verity.api.ScopedRuns.class);
            assertThat(requestAt(localPort, "POST", "/api/v1/events", "ingestor:" + INGEST,
                    event("raw-cap", "raw-cap", "CAPTURE", "raw-pay", "raw-payout", null, 100), null).statusCode())
                    .isEqualTo(202);
            String body = JSON.createObjectNode().put("kind", "payout").put("reference", "raw-payout")
                    .put("mode", "RECOMPUTE").put("ruleVersion", 1).put("policyVersion", 1)
                    .put("asOf", reportCutoff(db)).toString();
            assertThat(runRequest(localPort, path, analyst, key, body).statusCode()).isEqualTo(202);
            assertThat(runRequest(localPort, path, analyst, key, body.replace("\"policyVersion\":1", "\"policyVersion\":2"))
                    .statusCode()).isEqualTo(409);
            sql.execute("""
                    CREATE FUNCTION run_test_pause() RETURNS trigger LANGUAGE plpgsql AS $$
                    BEGIN
                        PERFORM pg_advisory_xact_lock(918749);
                        RETURN NEW;
                    END $$;
                    CREATE TRIGGER run_test_pause BEFORE INSERT ON reconciliation_run_outcomes
                    FOR EACH ROW EXECUTE FUNCTION run_test_pause();
                    SELECT pg_advisory_lock(918749);
                    """);
            var interrupted = pool.submit(worker::processOne);
            await(Duration.ofSeconds(5), () -> db.queryForObject("""
                    SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND classid=0 AND objid=918749 AND NOT granted
                    """, Long.class) == 1);
            assertThat(worker.processOne()).isFalse();
            try (var result = sql.executeQuery("""
                    SELECT pg_terminate_backend(a.pid)
                    FROM pg_locks l JOIN pg_stat_activity a USING (pid)
                    WHERE l.locktype='advisory' AND l.classid=0 AND l.objid=918749 AND NOT l.granted
                      AND a.datname=current_database() AND a.usename='verity_runtime'
                    """)) {
                assertThat(result.next() && result.getBoolean(1)).isTrue();
            }
            assertThatThrownBy(() -> interrupted.get(10, TimeUnit.SECONDS))
                    .isInstanceOf(java.util.concurrent.ExecutionException.class);
            assertThat(db.queryForObject("SELECT count(*) FROM reconciliation_run_outcomes", Long.class)).isZero();
            sql.execute("DROP TRIGGER run_test_pause ON reconciliation_run_outcomes");
        }
        try (var restarted = api(url)) {
            var db = restarted.getBean(JdbcTemplate.class);
            var worker = restarted.getBean(com.verity.api.ScopedRuns.class);
            assertThat(worker.processOne()).isTrue();
            assertThat(worker.processOne()).isFalse();
            var result = worker.get(TENANT, UUID.fromString(key), 0, 10);
            assertThat(result.status()).isEqualTo("COMPLETED");
            assertThat(result.results()).hasSize(1);
            assertThat(result.results().getFirst().path("status").asString()).isEqualTo("PENDING");
            java.nio.file.Files.writeString(Path.of("target", "historical-run-fixture.json"), JSON.writeValueAsString(result));
            for (String table : List.of("journals", "payout_decisions", "payment_decisions",
                    "payout_movement_ownership", "payout_recommendation_approvals")) {
                assertThat(db.queryForObject("SELECT count(*) FROM " + table, Long.class)).as(table).isZero();
            }
            assertThat(db.queryForObject("SELECT count(*) FROM reconciliation_run_outcomes", Long.class)).isEqualTo(1);
        }
    }

    @Test
    void paymentInvestigationNotesRemainBoundToHistoricalEvidence() throws Exception {
        try (var application = api(freshDatabase())) {
            int port = ((WebServerApplicationContext) application).getWebServer().getPort();
            var db = application.getBean(JdbcTemplate.class);
            String pay = "investigated";
            String path = "/api/v1/payments/" + pay + "/investigation/notes";
            String analyst = "analyst:" + ANALYST_PASSWORD;
            String auditor = "auditor:" + AUDIT;
            String ingestor = "ingestor:" + INGEST;
            var first = requestAt(port, "POST", "/api/v1/events", ingestor,
                    event("note-cap", "note-cap", "CAPTURE", pay, null, null, 100), null);
            assertThat(first.statusCode()).isEqualTo(202);
            drain(application.getBean(LedgerWorker.class));
            long version = db.queryForObject("SELECT max(decision_id) FROM payment_decisions", Long.class);
            var note = JSON.createObjectNode().put("noteId", UUID.randomUUID().toString()).put("decisionVersion", version)
                    .put("eventId", JSON.readTree(first.body()).path("eventId").asString()).put("note", "Check processor evidence");
            assertThat(requestAt(port, "POST", path, auditor, note.toString(), null).statusCode()).isEqualTo(403);
            var accepted = requestAt(port, "POST", path, analyst, note.toString(), null);
            assertThat(accepted.statusCode()).as(accepted.body()).isEqualTo(200);
            assertThat(requestAt(port, "POST", path, analyst, note.toString(), null).body()).isEqualTo(accepted.body());
            assertThat(requestAt(port, "POST", path, analyst, note.deepCopy().put("note", "Rewritten").toString(), null)
                    .statusCode()).isEqualTo(409);
            assertThat(requestAt(port, "POST", path, analyst, note.deepCopy().put("eventId", UUID.randomUUID().toString()).toString(), null)
                    .statusCode()).isEqualTo(409);
            assertThat(requestAt(port, "GET", path, "auditor-two:" + SECOND, null, null).body()).isEqualTo("[]");
            var second = requestAt(port, "POST", "/api/v1/events", ingestor,
                    event("note-late", "note-late", "CAPTURE", pay, null, null, 125), null);
            assertThat(second.statusCode()).isEqualTo(202);
            drain(application.getBean(LedgerWorker.class));
            assertThat(db.queryForObject("SELECT max(decision_id) FROM payment_decisions", Long.class)).isGreaterThan(version);
            var history = requestAt(port, "GET", path, auditor, null, null);
            assertThat(JSON.readTree(history.body()).get(0)).isEqualTo(JSON.readTree(accepted.body()));
            assertThatThrownBy(() -> db.update("DELETE FROM payment_investigation_notes"))
                    .rootCause().isInstanceOfSatisfying(SQLException.class,
                            error -> assertThat(error.getSQLState()).isEqualTo("42501"));
        }
    }

    @Test
    void independentPaymentReviewIsVersionedAndReopensOnLateEvidence() throws Exception {
        try (var application = api(freshDatabase()); var pool = Executors.newFixedThreadPool(2)) {
            int port = ((WebServerApplicationContext) application).getWebServer().getPort();
            var db = application.getBean(JdbcTemplate.class);
            String pay = "reviewed-payment";
            String path = "/api/v1/payments/" + pay + "/investigation/proposals";
            String analyst = "analyst:" + ANALYST_PASSWORD;
            String reviewer = "reviewer:" + REVIEWER_PASSWORD;
            String auditor = "auditor:" + AUDIT;
            String ingestor = "ingestor:" + INGEST;
            assertThat(requestAt(port, "POST", "/api/v1/events", ingestor,
                    event("invest-order", "invest-order", "ORDER_CREATED", pay, null, null, 100), null).statusCode()).isEqualTo(202);
            var capture = requestAt(port, "POST", "/api/v1/events", ingestor,
                    event("invest-cap", "invest-cap", "CAPTURE", pay, null, null, 90), null);
            assertThat(capture.statusCode()).isEqualTo(202);
            drain(application.getBean(LedgerWorker.class));
            long version = db.queryForObject("SELECT max(decision_id) FROM payment_decisions", Long.class);
            var ids = List.of(UUID.randomUUID(), UUID.randomUUID(), UUID.randomUUID());
            for (var id : ids) {
                var draft = JSON.createObjectNode().put("proposalId", id.toString()).put("expectedVersion", version)
                        .put("evidenceEventId", JSON.readTree(capture.body()).path("eventId").asString())
                        .put("reason", "Reviewed processor evidence");
                var result = requestAt(port, "POST", path, analyst, draft.toString(), null);
                assertThat(result.statusCode()).as(result.body()).isEqualTo(200);
            }
            String verdict = JSON.createObjectNode().put("expectedVersion", version).put("verdict", "APPROVED")
                    .put("reason", "Confirmed evidence").toString();
            assertThat(requestAt(port, "POST", path + "/" + ids.getFirst() + "/review", analyst, verdict, null)
                    .statusCode()).isEqualTo(403);
            var start = new CountDownLatch(1);
            var first = pool.submit(() -> {
                start.await();
                return requestAt(port, "POST", path + "/" + ids.getFirst() + "/review", reviewer, verdict, null);
            });
            var second = pool.submit(() -> {
                start.await();
                return requestAt(port, "POST", path + "/" + ids.get(1) + "/review", reviewer, verdict, null);
            });
            start.countDown();
            var accepted = List.of(first.get(10, TimeUnit.SECONDS), second.get(10, TimeUnit.SECONDS));
            assertThat(accepted).extracting(HttpResponse::statusCode).containsExactlyInAnyOrder(200, 409);
            String winner = JSON.readTree(accepted.stream().filter(a -> a.statusCode() == 200).findFirst().orElseThrow().body())
                    .path("proposalId").asString();
            assertThat(db.queryForObject("SELECT count(*) FROM journals", Long.class)).isEqualTo(1);
            assertThat(requestAt(port, "POST", "/api/v1/events", ingestor,
                    event("invest-late", "invest-late", "CAPTURE", pay, null, null, 25), null).statusCode()).isEqualTo(202);
            drain(application.getBean(LedgerWorker.class));
            var cases = requestAt(port, "GET", "/api/v1/cases/payment:" + pay, auditor, null, null);
            assertThat(cases.statusCode()).as(cases.body()).isEqualTo(200);
            var states = JSON.readTree(cases.body()).path("history").values();
            assertThat(states).extracting(row -> row.path("caseStatus").asString()).contains("MANUALLY_RESOLVED", "OPEN");
            assertThat(requestAt(port, "POST", path + "/" + ids.getLast() + "/review", reviewer, verdict, null)
                    .statusCode()).isEqualTo(409);
            assertThat(requestAt(port, "POST", path + "/" + winner + "/review", reviewer, verdict, null)
                    .statusCode()).isEqualTo(200);
            assertThat(db.queryForObject("SELECT count(*) FROM payment_case_reviews", Long.class)).isEqualTo(1);
        }
    }

    @Test
    void ingestionReplaysConflictAndTenantIsolation() throws Exception {
        String body = event("identity", "cap-id", "CAPTURE", "pay-id", null, null, 1000);
        var first = ingest(body, 202);
        assertThat(ingest(body, 200).path("eventId")).isEqualTo(first.path("eventId"));
        assertThat(ingest(body.replace("1000", "999"), 409).path("code").asString()).isEqualTo("IDENTITY_CONFLICT");
        assertThat(ingest(body.replace(TENANT, "demo-merchant-02"), 403).path("code").asString()).isEqualTo("TENANT_DENIED");
        var id = UUID.fromString(first.path("eventId").asString());
        assertThat(request("GET", "/api/v1/events/" + id, "auditor-two:" + SECOND, null).statusCode()).isEqualTo(404);
        assertThat(jdbc.queryForObject("SELECT amount_minor FROM source_events WHERE tenant_id=? AND event_id=?",
                Long.class, TENANT, id)).isEqualTo(1000);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM ingest_conflicts WHERE tenant_id=? AND event_id=?",
                Long.class, TENANT, id)).isEqualTo(1);
        drain();
    }

    @Test
    void durableRecommendationsReplayAndBecomeStaleWithoutFinancialWrites() throws Exception {
        String url = freshDatabase(11);
        assertThat(Flyway.configure().dataSource(url, "verity_owner", OWNER_PASSWORD).load().migrate().migrationsExecuted)
                .isEqualTo(SCHEMA_VERSION - 11);
        try (var application = api(url)) {
            int localPort = ((WebServerApplicationContext) application).getWebServer().getPort();
            var database = application.getBean(JdbcTemplate.class);
            var localWorker = application.getBean(LedgerWorker.class);
            String payout = "recommend-split";
            String ingestor = "ingestor:" + INGEST;
            String analyst = "analyst:" + ANALYST_PASSWORD;
            String auditor = "auditor:" + AUDIT;
            String path = "/api/v1/payouts/" + payout + "/recommendations";
            List<String> bodies = List.of(
                    event("reco-cap", "reco-cap", "CAPTURE", "reco-pay", payout, null, 100),
                    event("reco-declaration", "reco-declaration", "PAYOUT_DECLARED", null, payout, null, 100),
                    event("reco-bank-a", "reco-bank-a", "BANK_SETTLEMENT", null, payout, null, 40),
                    event("reco-bank-b", "reco-bank-b", "BANK_SETTLEMENT", null, payout, null, 60));
            var receipts = new java.util.ArrayList<String>();
            for (String body : bodies) {
                var receipt = requestAt(localPort, "POST", "/api/v1/events", ingestor, body, null);
                assertThat(receipt.statusCode()).isEqualTo(202);
                receipts.add(JSON.readTree(receipt.body()).path("eventId").asString());
            }
            drain(localWorker);
            long financialEffects = database.queryForObject("SELECT count(*) FROM journals", Long.class);
            String firstId = UUID.randomUUID().toString();
            var draft = recommendation(firstId, receipts.get(1));
            assertThat(requestAt(localPort, "POST", path, auditor, draft.toString(), null).statusCode()).isEqualTo(403);
            var fractional = draft.deepCopy().put("amountToleranceMinor", 0.5);
            assertThat(requestAt(localPort, "POST", path, analyst, fractional.toString(), null).statusCode()).isEqualTo(400);
            var result = requestAt(localPort, "POST", path, analyst, draft.toString(), null);
            assertThat(result.statusCode()).as(result.body()).isEqualTo(200);
            var stored = JSON.readTree(result.body());
            assertThat(stored.path("outcome").path("status").asString()).isEqualTo("UNIQUE");
            assertThat(stored.path("outcome").path("candidates").values())
                    .extracting(JsonNode::asString).containsExactlyInAnyOrder(receipts.get(2), receipts.get(3));
            assertThat(stored.path("evidence").size()).isEqualTo(4);
            assertThat(stored.path("current").asBoolean()).isTrue();
            assertThat(requestAt(localPort, "POST", path, analyst, draft.toString(), null).body()).isEqualTo(result.body());
            var changed = draft.deepCopy().put("candidateLimit", 5);
            assertThat(requestAt(localPort, "POST", path, analyst, changed.toString(), null).statusCode()).isEqualTo(409);
            assertThat(requestAt(localPort, "GET", path + "/" + firstId, "auditor-two:" + SECOND, null, null)
                    .statusCode()).isEqualTo(404);
            String secondId = UUID.randomUUID().toString();
            var alternate = recommendation(secondId, receipts.get(1)).put("amountToleranceMinor", 1);
            var competing = requestAt(localPort, "POST", path, analyst, alternate.toString(), null);
            assertThat(JSON.readTree(competing.body()).path("overlaps").get(0).asString()).isEqualTo(firstId);
            assertThat(database.queryForObject("SELECT count(*) FROM journals", Long.class)).isEqualTo(financialEffects);
            assertThat(database.queryForObject("SELECT count(*) FROM payout_allocations", Long.class)).isZero();

            var late = requestAt(localPort, "POST", "/api/v1/events", ingestor,
                    event("reco-bank-late", "reco-bank-late", "BANK_SETTLEMENT", null, payout, null, 100), null);
            assertThat(late.statusCode()).isEqualTo(202);
            var replay = requestAt(localPort, "GET", path + "/" + firstId + "/replay", auditor, null, null);
            assertThat(replay.statusCode()).as(replay.body()).isEqualTo(200);
            var replayed = JSON.readTree(replay.body());
            assertThat(replayed.path("current").asBoolean()).isFalse();
            assertThat(replayed.path("outcome")).isEqualTo(stored.path("outcome"));
            var stale = requestAt(localPort, "POST", path + "/" + firstId + "/approval",
                    "reviewer:" + REVIEWER_PASSWORD, approvalRequest(stored), null);
            assertThat(stale.statusCode()).as(stale.body()).isEqualTo(409);
            var pending = requestAt(localPort, "POST", path, analyst,
                    recommendation(UUID.randomUUID().toString(), receipts.get(1)).toString(), null);
            assertThat(JSON.readTree(pending.body()).path("outcome").path("status").asString())
                    .isEqualTo("INSUFFICIENT_EVIDENCE");
            drain(localWorker);
            var ambiguous = requestAt(localPort, "POST", path, analyst,
                    recommendation(UUID.randomUUID().toString(), receipts.get(1)).toString(), null);
            assertThat(JSON.readTree(ambiguous.body()).path("outcome").path("status").asString()).isEqualTo("AMBIGUOUS");
            assertThat(database.queryForObject("SELECT count(*) FROM payout_allocations", Long.class)).isZero();
            try (var connection = DriverManager.getConnection(url, "verity_runtime", RUNTIME_PASSWORD);
                 var sql = connection.createStatement()) {
                assertThatThrownBy(() -> sql.executeUpdate("DELETE FROM payout_recommendations"))
                        .isInstanceOf(SQLException.class).hasMessageContaining("permission denied");
                assertThatThrownBy(() -> sql.executeUpdate("UPDATE payout_recommendations SET outcome='{}'"))
                        .isInstanceOf(SQLException.class).hasMessageContaining("permission denied");
            }
        }
    }

    @Test
    void competingRecommendationApprovalsAreAtomicAndReplayAfterRestart() throws Exception {
        String url = freshDatabase(12);
        assertThat(Flyway.configure().dataSource(url, "verity_owner", OWNER_PASSWORD).load().migrate().migrationsExecuted)
                .isEqualTo(SCHEMA_VERSION - 12);
        String payout = "ownership-split";
        String path = "/api/v1/payouts/" + payout + "/recommendations";
        String reviewer = "reviewer:" + REVIEWER_PASSWORD;
        String analyst = "analyst:" + ANALYST_PASSWORD;
        String auditor = "auditor:" + AUDIT;
        String winner;
        String winningRequest;
        String committedApproval;
        String beforeApproval;
        try (var application = api(url)) {
            int localPort = ((WebServerApplicationContext) application).getWebServer().getPort();
            var database = application.getBean(JdbcTemplate.class);
            var receipts = new java.util.ArrayList<String>();
            for (String body : List.of(
                    event("own-cap", "own-cap", "CAPTURE", "own-pay", payout, null, 100),
                    event("own-decl", "own-decl", "PAYOUT_DECLARED", null, payout, null, 100),
                    event("own-bank-a", "own-bank-a", "BANK_SETTLEMENT", null, payout, null, 40),
                    event("own-bank-b", "own-bank-b", "BANK_SETTLEMENT", null, payout, null, 60))) {
                var accepted = requestAt(localPort, "POST", "/api/v1/events", "ingestor:" + INGEST, body, null);
                assertThat(accepted.statusCode()).as(accepted.body()).isEqualTo(202);
                receipts.add(JSON.readTree(accepted.body()).path("eventId").asString());
            }
            drain(application.getBean(LedgerWorker.class));
            assertThat(database.queryForObject("SELECT count(*) FROM payout_movement_ownership", Long.class)).isZero();
            var targets = List.of(UUID.randomUUID().toString(), UUID.randomUUID().toString());
            var bodies = new java.util.ArrayList<String>();
            for (String target : targets) {
                var proposal = requestAt(localPort, "POST", path, analyst,
                        recommendation(target, receipts.get(1)).toString(), null);
                assertThat(proposal.statusCode()).as(proposal.body()).isEqualTo(200);
                var stored = JSON.readTree(proposal.body());
                assertThat(stored.path("outcome").path("status").asString()).isEqualTo("UNIQUE");
                bodies.add(approvalRequest(stored));
            }
            String first = path + "/" + targets.getFirst() + "/approval";
            assertThat(requestAt(localPort, "POST", first, analyst, bodies.getFirst(), null).statusCode()).isEqualTo(403);
            assertThat(requestAt(localPort, "POST", first, auditor, bodies.getFirst(), null).statusCode()).isEqualTo(403);
            assertThat(requestAt(localPort, "POST", first, reviewer,
                    JSON.readTree(bodies.getFirst()).asObject().put("expectedRuleVersion", 2).toString(), null)
                    .statusCode()).isEqualTo(409);
            assertThat(requestAt(localPort, "POST", first, reviewer,
                    JSON.readTree(bodies.getFirst()).asObject().put("expectedRuleVersion", 1.0).toString(), null)
                    .statusCode()).isEqualTo(400);
            try (var owner = DriverManager.getConnection(url, "verity_owner", OWNER_PASSWORD);
                 var sql = owner.createStatement()) {
                sql.execute("""
                        CREATE FUNCTION test_fail_second_ownership() RETURNS trigger LANGUAGE plpgsql AS $$
                        BEGIN
                            IF (SELECT count(*) FROM payout_movement_ownership)>0 THEN
                                RAISE EXCEPTION 'synthetic partial allocation failure' USING ERRCODE='23514';
                            END IF;
                            RETURN NEW;
                        END $$;
                        CREATE TRIGGER test_fail_second_ownership BEFORE INSERT ON payout_movement_ownership
                        FOR EACH ROW EXECUTE FUNCTION test_fail_second_ownership();
                        """);
                var failed = requestAt(localPort, "POST", first, reviewer, bodies.getFirst(), null);
                assertThat(failed.statusCode()).as(failed.body()).isEqualTo(409);
                assertThat(database.queryForObject("SELECT count(*) FROM payout_recommendation_approvals", Long.class)).isZero();
                assertThat(database.queryForObject("SELECT count(*) FROM payout_movement_ownership", Long.class)).isZero();
                sql.execute("DROP TRIGGER test_fail_second_ownership ON payout_movement_ownership");
            }
            try (var admin = DriverManager.getConnection(url, ADMIN, System.getenv("VERITY_BOOTSTRAP_PASSWORD"));
                 var sql = admin.createStatement();
                 var pool = Executors.newSingleThreadExecutor()) {
                sql.execute("""
                        CREATE FUNCTION test_block_partial_ownership() RETURNS trigger LANGUAGE plpgsql AS $$
                        BEGIN
                            IF (SELECT count(*) FROM payout_movement_ownership)>0 THEN
                                PERFORM pg_advisory_xact_lock(918748);
                            END IF;
                            RETURN NEW;
                        END $$;
                        CREATE TRIGGER test_block_partial_ownership BEFORE INSERT ON payout_movement_ownership
                        FOR EACH ROW EXECUTE FUNCTION test_block_partial_ownership();
                        SELECT pg_advisory_lock(918748);
                        """);
                var interrupted = pool.submit(() -> requestAt(localPort, "POST", first, reviewer, bodies.getFirst(), null));
                await(Duration.ofSeconds(2), () -> database.queryForObject("""
                        SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND classid=0 AND objid=918748 AND NOT granted
                        """, Long.class) == 1);
                try (var result = sql.executeQuery("""
                        SELECT pg_terminate_backend(a.pid)
                        FROM pg_locks l JOIN pg_stat_activity a USING (pid)
                        WHERE l.locktype='advisory' AND l.classid=0 AND l.objid=918748 AND NOT l.granted
                          AND a.datname=current_database() AND a.usename='verity_runtime'
                        """)) {
                    assertThat(result.next() && result.getBoolean(1)).isTrue();
                }
                var failed = interrupted.get(5, TimeUnit.SECONDS);
                assertThat(failed.statusCode()).as(failed.body()).isEqualTo(503);
                assertThat(database.queryForObject("SELECT count(*) FROM payout_recommendation_approvals", Long.class)).isZero();
                assertThat(database.queryForObject("SELECT count(*) FROM payout_movement_ownership", Long.class)).isZero();
                sql.execute("DROP TRIGGER test_block_partial_ownership ON payout_movement_ownership");
            }
            try (var pool = Executors.newFixedThreadPool(2)) {
                var start = new CountDownLatch(1);
                var a = pool.submit(() -> {
                    start.await();
                    return requestAt(localPort, "POST", first, reviewer, bodies.getFirst(), null);
                });
                var b = pool.submit(() -> {
                    start.await();
                    return requestAt(localPort, "POST", path + "/" + targets.getLast() + "/approval",
                            reviewer, bodies.getLast(), null);
                });
                start.countDown();
                var responses = List.of(a.get(10, TimeUnit.SECONDS), b.get(10, TimeUnit.SECONDS));
                assertThat(responses).extracting(HttpResponse::statusCode).containsExactlyInAnyOrder(200, 409);
                int index = responses.getFirst().statusCode() == 200 ? 0 : 1;
                winner = path + "/" + targets.get(index) + "/approval";
                winningRequest = bodies.get(index);
                committedApproval = responses.get(index).body();
            }
            var approval = JSON.readTree(committedApproval);
            beforeApproval = OffsetDateTime.parse(approval.path("approvedAt").asString()).minusNanos(1000).toInstant().toString();
            var before = requestAt(localPort, "GET", "/api/v1/matches?asOf=" + beforeApproval, auditor, null, null);
            assertThat(before.statusCode()).as(before.body()).isEqualTo(200);
            assertThat(before.body()).isEqualTo("[]");
            var after = requestAt(localPort, "GET", "/api/v1/matches?asOf=" + reportCutoff(database),
                    auditor, null, null);
            assertThat(after.statusCode()).as(after.body()).isEqualTo(200);
            var match = JSON.readTree(after.body()).get(0);
            assertThat(match.path("ownership").asString()).isEqualTo("MANUAL");
            assertThat(match.path("recommendationId").asString()).isEqualTo(approval.path("recommendationId").asString());
            assertThat(match.path("eventIds").size()).isEqualTo(4);
            assertThat(approval.path("maker").asString()).isEqualTo("analyst");
            assertThat(approval.path("reviewer").asString()).isEqualTo("reviewer");
            assertThat(approval.path("movements").values())
                    .extracting(row -> row.path("eventType").asString() + ":" + row.path("amountMinor").asLong())
                    .containsExactlyInAnyOrder("CAPTURE:100", "PAYOUT_DECLARED:100", "BANK_SETTLEMENT:40", "BANK_SETTLEMENT:60");
            assertThat(requestAt(localPort, "GET", winner, "auditor-two:" + SECOND, null, null).statusCode()).isEqualTo(404);
            assertThat(database.queryForObject("SELECT count(*) FROM journals", Long.class)).isEqualTo(3);
            assertThat(database.queryForObject("""
                    SELECT sum(CASE side WHEN 'DEBIT' THEN amount_minor ELSE -amount_minor END)
                    FROM journal_lines WHERE account_code='PROCESSOR_RECEIVABLE'
                    """, Long.class)).isZero();
            assertThat(database.queryForObject("""
                    SELECT sum(CASE side WHEN 'DEBIT' THEN amount_minor ELSE -amount_minor END)
                    FROM journal_lines WHERE account_code='BANK_CASH'
                    """, Long.class)).isEqualTo(100);
        }
        try (var restarted = api(url)) {
            int localPort = ((WebServerApplicationContext) restarted).getWebServer().getPort();
            var db = restarted.getBean(JdbcTemplate.class);
            var releasePath = "/api/v1/payouts/" + payout + "/allocation-releases";
            var original = JSON.readTree(committedApproval);
            var draft = JSON.createObjectNode().put("releaseId", UUID.randomUUID().toString())
                    .put("recommendationId", original.path("recommendationId").asString())
                    .put("evidenceId", original.path("movements").get(0).path("eventId").asString())
                    .put("policyVersion", 1).put("reason", "Reopen allocation in response to bank evidence");
            String note = "{\"reason\":\"Independently verified the release\"}";
            var stale = requestAt(localPort, "POST", releasePath, analyst, draft.toString(), null);
            assertThat(stale.statusCode()).as(stale.body()).isEqualTo(200);
            String old = releasePath + "/" + draft.path("releaseId").asString();
            assertThat(requestAt(localPort, "GET", old, "auditor-two:" + SECOND, null, null).statusCode()).isEqualTo(404);
            assertThat(requestAt(localPort, "POST", winner, reviewer, winningRequest, null).body()).isEqualTo(committedApproval);
            var late = requestAt(localPort, "POST", "/api/v1/events", "ingestor:" + INGEST,
                    event("own-bank-late", "own-bank-late", "BANK_SETTLEMENT", null, payout, null, 1), null);
            assertThat(late.statusCode()).as(late.body()).isEqualTo(202);
            assertThat(requestAt(localPort, "POST", old + "/approve", reviewer, note, null).statusCode()).isEqualTo(409);
            drain(restarted.getBean(LedgerWorker.class));
            assertThat(requestAt(localPort, "GET", winner, auditor, null, null).body()).isEqualTo(committedApproval);
            assertThat(restarted.getBean(JdbcTemplate.class).queryForObject(
                    "SELECT count(*) FROM payout_movement_ownership WHERE automatic_decision_id IS NOT NULL", Long.class)).isZero();
            String cutoff = reportCutoff(db);
            long journals = db.queryForObject("SELECT count(*) FROM journals", Long.class);
            var two = List.of(UUID.randomUUID().toString(), UUID.randomUUID().toString());
            for (String id : two) {
                var candidate = requestAt(localPort, "POST", releasePath, analyst,
                        draft.deepCopy().put("releaseId", id).toString(), null);
                assertThat(candidate.statusCode()).as(candidate.body()).isEqualTo(200);
            }
            String first = releasePath + "/" + two.getFirst() + "/approve";
            assertThat(requestAt(localPort, "POST", first, analyst, note, null).statusCode()).isEqualTo(403);
            try (var owner = DriverManager.getConnection(url, "verity_owner", OWNER_PASSWORD);
                 var sql = owner.createStatement()) {
                sql.execute("""
                        CREATE FUNCTION fail_release() RETURNS trigger LANGUAGE plpgsql AS $$
                        BEGIN RAISE EXCEPTION USING ERRCODE='23514', MESSAGE='injected release failure'; END $$;
                        CREATE TRIGGER fail_release AFTER INSERT ON payout_allocation_releases
                        FOR EACH ROW EXECUTE FUNCTION fail_release();
                        """);
                assertThat(requestAt(localPort, "POST", first, reviewer, note, null).statusCode()).isEqualTo(409);
                assertThat(db.queryForObject("SELECT count(*) FROM payout_movement_ownership", Long.class)).isEqualTo(4);
                sql.execute("DROP TRIGGER fail_release ON payout_allocation_releases");
            }
            try (var admin = DriverManager.getConnection(url, ADMIN, System.getenv("VERITY_BOOTSTRAP_PASSWORD"));
                 var sql = admin.createStatement();
                 var pending = Executors.newSingleThreadExecutor()) {
                sql.execute("""
                        CREATE FUNCTION pause_release() RETURNS trigger LANGUAGE plpgsql AS $$
                        BEGIN PERFORM pg_advisory_xact_lock(918752); RETURN NEW; END $$;
                        CREATE TRIGGER pause_release AFTER INSERT ON payout_allocation_releases
                        FOR EACH ROW EXECUTE FUNCTION pause_release();
                        SELECT pg_advisory_lock(918752);
                        """);
                var interrupted = pending.submit(() -> requestAt(localPort, "POST", first, reviewer, note, null));
                try {
                    await(Duration.ofSeconds(2), () -> db.queryForObject("""
                            SELECT EXISTS(SELECT 1 FROM pg_locks WHERE locktype='advisory'
                                          AND classid=0 AND objid=918752 AND NOT granted)
                            """, Boolean.class));
                    try (var killed = sql.executeQuery("""
                            SELECT pg_terminate_backend(a.pid,5000) FROM pg_locks l JOIN pg_stat_activity a USING (pid)
                            WHERE l.locktype='advisory' AND l.classid=0 AND l.objid=918752 AND NOT l.granted
                              AND a.datname=current_database() AND a.usename='verity_runtime'
                            """)) {
                        assertThat(killed.next() && killed.getBoolean(1)).isTrue();
                    }
                    assertThat(interrupted.get(10, TimeUnit.SECONDS).statusCode()).isEqualTo(503);
                    assertThat(db.queryForObject("SELECT count(*) FROM payout_allocation_releases", Long.class)).isZero();
                    assertThat(db.queryForObject("SELECT count(*) FROM payout_movement_ownership", Long.class)).isEqualTo(4);
                } finally {
                    sql.execute("SELECT pg_advisory_unlock(918752)");
                    sql.execute("DROP TRIGGER pause_release ON payout_allocation_releases");
                }
            }
            try (var pool = Executors.newFixedThreadPool(2)) {
                var start = new CountDownLatch(1);
                var a = pool.submit(() -> {
                    start.await();
                    return requestAt(localPort, "POST", first, reviewer, note, null);
                });
                String second = releasePath + "/" + two.getLast() + "/approve";
                var b = pool.submit(() -> {
                    start.await();
                    return requestAt(localPort, "POST", second, reviewer, note, null);
                });
                start.countDown();
                var replies = List.of(a.get(10, TimeUnit.SECONDS), b.get(10, TimeUnit.SECONDS));
                assertThat(replies).extracting(HttpResponse::statusCode).containsExactlyInAnyOrder(200, 409);
                int index = replies.getFirst().statusCode() == 200 ? 0 : 1;
                assertThat(requestAt(localPort, "POST", index == 0 ? first : second, reviewer, note, null).body())
                        .isEqualTo(replies.get(index).body());
            }
            assertThat(db.queryForObject("SELECT count(*) FROM payout_movement_ownership", Long.class)).isZero();
            assertThat(db.queryForObject("SELECT count(*) FROM payout_manual_movements", Long.class)).isEqualTo(4);
            assertThat(db.queryForObject("SELECT count(*) FROM journals", Long.class)).isEqualTo(journals);
            var historic = requestAt(localPort, "GET", "/api/v1/matches?asOf=" + cutoff, auditor, null, null);
            assertThat(JSON.readTree(historic.body()).get(0).path("ownership").asString()).isEqualTo("MANUAL");
            assertThat(requestAt(localPort, "GET", "/api/v1/matches?asOf=" + reportCutoff(db), auditor, null, null).body())
                    .isEqualTo("[]");
            assertThat(requestAt(localPort, "GET", winner, auditor, null, null).body()).isEqualTo(committedApproval);
        }
    }

    private static String approvalRequest(JsonNode stored) {
        return JSON.createObjectNode().put("expectedRuleVersion", stored.path("ruleVersion").asInt())
                .put("scopeDigest", stored.path("scopeDigest").asString()).put("note", "Matched synthetic settlement").toString();
    }

    @Test
    void migratedManualOwnershipIsReleasedAndReacquiredByIndependentWorkers() throws Exception {
        String url = freshDatabase(17);
        String payout = "reacquire";
        String root = "/api/v1/payouts/" + payout;
        String analyst = "analyst:" + ANALYST_PASSWORD;
        String reviewer = "reviewer:" + REVIEWER_PASSWORD;
        String auditor = "auditor:" + AUDIT;
        String ingestor = "ingestor:" + INGEST;
        try (var application = api(url);
             var owner = DriverManager.getConnection(url, "verity_owner", OWNER_PASSWORD);
             var sql = owner.createStatement()) {
            int port = ((WebServerApplicationContext) application).getWebServer().getPort();
            var db = application.getBean(JdbcTemplate.class);
            // Use the old ownership read shape while the current worker loads a V17 fixture.
            sql.execute("""
                    CREATE VIEW active_manual_payouts AS SELECT * FROM payout_recommendation_approvals;
                    CREATE VIEW payout_allocation_releases AS SELECT tenant_id,payout_ref
                        FROM payout_recommendation_approvals WHERE false;
                    GRANT SELECT ON active_manual_payouts TO verity_runtime;
                    GRANT SELECT ON payout_allocation_releases TO verity_runtime;
                    """);
            var receipts = new java.util.ArrayList<String>();
            for (String event : List.of(
                    event("reclaim-cap", "reclaim-cap", "CAPTURE", "reclaim-pay", payout, null, 100),
                    event("reclaim-decl", "reclaim-decl", "PAYOUT_DECLARED", null, payout, null, 100),
                    event("reclaim-bank-a", "reclaim-bank-a", "BANK_SETTLEMENT", null, payout, "reclaim-decl", 40),
                    event("reclaim-bank-b", "reclaim-bank-b", "BANK_SETTLEMENT", null, payout, null, 60))) {
                var receipt = requestAt(port, "POST", "/api/v1/events", ingestor, event, null);
                assertThat(receipt.statusCode()).as(receipt.body()).isEqualTo(202);
                receipts.add(JSON.readTree(receipt.body()).path("eventId").asString());
            }
            drain(application.getBean(LedgerWorker.class));
            UUID recommendation = UUID.randomUUID();
            var suggestion = requestAt(port, "POST", root + "/recommendations", analyst,
                    recommendation(recommendation.toString(), receipts.get(1)).toString(), null);
            assertThat(suggestion.statusCode()).as(suggestion.body()).isEqualTo(200);
            assertThat(JSON.readTree(suggestion.body()).path("outcome").path("status").asString()).isEqualTo("UNIQUE");
            // Unmodified V17 approval trigger materializes the old ownership rows.
            db.update("""
                    INSERT INTO payout_recommendation_approvals (tenant_id,payout_ref,recommendation_id,maker,reviewer,note)
                    VALUES (?,?,?,'analyst','reviewer','V17 upgrade fixture')
                    """, TENANT, payout, recommendation);
            assertThat(db.queryForObject("SELECT count(*) FROM payout_movement_ownership", Long.class)).isEqualTo(4);
            String manualTime = reportCutoff(db);
            sql.execute("DROP VIEW active_manual_payouts,payout_allocation_releases");
            assertThat(Flyway.configure().dataSource(url, "verity_owner", OWNER_PASSWORD).load().migrate().migrationsExecuted)
                    .isEqualTo(SCHEMA_VERSION - 17);
            assertThat(db.queryForObject("SELECT count(*) FROM payout_manual_movements", Long.class)).isEqualTo(4);
            for (String event : List.of(
                    event("reclaim-reverse", "reclaim-reverse", "BANK_REVERSAL", null, payout, "reclaim-bank-b", -60),
                    event("reclaim-replacement", "reclaim-replacement", "BANK_SETTLEMENT", null, payout, "reclaim-decl", 60))) {
                var receipt = requestAt(port, "POST", "/api/v1/events", ingestor, event, null);
                assertThat(receipt.statusCode()).as(receipt.body()).isEqualTo(202);
            }
            String proposal = UUID.randomUUID().toString();
            String releases = root + "/allocation-releases";
            var draft = JSON.createObjectNode().put("releaseId", proposal).put("recommendationId", recommendation.toString())
                    .put("evidenceId", receipts.get(2)).put("policyVersion", 1).put("reason", "Replacement receipt received");
            var proposed = requestAt(port, "POST", releases, analyst, draft.toString(), null);
            assertThat(proposed.statusCode()).as(proposed.body()).isEqualTo(200);
            var before = allocationLedger(db);
            String approval = releases + "/" + proposal + "/approve";
            String note = "{\"reason\":\"Release old allocation before processing corrections\"}";
            HttpResponse<String> approved;
            sql.execute("""
                    CREATE FUNCTION hold_release_commit() RETURNS trigger LANGUAGE plpgsql AS $$
                    BEGIN PERFORM pg_advisory_xact_lock(918753); RETURN NEW; END $$;
                    CREATE TRIGGER hold_release_commit AFTER INSERT ON payout_allocation_releases
                    FOR EACH ROW EXECUTE FUNCTION hold_release_commit();
                    SELECT pg_advisory_lock(918753);
                    """);
            try (var race = Executors.newFixedThreadPool(2)) {
                var release = race.submit(() -> requestAt(port, "POST", approval, reviewer, note, null));
                java.util.concurrent.Future<HttpResponse<String>> closure;
                try {
                    await(Duration.ofSeconds(3), () -> db.queryForObject("""
                            SELECT EXISTS(SELECT 1 FROM pg_locks WHERE locktype='advisory'
                                          AND classid=0 AND objid=918753 AND NOT granted)
                            """, Boolean.class));
                    closure = race.submit(() -> requestAt(port, "POST", "/api/v1/events", ingestor,
                            event("reclaim-close", "reclaim-close", "SOURCE_WINDOW_CLOSED", null, payout, null, 0), null));
                    await(Duration.ofSeconds(3), () -> db.queryForObject("""
                            SELECT count(*) FROM pg_stat_activity WHERE datname=current_database()
                                AND usename='verity_runtime' AND wait_event='advisory'
                            """, Long.class) == 2);
                } finally {
                    sql.execute("SELECT pg_advisory_unlock(918753)");
                }
                approved = release.get(10, TimeUnit.SECONDS);
                var late = closure.get(10, TimeUnit.SECONDS);
                assertThat(late.statusCode()).as(late.body()).isEqualTo(202);
            }
            sql.execute("DROP TRIGGER hold_release_commit ON payout_allocation_releases");
            assertThat(approved.statusCode()).as(approved.body()).isEqualTo(200);
            var after = allocationLedger(db);
            assertThat(after).isEqualTo(before);
            assertThat(db.queryForObject("SELECT count(*) FROM payout_movement_ownership", Long.class)).isZero();
            String emptyTime = reportCutoff(db);
            sql.execute("SELECT pg_advisory_lock(hashtextextended('demo-merchant-01',923732))");
            Process first = null;
            Process second = null;
            try {
                try {
                    first = startWorker("reacquire-a", url);
                    second = startWorker("reacquire-b", url);
                    await(Duration.ofSeconds(30), () -> db.queryForObject("""
                            SELECT count(*) FROM pg_stat_activity
                            WHERE datname=current_database() AND usename='verity_runtime' AND wait_event='advisory'
                            """, Long.class) == 2);
                } finally {
                    sql.execute("SELECT pg_advisory_unlock(hashtextextended('demo-merchant-01',923732))");
                }
                await(Duration.ofSeconds(20), () -> db.queryForObject("""
                        SELECT count(*) FROM payout_movement_ownership WHERE automatic_decision_id IS NOT NULL
                        """, Long.class) == 5);
                assertThat(requestAt(port, "POST", approval, reviewer, note, null).body()).isEqualTo(approved.body());
            } finally {
                stopWorker(first);
                stopWorker(second);
            }
            var manual = JSON.readTree(requestAt(port, "GET", "/api/v1/matches?asOf=" + manualTime, auditor, null, null).body());
            var empty = JSON.readTree(requestAt(port, "GET", "/api/v1/matches?asOf=" + emptyTime, auditor, null, null).body());
            String automaticTime = reportCutoff(db);
            var automatic = JSON.readTree(requestAt(port, "GET", "/api/v1/matches?asOf=" + automaticTime, auditor, null, null).body());
            assertThat(manual.get(0).path("ownership").asString()).isEqualTo("MANUAL");
            assertThat(empty.size()).isZero();
            assertThat(automatic.get(0).path("ownership").asString()).isEqualTo("AUTOMATIC");
            assertThat(automatic.get(0).path("eventIds").size()).isEqualTo(5);
            java.nio.file.Files.writeString(Path.of("target", "allocation-reacquisition-fixture.json"), JSON.writeValueAsString(
                    java.util.Map.of("before", before, "after", after, "final", allocationLedger(db),
                            "manual", manual, "released", empty, "automatic", automatic,
                            "cutoffs", List.of(manualTime, emptyTime, automaticTime),
                            "manualReceipts", receipts, "recommendation", recommendation.toString())));
        }
    }

    private static List<String> allocationLedger(JdbcTemplate db) {
        return db.queryForList("""
                SELECT j.economic_effect_key || ':' || l.account_code || ':' || l.side || ':' || l.amount_minor
                FROM journals j JOIN journal_lines l USING (tenant_id,journal_id,currency)
                ORDER BY j.economic_effect_key,l.line_no
                """, String.class);
    }

    @Test
    void populatedV12UpgradePreservesAutomaticOwnershipAndHistory() throws Exception {
        String url = freshDatabase(12);
        String payout = "upgrade-owned";
        try (var application = api(url)) {
            int localPort = ((WebServerApplicationContext) application).getWebServer().getPort();
            for (String body : List.of(
                    event("up-cap", "up-cap", "CAPTURE", "up-pay", payout, null, 100),
                    event("up-decl", "up-decl", "PAYOUT_DECLARED", null, payout, null, 100),
                    event("up-bank", "up-bank", "BANK_SETTLEMENT", null, payout, "up-decl", 100))) {
                assertThat(requestAt(localPort, "POST", "/api/v1/events", "ingestor:" + INGEST, body, null)
                        .statusCode()).isEqualTo(202);
            }
            var database = application.getBean(JdbcTemplate.class);
            // Seed the historical V12 projection directly using rows admitted through the real API.
            database.update("""
                    INSERT INTO economic_facts (tenant_id,source,event_type,source_record_id,event_id)
                    SELECT tenant_id,source,event_type,source_record_id,event_id FROM source_events
                    """);
            try (var owner = DriverManager.getConnection(url, "verity_owner", OWNER_PASSWORD);
                 var sql = owner.createStatement()) {
                sql.execute("UPDATE work_items SET status='DONE', completed_at=clock_timestamp()");
            }
            for (int revision = 0; revision < 2; revision++) {
                long decision = database.queryForObject("""
                        INSERT INTO payout_decisions (tenant_id,payout_ref,status,details)
                        SELECT tenant_id,payout_ref,'MATCHED',jsonb_build_object('ruleVersion',1,'allocatedEventIds',
                            jsonb_agg(event_id ORDER BY event_id) FILTER (WHERE event_type<>'PAYOUT_DECLARED'))
                        FROM source_events GROUP BY tenant_id,payout_ref RETURNING decision_id
                        """, Long.class);
                database.update("""
                        INSERT INTO payout_evidence (tenant_id,payout_ref,decision_id,event_id)
                        SELECT tenant_id,payout_ref,?,event_id FROM source_events
                        """, decision);
                database.update("""
                        INSERT INTO payout_allocations (tenant_id,payout_ref,decision_id,event_id,amount_minor,event_type)
                        SELECT tenant_id,payout_ref,?,event_id,amount_minor,event_type FROM source_events
                        WHERE event_type<>'PAYOUT_DECLARED'
                        """, decision);
            }
            assertThat(Flyway.configure().dataSource(url, "verity_owner", OWNER_PASSWORD).load().migrate().migrationsExecuted)
                    .isEqualTo(SCHEMA_VERSION - 12);
            assertThat(database.queryForObject("SELECT count(*) FROM payout_allocations", Long.class)).isEqualTo(4);
            assertThat(database.queryForObject("SELECT count(*) FROM payout_movement_ownership", Long.class)).isEqualTo(2);
            assertThat(database.queryForObject("""
                    SELECT min(automatic_decision_id)=(SELECT max(decision_id) FROM payout_decisions)
                    FROM payout_movement_ownership
                    """, Boolean.class)).isTrue();
            String path = "/api/v1/payouts/" + payout + "/recommendations";
            String anchor = database.queryForObject("""
                    SELECT event_id::text FROM source_events WHERE event_type='PAYOUT_DECLARED'
                    """, String.class);
            String id = UUID.randomUUID().toString();
            var proposal = requestAt(localPort, "POST", path, "analyst:" + ANALYST_PASSWORD,
                    recommendation(id, anchor).toString(), null);
            assertThat(proposal.statusCode()).as(proposal.body()).isEqualTo(200);
            var stored = JSON.readTree(proposal.body());
            assertThat(stored.path("outcome").path("status").asString()).isEqualTo("UNIQUE");
            var competing = requestAt(localPort, "POST", path + "/" + id + "/approval",
                    "reviewer:" + REVIEWER_PASSWORD, approvalRequest(stored), null);
            assertThat(competing.statusCode()).as(competing.body()).isEqualTo(409);
            assertThat(database.queryForObject("SELECT count(*) FROM payout_recommendation_approvals", Long.class)).isZero();
            assertThat(database.queryForObject("SELECT count(*) FROM payout_movement_ownership", Long.class)).isEqualTo(2);
        }
    }

    private static tools.jackson.databind.node.ObjectNode recommendation(String id, String anchor) {
        return JSON.createObjectNode().put("recommendationId", id).put("anchorId", anchor)
                .put("expectedRuleVersion", 1).put("candidateLimit", 6)
                .put("amountToleranceMinor", 0).put("timeToleranceMinutes", 0);
    }

    @Test
    void secondTenantIngestorIsBoundToItsOwnTenant() throws Exception {
        String first = event("second-auth-cap", "second-auth-cap", "CAPTURE", "second-auth-pay", null, null, 37);
        String second = first.replace(TENANT, "demo-merchant-02");
        String login = "ingestor-two:" + SECOND_INGEST;
        assertThat(request("POST", "/api/v1/events", login, first).statusCode()).isEqualTo(403);
        assertThat(request("POST", "/api/v1/events", "ingestor:" + INGEST, second).statusCode()).isEqualTo(403);
        var accepted = request("POST", "/api/v1/events", login, second);
        assertThat(accepted.statusCode()).as(accepted.body()).isEqualTo(202);
        String id = JSON.readTree(accepted.body()).path("eventId").asString();
        assertThat(request("GET", "/api/v1/events/" + id, "auditor:" + AUDIT, null).statusCode()).isEqualTo(404);
        assertThat(request("GET", "/api/v1/events/" + id, "auditor-two:" + SECOND, null).statusCode()).isEqualTo(200);
        drain();
    }

    @Test
    void distinctEconomicEffectsAndWorkedBalances() throws Exception {
        ingest(event("worked-cap", "worked-cap", "CAPTURE", "worked-pay", "worked-payout", null, 100_000), 202);
        ingest(event("worked-fee", "worked-fee", "PROCESSING_FEE", "worked-pay", "worked-payout", "worked-cap", 2000), 202);
        ingest(event("worked-bank", "worked-bank", "BANK_SETTLEMENT", null, "worked-payout", null, 98_000), 202);
        var duplicate = ingest(event("worked-new-transport", "worked-cap", "CAPTURE", "worked-pay", "worked-payout", null, 100_000), 202);
        var conflict = ingest(event("worked-bad-transport", "worked-cap", "CAPTURE", "worked-pay", "worked-payout", null, 90_000), 202);
        drain();
        assertThat(reason(duplicate)).isEqualTo("DUPLICATE_ECONOMIC_EFFECT");
        assertThat(reason(conflict)).isEqualTo("ECONOMIC_CONFLICT");
        assertThat(jdbc.queryForObject("""
                SELECT count(*) FROM journals j JOIN source_events e USING (tenant_id,event_id)
                WHERE e.payout_ref='worked-payout'
                """, Long.class)).isEqualTo(3);
        assertThat(balance("worked-payout", "PROCESSOR_RECEIVABLE")).isEqualByComparingTo("0");
        assertThat(balance("worked-payout", "BANK_CASH")).isEqualByComparingTo("98000");
        assertThat(balance("worked-payout", "PROCESSING_FEE_EXPENSE")).isEqualByComparingTo("2000");
        ingest(event("worked-cap-two", "worked-cap-two", "CAPTURE", "worked-pay-two", null, null, 100_000), 202);
        drain();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM journals WHERE economic_effect_key='PROCESSOR:CAPTURE:worked-cap-two'",
                Long.class)).isEqualTo(1);
    }

    @Test
    void lateParentRefundCapAndLinkedReversals() throws Exception {
        var refund = ingest(event("refund-1", "refund-1", "REFUND", "reverse-pay", "rev-payout", "reverse-cap", 200), 202);
        drain();
        assertThat(receipt(refund).path("processingStatus").asString()).isEqualTo("WAITING");
        ingest(event("reverse-cap", "reverse-cap", "CAPTURE", "reverse-pay", "rev-payout", null, 1000), 202);
        drain();
        assertThat(receipt(refund).path("processingStatus").asString()).isEqualTo("DONE");
        var excessive = ingest(event("refund-2", "refund-2", "REFUND", "reverse-pay", "rev-payout", "reverse-cap", 801), 202);
        ingest(event("cb-1", "cb-1", "CHARGEBACK_DEBIT", "reverse-pay", "rev-payout", "reverse-cap", 90), 202);
        ingest(event("cb-2", "cb-2", "CHARGEBACK_REVERSAL", "reverse-pay", "rev-payout", "cb-1", 90), 202);
        ingest(event("rev-bank", "rev-bank", "BANK_SETTLEMENT", null, "rev-payout", null, 800), 202);
        ingest(event("rev-bank-back", "rev-bank-back", "BANK_REVERSAL", null, "rev-payout", "rev-bank", -800), 202);
        drain();
        assertThat(reason(excessive)).isEqualTo("INVALID_LIFECYCLE");
        assertThat(balance("rev-payout", "PROCESSOR_RECEIVABLE")).isEqualByComparingTo("800");
        assertThat(balance("rev-payout", "BANK_CASH")).isEqualByComparingTo("0");
        assertThat(balance("rev-payout", "CHARGEBACK_EXPENSE")).isEqualByComparingTo("0");
        assertThat(balance("rev-payout", "SALES_RETURNS")).isEqualByComparingTo("200");
        assertThat(jdbc.queryForList("""
                SELECT reversal.economic_effect_key || ' -> ' || original.economic_effect_key
                FROM journals reversal JOIN journals original
                  ON reversal.tenant_id=original.tenant_id AND reversal.reversal_of=original.journal_id
                WHERE reversal.tenant_id=? AND original.economic_effect_key IN
                    ('BANK:BANK_SETTLEMENT:rev-bank','PROCESSOR:CHARGEBACK_DEBIT:cb-1')
                """, String.class, TENANT)).containsExactlyInAnyOrder(
                        "BANK:BANK_REVERSAL:rev-bank-back -> BANK:BANK_SETTLEMENT:rev-bank",
                        "PROCESSOR:CHARGEBACK_REVERSAL:cb-2 -> PROCESSOR:CHARGEBACK_DEBIT:cb-1");
    }

    @Test
    void versionedPayoutPolicyRequiresPreviewAndReplaysHistoricalEvidence() throws Exception {
        String url = freshDatabase();
        try (var policyApi = api(url)) {
            int policyPort = ((WebServerApplicationContext) policyApi).getWebServer().getPort();
            var localWorker = policyApi.getBean(LedgerWorker.class);
            String admin = "administrator:" + ADMIN_PASSWORD;
            String auditor = "auditor:" + AUDIT;
            String root = "/api/v1/reconciliation";
            for (String body : policyPayout("policy-old")) {
                assertThat(requestAt(policyPort, "POST", "/api/v1/events", "ingestor:" + INGEST, body, null).statusCode()).isEqualTo(202);
            }
            drain(localWorker);
            String asOf = java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).toString();
            var draft = JSON.createObjectNode().put("expectedVersion", 1).put("maxBankCandidates", 1)
                    .put("payoutRef", "policy-old").put("asOf", asOf);
            String previewPath = root + "/payout-policies/preview";
            assertThat(requestAt(policyPort, "POST", previewPath, auditor, draft.toString(), null).statusCode()).isEqualTo(403);
            var invalid = draft.deepCopy().put("maxBankCandidates", 0);
            assertThat(requestAt(policyPort, "POST", previewPath, admin, invalid.toString(), null).statusCode()).isEqualTo(400);
            var unsupported = draft.deepCopy().put("matchStrategy", "AMOUNT_ONLY");
            assertThat(requestAt(policyPort, "POST", previewPath, admin, unsupported.toString(), null).statusCode()).isEqualTo(400);
            String repeated = "{\"maxBankCandidates\":2," + draft.toString().substring(1);
            assertThat(requestAt(policyPort, "POST", previewPath, admin, repeated, null).statusCode()).isEqualTo(400);
            assertThat(requestAt(policyPort, "POST", previewPath, admin, draft + " ".repeat(4096), null).statusCode()).isEqualTo(413);
            var preview = requestAt(policyPort, "POST", previewPath, admin, draft.toString(), null);
            assertThat(preview.statusCode()).as(preview.body()).isEqualTo(200);
            var proposal = JSON.readTree(preview.body());
            assertThat(proposal.path("decision").path("status").asString()).isEqualTo("AMBIGUOUS");
            assertThat(proposal.path("decision").path("allocatedEventIds").size()).isZero();
            String publishPath = root + "/payout-policies";
            var publication = JSON.createObjectNode().put("previewDigest", "0".repeat(64));
            publication.set("draft", draft);
            assertThat(requestAt(policyPort, "POST", publishPath, admin, publication.toString(), null).statusCode()).isEqualTo(409);
            publication.put("previewDigest", proposal.path("digest").asString());
            try (var racers = Executors.newFixedThreadPool(2)) {
                var first = racers.submit(() -> requestAt(policyPort, "POST", publishPath, admin, publication.toString(), null).statusCode());
                var second = racers.submit(() -> requestAt(policyPort, "POST", publishPath, admin, publication.toString(), null).statusCode());
                assertThat(List.of(first.get(10, TimeUnit.SECONDS), second.get(10, TimeUnit.SECONDS)))
                        .containsExactlyInAnyOrder(201, 409);
            }
            assertThat(requestAt(policyPort, "GET", publishPath + "/2", "auditor-two:" + SECOND, null, null).statusCode()).isEqualTo(404);
            String replay = root + "/payout-replay?payoutRef=policy-old&asOf=" + asOf + "&version=";
            var old = requestAt(policyPort, "GET", replay + "1", auditor, null, null);
            assertThat(old.statusCode()).as(old.body()).isEqualTo(200);
            assertThat(JSON.readTree(old.body()).path("status").asString()).isEqualTo("MATCHED");
            var newReplay = requestAt(policyPort, "GET", replay + "2", auditor, null, null);
            assertThat(newReplay.statusCode()).as(newReplay.body()).isEqualTo(200);
            assertThat(JSON.readTree(newReplay.body())).isEqualTo(proposal.path("decision"));
            assertThat(requestAt(policyPort, "GET", replay + "1", "auditor-two:" + SECOND, null, null).statusCode()).isEqualTo(404);
            assertThat(requestAt(policyPort, "GET", replay + "1", "ingestor:" + INGEST, null, null).statusCode()).isEqualTo(403);
            assertThat(requestAt(policyPort, "POST", "/api/v1/events", "ingestor:" + INGEST,
                    event("policy-late", "policy-late", "BANK_SETTLEMENT", null, "policy-old", null, 2), null).statusCode())
                    .isEqualTo(202);
            drain(localWorker);
            assertThat(requestAt(policyPort, "GET", replay + "1", auditor, null, null).body()).isEqualTo(old.body());
            var decision = requestAt(policyPort, "GET", "/api/v1/payouts/policy-old", auditor, null, null);
            assertThat(JSON.readTree(decision.body()).path("ruleVersion").asInt()).isEqualTo(2);
            assertThat(JSON.readTree(decision.body()).path("allocatedEventIds").size()).isZero();
            try (var conn = DriverManager.getConnection(url, "verity_runtime", RUNTIME_PASSWORD);
                 var statement = conn.createStatement()) {
                assertThatThrownBy(() -> statement.executeUpdate("UPDATE payout_policies SET max_bank_candidates=2 WHERE version=2"))
                        .isInstanceOf(SQLException.class).hasMessageContaining("permission denied");
                assertThatThrownBy(() -> statement.executeUpdate("DELETE FROM payout_policies WHERE version=2"))
                        .isInstanceOf(SQLException.class).hasMessageContaining("permission denied");
                try (var rows = statement.executeQuery("""
                        SELECT array_agg(DISTINCT rule_version ORDER BY rule_version)
                        FROM payout_decisions WHERE payout_ref='policy-old'
                        """)) {
                    assertThat(rows.next()).isTrue();
                    assertThat(rows.getString(1)).isEqualTo("{1,2}");
                }
            }
        }
    }

    private static List<String> policyPayout(String ref) {
        return List.of(event(ref + "-cap", ref + "-cap", "CAPTURE", ref + "-pay", ref, null, 100),
                event(ref + "-declared", ref + "-declared", "PAYOUT_DECLARED", null, ref, null, 100),
                event(ref + "-bank-a", ref + "-bank-a", "BANK_SETTLEMENT", null, ref, ref + "-declared", 40),
                event(ref + "-bank-b", ref + "-bank-b", "BANK_SETTLEMENT", null, ref, ref + "-declared", 60));
    }

    @Test
    void shortfallApprovalIsAtomicProtectedAndReplayable() throws Exception {
        String url = freshDatabase(10);
        assertThat(Flyway.configure().dataSource(url, "verity_owner", OWNER_PASSWORD).load().migrate().migrationsExecuted)
                .isEqualTo(SCHEMA_VERSION - 10);
        try (var adjustmentApi = api(url)) {
            int apiPort = ((WebServerApplicationContext) adjustmentApi).getWebServer().getPort();
            var localJdbc = adjustmentApi.getBean(JdbcTemplate.class);
            var localWorker = adjustmentApi.getBean(LedgerWorker.class);
            String payout = "adjustment-payout";
            String journalsPath = "/api/v1/ledger/journals";
            String path = "/api/v1/payouts/" + payout + "/resolutions";
            String analyst = "analyst:" + ANALYST_PASSWORD;
            String reviewer = "reviewer:" + REVIEWER_PASSWORD;
            String auditor = "auditor:" + AUDIT;
            String ingestor = "ingestor:" + INGEST;
            String cap = event("adjust-cap", "adjust-cap", "CAPTURE", "adjust-pay", payout, null, 100);
            String declared = event("adjust-decl", "adjust-decl", "PAYOUT_DECLARED", null, payout, null, 100);
            String bank = event("adjust-bank", "adjust-bank", "BANK_SETTLEMENT", null, payout, null, 90);
            String bankId = null;
            String capId = null;
            for (String body : List.of(cap, declared, bank)) {
                var receipt = requestAt(apiPort, "POST", "/api/v1/events", ingestor, body, null);
                assertThat(receipt.statusCode()).isEqualTo(202);
                bankId = JSON.readTree(receipt.body()).path("eventId").asString();
                if (body.equals(cap)) {
                    capId = bankId;
                }
            }
            drain(localWorker);
            long version = localJdbc.queryForObject("""
                    SELECT max(decision_id) FROM payout_decisions WHERE payout_ref='adjustment-payout'
                    """, Long.class);
            UUID id = UUID.randomUUID();
            var proposal = JSON.createObjectNode().put("proposalId", id.toString()).put("expectedVersion", version)
                    .put("evidenceEventId", capId).put("reason", "Bank verified final partial settlement")
                    .put("writeOffShortfall", true);
            assertThat(requestAt(apiPort, "POST", path, analyst, proposal.toString(), null).statusCode()).isEqualTo(409);
            proposal.put("evidenceEventId", bankId);
            assertThat(requestAt(apiPort, "POST", path, reviewer, proposal.toString(), null).statusCode()).isEqualTo(403);
            var proposed = requestAt(apiPort, "POST", path, analyst, proposal.toString(), null);
            assertThat(proposed.statusCode()).as(proposed.body()).isEqualTo(200);
            assertThat(JSON.readTree(proposed.body()).path("shortfallMinor").asInt()).isEqualTo(10);
            String originalReview = path + "/" + id + "/review";
            String originalApproval = review(version, "APPROVED");
            assertThat(requestAt(apiPort, "POST", originalReview, analyst, originalApproval, null).statusCode()).isEqualTo(403);
            assertThat(requestAt(apiPort, "POST", originalReview, "auditor-two:" + SECOND, originalApproval, null).statusCode()).isEqualTo(403);
            var closure = requestAt(apiPort, "POST", "/api/v1/events", ingestor,
                    event("adjust-closure", "adjust-closure", "SOURCE_WINDOW_CLOSED", null, payout, null, 0), null);
            assertThat(closure.statusCode()).isEqualTo(202);
            assertThat(requestAt(apiPort, "POST", originalReview, reviewer, originalApproval, null).statusCode())
                    .isEqualTo(409);
            drain(localWorker);
            long renewed = localJdbc.queryForObject("""
                    SELECT max(decision_id) FROM payout_decisions WHERE payout_ref='adjustment-payout'
                    """, Long.class);
            assertThat(renewed).isGreaterThan(version);
            assertThat(requestAt(apiPort, "POST", originalReview, reviewer, originalApproval, null).statusCode())
                    .isEqualTo(409);
            UUID renewedId = UUID.randomUUID();
            proposal.put("proposalId", renewedId.toString()).put("expectedVersion", renewed);
            assertThat(requestAt(apiPort, "POST", path, analyst, proposal.toString(), null).statusCode()).isEqualTo(200);
            String reviewPath = path + "/" + renewedId + "/review";
            String approval = review(renewed, "APPROVED");

            try (var owner = DriverManager.getConnection(url, "verity_owner", OWNER_PASSWORD);
                 var statement = owner.createStatement()) {
                statement.execute("""
                        CREATE FUNCTION fail_shortfall_line() RETURNS trigger LANGUAGE plpgsql AS $$
                        BEGIN
                            IF NEW.account_code='SETTLEMENT_SHORTFALL_EXPENSE' THEN
                                RAISE EXCEPTION 'simulated posting failure' USING ERRCODE='23514';
                            END IF;
                            RETURN NEW;
                        END $$;
                        CREATE TRIGGER fail_shortfall_line BEFORE INSERT ON journal_lines
                            FOR EACH ROW EXECUTE FUNCTION fail_shortfall_line();
                        """);
                assertThat(requestAt(apiPort, "POST", reviewPath, reviewer, approval, null).statusCode()).isEqualTo(409);
                assertThat(localJdbc.queryForObject("SELECT count(*) FROM payout_resolution_reviews", Long.class)).isZero();
                assertThat(localJdbc.queryForObject("SELECT count(*) FROM payout_shortfall_adjustments", Long.class)).isZero();
                assertThat(localJdbc.queryForObject("SELECT count(*) FROM journals", Long.class)).isEqualTo(2);
                statement.execute("DROP TRIGGER fail_shortfall_line ON journal_lines");
            }

            try (var racers = Executors.newFixedThreadPool(2)) {
                var first = racers.submit(() -> requestAt(apiPort, "POST", reviewPath, reviewer, approval, null));
                var second = racers.submit(() -> requestAt(apiPort, "POST", reviewPath, reviewer, approval, null));
                var accepted = first.get(10, TimeUnit.SECONDS);
                var replay = second.get(10, TimeUnit.SECONDS);
                assertThat(accepted.statusCode()).as(accepted.body()).isEqualTo(200);
                assertThat(replay.statusCode()).as(replay.body()).isEqualTo(200);
                assertThat(replay.body()).isEqualTo(accepted.body());
                assertThat(JSON.readTree(replay.body()).path("adjustmentJournalId").asString()).isNotBlank();
            }
            assertThat(localJdbc.queryForList("""
                    SELECT account_code || ':' || sum(CASE side WHEN 'DEBIT' THEN amount_minor ELSE -amount_minor END)
                    FROM journal_lines GROUP BY account_code ORDER BY account_code
                    """, String.class)).containsExactly("BANK_CASH:90", "PROCESSOR_RECEIVABLE:0",
                            "SALES_REVENUE:-100", "SETTLEMENT_SHORTFALL_EXPENSE:10");
            assertThat(localJdbc.queryForObject("SELECT count(*) FROM payout_shortfall_adjustments", Long.class)).isEqualTo(1);
            assertThat(requestAt(apiPort, "GET", journalsPath, "auditor-two:" + SECOND, null, null).body()).isEqualTo("[]");
            assertThat(requestAt(apiPort, "GET", journalsPath, auditor, null, null).body()).contains("PAYOUT_SHORTFALL:" + payout);
            try (var restricted = DriverManager.getConnection(url, "verity_runtime", RUNTIME_PASSWORD);
                 var statement = restricted.createStatement()) {
                assertThatThrownBy(() -> statement.executeUpdate("DELETE FROM payout_shortfall_adjustments"))
                        .isInstanceOf(SQLException.class).hasMessageContaining("permission denied");
                assertThatThrownBy(() -> statement.executeUpdate("INSERT INTO journals(adjustment_id) VALUES (gen_random_uuid())"))
                        .isInstanceOf(SQLException.class).hasMessageContaining("permission denied");
            }
            var newReceipt = requestAt(apiPort, "POST", "/api/v1/events", ingestor,
                    event("adjust-late", "adjust-late", "BANK_SETTLEMENT", null, payout, null, 10), null);
            assertThat(newReceipt.statusCode()).isEqualTo(202);
            drain(localWorker);
            assertThat(localJdbc.queryForObject("SELECT count(*) FROM payout_shortfall_adjustments", Long.class)).isEqualTo(1);
            String reversalPath = "/api/v1/payouts/" + payout + "/shortfall-reversals";
            UUID original = localJdbc.queryForObject("SELECT journal_id FROM journals WHERE adjustment_id IS NOT NULL", UUID.class);
            var reversalDraft = JSON.createObjectNode().put("originalJournalId", original.toString())
                    .put("evidenceId", JSON.readTree(newReceipt.body()).path("eventId").asString())
                    .put("policyVersion", 1).put("reason", "Later settlement refunded the shortfall");
            var reversalIds = List.of(UUID.randomUUID(), UUID.randomUUID());
            for (var reversalId : reversalIds) {
                var result = requestAt(apiPort, "POST", reversalPath, analyst,
                        reversalDraft.deepCopy().put("proposalId", reversalId.toString()).toString(), null);
                assertThat(result.statusCode()).as(result.body()).isEqualTo(200);
            }
            String firstReversal = reversalPath + "/" + reversalIds.getFirst() + "/approve";
            String otherReversal = reversalPath + "/" + reversalIds.getLast() + "/approve";
            String reversalReview = "{\"reason\":\"Confirmed late settlement and original write-off\"}";
            assertThat(requestAt(apiPort, "POST", firstReversal, analyst, reversalReview, null).statusCode()).isEqualTo(403);
            assertThat(requestAt(apiPort, "GET", reversalPath + "/" + reversalIds.getFirst(),
                    "auditor-two:" + SECOND, null, null).statusCode()).isEqualTo(404);
            try (var owner = DriverManager.getConnection(url, "verity_owner", OWNER_PASSWORD);
                 var sql = owner.createStatement()) {
                sql.execute("CREATE TRIGGER fail_reversing_line BEFORE INSERT ON journal_lines FOR EACH ROW EXECUTE FUNCTION fail_shortfall_line()");
                assertThat(requestAt(apiPort, "POST", firstReversal, reviewer, reversalReview, null).statusCode()).isEqualTo(409);
                assertThat(localJdbc.queryForObject("SELECT count(*) FROM shortfall_reversal_approvals", Long.class)).isZero();
                assertThat(localJdbc.queryForObject("SELECT count(*) FROM journals WHERE reversal_of=?", Long.class, original)).isZero();
                sql.execute("DROP TRIGGER fail_reversing_line ON journal_lines");
            }
            try (var racers = Executors.newFixedThreadPool(2)) {
                var a = racers.submit(() -> requestAt(apiPort, "POST", firstReversal, reviewer, reversalReview, null));
                var b = racers.submit(() -> requestAt(apiPort, "POST", otherReversal, reviewer, reversalReview, null));
                var results = List.of(a.get(10, TimeUnit.SECONDS), b.get(10, TimeUnit.SECONDS));
                assertThat(results).extracting(HttpResponse::statusCode).containsExactlyInAnyOrder(200, 409);
                int winning = results.getFirst().statusCode() == 200 ? 0 : 1;
                assertThat(requestAt(apiPort, "POST", winning == 0 ? firstReversal : otherReversal,
                        reviewer, reversalReview, null).body()).isEqualTo(results.get(winning).body());
            }
            var reversingLines = localJdbc.queryForList("""
                    SELECT l.account_code || ':' || l.side || ':' || l.amount_minor FROM journals j
                    JOIN journal_lines l USING (tenant_id,journal_id) WHERE j.reversal_of=? ORDER BY l.line_no
                    """, String.class, original);
            assertThat(reversingLines).containsExactly("PROCESSOR_RECEIVABLE:DEBIT:10", "SETTLEMENT_SHORTFALL_EXPENSE:CREDIT:10");
            var finalBalances = localJdbc.queryForList("""
                    SELECT account_code || ':' || sum(CASE side WHEN 'DEBIT' THEN amount_minor ELSE -amount_minor END)
                    FROM journal_lines GROUP BY account_code ORDER BY account_code
                    """, String.class);
            assertThat(finalBalances).containsExactly("BANK_CASH:100", "PROCESSOR_RECEIVABLE:0",
                            "SALES_REVENUE:-100", "SETTLEMENT_SHORTFALL_EXPENSE:0");
            java.nio.file.Files.writeString(Path.of("target", "shortfall-reversal-fixture.json"),
                    JSON.writeValueAsString(java.util.Map.of("reversal", reversingLines, "balances", finalBalances,
                            "originalJournalId", original.toString(),
                            "reversalOf", localJdbc.queryForObject(
                                    "SELECT reversal_of::text FROM journals WHERE reversal_of IS NOT NULL", String.class))));
        }
    }

    @Test
    void payoutResolutionRequiresDistinctReviewerAndCurrentCaseVersion() throws Exception {
        String url = freshDatabase();
        try (var reviewApi = api(url)) {
            int reviewPort = ((WebServerApplicationContext) reviewApi).getWebServer().getPort();
            var localWorker = reviewApi.getBean(LedgerWorker.class);
            var localJdbc = reviewApi.getBean(JdbcTemplate.class);
            String analyst = "analyst:" + ANALYST_PASSWORD;
            String reviewer = "reviewer:" + REVIEWER_PASSWORD;
            String auditor = "auditor:" + AUDIT;
            String path = "/api/v1/payouts/review-payout/resolutions";
            var openingEvents = List.of(
                    event("review-cap", "review-cap", "CAPTURE", "review-pay", "review-payout", null, 100),
                    event("review-decl", "review-decl", "PAYOUT_DECLARED", null, "review-payout", null, 100),
                    event("review-bank", "review-bank", "BANK_SETTLEMENT", null, "review-payout", null, 90));
            UUID bankId = null;
            for (String body : openingEvents) {
                var receipt = requestAt(reviewPort, "POST", "/api/v1/events", "ingestor:" + INGEST, body, null);
                assertThat(receipt.statusCode()).isEqualTo(202);
                bankId = UUID.fromString(JSON.readTree(receipt.body()).path("eventId").asString());
            }
            drain(localWorker);
            long oldVersion = payoutCaseHead(reviewPort, auditor).path("version").asLong();
            UUID stale = UUID.randomUUID();
            String proposal = proposal(stale, oldVersion, bankId);
            assertThat(requestAt(reviewPort, "POST", path, reviewer, proposal, null).statusCode()).isEqualTo(403);
            assertThat(requestAt(reviewPort, "POST", path, auditor, proposal, null).statusCode()).isEqualTo(403);
            assertThat(requestAt(reviewPort, "POST", path, analyst, proposal(stale, oldVersion, UUID.randomUUID()), null)
                    .statusCode()).isEqualTo(409);
            var created = requestAt(reviewPort, "POST", path, analyst, proposal, null);
            assertThat(created.statusCode()).as(created.body()).isEqualTo(200);
            assertThat(requestAt(reviewPort, "POST", path, analyst, proposal, null).body()).isEqualTo(created.body());
            assertThat(requestAt(reviewPort, "POST", path + "/" + stale + "/review", analyst,
                    review(oldVersion, "APPROVED"), null).statusCode()).isEqualTo(403);

            appendReviewSettlement(reviewPort, "review-late", 3);
            drain(localWorker);
            long currentVersion = payoutCaseHead(reviewPort, auditor).path("version").asLong();
            assertThat(currentVersion).isGreaterThan(oldVersion);
            assertThat(requestAt(reviewPort, "POST", path + "/" + stale + "/review", reviewer,
                    review(oldVersion, "APPROVED"), null).statusCode()).isEqualTo(409);
            UUID rejected = UUID.randomUUID();
            UUID first = UUID.randomUUID();
            UUID second = UUID.randomUUID();
            for (UUID id : List.of(rejected, first, second)) {
                assertThat(requestAt(reviewPort, "POST", path, analyst, proposal(id, currentVersion, bankId), null)
                        .statusCode()).isEqualTo(200);
            }
            assertThat(requestAt(reviewPort, "POST", path + "/" + rejected + "/review", reviewer,
                    review(currentVersion, "REJECTED"), null).statusCode()).isEqualTo(200);
            assertThat(payoutCaseHead(reviewPort, auditor).path("caseStatus").asString()).isEqualTo("OPEN");
            long journalsBefore = localJdbc.queryForObject("SELECT count(*) FROM journals", Long.class);
            UUID approved;
            try (var racers = Executors.newFixedThreadPool(2)) {
                var a = racers.submit(() -> requestAt(reviewPort, "POST", path + "/" + first + "/review", reviewer,
                        review(currentVersion, "APPROVED"), null).statusCode());
                var b = racers.submit(() -> requestAt(reviewPort, "POST", path + "/" + second + "/review", reviewer,
                        review(currentVersion, "APPROVED"), null).statusCode());
                int aStatus = a.get(10, TimeUnit.SECONDS);
                assertThat(List.of(aStatus, b.get(10, TimeUnit.SECONDS))).containsExactlyInAnyOrder(200, 409);
                approved = aStatus == 200 ? first : second;
            }
            assertThat(requestAt(reviewPort, "POST", path + "/" + approved + "/review", reviewer,
                    review(currentVersion, "APPROVED"), null).statusCode()).isEqualTo(200);
            assertThat(requestAt(reviewPort, "GET", path, "auditor-two:" + SECOND, null, null).body()).isEqualTo("[]");
            assertThat(payoutCaseHead(reviewPort, auditor).path("caseStatus").asString()).isEqualTo("MANUALLY_RESOLVED");
            var listed = requestAt(reviewPort, "GET", "/api/v1/cases?status=MANUALLY_RESOLVED", auditor, null, null);
            assertThat(JSON.readTree(listed.body()).get(0).path("caseId").asString()).isEqualTo("review-payout");
            assertThat(localJdbc.queryForObject("SELECT count(*) FROM journals", Long.class)).isEqualTo(journalsBefore);
            appendReviewSettlement(reviewPort, "review-reopen", 7);
            drain(localWorker);
            assertThat(payoutCaseHead(reviewPort, auditor).path("caseStatus").asString()).isEqualTo("OPEN");
            var history = JSON.readTree(requestAt(reviewPort, "GET", path, auditor, null, null).body());
            assertThat(history.size()).isEqualTo(4);
            assertThat(localJdbc.queryForObject("SELECT count(*) FROM payout_resolution_reviews WHERE verdict='APPROVED'",
                    Long.class)).isEqualTo(1);
            try (var conn = DriverManager.getConnection(url, "verity_runtime", RUNTIME_PASSWORD);
                 var statement = conn.createStatement()) {
                assertThatThrownBy(() -> statement.executeUpdate("DELETE FROM payout_resolution_reviews"))
                        .isInstanceOf(SQLException.class).hasMessageContaining("permission denied");
                assertThatThrownBy(() -> statement.executeUpdate("UPDATE payout_resolution_proposals SET reason='changed'"))
                        .isInstanceOf(SQLException.class).hasMessageContaining("permission denied");
            }
        }
    }

    private static JsonNode payoutCaseHead(int reviewPort, String auditor) throws Exception {
        var response = requestAt(reviewPort, "GET", "/api/v1/cases/review-payout", auditor, null, null);
        assertThat(response.statusCode()).as(response.body()).isEqualTo(200);
        var history = JSON.readTree(response.body()).path("history");
        return history.get(history.size() - 1);
    }

    private static String proposal(UUID proposal, long version, UUID evidence) {
        return JSON.createObjectNode().put("proposalId", proposal.toString()).put("expectedVersion", version)
                .put("evidenceEventId", evidence.toString()).put("reason", "Confirmed separately by bank").toString();
    }

    private static String review(long version, String verdict) {
        return JSON.createObjectNode().put("expectedVersion", version).put("verdict", verdict)
                .put("reason", "Compared evidence and bank confirmation").toString();
    }

    private static void appendReviewSettlement(int reviewPort, String id, int amount) throws Exception {
        var response = requestAt(reviewPort, "POST", "/api/v1/events", "ingestor:" + INGEST,
                event(id, id, "BANK_SETTLEMENT", null, "review-payout", null, amount), null);
        assertThat(response.statusCode()).as(response.body()).isEqualTo(202);
    }

    @Test
    void anotherTenantCanPostWhileTheFirstTenantIsLocked() throws Exception {
        String url = freshDatabase();
        try (var tenantApi = api(url);
             var blocker = DriverManager.getConnection(url, "verity_owner", OWNER_PASSWORD);
             var lock = blocker.createStatement();
             var contender = Executors.newSingleThreadExecutor()) {
            var codec = tenantApi.getBean(EventCodec.class);
            var receipts = tenantApi.getBean(Receipts.class);
            var localWorker = tenantApi.getBean(LedgerWorker.class);
            var localJdbc = tenantApi.getBean(JdbcTemplate.class);
            String first = event("isolation-cap", "isolation-cap", "CAPTURE", "same-pay", "same-payout", null, 100);
            for (String body : List.of(first, first.replace("demo-merchant-01", "demo-merchant-02").replace("100", "200"))) {
                byte[] raw = body.getBytes(StandardCharsets.UTF_8);
                assertThat(receipts.accept(codec.decode(raw), raw, "fixture-ingestor", UUID.randomUUID()).disposition())
                        .isEqualTo("ACCEPTED");
            }
            lock.execute("SELECT pg_advisory_lock(hashtextextended('demo-merchant-01', 923732))");
            var firstWorker = contender.submit(localWorker::processOne);
            try {
                await(Duration.ofSeconds(1), () -> localJdbc.queryForObject("""
                        SELECT EXISTS (SELECT 1 FROM pg_stat_activity
                            WHERE datname=current_database() AND wait_event='advisory')
                        """, Boolean.class));
                assertThat(localWorker.processOne()).isTrue();
                assertThat(localJdbc.queryForList("SELECT tenant_id FROM journals", String.class))
                        .containsExactly("demo-merchant-02");
            } finally {
                lock.execute("SELECT pg_advisory_unlock(hashtextextended('demo-merchant-01', 923732))");
            }
            assertThat(firstWorker.get(10, TimeUnit.SECONDS)).isTrue();
            assertThat(localJdbc.queryForList("""
                    SELECT l.tenant_id || ':' || l.amount_minor FROM journal_lines l
                    WHERE l.account_code='PROCESSOR_RECEIVABLE' ORDER BY l.tenant_id
                    """, String.class)).containsExactly("demo-merchant-01:100", "demo-merchant-02:200");
        }
    }

    @Test
    void competingWorkersCannotExceedAParentCapture() throws Exception {
        ingest(event("cap-race-parent", "cap-race-parent", "CAPTURE", "cap-race-pay", "cap-race-payout", null, 100), 202);
        drain();
        String firstBody = event("cap-race-first", "cap-race-first", "REFUND", "cap-race-pay", "cap-race-payout", "cap-race-parent", 70);
        var first = ingest(firstBody, 202);
        var second = ingest(event("cap-race-second", "cap-race-second", "REFUND", "cap-race-pay", "cap-race-payout", "cap-race-parent", 70), 202);
        var start = new CountDownLatch(1);
        try (var pool = Executors.newFixedThreadPool(2)) {
            var workers = new java.util.ArrayList<java.util.concurrent.Future<Boolean>>();
            for (int i = 0; i < 2; i++) {
                workers.add(pool.submit(() -> {
                    start.await();
                    return worker.processOne();
                }));
            }
            start.countDown();
            for (var completion : workers) {
                assertThat(completion.get(10, TimeUnit.SECONDS)).isTrue();
            }
        }
        assertThat(List.of(receipt(first).path("processingStatus").asString(),
                receipt(second).path("processingStatus").asString())).containsExactlyInAnyOrder("DONE", "QUARANTINED");
        assertThat(balance("cap-race-payout", "SALES_RETURNS")).isEqualByComparingTo("70");
        assertThat(ingest(firstBody, 200).path("eventId")).isEqualTo(first.path("eventId"));
        ingest(event("cap-race-final", "cap-race-final", "REFUND", "cap-race-pay", "cap-race-payout", "cap-race-parent", 30), 202);
        drain();
        assertThat(balance("cap-race-payout", "SALES_RETURNS")).isEqualByComparingTo("100");
        assertThat(balance("cap-race-payout", "PROCESSOR_RECEIVABLE")).isEqualByComparingTo("0");
    }

    @Test
    void restrictedRuntimeCannotCommitPartialJournalOrEditPostedJournal() throws Exception {
        var pending = ingest(event("sql-cap", "sql-cap", "CAPTURE", "sql-pay", null, null, 77), 202);
        UUID id = UUID.fromString(pending.path("eventId").asString());
        UUID journal = UUID.randomUUID();
        try (var connection = DriverManager.getConnection(dbUrl, "verity_runtime", RUNTIME_PASSWORD)) {
            connection.setAutoCommit(false);
            try (var header = connection.prepareStatement("""
                    INSERT INTO journals (tenant_id,journal_id,economic_effect_key,currency,event_id,effective_at)
                    VALUES (?,?,?,'INR',?,now())
                    """); var line = connection.prepareStatement("""
                    INSERT INTO journal_lines VALUES (?,?,1,'PROCESSOR_RECEIVABLE','INR','DEBIT',77)
                    """)) {
                header.setString(1, TENANT);
                header.setObject(2, journal);
                header.setString(3, "sql-incomplete");
                header.setObject(4, id);
                header.executeUpdate();
                line.setString(1, TENANT);
                line.setObject(2, journal);
                line.executeUpdate();
                assertThatThrownBy(connection::commit).isInstanceOfSatisfying(SQLException.class,
                        ex -> assertThat(ex.getSQLState()).isEqualTo("23514"));
                connection.rollback();
            }
        }
        assertThat(jdbc.queryForObject("SELECT count(*) FROM journals WHERE journal_id=?", Long.class, journal)).isZero();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM journal_lines WHERE journal_id=?", Long.class, journal)).isZero();
        drain();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM journal_lines l JOIN journals j USING (tenant_id,journal_id) WHERE j.event_id=?",
                Long.class, id)).isEqualTo(2);
        try (var connection = DriverManager.getConnection(dbUrl, "verity_runtime", RUNTIME_PASSWORD);
             var sql = connection.createStatement()) {
            for (String statement : new String[] {"UPDATE journals SET posted_at=now()", "DELETE FROM journal_lines",
                    "DELETE FROM source_events", "UPDATE audit_events SET actor='other'"}) {
                assertThatThrownBy(() -> sql.executeUpdate(statement)).isInstanceOfSatisfying(SQLException.class,
                        ex -> assertThat(ex.getSQLState()).isEqualTo("42501"));
            }
        }
    }

    @Test
    void concurrentIdenticalEventsHaveOneIdentityAndEffect() throws Exception {
        String body = event("concurrent-cap", "concurrent-cap", "CAPTURE", "concurrent-pay", null, null, 420);
        var start = new CountDownLatch(1);
        try (var pool = Executors.newFixedThreadPool(12)) {
            var futures = new java.util.ArrayList<java.util.concurrent.Future<HttpResponse<String>>>();
            for (int i = 0; i < 101; i++) {
                futures.add(pool.submit(() -> {
                    start.await();
                    return request("POST", "/api/v1/events", "ingestor:" + INGEST, body);
                }));
            }
            start.countDown();
            int accepted = 0;
            var ids = new java.util.HashSet<String>();
            for (var future : futures) {
                var response = future.get(45, TimeUnit.SECONDS);
                assertThat(response.statusCode()).isIn(200, 202);
                accepted += response.statusCode() == 202 ? 1 : 0;
                ids.add(JSON.readTree(response.body()).path("eventId").asString());
            }
            assertThat(accepted).isEqualTo(1);
            assertThat(ids).hasSize(1);
        }
        drain();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM journals WHERE economic_effect_key='PROCESSOR:CAPTURE:concurrent-cap'",
                Long.class)).isEqualTo(1);
    }

    @Test
    void concurrentConflictingReceiptsPreserveOneCanonicalPayload() throws Exception {
        String first = event("mutating-delivery", "mutating-cap", "CAPTURE", "mutating-pay", null, null, 812);
        String second = first.replace("812", "913");
        var start = new CountDownLatch(1);
        var responses = new java.util.ArrayList<HttpResponse<String>>();
        try (var pool = Executors.newFixedThreadPool(8)) {
            var calls = new java.util.ArrayList<java.util.concurrent.Future<HttpResponse<String>>>();
            for (int i = 0; i < 20; i++) {
                String payload = i % 2 == 0 ? first : second;
                calls.add(pool.submit(() -> {
                    start.await();
                    return request("POST", "/api/v1/events", "ingestor:" + INGEST, payload);
                }));
            }
            start.countDown();
            for (var call : calls) {
                responses.add(call.get(30, TimeUnit.SECONDS));
            }
        }
        assertThat(responses.stream().map(HttpResponse::statusCode).toList()).containsOnlyOnce(202);
        assertThat(responses.stream().filter(response -> response.statusCode() == 409).count()).isEqualTo(10);
        assertThat(responses.stream().filter(response -> response.statusCode() == 200).count()).isEqualTo(9);
        Long original = jdbc.queryForObject("""
                SELECT amount_minor FROM source_events WHERE source_event_id='mutating-delivery'
                """, Long.class);
        assertThat(original).isIn(812L, 913L);
        assertThat(jdbc.queryForObject("""
                SELECT count(*) FROM ingest_conflicts c JOIN source_events e USING (tenant_id,event_id)
                WHERE e.source_event_id='mutating-delivery'
                """, Long.class)).isEqualTo(1);
        drain();
        assertThat(jdbc.queryForList("""
                SELECT l.amount_minor FROM journals j JOIN journal_lines l USING (tenant_id,journal_id)
                WHERE j.economic_effect_key='PROCESSOR:CAPTURE:mutating-cap'
                """, Long.class)).containsExactlyInAnyOrder(original, original);
    }



    @Test
    void launchesPackagedWorkerAndProcessesDurableReceipt() throws Exception {
        var receipt = ingest(event("process-cap", "process-cap", "CAPTURE", "process-pay", null, null, 429), 202);
        var builder = new ProcessBuilder(Path.of(System.getProperty("java.home"), "bin", "java").toString(),
                "-jar", "target/verity-0.1.0-SNAPSHOT.jar", "--spring.profiles.active=worker",
                "--spring.datasource.url=" + dbUrl).redirectErrorStream(true)
                .redirectOutput(Path.of("target", "worker-it.log").toFile());
        builder.environment().put("VERITY_DB_PASSWORD", RUNTIME_PASSWORD);
        builder.environment().remove("VERITY_MIGRATION_PASSWORD");
        var process = builder.start();
        try {
            long deadline = System.nanoTime() + Duration.ofSeconds(25).toNanos();
            while (process.isAlive() && System.nanoTime() < deadline
                    && !"DONE".equals(receipt(receipt).path("processingStatus").asString())) {
                Thread.sleep(100);
            }
            assertThat(process.isAlive()).isTrue();
            assertThat(receipt(receipt).path("processingStatus").asString()).isEqualTo("DONE");
            assertThat(jdbc.queryForObject("SELECT count(*) FROM journals WHERE economic_effect_key='PROCESSOR:CAPTURE:process-cap'",
                    Long.class)).isEqualTo(1);
        } finally {
            process.destroy();
            if (!process.waitFor(5, TimeUnit.SECONDS)) {
                process.destroyForcibly().waitFor(5, TimeUnit.SECONDS);
            }
        }
    }


    @Test
    void exactReferencesRequireAgreementAndNeverMatchEqualAmountAlone() throws Exception {
        ingest(event("ex-order", "ex-order", "ORDER_CREATED", "exact", null, null, 1000), 202);
        ingest(event("ex-other", "ex-other", "CAPTURE", "other-payment", null, null, 1000), 202);
        drain();
        assertThat(view("payments/exact").path("status").asString()).isEqualTo("PENDING");
        ingest(event("ex-cap", "ex-cap", "CAPTURE", "exact", null, null, 900), 202);
        drain();
        assertThat(view("payments/exact").path("status").asString()).isEqualTo("AMOUNT_MISMATCH");
        assertThat(view("payments/exact").path("deltaMinor").asLong()).isEqualTo(-100);
        ingest(event("ex-ambiguous", "ex-ambiguous", "CAPTURE", "exact", null, null, 900), 202);
        drain();
        assertThat(view("payments/exact").path("status").asString()).isEqualTo("AMBIGUOUS");
    }


    @Test
    void v5UpgradeMaterializesLegacyPaymentEvidenceWithoutChangingReceipts() throws Exception {
        String legacyUrl = freshDatabase(5);
        UUID order = UUID.randomUUID();
        UUID capture = UUID.randomUUID();
        try (var connection = DriverManager.getConnection(legacyUrl, "verity_owner", OWNER_PASSWORD);
             var insert = connection.prepareStatement("""
                     INSERT INTO source_events (tenant_id,event_id,source,source_event_id,source_record_id,
                         schema_version,event_type,payment_ref,occurred_at,amount_minor,currency,canonical_payload,
                         canonical_bytes,raw_payload,payload_hash,order_ref)
                     VALUES (?,?,?,?,?,1,?,'legacy-payment',now(),?,'INR',?::jsonb,?,?,?,'legacy-order')
                     """); var finish = connection.prepareStatement("""
                     INSERT INTO work_items(tenant_id,event_id,status,completed_at) VALUES (?,?,'DONE',clock_timestamp())
                     """)) {
            for (var legacy : java.util.List.of(order, capture)) {
                boolean merchant = legacy.equals(order);
                String type = merchant ? "ORDER_CREATED" : "CAPTURE";
                String ref = merchant ? "legacy-order" : "legacy-capture";
                int amount = merchant ? 1500 : 1300;
                String body = event(ref, ref, type, "legacy-payment", null, null, amount);
                byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
                insert.setString(1, TENANT);
                insert.setObject(2, legacy);
                insert.setString(3, merchant ? "MERCHANT" : "PROCESSOR");
                insert.setString(4, ref);
                insert.setString(5, ref);
                insert.setString(6, type);
                insert.setInt(7, amount);
                insert.setString(8, body);
                insert.setBytes(9, bytes);
                insert.setBytes(10, bytes);
                insert.setString(11, java.util.HexFormat.of().formatHex(
                        java.security.MessageDigest.getInstance("SHA-256").digest(bytes)));
                insert.executeUpdate();
                finish.setString(1, TENANT);
                finish.setObject(2, legacy);
                finish.executeUpdate();
            }
        }
        assertThat(Flyway.configure().dataSource(legacyUrl, "verity_owner", OWNER_PASSWORD).load().migrate().migrationsExecuted)
                .isEqualTo(SCHEMA_VERSION - 5);
        int originalPort = port;
        try (var upgraded = api(legacyUrl)) {
            port = ((WebServerApplicationContext) upgraded).getWebServer().getPort();
            drain(upgraded.getBean(LedgerWorker.class));
            var history = view("cases/payment:legacy-payment").path("history");
            assertThat(history.size()).isEqualTo(1);
            assertThat(history.get(0).path("status").asString()).isEqualTo("AMOUNT_MISMATCH");
            assertThat(history.get(0).path("deltaMinor").asLong()).isEqualTo(-200);
            assertThat(history.get(0).path("sourceEvidence").size()).isEqualTo(2);
            assertThat(view("events/" + order).path("processingStatus").asString()).isEqualTo("DONE");
            assertThat(view("events/" + capture).path("processingStatus").asString()).isEqualTo("DONE");
        } finally {
            port = originalPort;
        }
    }


    @Test
    void paymentCaseHistoryTracksCutoffLateEvidenceAndAmbiguity() throws Exception {
        ingest(event("pc-order", "pc-order", "ORDER_CREATED", "case-test", null, null, 1500), 202);
        drain();
        assertThat(view("payments/case-test").path("status").asString()).isEqualTo("PENDING");
        assertThat(request("GET", "/api/v1/cases/payment:case-test", "auditor:" + AUDIT, null).statusCode()).isEqualTo(404);
        ingest(event("pc-close", "pc-close", "PROCESSOR_WINDOW_CLOSED", "case-test", null, null, 0), 202);
        drain();
        assertThat(view("payments/case-test").path("status").asString()).isEqualTo("MISSING_PROCESSOR");
        ingest(event("pc-cap", "pc-cap", "CAPTURE", "case-test", null, null, 1500), 202);
        drain();
        assertThat(view("payments/case-test").path("status").asString()).isEqualTo("MATCHED");
        ingest(event("pc-amb", "pc-amb", "CAPTURE", "case-test", null, null, 1500), 202);
        drain();
        var history = view("cases/payment:case-test").path("history");
        assertThat(history.size()).isEqualTo(3);
        assertThat(history.get(0).path("status").asString()).isEqualTo("MISSING_PROCESSOR");
        assertThat(history.get(0).path("sourceEvidence").size()).isEqualTo(2);
        assertThat(history.get(1).path("caseStatus").asString()).isEqualTo("RESOLVED");
        assertThat(history.get(2).path("status").asString()).isEqualTo("AMBIGUOUS");
        assertThat(history.get(2).path("sourceEvidence").size()).isEqualTo(4);
        assertThat(view("cases?reason=MULTIPLE_EXACT_REFERENCE_CANDIDATES&status=OPEN").valueStream()
                .map(node -> node.path("caseId").asString()).toList()).contains("payment:case-test");
        assertThat(request("GET", "/api/v1/cases/payment:case-test?after=99", "auditor-two:" + SECOND, null)
                .statusCode()).isEqualTo(404);
        try (var conn = DriverManager.getConnection(dbUrl, "verity_runtime", RUNTIME_PASSWORD);
             var sql = conn.createStatement()) {
            assertThatThrownBy(() -> sql.executeUpdate("DELETE FROM payment_evidence"))
                    .isInstanceOfSatisfying(SQLException.class, ex -> assertThat(ex.getSQLState()).isEqualTo("42501"));
        }
    }

    @Test
    void payoutAllocationRejectsMutationAndAnAmountDifferentFromEvidence() throws Exception {
        ingest(event("alloc-cap", "alloc-cap", "CAPTURE", "alloc-pay", "allocated", null, 200), 202);
        ingest(event("alloc-decl", "alloc-decl", "PAYOUT_DECLARED", null, "allocated", null, 200), 202);
        ingest(event("alloc-bank", "alloc-bank", "BANK_SETTLEMENT", null, "allocated", null, 200), 202);
        drain();
        assertThat(view("payouts/allocated").path("status").asString()).isEqualTo("MATCHED");
        assertThat(jdbc.queryForList("SELECT amount_minor FROM payout_allocations WHERE payout_ref='allocated'",
                Long.class)).containsExactlyInAnyOrder(200L, 200L);
        try (var conn = DriverManager.getConnection(dbUrl, "verity_runtime", RUNTIME_PASSWORD);
             var sql = conn.createStatement()) {
            assertThatThrownBy(() -> sql.executeUpdate("""
                    INSERT INTO payout_allocations (tenant_id,payout_ref,decision_id,event_id,amount_minor,event_type)
                    SELECT a.tenant_id,a.payout_ref,a.decision_id,e.event_id,1,'CAPTURE'
                    FROM payout_allocations a JOIN payout_evidence e USING (tenant_id,payout_ref,decision_id)
                    JOIN source_events s ON s.tenant_id=e.tenant_id AND s.event_id=e.event_id
                    WHERE a.payout_ref='allocated' AND s.event_type='PAYOUT_DECLARED' LIMIT 1
                    """)).isInstanceOfSatisfying(SQLException.class, ex -> assertThat(ex.getSQLState()).isEqualTo("23503"));
            assertThatThrownBy(() -> sql.executeUpdate("UPDATE payout_allocations SET amount_minor=1"))
                    .isInstanceOfSatisfying(SQLException.class, ex -> assertThat(ex.getSQLState()).isEqualTo("42501"));
        }
    }


    @Test
    void payoutShortfallMatchesHandCalculatedAdjustmentTotals() throws Exception {
        ingest(event("mis-cap1", "mis-cap1", "CAPTURE", "mis-pay1", "mis", null, 6_000_000), 202);
        ingest(event("mis-cap2", "mis-cap2", "CAPTURE", "mis-pay2", "mis", null, 4_000_000), 202);
        ingest(event("mis-fee", "mis-fee", "PROCESSING_FEE", "mis-pay1", "mis", "mis-cap1", 250_000), 202);
        ingest(event("mis-ref", "mis-ref", "REFUND", "mis-pay1", "mis", "mis-cap1", 500_000), 202);
        ingest(event("mis-cb", "mis-cb", "CHARGEBACK_DEBIT", "mis-pay2", "mis", "mis-cap2", 200_000), 202);
        ingest(event("mis-decl", "mis-decl", "PAYOUT_DECLARED", null, "mis", null, 9_050_000), 202);
        ingest(event("mis-bank", "mis-bank", "BANK_SETTLEMENT", null, "mis", null, 8_900_000), 202);
        drain();
        var payout = view("payouts/mis");
        assertThat(payout.path("expectedNetMinor").asLong()).isEqualTo(9_050_000);
        assertThat(payout.path("observedNetMinor").asLong()).isEqualTo(8_900_000);
        assertThat(payout.path("deltaMinor").asLong()).isEqualTo(-150_000);
        assertThat(payout.path("status").asString()).isEqualTo("AMOUNT_MISMATCH");
        assertThat(payout.path("allocatedEventIds").size()).isZero();
        assertThat(balance("mis", "PROCESSOR_RECEIVABLE")).isEqualByComparingTo("150000");
        assertThat(view("cases/mis").path("history").get(0).path("sourceEvidence").size()).isEqualTo(7);
    }

    @Test
    void cutoffAndLateEvidenceRetainCaseHistoryAndAmbiguityClearsAllocations() throws Exception {
        ingest(event("late-cap", "late-cap", "CAPTURE", "late-pay", "late-bank", null, 1000), 202);
        ingest(event("late-decl", "late-decl", "PAYOUT_DECLARED", null, "late-bank", null, 1000), 202);
        drain();
        assertThat(view("payouts/late-bank").path("status").asString()).isEqualTo("PENDING");
        ingest(event("late-close", "late-close", "SOURCE_WINDOW_CLOSED", null, "late-bank", null, 0), 202);
        drain();
        assertThat(view("payouts/late-bank").path("status").asString()).isEqualTo("MISSING_BANK");
        ingest(event("late-first", "late-first", "BANK_SETTLEMENT", null, "late-bank", null, 1000), 202);
        drain();
        assertThat(view("payouts/late-bank").path("status").asString()).isEqualTo("MATCHED");
        assertThat(view("payouts/late-bank").path("allocatedEventIds").size()).isEqualTo(2);
        ingest(event("late-next", "late-next", "BANK_SETTLEMENT", null, "late-bank", null, 1000), 202);
        drain();
        var payout = view("payouts/late-bank");
        assertThat(payout.path("status").asString()).isEqualTo("AMBIGUOUS");
        assertThat(payout.path("allocatedEventIds").size()).isZero();
        var history = view("cases/late-bank").path("history");
        assertThat(history.size()).isEqualTo(3);
        assertThat(history.get(0).path("status").asString()).isEqualTo("MISSING_BANK");
        assertThat(history.get(1).path("caseStatus").asString()).isEqualTo("RESOLVED");
        assertThat(history.get(2).path("caseStatus").asString()).isEqualTo("OPEN");
        assertThat(request("GET", "/api/v1/cases/late-bank", "auditor-two:" + SECOND, null).statusCode()).isEqualTo(404);
    }

    @Test
    void explicitSplitAllocatesEachDistinctBankLineOnce() throws Exception {
        ingest(event("split-cap", "split-cap", "CAPTURE", "split-pay", "split", null, 1000), 202);
        ingest(event("split-decl", "split-decl", "PAYOUT_DECLARED", null, "split", null, 1000), 202);
        ingest(event("split-1", "split-1", "BANK_SETTLEMENT", null, "split", "split-decl", 700), 202);
        ingest(event("split-2", "split-2", "BANK_SETTLEMENT", null, "split", "split-decl", 300), 202);
        drain();
        var payout = view("payouts/split");
        assertThat(payout.path("status").asString()).isEqualTo("MATCHED");
        assertThat(payout.path("observedNetMinor").asLong()).isEqualTo(1000);
        assertThat(payout.path("allocatedEventIds").size()).isEqualTo(3);
    }


    @Test
    void retriesQuarantineAfterFiveFailuresAndAdminCanRedriveOneCycle() throws Exception {
        ownerSql("""
                CREATE OR REPLACE FUNCTION test_retry_journal() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                  IF NEW.economic_effect_key='PROCESSOR:CAPTURE:retry-exhausted' THEN
                    RAISE EXCEPTION 'synthetic serialization failure' USING ERRCODE='40001';
                  END IF;
                  IF NEW.economic_effect_key='PROCESSOR:CAPTURE:retry-once' AND NOT EXISTS (
                    SELECT FROM work_failures WHERE tenant_id=NEW.tenant_id AND event_id=NEW.event_id
                  ) THEN
                    RAISE EXCEPTION 'synthetic deadlock' USING ERRCODE='40P01';
                  END IF;
                  RETURN NEW;
                END
                $$;
                CREATE TRIGGER test_retry BEFORE INSERT ON journals FOR EACH ROW EXECUTE FUNCTION test_retry_journal();
                """);
        try {
            var exhausted = ingest(event("retry-exhausted", "retry-exhausted", "CAPTURE", "retry-pay", null, null, 17), 202);
            var recovered = ingest(event("retry-once", "retry-once", "CAPTURE", "recover-pay", null, null, 19), 202);
            UUID exhaustedId = UUID.fromString(exhausted.path("eventId").asString());
            UUID recoveredId = UUID.fromString(recovered.path("eventId").asString());
            await(Duration.ofSeconds(15), () -> {
                drain();
                return "QUARANTINED".equals(receipt(exhausted).path("processingStatus").asString())
                        && "DONE".equals(receipt(recovered).path("processingStatus").asString());
            });
            assertThat(reason(exhausted)).isEqualTo("RETRIES_EXHAUSTED");
            assertThat(jdbc.queryForList("SELECT sqlstate FROM work_failures WHERE event_id=? ORDER BY attempt",
                    String.class, exhaustedId)).containsExactly("40001", "40001", "40001", "40001", "40001");
            assertThat(jdbc.queryForList("SELECT sqlstate FROM work_failures WHERE event_id=? ORDER BY attempt",
                    String.class, recoveredId)).containsExactly("40P01");
            assertThat(jdbc.queryForObject("SELECT count(*) FROM economic_facts WHERE event_id=?", Long.class,
                    exhaustedId)).isZero();
            assertThat(jdbc.queryForObject("SELECT count(*) FROM journals WHERE event_id=?", Long.class, recoveredId))
                    .isEqualTo(1);
            var admin = "administrator:" + ADMIN_PASSWORD;
            var deadLetters = request("GET", "/api/v1/admin/dead-letter", admin, null);
            assertThat(deadLetters.statusCode()).isEqualTo(200);
            assertThat(JSON.readTree(deadLetters.body()).valueStream()
                    .map(entry -> entry.path("eventId").asString()).toList()).contains(exhaustedId.toString());
            String redrive = "/api/v1/admin/dead-letter/" + exhaustedId + "/redrive";
            assertThat(request("POST", redrive, "auditor:" + AUDIT, null, "redrive-exhausted").statusCode()).isEqualTo(403);
            assertThat(request("POST", redrive, admin, null).statusCode()).isEqualTo(400);
            ownerSql("DROP TRIGGER test_retry ON journals");
            var accepted = request("POST", redrive, admin, null, "redrive-exhausted");
            assertThat(accepted.statusCode()).isEqualTo(202);
            drain();
            var replay = request("POST", redrive, admin, null, "redrive-exhausted");
            assertThat(replay.statusCode()).isEqualTo(200);
            assertThat(JSON.readTree(replay.body()).path("correlationId"))
                    .isEqualTo(JSON.readTree(accepted.body()).path("correlationId"));
            assertThat(request("POST", redrive, admin, null, "another-redrive-key").statusCode()).isEqualTo(409);
            assertThat(jdbc.queryForObject("SELECT count(*) FROM work_failures WHERE event_id=? AND retry_cycle=0",
                    Long.class, exhaustedId)).isEqualTo(5);
            assertThat(jdbc.queryForObject("SELECT count(*) FROM redrive_requests WHERE event_id=?", Long.class,
                    exhaustedId)).isEqualTo(1);
            assertThat(jdbc.queryForObject("SELECT count(*) FROM journals WHERE event_id=?", Long.class, exhaustedId))
                    .isEqualTo(1);
        } finally {
            ownerSql("DROP TRIGGER IF EXISTS test_retry ON journals");
        }
    }

    @Test
    void ndjsonBatchAuthorizesAllRowsAndReplaysTransportIdentities() throws Exception {
        String first = event("http-batch-a", "http-batch-a", "CAPTURE", "http-batch-a", null, null, 125);
        String second = event("http-batch-b", "http-batch-b", "CAPTURE", "http-batch-b", null, null, 275);
        assertThat(postNdjson(first + "\n" + second.replace(TENANT, "demo-merchant-02"), "ingestor:" + INGEST).statusCode())
                .isEqualTo(403);
        assertThat(postNdjson(first + "\nnot-json", "ingestor:" + INGEST).statusCode()).isEqualTo(400);
        assertThat(postNdjson(String.join("\n", java.util.Collections.nCopies(65, first)), "ingestor:" + INGEST).statusCode())
                .isEqualTo(413);
        assertThat(postNdjson(first + "\n" + second, "auditor:" + AUDIT).statusCode()).isEqualTo(403);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM source_events WHERE source_event_id LIKE 'http-batch-%'", Long.class))
                .isZero();

        var accepted = postNdjson(first + "\r\n" + second + "\n", "ingestor:" + INGEST);
        assertThat(accepted.statusCode()).isEqualTo(200);
        var receipt = JSON.readTree(accepted.body());
        assertThat(receipt.size()).isEqualTo(2);
        assertThat(receipt.get(0).path("disposition").asString()).isEqualTo("ACCEPTED");
        assertThat(receipt.get(1).path("disposition").asString()).isEqualTo("ACCEPTED");
        var retried = JSON.readTree(postNdjson(first + "\n" + second.replace("275", "276"), "ingestor:" + INGEST).body());
        assertThat(retried.get(0).path("eventId").asString()).isEqualTo(receipt.get(0).path("eventId").asString());
        assertThat(retried.get(0).path("disposition").asString()).isEqualTo("DUPLICATE");
        assertThat(retried.get(1).path("disposition").asString()).isEqualTo("IDENTITY_CONFLICT");
        assertThat(jdbc.queryForObject("SELECT raw_payload FROM source_events WHERE source_event_id='http-batch-a'", byte[].class))
                .isEqualTo(first.getBytes(StandardCharsets.UTF_8));
        drain();
        assertThat(journalCount("PROCESSOR:CAPTURE:http-batch-a")).isEqualTo(1);
        assertThat(journalCount("PROCESSOR:CAPTURE:http-batch-b")).isEqualTo(1);
    }

    @Test
    void ndjsonByteAndRecordBoundariesPreserveAllOrNothingValidation() throws Exception {
        String auth = "ingestor:" + INGEST;
        String row = event("edge-0", "edge-0", "CAPTURE", "edge-0", null, null, 125);
        String prefix = row + "\n";
        String tail = event("edge-1", "edge-1", "CAPTURE", "edge-1", null, null, 125);
        String tooLong = tail + " ".repeat(65_537 - tail.getBytes(StandardCharsets.UTF_8).length);
        var oversized = postNdjson(prefix + tooLong, auth);
        assertThat(oversized.statusCode()).isEqualTo(413);
        assertThat(JSON.readTree(oversized.body()).path("code").asString()).isEqualTo("PAYLOAD_TOO_LARGE");
        for (String value : java.util.List.of("1.25", "9223372036854775808", "1e2")) {
            var bad = postNdjson(prefix + tail.replace("125", value), auth);
            assertThat(bad.statusCode()).isEqualTo(400);
            assertThat(JSON.readTree(bad.body()).path("code").asString()).isEqualTo("INTEGER_MINOR_UNITS_REQUIRED");
        }
        // ASCII fixtures. First row exactly 64 KiB. 64 rows including delimiters total exactly 1 MiB.
        StringBuilder body = new StringBuilder();
        for (int i = 0; i < 64; i++) {
            String key = "edge-" + i;
            String item = event(key, key, "CAPTURE", key, null, null, 125);
            int bytes = i == 0 ? 65_536 : i == 63 ? 1_048_576 - body.length() - 1 : 15_600;
            body.append(item).append(" ".repeat(bytes - item.length())).append('\n');
        }
        assertThat(body.toString().getBytes(StandardCharsets.UTF_8).length).isEqualTo(1_048_576);
        var overflow = postNdjson(body + "\n", auth);
        assertThat(overflow.statusCode()).isEqualTo(413);
        assertThat(JSON.readTree(overflow.body()).path("code").asString()).isEqualTo("BATCH_TOO_LARGE");
        assertThat(jdbc.queryForObject("SELECT count(*) FROM source_events WHERE source_event_id LIKE 'edge-%'", Long.class))
                .isZero();
        var response = postNdjson(body.toString(), auth);
        assertThat(response.statusCode()).isEqualTo(200);
        var receipts = JSON.readTree(response.body());
        assertThat(receipts.size()).isEqualTo(64);
        for (var receipt : receipts) {
            assertThat(receipt.path("disposition").asString()).isEqualTo("ACCEPTED");
        }
        drain();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM journals WHERE economic_effect_key LIKE 'PROCESSOR:CAPTURE:edge-%'", Long.class))
                .isEqualTo(64);
    }

    @Test
    void ndjsonRetryAfterSecondRowStorageFailurePreservesCommittedPrefix() throws Exception {
        String auth = "ingestor:" + INGEST;
        String body = event("partial-a", "partial-a", "CAPTURE", "partial-a", null, null, 125)
                + "\n" + event("partial-b", "partial-b", "CAPTURE", "partial-b", null, null, 275);
        ownerSql("""
                CREATE FUNCTION interrupt_batch_receipt() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.source_event_id='partial-b' THEN
                        RAISE EXCEPTION 'test serialization failure' USING ERRCODE='40001';
                    END IF;
                    RETURN NEW;
                END $$;
                CREATE TRIGGER interrupt_batch BEFORE INSERT ON source_events
                    FOR EACH ROW EXECUTE FUNCTION interrupt_batch_receipt();
                """);
        try {
            var failed = postNdjson(body, auth);
            assertThat(failed.statusCode()).isEqualTo(503);
            assertThat(JSON.readTree(failed.body()).path("code").asString()).isEqualTo("STORAGE_UNAVAILABLE");
        } finally {
            ownerSql("DROP TRIGGER interrupt_batch ON source_events; DROP FUNCTION interrupt_batch_receipt()");
        }
        String original = jdbc.queryForObject("SELECT event_id::text FROM source_events WHERE source_event_id='partial-a'", String.class);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM source_events WHERE source_event_id='partial-b'", Long.class)).isZero();
        drain();
        assertThat(journalCount("PROCESSOR:CAPTURE:partial-a")).isOne();
        assertThat(journalCount("PROCESSOR:CAPTURE:partial-b")).isZero();
        var retry = postNdjson(body, auth);
        assertThat(retry.statusCode()).isEqualTo(200);
        var receipts = JSON.readTree(retry.body());
        assertThat(receipts.size()).isEqualTo(2);
        assertThat(receipts.get(0).path("eventId").asString()).isEqualTo(original);
        assertThat(receipts.get(0).path("disposition").asString()).isEqualTo("DUPLICATE");
        assertThat(receipts.get(1).path("disposition").asString()).isEqualTo("ACCEPTED");
        drain();
        assertThat(journalCount("PROCESSOR:CAPTURE:partial-a")).isOne();
        assertThat(journalCount("PROCESSOR:CAPTURE:partial-b")).isOne();
    }

    private static HttpResponse<String> postNdjson(String body, String auth) throws Exception {
        var encoded = java.util.Base64.getEncoder().encodeToString(auth.getBytes(StandardCharsets.UTF_8));
        var request = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/v1/events/batch"))
                .header("Authorization", "Basic " + encoded).header("Content-Type", "application/x-ndjson")
                .POST(HttpRequest.BodyPublishers.ofString(body)).build();
        return HTTP.send(request, HttpResponse.BodyHandlers.ofString());
    }



    @Test
    void databaseDisconnectDuringJournalWriteLeavesDurableReceiptAndNoEffect() throws Exception {
        var accepted = ingest(event("disconnect-event", "disconnect-cap", "CAPTURE", "disconnect-pay", null, null, 703), 202);
        ownerSql("""
                CREATE FUNCTION block_disconnect_journal() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.economic_effect_key='PROCESSOR:CAPTURE:disconnect-cap' THEN
                        PERFORM set_config('lock_timeout','0',true);
                        PERFORM pg_advisory_xact_lock(918747);
                    END IF;
                    RETURN NEW;
                END $$;
                CREATE TRIGGER block_disconnect_journal BEFORE INSERT ON journals
                    FOR EACH ROW EXECUTE FUNCTION block_disconnect_journal();
                """);
        try (var gate = DriverManager.getConnection(dbUrl, "verity_owner", OWNER_PASSWORD);
             var gateSql = gate.createStatement();
             var pool = Executors.newSingleThreadExecutor()) {
            gateSql.execute("SELECT pg_advisory_lock(918747)");
            var active = pool.submit(() -> worker.processBatch(1));
            try {
                await(Duration.ofSeconds(5), () -> jdbc.queryForObject("""
                        SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND classid=0 AND objid=918747 AND NOT granted
                        """, Long.class) == 1);
                try (var admin = DriverManager.getConnection(dbUrl, ADMIN, System.getenv("VERITY_BOOTSTRAP_PASSWORD"));
                     var sql = admin.createStatement(); var result = sql.executeQuery("""
                             SELECT pg_terminate_backend(a.pid)
                             FROM pg_locks l JOIN pg_stat_activity a USING (pid)
                             WHERE l.locktype='advisory' AND l.classid=0 AND l.objid=918747 AND NOT l.granted
                               AND a.datname=current_database() AND a.usename='verity_runtime'
                             """)) {
                    assertThat(result.next() && result.getBoolean(1)).isTrue();
                    assertThat(result.next()).isFalse();
                }
                assertThatThrownBy(() -> active.get(10, TimeUnit.SECONDS))
                        .isInstanceOf(java.util.concurrent.ExecutionException.class);
                assertThat(receipt(accepted).path("processingStatus").asString()).isEqualTo("READY");
                assertThat(journalCount("PROCESSOR:CAPTURE:disconnect-cap")).isZero();
            } finally {
                gateSql.execute("SELECT pg_advisory_unlock(918747)");
            }
        } finally {
            ownerSql("DROP TRIGGER block_disconnect_journal ON journals");
        }
        drain();
        assertThat(receipt(accepted).path("processingStatus").asString()).isEqualTo("DONE");
        assertThat(journalCount("PROCESSOR:CAPTURE:disconnect-cap")).isEqualTo(1);
    }



    @Test
    void serializableWorkerRestartsTheWholeBatchAfterSnapshotFailure() throws Exception {
        ingest(event("serial-first", "serial-first", "CAPTURE", "serial-first", null, null, 150), 202);
        ingest(event("serial-retry", "serial-retry", "CAPTURE", "serial-retry", null, null, 250), 202);
        ownerSql("""
                CREATE SEQUENCE serial_retry_probe;
                GRANT USAGE ON SEQUENCE serial_retry_probe TO verity_runtime;
                CREATE FUNCTION serial_fail_once() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.economic_effect_key='PROCESSOR:CAPTURE:serial-retry' THEN
                        IF current_setting('transaction_isolation') <> 'serializable' THEN
                            RAISE EXCEPTION 'test requires SERIALIZABLE' USING ERRCODE='23514';
                        END IF;
                        IF nextval('serial_retry_probe')=1 THEN
                            RAISE EXCEPTION 'synthetic snapshot failure' USING ERRCODE='40001';
                        END IF;
                    END IF;
                    RETURN NEW;
                END $$;
                CREATE TRIGGER serial_fail_once BEFORE INSERT ON journals
                    FOR EACH ROW EXECUTE FUNCTION serial_fail_once();
                """);
        try (var serialApi = api(dbUrl, "serializable")) {
            assertThat(serialApi.getBean(LedgerWorker.class).processBatch(2)).isEqualTo(2);
            assertThat(journalCount("PROCESSOR:CAPTURE:serial-first")).isEqualTo(1);
            assertThat(journalCount("PROCESSOR:CAPTURE:serial-retry")).isEqualTo(1);
            assertThat(jdbc.queryForObject("""
                    SELECT count(*) FROM work_failures f JOIN source_events e USING (tenant_id,event_id)
                    WHERE e.source_event_id IN ('serial-first','serial-retry')
                    """, Long.class)).isZero();
            try (var owner = DriverManager.getConnection(dbUrl, "verity_owner", OWNER_PASSWORD);
                 var statement = owner.createStatement();
                 var result = statement.executeQuery("SELECT last_value FROM serial_retry_probe")) {
                assertThat(result.next() && result.getLong(1) == 2).isTrue();
            }
        } finally {
            ownerSql("DROP TRIGGER serial_fail_once ON journals");
        }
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

    @Test
    void workerBatchRollsBackAllEntriesOnNonRetryableJournalFailure() throws Exception {
        var first = ingest(event("batch-first", "batch-first", "CAPTURE", "batch-first-pay", null, null, 125), 202);
        var second = ingest(event("batch-fault", "batch-fault", "CAPTURE", "batch-fault-pay", null, null, 275), 202);
        ownerSql("""
                CREATE FUNCTION fail_second_batch_journal() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.economic_effect_key='PROCESSOR:CAPTURE:batch-fault' THEN
                        RAISE EXCEPTION 'batch test integrity failure' USING ERRCODE='23514';
                    END IF;
                    RETURN NEW;
                END $$;
                CREATE TRIGGER fail_second_batch_journal BEFORE INSERT ON journals
                    FOR EACH ROW EXECUTE FUNCTION fail_second_batch_journal();
                """);
        try {
            assertThatThrownBy(() -> worker.processBatch(2)).isInstanceOf(org.springframework.dao.DataAccessException.class);
            assertThat(view("events/" + first.path("eventId").asString()).path("processingStatus").asString()).isEqualTo("READY");
            assertThat(view("events/" + second.path("eventId").asString()).path("processingStatus").asString()).isEqualTo("READY");
            assertThat(journalCount("PROCESSOR:CAPTURE:batch-first")).isZero();
            assertThat(journalCount("PROCESSOR:CAPTURE:batch-fault")).isZero();
        } finally {
            ownerSql("DROP TRIGGER fail_second_batch_journal ON journals");
        }
        assertThat(worker.processBatch(2)).isEqualTo(2);
        assertThat(journalCount("PROCESSOR:CAPTURE:batch-first")).isEqualTo(1);
        assertThat(journalCount("PROCESSOR:CAPTURE:batch-fault")).isEqualTo(1);
    }



    @Test
    void realProcessDeathBeforeCommitRollsBackAndSecondWorkerRecovers() throws Exception {
        ownerSql("""
                CREATE OR REPLACE FUNCTION test_crash_barrier() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                  IF NEW.economic_effect_key='PROCESSOR:CAPTURE:crash-precommit' THEN
                    PERFORM set_config('lock_timeout','0',true);
                    PERFORM set_config('statement_timeout','30s',true);
                    PERFORM pg_advisory_xact_lock(917315);
                  END IF;
                  RETURN NEW;
                END
                $$;
                CREATE TRIGGER test_crash BEFORE INSERT ON journals FOR EACH ROW EXECUTE FUNCTION test_crash_barrier();
                """);
        Process first = null;
        Process second = null;
        var input = event("crash-precommit", "crash-precommit", "CAPTURE", "crash-precommit", "crash-batch", null, 710);
        try (var gate = DriverManager.getConnection(dbUrl, "verity_owner", OWNER_PASSWORD);
             var sql = gate.createStatement()) {
            sql.execute("SELECT pg_advisory_lock(917315)");
            var accepted = ingest(input, 202);
            first = startWorker("crash-first");
            await(Duration.ofSeconds(20), () -> jdbc.queryForObject("""
                    SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND classid=0 AND objid=917315 AND NOT granted
                    """, Long.class) == 1);
            assertThat(journalCount("PROCESSOR:CAPTURE:crash-precommit")).isZero();
            assertThat(receipt(accepted).path("processingStatus").asString()).isEqualTo("READY");
            var declaration = ingest(event("crash-decl", "crash-decl", "PAYOUT_DECLARED", null, "crash-batch", null, 710), 202);
            var bank = ingest(event("crash-bank", "crash-bank", "BANK_SETTLEMENT", null, "crash-batch", null, 710), 202);
            second = startWorker("crash-second");
            await(Duration.ofSeconds(12), () -> jdbc.queryForObject("""
                    WITH key AS (SELECT hashtextextended(?,923732) AS value)
                    SELECT count(*) FROM pg_locks CROSS JOIN key WHERE locktype='advisory' AND NOT granted
                      AND classid::bigint=((key.value >> 32) & 4294967295)
                      AND objid::bigint=(key.value & 4294967295)
                    """, Long.class, TENANT) == 1);
            assertThat(first.isAlive() && second.isAlive()).isTrue();
            assertThat(first.destroyForcibly().waitFor(10, TimeUnit.SECONDS)).isTrue();
            // First worker is dead while the barrier remains closed. Its journal is still absent.
            assertThat(journalCount("PROCESSOR:CAPTURE:crash-precommit")).isZero();
            sql.execute("SELECT pg_advisory_unlock(917315)");
            await(Duration.ofSeconds(25), () -> "DONE".equals(receipt(accepted).path("processingStatus").asString())
                    && "DONE".equals(receipt(declaration).path("processingStatus").asString())
                    && "DONE".equals(receipt(bank).path("processingStatus").asString()));
            assertThat(second.isAlive()).isTrue();
            assertThat(view("payouts/crash-batch").path("status").asString()).isEqualTo("MATCHED");
            assertThat(journalCount("PROCESSOR:CAPTURE:crash-precommit")).isEqualTo(1);

            // The second JVM is terminated after its commit is visible to independent connections.
            assertThat(second.destroyForcibly().waitFor(10, TimeUnit.SECONDS)).isTrue();
            assertThat(ingest(input, 200).path("eventId")).isEqualTo(accepted.path("eventId"));
            second = startWorker("crash-restarted");
            var probe = ingest(event("crash-probe", "crash-probe", "CAPTURE", "crash-probe", null, null, 1), 202);
            await(Duration.ofSeconds(20), () -> "DONE".equals(receipt(probe).path("processingStatus").asString()));
            assertThat(journalCount("PROCESSOR:CAPTURE:crash-precommit")).isEqualTo(1);
            assertThat(view("payouts/crash-batch").path("allocatedEventIds").size()).isEqualTo(2);
        } finally {
            stopWorker(first);
            stopWorker(second);
            ownerSql("DROP TRIGGER test_crash ON journals");
        }
    }

    @Test
    void clientDisconnectAfterSendCanRecoverTheDurableReceipt() throws Exception {
        String payload = event("lost-ack", "lost-ack", "CAPTURE", "lost-ack", null, null, 35);
        byte[] body = payload.getBytes(StandardCharsets.UTF_8);
        String auth = Base64.getEncoder().encodeToString(("ingestor:" + INGEST).getBytes(StandardCharsets.UTF_8));
        try (var socket = new java.net.Socket("127.0.0.1", port)) {
            var output = socket.getOutputStream();
            output.write(("POST /api/v1/events HTTP/1.1\r\nHost: localhost\r\nAuthorization: Basic " + auth
                    + "\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: " + body.length
                    + "\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
            output.write(body);
            output.flush();
            socket.shutdownOutput();
        }
        await(Duration.ofSeconds(10), () -> jdbc.queryForObject("""
                SELECT count(*) FROM source_events WHERE tenant_id=? AND source_event_id='lost-ack'
                """, Long.class, TENANT) == 1);
        var receipt = ingest(payload, 200);
        assertThat(UUID.fromString(receipt.path("eventId").asString())).isEqualTo(jdbc.queryForObject("""
                SELECT event_id FROM source_events WHERE tenant_id=? AND source_event_id='lost-ack'
                """, UUID.class, TENANT));
        drain();
        assertThat(journalCount("PROCESSOR:CAPTURE:lost-ack")).isEqualTo(1);
    }

    private static Process startWorker(String tag) throws java.io.IOException {
        return startWorker(tag, dbUrl);
    }

    private static Process startWorker(String tag, String url) throws java.io.IOException {
        var builder = new ProcessBuilder(Path.of(System.getProperty("java.home"), "bin", "java").toString(),
                "-jar", "target/verity-0.1.0-SNAPSHOT.jar", "--spring.profiles.active=worker",
                "--spring.datasource.url=" + url).redirectErrorStream(true)
                .redirectOutput(Path.of("target", "worker-" + tag + ".log").toFile());
        builder.environment().put("VERITY_DB_PASSWORD", RUNTIME_PASSWORD);
        builder.environment().remove("VERITY_MIGRATION_PASSWORD");
        builder.environment().remove("VERITY_BOOTSTRAP_PASSWORD");
        return builder.start();
    }

    private static void stopWorker(Process process) throws InterruptedException {
        if (process != null && process.isAlive()) {
            process.destroy();
            if (!process.waitFor(5, TimeUnit.SECONDS)) {
                process.destroyForcibly().waitFor(5, TimeUnit.SECONDS);
            }
        }
    }

    private static void ownerSql(String command) throws SQLException {
        try (var conn = DriverManager.getConnection(dbUrl, "verity_owner", OWNER_PASSWORD);
             var sql = conn.createStatement()) {
            sql.execute(command);
        }
    }

    private static long journalCount(String key) {
        return jdbc.queryForObject("SELECT count(*) FROM journals WHERE economic_effect_key=?", Long.class, key);
    }

    @FunctionalInterface
    private interface Condition {
        boolean satisfied() throws Exception;
    }

    private static void await(Duration timeout, Condition condition) throws Exception {
        long deadline = System.nanoTime() + timeout.toNanos();
        while (System.nanoTime() < deadline) {
            if (condition.satisfied()) {
                return;
            }
            Thread.sleep(75);
        }
        fail("Condition was not satisfied within " + timeout);
    }



    @Test
    void reversedDeliveryIntoSeparateDatabaseConverges() throws Exception {
        var inputs = java.util.List.of(
                event("perm-order", "perm-order", "ORDER_CREATED", "perm-pay", null, null, 1000),
                event("perm-cap", "perm-cap", "CAPTURE", "perm-pay", "perm", null, 1000),
                event("perm-fee", "perm-fee", "PROCESSING_FEE", "perm-pay", "perm", "perm-cap", 20),
                event("perm-ref", "perm-ref", "REFUND", "perm-pay", "perm", "perm-cap", 180),
                event("perm-decl", "perm-decl", "PAYOUT_DECLARED", null, "perm", null, 800),
                event("perm-bank", "perm-bank", "BANK_SETTLEMENT", null, "perm", null, 800),
                event("perm-close", "perm-close", "SOURCE_WINDOW_CLOSED", null, "perm", null, 0));
        for (String body : inputs) {
            ingest(body, 202);
            drain();
        }
        var expected = canonicalPayout(jdbc);
        assertThat(view("payouts/perm").path("status").asString()).isEqualTo("MATCHED");
        assertThat(expected).hasSize(9);
        String replayUrl = freshDatabase();
        int originalPort = port;
        try (var replay = api(replayUrl)) {
            port = ((WebServerApplicationContext) replay).getWebServer().getPort();
            var replayWorker = replay.getBean(LedgerWorker.class);
            for (String body : inputs.reversed()) {
                ingest(body, 202);
                drain(replayWorker);
            }
            assertThat(view("payments/perm-pay").path("status").asString()).isEqualTo("MATCHED");
            assertThat(view("payouts/perm").path("status").asString()).isEqualTo("MATCHED");
            assertThat(canonicalPayout(replay.getBean(JdbcTemplate.class))).containsExactlyElementsOf(expected);
        } finally {
            port = originalPort;
        }
    }

    private static java.util.List<String> canonicalPayout(JdbcTemplate db) {
        var rows = new java.util.ArrayList<>(db.queryForList("""
                SELECT concat_ws(':',j.economic_effect_key,l.side,l.account_code,l.amount_minor,l.currency)
                FROM journals j JOIN journal_lines l USING (tenant_id,journal_id)
                JOIN source_events e USING (tenant_id,event_id)
                WHERE j.tenant_id=? AND e.payout_ref='perm'
                ORDER BY j.economic_effect_key,l.side
                """, String.class, TENANT));
        rows.add(db.queryForObject("""
                SELECT concat_ws(':',status,details->>'expectedNetMinor',details->>'observedNetMinor',
                          details->>'deltaMinor',details->>'sourceWindowComplete')
                FROM payout_decisions WHERE tenant_id=? AND payout_ref='perm' ORDER BY decision_id DESC LIMIT 1
                """, String.class, TENANT));
        return rows;
    }


    private static JsonNode view(String path) throws Exception {
        var result = request("GET", "/api/v1/" + path, "auditor:" + AUDIT, null);
        assertThat(result.statusCode()).as(result.body()).isEqualTo(200);
        return JSON.readTree(result.body());
    }

    private static JsonNode ingest(String body, int status) throws Exception {
        var result = request("POST", "/api/v1/events", "ingestor:" + INGEST, body);
        assertThat(result.statusCode()).as(result.body()).isEqualTo(status);
        return JSON.readTree(result.body());
    }

    private static JsonNode receipt(JsonNode initial) throws Exception {
        var result = request("GET", "/api/v1/events/" + initial.path("eventId").asString(), "auditor:" + AUDIT, null);
        assertThat(result.statusCode()).as(result.body()).isEqualTo(200);
        return JSON.readTree(result.body());
    }

    private static String reason(JsonNode initial) throws Exception {
        return receipt(initial).path("reason").asString();
    }

    private static HttpResponse<String> request(String method, String path, String auth, String body) throws Exception {
        return request(method, path, auth, body, null);
    }

    private static HttpResponse<String> request(String method, String path, String auth, String body, String key) throws Exception {
        return requestAt(port, method, path, auth, body, key);
    }

    private static HttpResponse<String> requestAt(int apiPort, String method, String path, String auth, String body,
                                                  String key) throws Exception {
        var builder = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + apiPort + path)).timeout(Duration.ofSeconds(30));
        if (key != null) {
            builder.header("Idempotency-Key", key);
        }
        if (auth != null) {
            builder.header("Authorization", "Basic " + Base64.getEncoder().encodeToString(auth.getBytes(StandardCharsets.UTF_8)));
        }
        if (body != null) {
            builder.header("Content-Type", "application/json");
        }
        return HTTP.send(builder.method(method, body == null ? HttpRequest.BodyPublishers.noBody()
                : HttpRequest.BodyPublishers.ofString(body)).build(), HttpResponse.BodyHandlers.ofString());
    }

    private static String event(String id, String record, String type, String payment, String payout, String related, long amount) {
        var json = JSON.createObjectNode().put("schemaVersion", 1).put("tenantId", TENANT)
                .put("source", type.startsWith("BANK") || "SOURCE_WINDOW_CLOSED".equals(type) ? "BANK"
                        : ("ORDER_CREATED".equals(type) || "MERCHANT_WINDOW_CLOSED".equals(type)) ? "MERCHANT" : "PROCESSOR")
                .put("sourceEventId", id).put("sourceRecordId", record).put("eventType", type)
                .put("paymentRef", payment).put("payoutRef", payout).put("relatedRecordRef", related)
                .put("amountMinor", amount).put("currency", "INR").put("occurredAt", "2026-12-03T10:00:00Z");
        if ("ORDER_CREATED".equals(type)) {
            json.put("orderRef", record);
        }
        return json.toString();
    }

    private static void drain() {
        drain(worker);
    }

    private static void drain(LedgerWorker worker) {
        for (int i = 0; i < 150; i++) {
            if (!worker.processOne()) {
                return;
            }
        }
        fail("Unexpected persistent queue backlog");
    }

    private static BigDecimal balance(String payout, String account) {
        return jdbc.queryForObject("""
                SELECT coalesce(sum(CASE WHEN l.side='DEBIT' THEN l.amount_minor::numeric ELSE -l.amount_minor::numeric END),0)
                FROM journal_lines l JOIN journals j USING (tenant_id,journal_id)
                JOIN source_events e USING (tenant_id,event_id)
                WHERE e.payout_ref=? AND l.account_code=?
                """, BigDecimal.class, payout, account);
    }
}
