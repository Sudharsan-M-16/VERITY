package com.verity.monitoring;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Duration;
import org.springframework.jdbc.core.JdbcTemplate;

/** Sample the real queue gauges without exposing a network endpoint or changing visibility. */
public record QueueProbe(double up, double ready, double age) {
    public static QueueProbe sample(JdbcTemplate jdbc) {
        var registry = new SimpleMeterRegistry();
        try {
            var metrics = new QueueMetrics(jdbc, registry, Duration.ofSeconds(15));
            metrics.refresh();
            return new QueueProbe(registry.get("verity.queue.snapshot.up").gauge().value(),
                    registry.get("verity.queue.items").tag("state", "READY").gauge().value(),
                    registry.get("verity.queue.oldest.ready.seconds").gauge().value());
        } finally {
            registry.close();
        }
    }
}
