package com.verity;

import static org.assertj.core.api.Assertions.assertThat;
import com.verity.ingestion.EventCodec;
import com.verity.ingestion.Receipts;
import com.verity.matching.PaymentCaseReviews;
import com.verity.matching.PayoutResolutions;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.server.ResponseStatusException;

/** Two real application transactions and an independent lock observer. */
@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class ReceiptFencePostgresIT extends PostgresFixture {
    private record Outcome(String follower, String decision, long approvals) {}

    @Test
    void paymentFenceOrdersReceiptAndReview() throws Exception {
        var reviewFirst = race(true);
        var receiptFirst = race(false);
        System.out.printf("FENCE review-first=%s receipt-first=%s%n", reviewFirst, receiptFirst);
        assertThat(reviewFirst.follower()).as("receipt behind review").isEqualTo("BLOCKED");
        assertThat(reviewFirst.decision()).isEqualTo("APPROVED");
        assertThat(reviewFirst.approvals()).isOne();
        assertThat(receiptFirst.follower()).as("review behind receipt").isEqualTo("BLOCKED");
        assertThat(receiptFirst.decision()).isEqualTo("STALE");
        assertThat(receiptFirst.approvals()).isZero();
    }

    private Outcome race(boolean reviewFirst) throws Exception {
        String ref = reviewFirst ? "review-first" : "receipt-first";
        ingest(event(ref + "-order", ref + "-order", "ORDER_CREATED", ref, null, null, 100), 202);
        UUID capture = UUID.fromString(ingest(event(ref, ref, "CAPTURE", ref, null, null, 90), 202)
                .path("eventId").asString());
        drain();
        long version = jdbc.queryForObject("""
                SELECT max(decision_id) FROM payment_decisions WHERE tenant_id=? AND payment_ref=?
                """, Long.class, TENANT, ref);
        var reviews = app.getBean(PaymentCaseReviews.class);
        UUID proposal = UUID.randomUUID();
        reviews.propose(TENANT, ref, "analyst",
                new PaymentCaseReviews.Draft(proposal, version, capture, "Check order amount"));
        var verdict = new PaymentCaseReviews.Review(version, PayoutResolutions.Verdict.APPROVED, "Evidence checked");
        var service = app.getBean(Receipts.class);
        byte[] bytes = event(ref + "-late", ref + "-late", "CAPTURE", ref, null, null, 10)
                .getBytes(StandardCharsets.UTF_8);
        var decoded = app.getBean(EventCodec.class).decode(bytes);
        Supplier<String> intake = () -> service.accept(decoded, bytes, "ingestor", UUID.randomUUID()).disposition();
        Supplier<String> approval = () -> reviews.review(TENANT, ref, "reviewer", proposal, verdict).verdict();
        var tx = new TransactionTemplate(app.getBean(PlatformTransactionManager.class));
        var holder = new CompletableFuture<Integer>();
        var waiter = new CompletableFuture<Integer>();
        var release = new CountDownLatch(1);
        String observation;
        String decision;
        try (var pool = Executors.newVirtualThreadPerTaskExecutor()) {
            var first = pool.submit(() -> tx.execute(status -> {
                String value = (reviewFirst ? approval : intake).get();
                holder.complete(pid());
                try {
                    if (!release.await(15, TimeUnit.SECONDS)) throw new AssertionError("Fence control timed out");
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new AssertionError(ex);
                }
                return value;
            }));
            try {
                await(Duration.ofSeconds(6), () -> holder.isDone() || first.isDone());
                if (first.isDone()) first.get();
                int blocking = holder.get(1, TimeUnit.SECONDS);
                var second = pool.submit(() -> {
                    try {
                        return tx.execute(status -> {
                            waiter.complete(pid());
                            return (reviewFirst ? intake : approval).get();
                        });
                    } catch (ResponseStatusException ex) {
                        if (reviewFirst || ex.getStatusCode().value() != 409
                                || !ex.getReason().startsWith("Payment evidence changed")) throw ex;
                        return "STALE";
                    }
                });
                int waiting = waiter.get(3, TimeUnit.SECONDS);
                assertThat(waiting).isNotEqualTo(blocking);
                assertThat(pid()).isNotIn(blocking, waiting);
                await(Duration.ofSeconds(3), () -> second.isDone() || jdbc.queryForObject("""
                        SELECT EXISTS (SELECT FROM pg_locks WHERE pid=? AND locktype='advisory'
                            AND NOT granted AND ?=ANY(pg_blocking_pids(pid)))
                        """, Boolean.class, waiting, blocking));
                observation = second.isDone() ? "FINISHED" : "BLOCKED";
                release.countDown();
                String a = first.get(5, TimeUnit.SECONDS);
                String b = second.get(5, TimeUnit.SECONDS);
                assertThat(reviewFirst ? b : a).isEqualTo("ACCEPTED");
                decision = reviewFirst ? a : b;
            } finally {
                release.countDown();
            }
        }
        long approvals = jdbc.queryForObject("""
                SELECT count(*) FROM payment_case_reviews WHERE tenant_id=? AND proposal_id=? AND verdict='APPROVED'
                """, Long.class, TENANT, proposal);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM source_events WHERE tenant_id=? AND payment_ref=?",
                Long.class, TENANT, ref)).isEqualTo(3);
        drain();
        assertThat(journalCount("PROCESSOR:CAPTURE:" + ref + "-late")).isOne();
        return new Outcome(observation, decision, approvals);
    }

    private static int pid() {
        return jdbc.queryForObject("SELECT pg_backend_pid()", Integer.class);
    }
}
