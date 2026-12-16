package com.verity;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.web.server.context.WebServerApplicationContext;

/** Exports seeded observations only. It never computes an expected financial result. */
@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class GeneratedLifecyclePostgresIT extends PostgresFixture {
    @Test
    void generatedSourceHistoriesHaveExactReceiptsPostingsAndTenantScopedEvidence() throws Exception {
        var inputs = JSON.readTree(Files.readString(Path.of("src/test/resources/generated-lifecycle.json")));
        assertThat(inputs.size()).isEqualTo(8);
        var output = JSON.createArrayNode();
        var originalApp = app;
        var originalJdbc = jdbc;
        var originalWorker = worker;
        int originalPort = port;
        try {
            for (int start = 0; start < inputs.size(); start += 2) {
                try (var context = api(freshDatabase())) {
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
                }
            }
        } finally {
            app = originalApp;
            jdbc = originalJdbc;
            worker = originalWorker;
            port = originalPort;
        }
        Files.writeString(Path.of("target/generated-lifecycle-observed.json"), output.toString());
    }
}
