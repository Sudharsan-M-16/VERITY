package com.verity.matching;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowCallbackHandler;

public final class ReconciliationLock {
    private ReconciliationLock() {}

    public static void forTenant(JdbcTemplate jdbc, String tenant) {
        jdbc.query("SELECT pg_advisory_xact_lock(hashtextextended(?, 923732))",
                (RowCallbackHandler) result -> {}, tenant);
    }

    public static boolean tryForTenant(JdbcTemplate jdbc, String tenant) {
        return Boolean.TRUE.equals(jdbc.queryForObject("SELECT pg_try_advisory_xact_lock(hashtextextended(?, 923732))",
                Boolean.class, tenant));
    }

    static void forPayoutReceipts(JdbcTemplate jdbc, String tenant, String payout) {
        jdbc.query("SELECT lock_payout_receipts(?,?)", (RowCallbackHandler) result -> {}, tenant, payout);
    }

    enum Scope { PAYMENT, PAYOUT }

    // Caller holds the tenant lock against workers and policy changes. Serialize
    // against ingress too, then use a fresh READ COMMITTED snapshot. A decision
    // can be the latest version and still predate an acknowledged receipt.
    static boolean evidenceCurrent(JdbcTemplate jdbc, Scope scope, String tenant, String ref, long version) {
        if (scope == Scope.PAYMENT) {
            jdbc.query("SELECT lock_payment_receipts(?,?)", (RowCallbackHandler) result -> {}, tenant, ref);
        } else {
            forPayoutReceipts(jdbc, tenant, ref);
        }
        String kind = scope == Scope.PAYMENT ? "payment" : "payout";
        return Boolean.TRUE.equals(jdbc.queryForObject("""
                SELECT NOT EXISTS (
                    SELECT FROM source_events e
                    LEFT JOIN work_items w USING (tenant_id,event_id)
                    LEFT JOIN projection_refreshes r USING (tenant_id,event_id)
                    LEFT JOIN %1$s_evidence proof ON proof.tenant_id=e.tenant_id AND proof.event_id=e.event_id
                        AND proof.%1$s_ref=e.%1$s_ref AND proof.decision_id=?
                    WHERE e.tenant_id=? AND e.%1$s_ref=? AND (
                        proof.event_id IS NULL OR w.status IS NULL OR w.status IN ('READY','RETRY','WAITING')
                        OR (r.pending AND ?)
                        OR w.reason IN ('PROCESSING_DATA_ERROR','RETRIES_EXHAUSTED')
                    )
                )
                """.formatted(kind), Boolean.class, version, tenant, ref, scope == Scope.PAYMENT));
    }
}
