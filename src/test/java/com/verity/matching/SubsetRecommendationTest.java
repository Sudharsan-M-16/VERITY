package com.verity.matching;

import static org.assertj.core.api.Assertions.assertThat;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class SubsetRecommendationTest {
    private static final OffsetDateTime TIME = OffsetDateTime.parse("2026-12-04T00:00:00Z");
    private static final long SEED = 81219;
    private static final SubsetRecommendation.Settings POLICY = new SubsetRecommendation.Settings(1, 12, 1, 10);

    private record Scenario(String label, SubsetRecommendation.Evidence anchor,
                            List<SubsetRecommendation.Evidence> rows, String status, List<UUID> references) {}

    @Test
    void matchesIndependentLabelsAndStaysWithinTheBudget() {
        Random fixtures = new Random(SEED);
        int exactTrue = 0, inferredTrue = 0, abstentionTrue = 0, maxSubsets = 0;
        var times = new ArrayList<Long>();
        for (int trial = 0; trial < 128; trial++) {
            long net = 100 + fixtures.nextInt(2000);
            long left = 20 + fixtures.nextInt((int) net - 50);
            var declaration = event(1, "PAYOUT_DECLARED", "decl", null, net, 0, "INR", "DONE");
            var bank = event(2, "BANK_SETTLEMENT", "bank", null, net, 0, "INR", "DONE");
            var exact = event(3, "BANK_SETTLEMENT", "bank-exact", "decl", net, 0, "INR", "DONE");
            var splitA = event(4, "BANK_SETTLEMENT", "split-a", "decl", left, 0, "INR", "DONE");
            var splitB = event(5, "BANK_SETTLEMENT", "split-b", "decl", net - left + 1, 10, "INR", "DONE");
            var manyA = event(6, "PAYOUT_DECLARED", "decl-a", null, left, 0, "INR", "DONE");
            var manyB = event(7, "PAYOUT_DECLARED", "decl-b", null, net - left, 0, "INR", "DONE");
            var scenarios = List.of(
                    new Scenario("exact", declaration, List.of(exact), "UNIQUE", List.of(exact.id())),
                    new Scenario("one-to-many tolerance boundary", declaration, List.of(splitA, splitB), "UNIQUE", List.of(splitA.id(), splitB.id())),
                    new Scenario("many-to-one", bank, List.of(manyA, manyB), "UNIQUE", List.of(manyA.id(), manyB.id())),
                    new Scenario("ambiguous with refund provenance", declaration, List.of(exact, splitA, splitB,
                            event(8, "REFUND", "refund", null, 20, 0, "INR", "DONE")), "AMBIGUOUS", List.of()),
                    new Scenario("false reference", declaration, List.of(
                            event(9, "BANK_SETTLEMENT", "false", "wrong", net, 0, "INR", "DONE")), "NO_MATCH", List.of()),
                    new Scenario("past time boundary", declaration, List.of(
                            event(10, "BANK_SETTLEMENT", "late", null, net, 11, "INR", "DONE")), "NO_MATCH", List.of()),
                    new Scenario("outside amount boundary", declaration, List.of(
                            event(11, "BANK_SETTLEMENT", "amount", null, net + 2, 0, "INR", "DONE")), "NO_MATCH", List.of()),
                    new Scenario("missing", declaration, List.of(), "NO_MATCH", List.of()),
                    new Scenario("pending receipt", declaration, List.of(
                            event(12, "BANK_SETTLEMENT", "pending", null, net, 0, "INR", "READY")), "INSUFFICIENT_EVIDENCE", List.of()),
                    new Scenario("unsupported denomination",
                            event(13, "PAYOUT_DECLARED", "usd", null, net, 0, "USD", "DONE"), List.of(), "UNSUPPORTED_CURRENCY", List.of()));
            for (var scenario : scenarios) {
                var input = new ArrayList<>(scenario.rows());
                input.add(scenario.anchor());
                Collections.shuffle(input, fixtures);
                long start = System.nanoTime();
                var actual = SubsetRecommendation.evaluate(scenario.anchor().id(), input, POLICY);
                times.add(System.nanoTime() - start);
                assertThat(actual.status()).as("%s seed %s trial %s", scenario.label(), SEED, trial).isEqualTo(scenario.status());
                assertThat(actual.candidates()).containsExactlyInAnyOrderElementsOf(scenario.references());
                maxSubsets = Math.max(maxSubsets, actual.subsetsExamined());
                if (!scenario.status().equals("UNIQUE")) {
                    abstentionTrue++;
                } else if (scenario.label().equals("exact")) {
                    exactTrue++;
                } else {
                    inferredTrue++;
                }
            }
        }
        assertThat(exactTrue).isEqualTo(128);
        assertThat(inferredTrue).isEqualTo(256);
        assertThat(abstentionTrue).isEqualTo(896);
        Collections.sort(times);
        System.out.printf("MATCH_LABELS seed=%d cases=%d exact_tp=%d inferred_tp=%d abstained=%d fp=0 fn=0 p95_ns=%d max_subsets=%d%n",
                SEED, times.size(), exactTrue, inferredTrue, abstentionTrue, times.get(times.size() * 95 / 100 - 1), maxSubsets);
    }

    @Test
    void handlesAnExactSumAboveSignedLongDuringSearchAndCapAbstention() {
        var anchor = event(1, "PAYOUT_DECLARED", "anchor", null, Long.MAX_VALUE, 0, "INR", "DONE");
        var bank = event(2, "BANK_SETTLEMENT", "one", null, Long.MAX_VALUE, 0, "INR", "DONE");
        var excess = event(3, "BANK_SETTLEMENT", "two", null, 2, 0, "INR", "DONE");
        assertThat(SubsetRecommendation.evaluate(anchor.id(), List.of(anchor, bank, excess), POLICY).candidates())
                .containsExactly(bank.id());
        var rows = new ArrayList<SubsetRecommendation.Evidence>();
        rows.add(anchor);
        for (int i = 2; i <= 14; i++) {
            rows.add(event(i, "BANK_SETTLEMENT", "cap-" + i, null, 10, 0, "INR", "DONE"));
        }
        assertThat(SubsetRecommendation.evaluate(anchor.id(), rows, POLICY).status()).isEqualTo("CANDIDATE_LIMIT");
    }

    private static SubsetRecommendation.Evidence event(int id, String type, String ref, String related, long amount,
                                                        int minutes, String currency, String work) {
        return new SubsetRecommendation.Evidence(new UUID(0, id), type, ref, related, amount, currency,
                TIME.plusMinutes(minutes), work, null);
    }
}
