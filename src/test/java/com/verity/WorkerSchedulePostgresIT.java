package com.verity;

import static org.assertj.core.api.Assertions.assertThat;
import com.verity.ingestion.EventCodec;
import com.verity.ingestion.Receipts;
import java.nio.charset.StandardCharsets;
import java.sql.DriverManager;
import java.time.Duration;
import java.util.Random;
import java.util.UUID;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

/** Seeds specify the competing facts. Either serial winner is legal. */
@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class WorkerSchedulePostgresIT extends PostgresFixture {
    @Test
    void twoClaimedReceiptsCannotSpendTheSameEffectOrCap() throws Exception {
        for (int seed = 9100; seed <= 9115; seed++) {
            try {
                race(seed);
            } catch (Exception | AssertionError failure) {
                throw new AssertionError("Worker schedule seed " + seed, failure);
            }
        }
    }

    private static void race(int seed) throws Exception {
        var rng = new Random(seed);
        String ref = "schedule-" + seed;
        String original = ref + "-parent";
        String kind = switch (seed % 4) {
            case 2 -> "REFUND";
            case 3 -> "CHARGEBACK_DEBIT";
            default -> "CAPTURE";
        };
        boolean capped = !kind.equals("CAPTURE");
        boolean duplicate = seed % 4 == 0;
        if (capped) {
            submit(event(original, original, "CAPTURE", ref, null, null, 1000));
            drain();
        }
        int amount = 501 + rng.nextInt(499);
        String a = event(ref + "-a", ref, kind, ref, ref, capped ? original : null, amount);
        String b = event(ref + "-b", capped ? ref + "-r" : ref, kind, ref,
                seed % 4 == 1 ? ref + "-changed" : ref, capped ? original : null,
                capped ? 1001 - amount : amount);
        boolean reverse = rng.nextBoolean();
        try (var pool = Executors.newVirtualThreadPerTaskExecutor()) {
            var start = new CyclicBarrier(2);
            var one = pool.submit(() -> {
                start.await(5, TimeUnit.SECONDS);
                return submit(reverse ? b : a);
            });
            var two = pool.submit(() -> {
                start.await(5, TimeUnit.SECONDS);
                return submit(reverse ? a : b);
            });
            UUID left = one.get(8, TimeUnit.SECONDS);
            UUID right = two.get(8, TimeUnit.SECONDS);
            assertThat(left).isNotEqualTo(right);

            // Both workers must own distinct work rows before either enters the tenant section.
            try (var gate = DriverManager.getConnection(dbUrl, "verity_runtime", RUNTIME_PASSWORD);
                 var lock = gate.prepareStatement("SELECT pg_backend_pid(),pg_advisory_xact_lock(hashtextextended(?,923732))")) {
                gate.setAutoCommit(false);
                lock.setString(1, TENANT);
                int holder;
                try (var row = lock.executeQuery()) {
                    assertThat(row.next()).isTrue();
                    holder = row.getInt(1);
                }
                var first = pool.submit(() -> { return worker.processOne(); });
                var second = pool.submit(() -> { return worker.processOne(); });
                try {
                    await(Duration.ofMillis(1500), () -> jdbc.queryForObject("""
                            SELECT count(DISTINCT waiter.pid) FROM pg_locks owner JOIN pg_locks waiter
                                USING (locktype,database,classid,objid,objsubid)
                            WHERE owner.pid=? AND owner.locktype='advisory' AND owner.granted AND NOT waiter.granted
                            """, Long.class, holder) == 2);
                } finally {
                    gate.rollback();
                }
                assertThat(first.get(6, TimeUnit.SECONDS)).isTrue();
                assertThat(second.get(6, TimeUnit.SECONDS)).isTrue();
            }
            String loser = capped ? "QUARANTINED:INVALID_LIFECYCLE"
                    : duplicate ? "DONE:DUPLICATE_ECONOMIC_EFFECT" : "QUARANTINED:ECONOMIC_CONFLICT";
            assertThat(jdbc.queryForList("""
                    SELECT concat_ws(':',status,reason) FROM work_items
                    WHERE tenant_id=? AND event_id IN (?,?)
                    """, String.class, TENANT, left, right)).containsExactlyInAnyOrder("DONE", loser);
            assertThat(jdbc.queryForList("""
                    SELECT w.status='DONE' AND w.reason IS NULL AND count(l.line_no)=2
                        AND bool_and(l.amount_minor=e.amount_minor) AND sum(
                            CASE WHEN l.side='DEBIT' THEN l.amount_minor ELSE -l.amount_minor END)=0
                    FROM economic_facts f JOIN source_events e USING (tenant_id,event_id)
                    JOIN work_items w USING (tenant_id,event_id) JOIN journals j USING (tenant_id,event_id)
                    JOIN journal_lines l USING (tenant_id,journal_id)
                    WHERE f.tenant_id=? AND f.event_id IN (?,?)
                    GROUP BY w.status,w.reason,j.journal_id
                    """, Boolean.class, TENANT, left, right)).containsExactly(true);
            for (var table : new String[]{"economic_facts", "journals"}) {
                assertThat(jdbc.queryForObject("SELECT count(*) FROM " + table +
                        " WHERE tenant_id=? AND event_id IN (?,?)", Long.class, TENANT, left, right)).isOne();
            }
        }
    }

    private static UUID submit(String text) {
        var bytes = text.getBytes(StandardCharsets.UTF_8);
        var decoded = app.getBean(EventCodec.class).decode(bytes);
        var receipt = app.getBean(Receipts.class).accept(decoded, bytes, "ingestor", UUID.randomUUID());
        assertThat(receipt.disposition()).isEqualTo("ACCEPTED");
        return receipt.eventId();
    }
}
