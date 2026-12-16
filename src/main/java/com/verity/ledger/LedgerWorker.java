
package com.verity.ledger;

import com.verity.domain.Event.Type;
import com.verity.matching.Decisions;
import com.verity.matching.ReconciliationLock;
import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.util.Objects;
import java.util.UUID;
import java.util.Set;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DataAccessException;
import org.springframework.transaction.TransactionStatus;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class LedgerWorker {
    private static final Set<String> RETRYABLE_SQLSTATES = Set.of("40001", "40P01", "55P03", "57014");
    private static final Set<String> RECORD_ERRORS = Set.of("22001", "22003");
    private record Work(Fact event, int failures, int cycle, String reason) {}
    private record Fact(UUID id, String tenant, String source, Type type, String record, String payment,
                        String order, String payout, String related, String currency, long amount,
                        OffsetDateTime occurredAt) {
        boolean sameEconomics(Fact other) {
            return amount == other.amount && currency.equals(other.currency)
                    && Objects.equals(payment, other.payment) && Objects.equals(order, other.order)
                    && Objects.equals(payout, other.payout) && Objects.equals(related, other.related)
                    && occurredAt.isEqual(other.occurredAt);
        }
    }

    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;
    private final Decisions decisions;
    private final int maxAttempts;
    private final boolean serializable;
    private final String globalClaimSql;
    private final String tenantClaimSql;
    private final String otherTenantClaimSql;
    // A single scheduling hint only. The row lock and tenant lock remain authoritative.
    private final AtomicReference<String> contendedTenant = new AtomicReference<>();

    LedgerWorker(JdbcTemplate jdbc, TransactionTemplate tx, Decisions decisions,
                 @Value("${VERITY_WORKER_MAX_FAILURES:5}") int maxAttempts,
                 @Value("${VERITY_WORKER_ISOLATION:read_committed}") String isolation,
                 @Value("${VERITY_WORKER_CLAIM_LAYOUT:joined}") String claimLayout) {
        if (maxAttempts < 1 || maxAttempts > 20) {
            throw new IllegalArgumentException("VERITY_WORKER_MAX_FAILURES must be between 1 and 20");
        }
        this.maxAttempts = maxAttempts;
        this.jdbc = jdbc;
        serializable = switch (isolation) {
            case "read_committed" -> false;
            case "serializable" -> true;
            default -> throw new IllegalArgumentException("Unsupported worker isolation");
        };
        String claimSql = switch (claimLayout) {
            case "joined" -> joinedClaimSql();
            case "staged" -> stagedClaimSql(false);
            case "keyed" -> stagedClaimSql(true);
            default -> throw new IllegalArgumentException("Unsupported worker claim layout");
        };
        globalClaimSql = claimSql.replace("/* tenant filter */", "");
        tenantClaimSql = claimSql.replace("/* tenant filter */", "AND w.tenant_id=?");
        otherTenantClaimSql = claimSql.replace("/* tenant filter */", "AND w.tenant_id<>?");
        this.tx = new TransactionTemplate(java.util.Objects.requireNonNull(tx.getTransactionManager()));
        this.tx.setIsolationLevel(serializable ? TransactionDefinition.ISOLATION_SERIALIZABLE
                : TransactionDefinition.ISOLATION_READ_COMMITTED);
        this.decisions = decisions;
        this.tx.setTimeout(15);
    }

    public boolean processOne() {
        return processBatch(1) != 0;
    }

    public int processBatch(int limit) {
        if (limit < 1 || limit > 32) {
            throw new IllegalArgumentException("Work batch limit must be between 1 and 32");
        }
        for (int attempt = 1; ; attempt++) {
            try {
                return executeBatch(limit);
            } catch (RuntimeException failure) {
                if (!serializable || !snapshotFailure(sqlState(failure)) || attempt >= maxAttempts) {
                    throw failure;
                }
                try {
                    Thread.sleep(ThreadLocalRandom.current().nextInt(5, 31));
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw failure;
                }
            }
        }
    }

    private int executeBatch(int limit) {
        return tx.execute(status -> {
            String busy = contendedTenant.getAndSet(null);
            Work first = busy == null ? null : claim(otherTenantClaimSql, busy);
            if (first == null) {
                first = claim(globalClaimSql);
            }
            if (first == null) {
                return refreshProjection() ? 1 : 0;
            }
            String tenant = first.event().tenant();
            Work work = first;
            int claimed = 0;
            do {
                claimed++;
                if (!handle(work, status, claimed == 1, limit == 1) || claimed == limit) {
                    break;
                }
                work = claim(tenantClaimSql, tenant);
            } while (work != null);
            return claimed;
        });
    }

    private Work claim(String sql, Object... arguments) {
        var rows = jdbc.query(sql, (rs, row) -> new Work(fact(rs), rs.getInt("attempt_count"),
                rs.getInt("retry_cycle"), rs.getString("work_reason")), arguments);
        return rows.isEmpty() ? null : rows.getFirst();
    }

    private static String joinedClaimSql() {
        return """
                SELECT w.attempt_count,w.retry_cycle,w.reason AS work_reason,e.*
                FROM work_items w JOIN source_events e USING (tenant_id,event_id)
                WHERE w.status IN ('READY','RETRY','WAITING')
                  AND (w.status='READY' OR (w.status='RETRY' AND w.available_at<=clock_timestamp()) OR (w.status='WAITING' AND EXISTS (
                    SELECT 1 FROM economic_facts f
                    WHERE f.tenant_id=e.tenant_id AND f.source=e.source
                      AND f.event_type=w.reason AND f.source_record_id=e.related_record_ref)))
                /* tenant filter */ ORDER BY w.work_id LIMIT 1 FOR UPDATE OF w SKIP LOCKED
                """;
    }

    private static String stagedClaimSql(boolean keyed) {
        String prerequisite = keyed ? """
                SELECT 1 FROM economic_facts f
                WHERE f.tenant_id=w.tenant_id AND f.event_type=w.reason
                  AND (f.source,f.source_record_id) = (
                    SELECT e.source,e.related_record_ref FROM source_events e
                    WHERE e.tenant_id=w.tenant_id AND e.event_id=w.event_id)
                """ : """
                SELECT 1 FROM source_events e JOIN economic_facts f
                  ON f.tenant_id=e.tenant_id AND f.source=e.source
                 AND f.event_type=w.reason AND f.source_record_id=e.related_record_ref
                WHERE e.tenant_id=w.tenant_id AND e.event_id=w.event_id
                """;
        return """
                WITH claimed AS MATERIALIZED (
                    SELECT w.tenant_id,w.event_id,w.attempt_count,w.retry_cycle,w.reason
                    FROM work_items w
                    WHERE w.status IN ('READY','RETRY','WAITING')
                      AND CASE w.status
                        WHEN 'READY' THEN true
                        WHEN 'RETRY' THEN w.available_at <= clock_timestamp()
                        WHEN 'WAITING' THEN EXISTS (%s)
                        ELSE false
                      END
                    /* tenant filter */ ORDER BY w.work_id LIMIT 1 FOR UPDATE OF w SKIP LOCKED
                )
                SELECT e.event_id,e.tenant_id,e.source,e.event_type,e.source_record_id,e.payment_ref,
                       e.order_ref,e.payout_ref,e.related_record_ref,e.currency,e.amount_minor,e.occurred_at,
                       c.attempt_count,c.retry_cycle,c.reason AS work_reason
                FROM claimed c JOIN source_events e USING (tenant_id,event_id)
                """.formatted(prerequisite);
    }

    // Reserve one opportunity during sustained ingress too. The usual drain
    // path handles any remaining refreshes as soon as the queue goes idle.
    public boolean refreshOne() {
        return Boolean.TRUE.equals(tx.execute(status -> refreshProjection()));
    }

    private boolean refreshProjection() {
        // V7 and V24 rebuild payment heads only. Reapplying the *current*
        // payout policy here could silently supersede an earlier attribution.
        // An exhausted receipt, on the other hand, invalidates both heads.
        record Refresh(Fact event, boolean failed) {}
        var pending = jdbc.query("""
                SELECT e.*,w.reason='RETRIES_EXHAUSTED' AS failed
                FROM projection_refreshes r JOIN source_events e USING (tenant_id,event_id)
                JOIN work_items w USING (tenant_id,event_id)
                WHERE r.pending ORDER BY r.tenant_id,r.event_id LIMIT 1 FOR UPDATE OF r SKIP LOCKED
                """, (rs, row) -> new Refresh(fact(rs), rs.getBoolean("failed")));
        if (pending.isEmpty()) {
            return false;
        }
        Refresh refresh = pending.getFirst();
        Fact event = refresh.event();
        if (!ReconciliationLock.tryForTenant(jdbc, event.tenant())) {
            return false;
        }
        decisions.update(event.tenant(), event.payment(), refresh.failed() ? event.payout() : null);
        jdbc.update("UPDATE projection_refreshes SET pending=false WHERE tenant_id=? AND event_id=?",
                event.tenant(), event.id());
        return true;
    }

    private void lockTenant(String tenant) {
        ReconciliationLock.forTenant(jdbc, tenant);
    }

    private boolean handle(Work work, TransactionStatus status, boolean first, boolean checkImmediately) {
        Fact event = work.event();
        if (first) {
            jdbc.execute("SET LOCAL lock_timeout = '2s'");
        }
        Object savepoint = status.createSavepoint();
        boolean processing = false;
        try {
            if (first) {
                lockTenant(event.tenant());
            }
            processing = true;
            process(event);
            processing = false;
            // A multi-event transaction validates every deferred journal constraint at commit.
            if (checkImmediately) {
                jdbc.execute("SET CONSTRAINTS journal_balanced_at_commit IMMEDIATE");
            }
            decisions.update(event.tenant(), event.payment(), event.payout());
            status.releaseSavepoint(savepoint);
            return true;
        } catch (DataAccessException failure) {
            String code = sqlState(failure);
            // Only data length/range errors within the record path are isolated.
            // Integrity checks, projections, infrastructure and unknown outcomes fail the transaction.
            boolean recordError = processing && RECORD_ERRORS.contains(code);
            if (!(recordError || RETRYABLE_SQLSTATES.contains(code)) || (serializable && snapshotFailure(code))) {
                throw failure;
            }
            status.rollbackToSavepoint(savepoint);
            status.releaseSavepoint(savepoint);
            if ("55P03".equals(code)) {
                deferContention(work);
            } else {
                // Rolling back the first savepoint also released its advisory lock.
                if (recordError && first) {
                    lockTenant(event.tenant());
                }
                scheduleFailure(work, code, recordError);
                if (recordError) {
                    decisions.update(event.tenant(), event.payment(), event.payout());
                }
            }
            return false;
        }
    }

    private void deferContention(Work work) {
        Fact event = work.event();
        jdbc.update("""
                UPDATE work_items SET status='RETRY',reason='LOCK_CONTENTION',
                    available_at=clock_timestamp() + (? * interval '1 millisecond')
                WHERE tenant_id=? AND event_id=?
                """, ThreadLocalRandom.current().nextInt(500, 1501), event.tenant(), event.id());
        if (!"LOCK_CONTENTION".equals(work.reason())) {
            jdbc.update("INSERT INTO audit_events (tenant_id,event_id,action,actor) VALUES (?,?,'RETRY:LOCK_CONTENTION','worker')",
                    event.tenant(), event.id());
        }
        contendedTenant.set(event.tenant());
    }

    private boolean snapshotFailure(String code) {
        return "40001".equals(code) || "40P01".equals(code);
    }

    private String sqlState(Throwable failure) {
        for (Throwable cause = failure; cause != null; cause = cause.getCause()) {
            if (cause instanceof SQLException sql && sql.getSQLState() != null) {
                return sql.getSQLState();
            }
        }
        return "";
    }

    private void scheduleFailure(Work work, String code, boolean recordError) {
        Fact event = work.event();
        int attempts = work.failures() + 1;
        boolean exhausted = recordError || attempts >= maxAttempts;
        String reason = recordError ? "PROCESSING_DATA_ERROR" : exhausted ? "RETRIES_EXHAUSTED" : "TRANSIENT_" + code;
        int ceiling = Math.min(10_000, 100 << Math.min(attempts - 1, 7));
        int delay = ThreadLocalRandom.current().nextInt(ceiling / 2, ceiling + 1);
        jdbc.update("""
                UPDATE work_items SET status=?,reason=?,attempt_count=?,available_at=clock_timestamp() +
                    (? * interval '1 millisecond'),completed_at=CASE WHEN ? THEN clock_timestamp() END
                WHERE tenant_id=? AND event_id=?
                """, exhausted ? "QUARANTINED" : "RETRY", reason,
                attempts, delay, exhausted, event.tenant(), event.id());
        if (exhausted && !recordError && (event.payment() != null || event.payout() != null)) {
            jdbc.update("""
                    INSERT INTO projection_refreshes (tenant_id,event_id) VALUES (?,?)
                    ON CONFLICT (tenant_id,event_id) DO UPDATE SET pending=true
                    """, event.tenant(), event.id());
        }
        jdbc.update("INSERT INTO work_failures (tenant_id,event_id,retry_cycle,attempt,sqlstate) VALUES (?,?,?,?,?)",
                event.tenant(), event.id(), work.cycle(), attempts, code);
        jdbc.update("INSERT INTO audit_events (tenant_id,event_id,action,actor) VALUES (?,?,?,'worker')",
                event.tenant(), event.id(), exhausted ? "QUARANTINED:" + reason : "RETRY:" + code);
    }

    private void process(Fact e) {
        Fact existing = lookup(e.tenant(), e.source(), e.type(), e.record());
        if (existing != null) {
            finish(e, existing.sameEconomics(e) ? "DONE" : "QUARANTINED",
                    existing.sameEconomics(e) ? "DUPLICATE_ECONOMIC_EFFECT" : "ECONOMIC_CONFLICT");
            return;
        }

        Type parentType = PostingPolicy.parentType(e.type());
        UUID reversalOf = null;
        if (parentType != null) {
            Fact parent = lookup(e.tenant(), e.source(), parentType, e.related());
            if (parent == null) {
                finish(e, "WAITING", parentType.name());
                return;
            }
            if (!Objects.equals(parent.payment(), e.payment()) || !parent.currency().equals(e.currency())
                    || e.occurredAt().isBefore(parent.occurredAt())
                    || e.type() == Type.BANK_REVERSAL && !Objects.equals(e.payout(), parent.payout())) {
                finish(e, "QUARANTINED", "INVALID_LIFECYCLE");
                return;
            }
            if (e.type() != Type.PROCESSING_FEE && exceedsParent(e, parent)) {
                finish(e, "QUARANTINED", "INVALID_LIFECYCLE");
                return;
            }
            if (e.type() == Type.BANK_REVERSAL || e.type() == Type.CHARGEBACK_REVERSAL) {
                reversalOf = jdbc.queryForObject("SELECT journal_id FROM journals WHERE tenant_id=? AND event_id=?",
                        UUID.class, e.tenant(), parent.id());
            }
        }

        jdbc.update("""
                INSERT INTO economic_facts (tenant_id,source,event_type,source_record_id,event_id) VALUES (?,?,?,?,?)
                """, e.tenant(), e.source(), e.type().name(), e.record(), e.id());
        var posting = PostingPolicy.posting(e.type(), e.amount());
        if (posting.isPresent()) {
            post(e, posting.get(), reversalOf);
        }
        finish(e, "DONE", null);
    }

    private boolean exceedsParent(Fact e, Fact parent) {
        BigDecimal used = jdbc.queryForObject("""
                SELECT coalesce(sum(abs(e.amount_minor::numeric)),0)
                FROM economic_facts f JOIN source_events e USING (tenant_id,event_id)
                WHERE f.tenant_id=? AND f.source=? AND f.event_type=? AND e.related_record_ref=?
                """, BigDecimal.class, e.tenant(), e.source(), e.type().name(), e.related());
        return used.add(BigDecimal.valueOf(e.amount()).abs()).compareTo(BigDecimal.valueOf(parent.amount())) > 0;
    }

    private void post(Fact e, PostingPolicy.Posting posting, UUID reversalOf) {
        UUID journal = UUID.randomUUID();
        String key = e.source() + ":" + e.type() + ":" + e.record();
        jdbc.update("""
                INSERT INTO journals (tenant_id,journal_id,economic_effect_key,currency,event_id,reversal_of,effective_at)
                VALUES (?,?,?,?,?,?,?)
                """, e.tenant(), journal, key, e.currency(), e.id(), reversalOf, e.occurredAt());
        jdbc.update("""
                INSERT INTO journal_lines (tenant_id,journal_id,line_no,account_code,currency,side,amount_minor)
                VALUES (?,?,1,?,?,'DEBIT',?), (?,?,2,?,?,'CREDIT',?)
                """, e.tenant(), journal, posting.debit(), e.currency(), posting.amountMinor(),
                e.tenant(), journal, posting.credit(), e.currency(), posting.amountMinor());
    }

    private void finish(Fact e, String state, String reason) {
        jdbc.update("""
                UPDATE work_items SET status=?,reason=?,completed_at=CASE WHEN ?='WAITING' THEN NULL ELSE clock_timestamp() END
                WHERE tenant_id=? AND event_id=?
                """, state, reason, state, e.tenant(), e.id());
        jdbc.update("INSERT INTO audit_events (tenant_id,event_id,action,actor) VALUES (?,?,?,'worker')",
                e.tenant(), e.id(), reason == null ? state : state + ":" + reason);
    }

    private static Fact fact(ResultSet rs) throws SQLException {
        return new Fact(rs.getObject("event_id", UUID.class), rs.getString("tenant_id"), rs.getString("source"),
                Type.valueOf(rs.getString("event_type")), rs.getString("source_record_id"), rs.getString("payment_ref"),
                rs.getString("order_ref"), rs.getString("payout_ref"), rs.getString("related_record_ref"),
                rs.getString("currency"), rs.getLong("amount_minor"), rs.getObject("occurred_at", OffsetDateTime.class));
    }

    private Fact lookup(String tenant, String source, Type type, String record) {
        return jdbc.query("""
                SELECT e.* FROM economic_facts f JOIN source_events e USING (tenant_id,event_id)
                WHERE f.tenant_id=? AND f.source=? AND f.event_type=? AND f.source_record_id=?
                """, (rs, row) -> fact(rs), tenant, source, type.name(), record).stream().findFirst().orElse(null);
    }
}
