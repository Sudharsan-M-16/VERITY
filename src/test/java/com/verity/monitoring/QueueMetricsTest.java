package com.verity.monitoring;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;

class QueueMetricsTest {
    @ParameterizedTest
    @CsvSource({"15,60", "30,120", "1,60"})
    void oldReadingsExpireEvenIfRefreshStopsAndRecoverOnNextSuccess(int interval, int expiresAt) {
        var clock = new MockClock();
        var registry = new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        var jdbc = mock(JdbcTemplate.class);
        when(jdbc.queryForObject(anyString(), eq(Double.class))).thenReturn(12.0);
        when(jdbc.queryForObject(anyString(), org.mockito.ArgumentMatchers.<RowMapper<double[]>>any()))
                .thenReturn(new double[] {0.5, 0.95});
        var metrics = new QueueMetrics(jdbc, registry, Duration.ofSeconds(interval));
        var up = registry.get("verity.queue.snapshot.up").gauge();
        var ready = registry.get("verity.queue.items").tag("state", "READY").gauge();
        var age = registry.get("verity.queue.oldest.ready.seconds").gauge();
        var pending = registry.get("verity.queue.oldest.pending.seconds").gauge();
        var deferred = registry.get("verity.queue.lock.deferred").gauge();
        var adjustments = registry.get("verity.payout.adjustment.records").gauge();
        assertThat(up.value()).isZero();
        assertThat(ready.value()).isNaN();
        metrics.refresh();
        clock.add(Duration.ofSeconds(expiresAt - 1));
        assertThat(up.value()).isOne();
        assertThat(ready.value()).isZero();
        assertThat(age.value()).isEqualTo(12.0);
        assertThat(pending.value()).isEqualTo(12.0);
        assertThat(deferred.value()).isEqualTo(12.0);
        clock.add(Duration.ofSeconds(1));
        assertThat(up.value()).isZero();
        assertThat(ready.value()).isNaN();
        assertThat(age.value()).isNaN();
        assertThat(adjustments.value()).isNaN();
        assertThat(pending.value()).isNaN();
        assertThat(deferred.value()).isNaN();
        metrics.refresh();
        assertThat(up.value()).isOne();
        assertThat(adjustments.value()).isZero();
        when(jdbc.queryForObject(anyString(), eq(Double.class)))
                .thenThrow(new DataAccessResourceFailureException("offline"));
        metrics.refresh();
        assertThat(up.value()).isZero();
        assertThat(age.value()).isNaN();
    }

    @Test
    void aSlowRefreshDoesNotPresentOldReadingsAsFreshOnCompletion() {
        var clock = new MockClock();
        var registry = new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        var jdbc = mock(JdbcTemplate.class);
        when(jdbc.queryForObject(anyString(), eq(Double.class))).thenReturn(3.0);
        when(jdbc.queryForObject(anyString(), org.mockito.ArgumentMatchers.<RowMapper<double[]>>any()))
                .thenAnswer(invocation -> {
                    clock.add(Duration.ofSeconds(61));
                    return new double[] {0.5, 0.95};
                });
        var metrics = new QueueMetrics(jdbc, registry, Duration.ofSeconds(15));
        metrics.refresh();
        assertThat(registry.get("verity.queue.snapshot.up").gauge().value()).isZero();
        assertThat(registry.get("verity.worker.receipt.to.done.seconds").gauges())
                .allSatisfy(g -> assertThat(g.value()).isNaN());
    }
}
