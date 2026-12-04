package com.verity.matching;

import static org.assertj.core.api.Assertions.assertThat;

import com.verity.domain.Event.Type;
import java.math.BigInteger;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PayoutPolicyTest {
    private static final OffsetDateTime TIME = OffsetDateTime.parse("2026-12-03T10:00:00Z");

    @Test
    void explicitSplitIsPermutationInvariantAndAbstainsBeyondPolicyLimit() {
        for (int seed = 0; seed < 128; seed++) {
            var random = new Random(seed);
            int bankCount = random.nextInt(2, 16);
            var inputs = new ArrayList<Reconciliation.Input>();
            long gross = 0;
            for (int i = 0; i < bankCount; i++) {
                long amount = random.nextLong(1, 100_000);
                gross += amount;
                inputs.add(input(seed, i, Type.BANK_SETTLEMENT, "bank", "declaration", amount));
            }
            var bankIds = inputs.stream().map(Reconciliation.Input::eventId).toList();
            var capture = input(seed, bankCount, Type.CAPTURE, "capture", null, gross);
            inputs.add(capture);
            inputs.add(input(seed, bankCount + 1, Type.PAYOUT_DECLARED, "declaration", null, gross));
            Collections.shuffle(inputs, random);
            var accepted = Reconciliation.payout("split", inputs, 2, bankCount);
            assertThat(Reconciliation.payout("split", inputs).status()).isEqualTo("MATCHED");
            assertThat(accepted.status()).as("seed %s", seed).isEqualTo("MATCHED");
            assertThat(accepted.expectedNetMinor()).isEqualTo(BigInteger.valueOf(gross));
            assertThat(accepted.observedNetMinor()).isEqualTo(BigInteger.valueOf(gross));
            assertThat(accepted.allocatedEventIds()).contains(capture.eventId()).containsAll(bankIds).hasSize(bankCount + 1);
            var limited = Reconciliation.payout("split", inputs, 3, bankCount - 1);
            assertThat(limited.status()).isEqualTo("AMBIGUOUS");
            assertThat(limited.allocatedEventIds()).isEmpty();

            var wrongReference = inputs.stream().map(row -> row.eventId().equals(bankIds.getFirst())
                    ? input(row.eventId().getMostSignificantBits(), 0, Type.BANK_SETTLEMENT, "bank", "other", row.amount())
                    : row).toList();
            var ambiguous = Reconciliation.payout("split", wrongReference, 2, bankCount);
            assertThat(ambiguous.status()).isEqualTo("AMBIGUOUS");
            assertThat(ambiguous.allocatedEventIds()).isEqualTo(List.of());
        }
    }

    private static Reconciliation.Input input(long seed, int id, Type kind, String record, String related, long amount) {
        return new Reconciliation.Input(new UUID(seed, id), kind == Type.BANK_SETTLEMENT ? "BANK" : "PROCESSOR",
                kind, kind == Type.BANK_SETTLEMENT ? record + id : record, null, related, amount, TIME, "DONE", null);
    }
}
