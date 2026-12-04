package com.verity.matching;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowCallbackHandler;

public final class ReconciliationLock {
    private ReconciliationLock() {}

    public static void forTenant(JdbcTemplate jdbc, String tenant) {
        jdbc.query("SELECT pg_advisory_xact_lock(hashtextextended(?, 923732))",
                (RowCallbackHandler) result -> {}, tenant);
    }

    static void forPayoutReceipts(JdbcTemplate jdbc, String tenant, String payout) {
        jdbc.query("SELECT lock_payout_receipts(?,?)", (RowCallbackHandler) result -> {}, tenant, payout);
    }
}
