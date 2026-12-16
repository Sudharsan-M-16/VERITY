
package com.verity.runtime;

import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DeadLetters {
    public record Entry(long workId, UUID eventId, String reason, int failureCount, int retryCycle) {}

    public enum Disposition { REDRIVEN, DUPLICATE, NOT_FOUND, NOT_ELIGIBLE }

    public record Result(UUID eventId, Disposition disposition, Integer retryCycle, UUID correlationId) {}

    private final JdbcTemplate jdbc;

    public DeadLetters(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(readOnly = true)
    public List<Entry> list(String tenant, long after, int limit) {
        return jdbc.query("""
                SELECT work_id,event_id,reason,attempt_count,retry_cycle FROM work_items
                WHERE tenant_id=? AND status='QUARANTINED' AND work_id>? ORDER BY work_id LIMIT ?
                """, (rs, n) -> new Entry(rs.getLong(1), rs.getObject(2, UUID.class), rs.getString(3),
                rs.getInt(4), rs.getInt(5)), tenant, after, limit);
    }

    @Transactional
    public Result redrive(String tenant, UUID eventId, String key, String actor) {
        UUID correlation = UUID.randomUUID();
        record Work(String state, String reason, int cycle) {}
        var work = jdbc.query("""
                SELECT status,reason,retry_cycle FROM work_items
                WHERE tenant_id=? AND event_id=? FOR UPDATE
                """, (rs, n) -> new Work(rs.getString(1), rs.getString(2), rs.getInt(3)), tenant, eventId);
        if (work.isEmpty()) {
            return new Result(eventId, Disposition.NOT_FOUND, null, correlation);
        }
        var prior = jdbc.query("""
                SELECT retry_cycle,correlation_id FROM redrive_requests WHERE tenant_id=? AND event_id=? AND request_key=?
                """, (rs, n) -> new Result(eventId, Disposition.DUPLICATE, rs.getInt(1), rs.getObject(2, UUID.class)),
                tenant, eventId, key);
        if (!prior.isEmpty()) {
            return prior.getFirst();
        }
        var current = work.getFirst();
        if (!"QUARANTINED".equals(current.state()) || !("RETRIES_EXHAUSTED".equals(current.reason())
                || "PROCESSING_DATA_ERROR".equals(current.reason()))) {
            return new Result(eventId, Disposition.NOT_ELIGIBLE, current.cycle(), correlation);
        }
        int cycle = Math.incrementExact(current.cycle());
        jdbc.update("""
                UPDATE work_items SET status='RETRY',reason=NULL,attempt_count=0,retry_cycle=?,
                    available_at=clock_timestamp(),completed_at=NULL WHERE tenant_id=? AND event_id=?
                """, cycle, tenant, eventId);
        jdbc.update("""
                INSERT INTO redrive_requests (tenant_id,event_id,request_key,retry_cycle,actor,correlation_id)
                VALUES (?,?,?,?,?,?)
                """, tenant, eventId, key, cycle, actor, correlation);
        jdbc.update("INSERT INTO audit_events (tenant_id,event_id,action,actor,correlation_id) VALUES (?,?,'REDRIVEN',?,?)",
                tenant, eventId, actor, correlation);
        return new Result(eventId, Disposition.REDRIVEN, cycle, correlation);
    }
}
