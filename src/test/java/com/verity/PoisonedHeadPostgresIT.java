package com.verity;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import com.verity.monitoring.QueueProbe;
import java.sql.SQLException;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.dao.DataAccessException;

/** A systemic failure is deliberately different from a bad individual record. */
@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class PoisonedHeadPostgresIT extends PostgresFixture {
    @Test
    void integrityFailureRetainsBothTenantsUntilTheCauseIsRemoved() throws Exception {
        // Age just the synthetic head at insertion. The alert's duration and reset
        // are exercised separately in infra/monitoring/alerts.test.yml.
        ownerSql("""
                CREATE FUNCTION age_test_receipt() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.source_event_id='blocked' THEN
                        NEW.received_at := clock_timestamp() - interval '5 minutes';
                    END IF;
                    RETURN NEW;
                END $$;
                CREATE TRIGGER age_test_receipt BEFORE INSERT ON source_events
                    FOR EACH ROW EXECUTE FUNCTION age_test_receipt();
                CREATE FUNCTION fail_test_head() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.economic_effect_key='PROCESSOR:CAPTURE:blocked' THEN
                        RAISE EXCEPTION 'injected head integrity fault' USING ERRCODE='23514';
                    END IF;
                    RETURN NEW;
                END $$;
                CREATE TRIGGER fail_test_head BEFORE INSERT ON journals
                    FOR EACH ROW EXECUTE FUNCTION fail_test_head();
                """);
        var head = event("blocked", "blocked", "CAPTURE", "first", null, null, 300);
        var peer = event("peer", "peer", "CAPTURE", "second", null, null, 400)
                .replace(TENANT, "demo-merchant-02");
        UUID first;
        UUID second;
        try {
            first = UUID.fromString(ingest(head, 202).path("eventId").asString());
            second = peer(peer, 202);
            for (int i = 0; i < 3; i++) {
                assertThatThrownBy(() -> worker.processBatch(8)).isInstanceOfSatisfying(DataAccessException.class, ex -> {
                    var failure = (SQLException) ex.getMostSpecificCause();
                    assertThat(failure.getSQLState()).isEqualTo("23514");
                    assertThat(failure.getMessage()).contains("injected head integrity fault");
                });
                assertThat(jdbc.queryForObject("""
                        SELECT count(*) FROM work_items WHERE status='READY' AND attempt_count=0
                            AND completed_at IS NULL AND event_id IN (?,?)
                        """, Long.class, first, second)).isEqualTo(2);
                assertThat(jdbc.queryForObject("""
                        SELECT (SELECT count(*) FROM economic_facts) + (SELECT count(*) FROM journals)
                            + (SELECT count(*) FROM journal_lines) + (SELECT count(*) FROM payment_decisions)
                            + (SELECT count(*) FROM work_failures)
                        """, Long.class)).isZero();
            }
            var observed = QueueProbe.sample(jdbc);
            assertThat(observed.ready()).isEqualTo(2);
            assertThat(observed.age()).isGreaterThan(120);
            assertThat(observed.up()).isEqualTo(1);
            System.out.println("Integrity stop " + observed);
        } finally {
            // Only the controlled cause is removed. No grants, evidence or queue states are edited.
            ownerSql("""
                    DROP TRIGGER fail_test_head ON journals;
                    DROP TRIGGER age_test_receipt ON source_events;
                    DROP FUNCTION fail_test_head();
                    DROP FUNCTION age_test_receipt();
                    """);
        }
        drain();
        assertThat(ingest(head, 200).path("eventId").asString()).isEqualTo(first.toString());
        assertThat(peer(peer, 200)).isEqualTo(second);
        assertThat(jdbc.queryForList("""
                SELECT e.tenant_id || ':' || e.amount_minor FROM source_events e
                JOIN work_items w USING (tenant_id,event_id) JOIN economic_facts f USING (tenant_id,event_id)
                JOIN journals j USING (tenant_id,event_id)
                WHERE w.status='DONE' AND w.reason IS NULL AND w.completed_at IS NOT NULL
                    AND (SELECT count(*) FROM journal_lines l WHERE l.tenant_id=j.tenant_id
                         AND l.journal_id=j.journal_id AND l.amount_minor=e.amount_minor)=2
                """, String.class)).containsExactlyInAnyOrder(TENANT + ":300", "demo-merchant-02:400");
        assertThat(jdbc.queryForList("SELECT event_id FROM audit_events WHERE action='DONE'", UUID.class))
                .containsExactlyInAnyOrder(first, second);
        var recovery = QueueProbe.sample(jdbc);
        assertThat(recovery).isEqualTo(new QueueProbe(1, 0, 0));
        System.out.println("Queue recovered " + recovery);
    }

    private static UUID peer(String body, int expected) throws Exception {
        var result = request("POST", "/api/v1/events", "ingestor-two:" + SECOND_INGEST, body);
        assertThat(result.statusCode()).as(result.body()).isEqualTo(expected);
        return UUID.fromString(JSON.readTree(result.body()).path("eventId").asString());
    }
}
