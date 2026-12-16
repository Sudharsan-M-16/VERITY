package com.verity.monitoring;

import io.micrometer.core.instrument.Clock;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.function.ToDoubleFunction;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@Profile("api")
@ConditionalOnProperty(name = "verity.monitoring.enabled", havingValue = "true")
class QueueMetrics {
    private record Sample(Map<String, Long> counts, Map<String, Long> outcomes, double oldest, double pending,
                          double deferred, double retries, double median, double p95, long startedAt) {}
    private static final Sample UNAVAILABLE =
            new Sample(Map.of(), Map.of(), Double.NaN, Double.NaN, Double.NaN, Double.NaN, Double.NaN, Double.NaN, 0);
    private volatile Sample sample = UNAVAILABLE;
    private final JdbcTemplate jdbc;
    private final Clock clock;
    private final long staleAfterNanos;

    QueueMetrics(JdbcTemplate jdbc, MeterRegistry registry,
                 @Value("${verity.monitoring.refresh-ms:15000}") Duration interval) {
        this.jdbc = jdbc;
        this.clock = registry.config().clock();
        this.staleAfterNanos = Math.max(Duration.ofMinutes(1).toNanos(), interval.multipliedBy(4).toNanos());
        for (String state : new String[] {"READY", "WAITING", "RETRY", "DONE", "QUARANTINED"}) {
            gauge("verity.queue.items",
                    s -> s == UNAVAILABLE ? Double.NaN : s.counts().getOrDefault(state, 0L))
                    .tag("state", state).register(registry);
        }
        gauge("verity.queue.oldest.ready.seconds", s -> s.oldest()).register(registry);
        gauge("verity.queue.oldest.pending.seconds", Sample::pending).register(registry);
        gauge("verity.queue.lock.deferred", Sample::deferred).register(registry);
        gauge("verity.worker.retry.records", s -> s.retries()).register(registry);
        gauge("verity.worker.receipt.to.done.seconds", s -> s.median())
                .tag("quantile", "0.50").register(registry);
        gauge("verity.worker.receipt.to.done.seconds", s -> s.p95())
                .tag("quantile", "0.95").register(registry);
        gauge("verity.queue.snapshot.up", s -> s == UNAVAILABLE ? 0 : 1).register(registry);
        for (String verdict : new String[] {"APPROVED", "REJECTED"}) {
            gauge("verity.payout.review.records", s -> outcome(s, "review:" + verdict))
                    .tag("verdict", verdict).register(registry);
        }
        for (String status : new String[] {"PENDING", "MATCHED", "AMOUNT_MISMATCH", "MISSING_BANK",
                "AMBIGUOUS", "INVALID_LIFECYCLE", "ECONOMIC_CONFLICT"}) {
            gauge("verity.payout.decision.records", s -> outcome(s, "payout:" + status))
                    .tag("status", status).register(registry);
        }
        gauge("verity.payout.adjustment.records", s -> outcome(s, "adjustment")).register(registry);
    }

    // Check age on scrape, independently of the scheduled thread. A blocked
    // query cannot invalidate its own previous successful reading.
    private Gauge.Builder<QueueMetrics> gauge(String name, ToDoubleFunction<Sample> read) {
        return Gauge.builder(name, this, metrics -> {
            Sample last = metrics.sample;
            boolean expired = metrics.clock.monotonicTime() - last.startedAt() >= metrics.staleAfterNanos;
            return read.applyAsDouble(expired ? UNAVAILABLE : last);
        });
    }

    private static double outcome(Sample value, String key) {
        return value == UNAVAILABLE ? Double.NaN : value.outcomes().getOrDefault(key, 0L);
    }

    @Scheduled(fixedDelayString = "${verity.monitoring.refresh-ms:15000}")
    void refresh() {
        long startedAt = clock.monotonicTime();
        try {
            var counts = new HashMap<String, Long>();
            jdbc.query("SELECT status,count(*) FROM work_items GROUP BY status",
                    (org.springframework.jdbc.core.RowCallbackHandler) rs -> counts.put(rs.getString(1), rs.getLong(2)));
            double oldest = jdbc.queryForObject("""
                    SELECT coalesce(extract(epoch FROM clock_timestamp()-min(e.received_at)),0)
                    FROM work_items w JOIN source_events e USING (tenant_id,event_id)
                    WHERE w.status='READY' OR (w.status='RETRY' AND w.available_at<=statement_timestamp())
                    """, Double.class);
            double pending = jdbc.queryForObject("""
                    SELECT coalesce(extract(epoch FROM clock_timestamp()-min(e.received_at)),0)
                    FROM work_items w JOIN source_events e USING (tenant_id,event_id)
                    WHERE w.status IN ('READY','RETRY','WAITING')
                    """, Double.class);
            double deferred = jdbc.queryForObject("""
                    SELECT count(*) FROM work_items WHERE status='RETRY' AND reason='LOCK_CONTENTION'
                    """, Double.class);
            double retries = jdbc.queryForObject("SELECT count(*) FROM work_failures", Double.class);
            double[] latency = jdbc.queryForObject("""
                    SELECT percentile_cont(0.50) WITHIN GROUP (ORDER BY age_seconds),
                           percentile_cont(0.95) WITHIN GROUP (ORDER BY age_seconds)
                    FROM (SELECT extract(epoch FROM w.completed_at-e.received_at) AS age_seconds
                          FROM work_items w JOIN source_events e USING (tenant_id,event_id)
                          WHERE w.status='DONE' ORDER BY completed_at DESC LIMIT 1000) recent
                    """, (rs, row) -> {
                double p50 = rs.getDouble(1);
                boolean empty = rs.wasNull();
                return empty ? new double[] {Double.NaN, Double.NaN} : new double[] {p50, rs.getDouble(2)};
            });
            var outcomes = new HashMap<String, Long>();
            jdbc.query("""
                    SELECT 'review:' || verdict,count(*) FROM payout_resolution_reviews GROUP BY verdict
                    UNION ALL SELECT 'payout:' || status,count(*) FROM payout_decisions GROUP BY status
                    UNION ALL SELECT 'adjustment',count(*) FROM payout_shortfall_adjustments
                    """, (org.springframework.jdbc.core.RowCallbackHandler) rs ->
                    outcomes.put(rs.getString(1), rs.getLong(2)));
            sample = new Sample(Map.copyOf(counts), Map.copyOf(outcomes), oldest, pending, deferred, retries,
                    latency[0], latency[1], startedAt);
        } catch (DataAccessException failure) {
            sample = UNAVAILABLE;
        }
    }
}
