package com.verity;

import static org.assertj.core.api.Assertions.*;
import com.verity.ledger.LedgerWorker;
import java.math.BigDecimal;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.time.Duration;
import java.util.Base64;
import java.util.UUID;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.*;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.server.context.WebServerApplicationContext;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Every suite creates a private migrated PostgreSQL database and loopback HTTP server.
 * Test classes sharing this process-local fixture run in isolation. */
@org.junit.jupiter.api.parallel.Isolated
abstract class PostgresFixture {
    static final int SCHEMA_VERSION = 25;
    static final String TENANT = "demo-merchant-01";
    static final String ADMIN = System.getenv().getOrDefault("VERITY_IT_ADMIN_USER", "verity_bootstrap");
    static final String OWNER_PASSWORD = System.getenv("VERITY_MIGRATION_PASSWORD");
    static final String RUNTIME_PASSWORD = System.getenv("VERITY_DB_PASSWORD");
    static final String INGEST = "synthetic-ingestion-local";
    static final String AUDIT = "synthetic-audit-local";
    static final String SECOND = "synthetic-second-audit-local";
    static final String SECOND_INGEST = "synthetic-second-ingestion-local";
    static final String ADMIN_PASSWORD = "synthetic-admin-local";
    static final String ANALYST_PASSWORD = "synthetic-analyst-local";
    static final String REVIEWER_PASSWORD = "synthetic-reviewer-local";
    static final JsonMapper JSON = JsonMapper.builder().build();
    static final HttpClient HTTP = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
    static ConfigurableApplicationContext app;
    static JdbcTemplate jdbc;
    static LedgerWorker worker;
    static String dbUrl;
    static int port;

    @BeforeAll
    static void createFreshDatabaseAndMigrate() throws Exception {
        java.util.TimeZone.setDefault(java.util.TimeZone.getTimeZone("UTC"));
        dbUrl = freshDatabase();
        app = api(dbUrl);
        port = ((WebServerApplicationContext) app).getWebServer().getPort();
        jdbc = app.getBean(JdbcTemplate.class);
        worker = app.getBean(LedgerWorker.class);
    }

    static String freshDatabase() throws SQLException {
        return freshDatabase(SCHEMA_VERSION);
    }

    static String freshDatabase(int version) throws SQLException {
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

    static ConfigurableApplicationContext api(String url) {
        return api(url, "read_committed");
    }

    static ConfigurableApplicationContext api(String url, String isolation) {
        return api(url, isolation, "");
    }

    static ConfigurableApplicationContext api(String url, String isolation, String signingKeys) {
        return api(url, isolation, signingKeys, false);
    }

    static ConfigurableApplicationContext api(String url, String isolation, String signingKeys, boolean console) {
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

    @AfterAll
    static void stopApi() {
        if (app != null) {
            app.close();
        }
    }

    static String proposal(UUID proposal, long version, UUID evidence) {
        return JSON.createObjectNode().put("proposalId", proposal.toString()).put("expectedVersion", version)
                .put("evidenceEventId", evidence.toString()).put("reason", "Confirmed separately by bank").toString();
    }

    static String review(long version, String verdict) {
        return JSON.createObjectNode().put("expectedVersion", version).put("verdict", verdict)
                .put("reason", "Compared evidence and bank confirmation").toString();
    }

    static void ownerSql(String command) throws SQLException {
        try (var conn = DriverManager.getConnection(dbUrl, "verity_owner", OWNER_PASSWORD);
             var sql = conn.createStatement()) {
            sql.execute(command);
        }
    }

    static long journalCount(String key) {
        return jdbc.queryForObject("SELECT count(*) FROM journals WHERE economic_effect_key=?", Long.class, key);
    }

    @FunctionalInterface
    interface Condition {
        boolean satisfied() throws Exception;
    }

    static void await(Duration timeout, Condition condition) throws Exception {
        long deadline = System.nanoTime() + timeout.toNanos();
        while (System.nanoTime() < deadline) {
            if (condition.satisfied()) {
                return;
            }
            Thread.sleep(75);
        }
        fail("Condition was not satisfied within " + timeout);
    }

    static JsonNode view(String path) throws Exception {
        var result = request("GET", "/api/v1/" + path, "auditor:" + AUDIT, null);
        assertThat(result.statusCode()).as(result.body()).isEqualTo(200);
        return JSON.readTree(result.body());
    }

    static JsonNode ingest(String body, int status) throws Exception {
        var result = request("POST", "/api/v1/events", "ingestor:" + INGEST, body);
        assertThat(result.statusCode()).as(result.body()).isEqualTo(status);
        return JSON.readTree(result.body());
    }

    static JsonNode receipt(JsonNode initial) throws Exception {
        var result = request("GET", "/api/v1/events/" + initial.path("eventId").asString(), "auditor:" + AUDIT, null);
        assertThat(result.statusCode()).as(result.body()).isEqualTo(200);
        return JSON.readTree(result.body());
    }

    static String reason(JsonNode initial) throws Exception {
        return receipt(initial).path("reason").asString();
    }

    static HttpResponse<String> request(String method, String path, String auth, String body) throws Exception {
        return request(method, path, auth, body, null);
    }

    static HttpResponse<String> request(String method, String path, String auth, String body, String key) throws Exception {
        return requestAt(port, method, path, auth, body, key);
    }

    static HttpResponse<String> requestAt(int apiPort, String method, String path, String auth, String body,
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

    static String event(String id, String record, String type, String payment, String payout, String related, long amount) {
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

    static void drain() {
        drain(worker);
    }

    static void drain(LedgerWorker worker) {
        for (int i = 0; i < 150; i++) {
            if (!worker.processOne()) {
                return;
            }
        }
        fail("Unexpected persistent queue backlog");
    }

    static BigDecimal balance(String payout, String account) {
        return jdbc.queryForObject("""
                SELECT coalesce(sum(CASE WHEN l.side='DEBIT' THEN l.amount_minor::numeric ELSE -l.amount_minor::numeric END),0)
                FROM journal_lines l JOIN journals j USING (tenant_id,journal_id)
                JOIN source_events e USING (tenant_id,event_id)
                WHERE e.payout_ref=? AND l.account_code=?
                """, BigDecimal.class, payout, account);
    }

    static HttpRequest signed(int port, String key, byte[] secret, long time, UUID nonce, String signed, String sent)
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

    static HttpResponse<String> postNdjson(String body, String auth) throws Exception {
        var encoded = java.util.Base64.getEncoder().encodeToString(auth.getBytes(StandardCharsets.UTF_8));
        var request = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/v1/events/batch"))
                .header("Authorization", "Basic " + encoded).header("Content-Type", "application/x-ndjson")
                .POST(HttpRequest.BodyPublishers.ofString(body)).build();
        return HTTP.send(request, HttpResponse.BodyHandlers.ofString());
    }
}
