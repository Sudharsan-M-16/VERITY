package com.verity;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.DriverManager;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.web.server.context.WebServerApplicationContext;
import tools.jackson.databind.JsonNode;

/** Exports seeded observations only. It never computes an expected financial result. */
@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class GeneratedLifecyclePostgresIT extends PostgresFixture {
    @Test
    void generatedSourceHistoriesHaveExactReceiptsPostingsAndTenantScopedEvidence() throws Exception {
        var inputs = JSON.createArrayNode();
        for (String fixture : new String[]{"generated-lifecycle.json", "varied-lifecycle.json"}) {
            var trials = JSON.readTree(Files.readString(Path.of("src/test/resources", fixture)));
            assertThat(trials.size()).isEqualTo(8);
            for (var trial : trials) inputs.add(trial);
        }
        var output = observePairs(inputs, false);
        Files.writeString(Path.of("target/generated-lifecycle-observed.json"), output.toString());
    }

    static JsonNode observePairs(JsonNode inputs, boolean checkSql) throws Exception {
        var output = JSON.createArrayNode();
        var originalApp = app;
        var originalJdbc = jdbc;
        var originalWorker = worker;
        int originalPort = port;
        try {
            for (int start = 0; start < inputs.size(); start += 2) {
                var database = freshDatabase();
                try (var context = api(database)) {
                    app = context;
                    jdbc = context.getBean(org.springframework.jdbc.core.JdbcTemplate.class);
                    worker = context.getBean(com.verity.ledger.LedgerWorker.class);
                    port = ((WebServerApplicationContext) context).getWebServer().getPort();
                    for (int index = start; index < start + 2; index++) {
                        var trial = inputs.get(index);
                        String tenant = trial.path("tenant").asString();
                        assertThat(tenant).isIn(TENANT, "demo-merchant-02");
                        var observed = LifecyclePostgresIT.observe(trial.path("stages"), tenant,
                                tenant.equals(TENANT) ? "ingestor:" + INGEST : "ingestor-two:" + SECOND_INGEST);
                        output.addObject().put("seed", trial.path("seed").asLong())
                                .put("tenant", tenant).set("snapshots", observed);
                    }
                    // Re-read closed boundaries once both tenants have delivered later evidence.
                    for (int index = start; index < start + 2; index++) {
                        var trial = output.get(index);
                        String auditor = trial.path("tenant").asString().equals(TENANT)
                                ? "auditor:" + AUDIT : "auditor-two:" + SECOND;
                        for (var snapshot : trial.path("snapshots")) {
                            var path = "/api/v1/reports/integrity?asOf=" + snapshot.path("cutoff").asString();
                            var report = request("GET", path, auditor, null);
                            assertThat(report.statusCode()).as(report.body()).isEqualTo(200);
                            snapshot.asObject().set("report", JSON.readTree(report.body()));
                        }
                    }
                    if (checkSql) {
                        output.get(start + 1).asObject().set("pairInvariants", invariants(database));
                    }
                }
            }
        } finally {
            app = originalApp;
            jdbc = originalJdbc;
            worker = originalWorker;
            port = originalPort;
        }
        return output;
    }

    private static JsonNode invariants(String database) throws Exception {
        var sql = Files.readString(Path.of("verify/invariants.sql")).replace("\\set ON_ERROR_STOP on", "");
        var counts = JSON.createObjectNode();
        try (var connection = DriverManager.getConnection(database, "verity_owner", OWNER_PASSWORD);
             var statement = connection.createStatement()) {
            boolean result = statement.execute(sql);
            while (result || statement.getUpdateCount() != -1) {
                if (result) {
                    try (var rows = statement.getResultSet()) {
                        assertThat(rows.next()).isTrue();
                        String name = rows.getString(1);
                        assertThat(counts.has(name)).isFalse();
                        counts.put(name, rows.getLong(2));
                        assertThat(rows.wasNull()).isFalse();
                        assertThat(rows.next()).isFalse();
                    }
                }
                result = statement.getMoreResults();
            }
        }
        return counts;
    }
}
