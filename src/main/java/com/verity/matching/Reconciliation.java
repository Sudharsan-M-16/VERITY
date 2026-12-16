
package com.verity.matching;

import com.verity.domain.Event.Type;
import java.math.BigInteger;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public final class Reconciliation {
    private Reconciliation() {}

    public record Input(UUID eventId, String source, Type type, String record, String orderRef, String relatedRef,
                        long amount, OffsetDateTime occurredAt, String state, String reason) {
        boolean eligible() {
            return "DONE".equals(state) && reason == null;
        }
    }

    public record Payout(String payoutRef, String currency, int ruleVersion, String status, String reason,
                         BigInteger grossMinor, BigInteger feeMinor, BigInteger refundMinor, BigInteger chargebackMinor,
                         BigInteger chargebackReversalMinor, BigInteger expectedNetMinor, BigInteger declaredNetMinor,
                         BigInteger observedNetMinor, BigInteger deltaMinor, boolean sourceWindowComplete,
                         OffsetDateTime bankCutoff, List<UUID> evidenceEventIds, List<UUID> allocatedEventIds) {}

    public record Payment(String paymentRef, String currency, int ruleVersion, String status, String reason,
                          Long expectedMinor, Long observedMinor, BigInteger deltaMinor, List<UUID> evidenceEventIds,
                          @com.fasterxml.jackson.annotation.JsonInclude(com.fasterxml.jackson.annotation.JsonInclude.Include.NON_NULL)
                          BigInteger excessDebitMinor) {}

    public static Payout payout(String ref, List<Input> input) {
        return payout(ref, input, 1, null);
    }

    public static Payout payout(String ref, List<Input> input, int version, Integer maxBankCandidates) {
        return payout(ref, input, version, maxBankCandidates, false, false);
    }

    static Payout payout(String ref, List<Input> input, int version, Integer maxBankCandidates,
                         boolean manuallyOwned, boolean released) {
        List<Input> eligible = input.stream().filter(Input::eligible).toList();
        var declarations = ofType(eligible, Type.PAYOUT_DECLARED);
        var banks = ofType(eligible, Type.BANK_SETTLEMENT);
        var bankReversals = ofType(eligible, Type.BANK_REVERSAL);
        var candidates = released ? liveBankCandidates(banks, bankReversals) : banks;
        var closures = ofType(eligible, Type.SOURCE_WINDOW_CLOSED);
        var gross = sum(eligible, Type.CAPTURE);
        var fee = sum(eligible, Type.PROCESSING_FEE);
        var refunds = sum(eligible, Type.REFUND);
        var chargebacks = sum(eligible, Type.CHARGEBACK_DEBIT);
        var chargebackReversals = sum(eligible, Type.CHARGEBACK_REVERSAL);
        var expected = gross.subtract(fee).subtract(refunds).subtract(chargebacks).add(chargebackReversals);
        BigInteger declared = declarations.size() == 1 ? sum(declarations, Type.PAYOUT_DECLARED) : null;
        boolean exceedsCandidateLimit = maxBankCandidates != null && candidates.size() > maxBankCandidates;
        boolean explicitSplit = !exceedsCandidateLimit && declarations.size() == 1 && candidates.size() > 1
                && candidates.stream().allMatch(bank -> declarations.getFirst().record().equals(bank.relatedRef()));
        boolean wrongDeclaration = declarations.size() == 1 && candidates.size() == 1
                && candidates.getFirst().relatedRef() != null
                && !declarations.getFirst().record().equals(candidates.getFirst().relatedRef());
        BigInteger observed = candidates.size() == 1 || explicitSplit
                ? sum(banks, Type.BANK_SETTLEMENT).add(sum(bankReversals, Type.BANK_REVERSAL)) : null;
        BigInteger delta = observed == null ? null : observed.subtract(expected);
        var cutoff = closures.stream().map(Input::occurredAt).max(OffsetDateTime::compareTo).orElse(null);
        boolean complete = cutoff != null && declarations.size() == 1
                && !declarations.getFirst().occurredAt().isAfter(cutoff);
        String status;
        String reason;
        if (hasReason(input, "ECONOMIC_CONFLICT")) {
            status = reason = "ECONOMIC_CONFLICT";
        } else if (hasReason(input, "PROCESSING_DATA_ERROR")) {
            status = "INVALID_LIFECYCLE";
            reason = "PROCESSING_DATA_ERROR";
        } else if (exceedsCandidateLimit) {
            status = "AMBIGUOUS";
            reason = "BANK_CANDIDATE_LIMIT_EXCEEDED";
        } else if (declarations.size() > 1 || candidates.size() > 1 && !explicitSplit) {
            status = "AMBIGUOUS";
            reason = declarations.size() > 1 ? "MULTIPLE_PAYOUT_DECLARATIONS" : "MULTIPLE_BANK_SETTLEMENTS";
        } else if (hasReason(input, "INVALID_LIFECYCLE") || hasReason(input, "RETRIES_EXHAUSTED")) {
            status = reason = "INVALID_LIFECYCLE";
        } else if (wrongDeclaration) {
            status = "INVALID_LIFECYCLE";
            reason = "BANK_DECLARATION_REFERENCE_DIFFERS";
        } else if (input.stream().anyMatch(i -> "WAITING".equals(i.state()) || "READY".equals(i.state()) || "RETRY".equals(i.state()))) {
            status = "PENDING";
            reason = "UNPROCESSED_EVIDENCE";
        } else if (declared == null || gross.signum() == 0) {
            status = "PENDING";
            reason = declared == null ? "NO_DECLARATION" : "NO_CAPTURE_MEMBERS";
        } else if (expected.compareTo(declared) != 0) {
            status = observed == null ? "PENDING" : "AMOUNT_MISMATCH";
            reason = "DECLARATION_MEMBER_TOTAL_DIFFERS";
        } else if (observed == null) {
            status = complete && declared.signum() > 0 ? "MISSING_BANK" : "PENDING";
            reason = complete && declared.signum() > 0 ? "BANK_WINDOW_CLOSED" : "AWAITING_BANK_EVIDENCE";
        } else if (delta.signum() != 0) {
            status = "AMOUNT_MISMATCH";
            reason = "BANK_NET_DIFFERS";
        } else if (manuallyOwned) {
            status = "AMBIGUOUS";
            reason = "MANUAL_ALLOCATION_REQUIRES_REVIEW";
        } else {
            status = "MATCHED";
            reason = "EXPLICIT_PAYOUT_NET_AGREES";
        }

        List<UUID> allocated = new ArrayList<>();
        if ("MATCHED".equals(status)) {
            eligible.stream().filter(i -> switch (i.type()) {
                case CAPTURE, PROCESSING_FEE, REFUND, CHARGEBACK_DEBIT, CHARGEBACK_REVERSAL, BANK_SETTLEMENT,
                     BANK_REVERSAL -> true;
                default -> false;
            }).map(Input::eventId).forEach(allocated::add);
        }
        return new Payout(ref, "INR", version, status, reason, gross, fee, refunds, chargebacks, chargebackReversals,
                expected, declared, observed, delta, complete, cutoff, input.stream().map(Input::eventId).toList(),
                List.copyOf(allocated));
    }

    private static List<Input> liveBankCandidates(List<Input> banks, List<Input> reversals) {
        var reversedAmounts = new HashMap<String, BigInteger>();
        reversals.forEach(reversal -> reversedAmounts.merge(reversal.relatedRef(),
                BigInteger.valueOf(reversal.amount()).abs(), BigInteger::add));
        // On release, fully returned receipts no longer compete for attribution. Both movements stay in the cash net.
        var live = banks.stream().filter(bank -> !BigInteger.valueOf(bank.amount()).abs()
                .equals(reversedAmounts.get(bank.record()))).toList();
        return live.isEmpty() ? banks : live;
    }

    public static Payment payment(String ref, List<Input> input) {
        // Preserve the original rule for histories outside the new overlap policy.
        boolean overlap = input.stream().anyMatch(i -> i.eligible() && i.type() == Type.REFUND)
                && input.stream().anyMatch(i -> i.eligible() && i.type() == Type.CHARGEBACK_DEBIT);
        return payment(ref, input, overlap ? 2 : 1);
    }

    public static Payment payment(String ref, List<Input> input, int version) {
        if (version != 1 && version != 2) {
            throw new IllegalArgumentException("Unsupported payment rule version");
        }
        List<Input> eligible = input.stream().filter(Input::eligible).toList();
        var orders = ofType(eligible, Type.ORDER_CREATED);
        var captures = ofType(eligible, Type.CAPTURE);
        var failures = ofType(eligible, Type.CAPTURE_FAILED);
        Input order = orders.size() == 1 ? orders.getFirst() : null;
        Input capture = captures.size() == 1 ? captures.getFirst() : null;
        Long expected = order == null ? null : order.amount();
        Long observed = capture == null ? null : capture.amount();
        BigInteger delta = expected == null || observed == null ? null
                : BigInteger.valueOf(observed).subtract(BigInteger.valueOf(expected));
        // Posted refunds and confirmed dispute debits are separate cash claims.
        // Neither can erase the other. Only linked reversals reduce the latter.
        BigInteger excess = version == 2 && capture != null
                ? sum(eligible, Type.REFUND).add(sum(eligible, Type.CHARGEBACK_DEBIT))
                    .subtract(sum(eligible, Type.CHARGEBACK_REVERSAL))
                    .subtract(BigInteger.valueOf(capture.amount())).max(BigInteger.ZERO)
                : null;
        String status;
        String reason;
        if (hasReason(input, "ECONOMIC_CONFLICT")) {
            status = reason = "ECONOMIC_CONFLICT";
        } else if (hasReason(input, "PROCESSING_DATA_ERROR")) {
            status = "INVALID_LIFECYCLE";
            reason = "PROCESSING_DATA_ERROR";
        } else if (orders.size() > 1 || captures.size() > 1) {
            status = "AMBIGUOUS";
            reason = "MULTIPLE_EXACT_REFERENCE_CANDIDATES";
        } else if (hasReason(input, "INVALID_LIFECYCLE") || hasReason(input, "RETRIES_EXHAUSTED")) {
            status = reason = "INVALID_LIFECYCLE";
        } else if (excess != null && excess.signum() > 0) {
            status = "STATUS_MISMATCH";
            reason = "REFUND_AND_DISPUTE_EXCEED_CAPTURE";
        } else if (order != null && !failures.isEmpty()) {
            status = "STATUS_MISMATCH";
            reason = "PROCESSOR_REPORTED_CAPTURE_FAILURE";
        } else if (input.stream().anyMatch(i -> ("READY".equals(i.state()) || "RETRY".equals(i.state()) || "WAITING".equals(i.state())))) {
            status = "PENDING";
            reason = "UNPROCESSED_EVIDENCE";
        } else if (order != null && capture == null && closes(eligible, Type.PROCESSOR_WINDOW_CLOSED, order)) {
            status = "MISSING_PROCESSOR";
            reason = "PROCESSOR_WINDOW_CLOSED";
        } else if (capture != null && order == null && closes(eligible, Type.MERCHANT_WINDOW_CLOSED, capture)) {
            status = "MISSING_MERCHANT";
            reason = "MERCHANT_WINDOW_CLOSED";
        } else if (order == null || capture == null) {
            status = "PENDING";
            reason = "MISSING_EXACT_REFERENCE_COUNTERPART";
        } else if (capture.orderRef() != null && !Objects.equals(capture.orderRef(), order.orderRef())) {
            status = "STATUS_MISMATCH";
            reason = "ORDER_REFERENCE_DIFFERS";
        } else if (delta.signum() != 0) {
            status = "AMOUNT_MISMATCH";
            reason = "CAPTURE_AMOUNT_DIFFERS";
        } else {
            status = "MATCHED";
            reason = "EXACT_PAYMENT_REFERENCE_AGREES";
        }
        return new Payment(ref, "INR", version, status, reason, expected, observed, delta,
                input.stream().map(Input::eventId).toList(), excess);
    }

    private static boolean closes(List<Input> evidence, Type closingType, Input counterpart) {
        return evidence.stream().anyMatch(i -> i.type() == closingType && !i.occurredAt().isBefore(counterpart.occurredAt()));
    }

    private static List<Input> ofType(List<Input> input, Type type) {
        return input.stream().filter(i -> i.type() == type).toList();
    }

    private static BigInteger sum(List<Input> input, Type type) {
        return input.stream().filter(i -> i.type() == type).map(i -> BigInteger.valueOf(i.amount()))
                .reduce(BigInteger.ZERO, BigInteger::add);
    }

    private static boolean hasReason(List<Input> input, String reason) {
        return input.stream().anyMatch(i -> reason.equals(i.reason()));
    }
}
