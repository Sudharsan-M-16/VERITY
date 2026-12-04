
package com.verity.domain;

import java.time.Instant;

public record Event(int schemaVersion, String tenantId, Source source, String sourceEventId,
                    String sourceRecordId, Type eventType, String paymentRef, String orderRef,
                    String payoutRef, String relatedRecordRef, long amountMinor, String currency,
                    Instant occurredAt, Long sourceSequence) {
    public enum Source { MERCHANT, PROCESSOR, BANK }

    public enum Type {
        ORDER_CREATED(Source.MERCHANT, true, false, false, false),
        AUTHORIZED(Source.PROCESSOR, true, false, false, false),
        CAPTURE(Source.PROCESSOR, true, false, false, false),
        CAPTURE_FAILED(Source.PROCESSOR, true, false, false, false),
        PROCESSING_FEE(Source.PROCESSOR, true, false, true, false),
        REFUND(Source.PROCESSOR, true, false, true, false),
        CHARGEBACK_DEBIT(Source.PROCESSOR, true, false, true, false),
        CHARGEBACK_REVERSAL(Source.PROCESSOR, true, false, true, false),
        PAYOUT_DECLARED(Source.PROCESSOR, false, true, false, false),
        BANK_SETTLEMENT(Source.BANK, false, true, false, false),
        BANK_REVERSAL(Source.BANK, false, true, true, true),
        SOURCE_WINDOW_CLOSED(Source.BANK, false, true, false, false),
        MERCHANT_WINDOW_CLOSED(Source.MERCHANT, true, false, false, false),
        PROCESSOR_WINDOW_CLOSED(Source.PROCESSOR, true, false, false, false);

        public boolean closure() {
            return this == SOURCE_WINDOW_CLOSED || this == MERCHANT_WINDOW_CLOSED || this == PROCESSOR_WINDOW_CLOSED;
        }

        public final Source source;
        public final boolean needsPayment;
        public final boolean needsPayout;
        public final boolean needsRelated;
        public final boolean negative;

        Type(Source source, boolean payment, boolean payout, boolean related, boolean negative) {
            this.source = source;
            needsPayment = payment;
            needsPayout = payout;
            needsRelated = related;
            this.negative = negative;
        }
    }
}
