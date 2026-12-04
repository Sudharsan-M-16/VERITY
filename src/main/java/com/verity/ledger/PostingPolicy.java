
package com.verity.ledger;

import com.verity.domain.Event.Type;
import java.util.Optional;

public final class PostingPolicy {
    private PostingPolicy() {}

    public record Posting(String debit, String credit, long amountMinor) {}

    public static Optional<Posting> posting(Type type, long amount) {
        return Optional.ofNullable(switch (type) {
            case CAPTURE -> new Posting("PROCESSOR_RECEIVABLE", "SALES_REVENUE", amount);
            case PROCESSING_FEE -> new Posting("PROCESSING_FEE_EXPENSE", "PROCESSOR_RECEIVABLE", amount);
            case REFUND -> new Posting("SALES_RETURNS", "PROCESSOR_RECEIVABLE", amount);
            case CHARGEBACK_DEBIT -> new Posting("CHARGEBACK_EXPENSE", "PROCESSOR_RECEIVABLE", amount);
            case CHARGEBACK_REVERSAL -> new Posting("PROCESSOR_RECEIVABLE", "CHARGEBACK_EXPENSE", amount);
            case BANK_SETTLEMENT -> new Posting("BANK_CASH", "PROCESSOR_RECEIVABLE", amount);
            case BANK_REVERSAL -> new Posting("PROCESSOR_RECEIVABLE", "BANK_CASH", Math.negateExact(amount));
            default -> null;
        });
    }

    public static Type parentType(Type type) {
        return switch (type) {
            case PROCESSING_FEE, REFUND, CHARGEBACK_DEBIT -> Type.CAPTURE;
            case BANK_REVERSAL -> Type.BANK_SETTLEMENT;
            case CHARGEBACK_REVERSAL -> Type.CHARGEBACK_DEBIT;
            default -> null;
        };
    }
}
