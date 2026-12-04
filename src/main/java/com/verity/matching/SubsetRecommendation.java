package com.verity.matching;

import java.math.BigInteger;
import java.time.Duration;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;

final class SubsetRecommendation {
    static final int EVIDENCE_LIMIT = 256;
    static final int VERSION = 1;

    record Settings(int algorithmVersion, int limit, int amountToleranceMinor, int timeToleranceMinutes) {}
    record Evidence(UUID id, String type, String record, String related, long amount, String currency,
                    OffsetDateTime occurredAt, String state, String reason) {}
    record Outcome(String status, List<UUID> candidates, int qualifiedCandidates, int subsetsExamined) {
        static Outcome abstain(String status) {
            return new Outcome(status, List.of(), 0, 0);
        }
    }

    private SubsetRecommendation() {}

    static Outcome evaluate(UUID anchorId, List<Evidence> evidence, Settings settings) {
        if (settings.algorithmVersion() != VERSION) {
            throw new IllegalArgumentException("Unsupported recommendation algorithm");
        }
        if (evidence.size() > EVIDENCE_LIMIT) {
            return Outcome.abstain("EVIDENCE_LIMIT");
        }
        var anchor = evidence.stream().filter(row -> row.id().equals(anchorId)).findFirst().orElseThrow();
        if (!anchor.currency().equals("INR")) {
            return Outcome.abstain("UNSUPPORTED_CURRENCY");
        }
        boolean bankAnchor = anchor.type().equals("BANK_SETTLEMENT");
        if ((!bankAnchor && !anchor.type().equals("PAYOUT_DECLARED")) || anchor.amount() <= 0) {
            return Outcome.abstain("INVALID_ANCHOR");
        }
        if (evidence.stream().anyMatch(row -> !row.state().equals("DONE")
                || row.reason() != null || row.type().equals("BANK_REVERSAL"))) {
            return Outcome.abstain("INSUFFICIENT_EVIDENCE");
        }
        String opposite = bankAnchor ? "PAYOUT_DECLARED" : "BANK_SETTLEMENT";
        Duration window = Duration.ofMinutes(settings.timeToleranceMinutes());
        var candidates = evidence.stream().filter(row -> row.type().equals(opposite)
                        && row.currency().equals(anchor.currency()) && row.amount() > 0
                        && Duration.between(anchor.occurredAt(), row.occurredAt()).abs().compareTo(window) <= 0)
                .filter(row -> referencesAgree(bankAnchor ? anchor : row, bankAnchor ? row : anchor))
                .sorted(Comparator.comparing(Evidence::id)).toList();
        if (candidates.size() > settings.limit()) {
            return new Outcome("CANDIDATE_LIMIT", List.of(), candidates.size(), 0);
        }
        if (candidates.stream().map(Evidence::record).distinct().count() != candidates.size()) {
            return new Outcome("AMBIGUOUS_REFERENCE", List.of(), candidates.size(), 0);
        }
        return search(anchor, candidates, settings.amountToleranceMinor());
    }

    private static boolean referencesAgree(Evidence bank, Evidence declaration) {
        return bank.related() == null || bank.related().equals(declaration.record());
    }

    private static Outcome search(Evidence anchor, List<Evidence> candidates, int tolerance) {
        BigInteger expected = BigInteger.valueOf(anchor.amount());
        BigInteger bound = BigInteger.valueOf(tolerance);
        int combinations = 1 << candidates.size();
        int matched = 0;
        for (int subset = 1; subset < combinations; subset++) {
            BigInteger amount = BigInteger.ZERO;
            for (int i = 0; i < candidates.size(); i++) {
                if ((subset & (1 << i)) != 0) {
                    amount = amount.add(BigInteger.valueOf(candidates.get(i).amount()));
                }
            }
            if (amount.subtract(expected).abs().compareTo(bound) <= 0) {
                if (matched != 0) {
                    return new Outcome("AMBIGUOUS", List.of(), candidates.size(), subset);
                }
                matched = subset;
            }
        }
        var choice = new ArrayList<UUID>();
        for (int i = 0; i < candidates.size(); i++) {
            if ((matched & (1 << i)) != 0) {
                choice.add(candidates.get(i).id());
            }
        }
        return new Outcome(matched == 0 ? "NO_MATCH" : "UNIQUE", List.copyOf(choice), candidates.size(), combinations - 1);
    }
}
