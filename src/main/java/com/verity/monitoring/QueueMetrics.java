package com.verity.monitoring;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;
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
    private record Sample(Map<String, Long> counts, Map<String, Long> outcomes, double oldest, double retries,
                          double median, double p95, int up) {}
    private final AtomicReference<Sample> sample =
            new AtomicReference<>(new Sample(Map.of(), Map.of(), Double.NaN, Double.NaN, Double.NaN, Double.NaN, 0));
    private final JdbcTemplate jdbc;

    QueueMetrics(JdbcTemplate jdbc, MeterRegistry registry) {
        this.jdbc = jdbc;
        for (String state : new String[] {"READY", "WAITING", "RETRY", "DONE", "QUARANTINED"}) {
            Gauge.builder("verity.queue.items", sample,
                    s -> s.get().up() == 0 ? Double.NaN : s.get().counts().getOrDefault(state, 0L))
                    .tag("state", state).register(registry);
        }
        Gauge.builder("verity.queue.oldest.ready.seconds", sample, s -> s.get().oldest()).register(registry);
        Gauge.builder("verity.worker.retry.records", sample, s -> s.get().retries()).register(registry);
        Gauge.builder("verity.worker.receipt.to.done.seconds", sample, s -> s.get().median())
                .tag("quantile", "0.50").register(registry);
        Gauge.builder("verity.worker.receipt.to.done.seconds", sample, s -> s.get().p95())
                .tag("quantile", "0.95").register(registry);
        Gauge.builder("verity.queue.snapshot.up", sample, s -> s.get().up()).register(registry);
        for (String verdict : new String[] {"APPROVED", "REJECTED"}) {
            Gauge.builder("verity.payout.review.records", sample, s -> outcome(s.get(), "review:" + verdict))
                    .tag("verdict", verdict).register(registry);
        }
        for (String status : new String[] {"PENDING", "MATCHED", "AMOUNT_MISMATCH", "MISSING_BANK",
                "AMBIGUOUS", "INVALID_LIFECYCLE", "ECONOMIC_CONFLICT"}) {
            Gauge.builder("verity.payout.decision.records", sample, s -> outcome(s.get(), "payout:" + status))
                    .tag("status", status).register(registry);
        }
        Gauge.builder("verity.payout.adjustment.records", sample, s -> outcome(s.get(), "adjustment")).register(registry);
    }

    private static double outcome(Sample value, String key) {
        return value.up() == 0 ? Double.NaN : value.outcomes().getOrDefault(key, 0L);
    }

    @Scheduled(fixedDelayString = "${verity.monitoring.refresh-ms:15000}")
    void refresh() {
        try {
            var counts = new HashMap<String, Long>();
            jdbc.query("SELECT status,count(*) FROM work_items GROUP BY status",
                    (org.springframework.jdbc.core.RowCallbackHandler) rs -> counts.put(rs.getString(1), rs.getLong(2)));
            double oldest = jdbc.queryForObject("""
                    SELECT coalesce(extract(epoch FROM clock_timestamp()-min(e.received_at)),0)
                    FROM work_items w JOIN source_events e USING (tenant_id,event_id)
                    WHERE w.status='READY' OR (w.status='RETRY' AND w.available_at<=statement_timestamp())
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
            sample.set(new Sample(Map.copyOf(counts), Map.copyOf(outcomes), oldest, retries, latency[0], latency[1], 1));
        } catch (DataAccessException failure) {
            sample.set(new Sample(Map.of(), Map.of(), Double.NaN, Double.NaN, Double.NaN, Double.NaN, 0));
        }
    }
}
