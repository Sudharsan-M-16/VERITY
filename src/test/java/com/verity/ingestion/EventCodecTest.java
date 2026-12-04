
package com.verity.ingestion;

import static org.assertj.core.api.Assertions.*;
import com.verity.domain.Money;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class EventCodecTest {
    private final EventCodec codec = new EventCodec();
    private static final String CAPTURE = """
            {"tenantId":"demo-merchant-01","schemaVersion":1,"source":"PROCESSOR","eventType":"CAPTURE",
            "sourceEventId":"t-1","sourceRecordId":"c-1","paymentRef":"p-1","occurredAt":"2026-12-03T10:00:00Z",
            "amountMinor":1000,"currency":"INR","attributes":{"b":"two","a":"one"}}
            """;

    @Test
    void canonicalizationIgnoresFieldOrderFormattingAndEquivalentUtcTime() {
        var first = decode(CAPTURE);
        var second = decode(CAPTURE.replace("10:00:00Z", "15:30:00+05:30")
                .replace("\"b\":\"two\",\"a\":\"one\"", "\"a\":\"one\",\"b\":\"two\""));
        assertThat(second.hash()).isEqualTo(first.hash());
        assertThat(second.canonical()).isEqualTo(first.canonical());
    }

    @Test
    void rejectsFractionalOverflowDuplicateFieldsAndTrailingJson() {
        for (String candidate : new String[] {CAPTURE.replace("1000", "1000.0"),
                CAPTURE.replace("1000", "9223372036854775808"), CAPTURE.replace("1000", "1000,\"amountMinor\":1"),
                CAPTURE + "{}"}) {
            assertThatThrownBy(() -> decode(candidate)).isInstanceOfSatisfying(EventCodec.Invalid.class,
                    ex -> assertThat(ex.status).isEqualTo(400));
        }
    }

    @Test
    void rejectsUnsupportedSemanticsAndUsesCheckedArithmetic() {
        assertThatThrownBy(() -> decode(CAPTURE.replace("INR", "USD")))
                .isInstanceOfSatisfying(EventCodec.Invalid.class, ex -> assertThat(ex.status).isEqualTo(422));
        assertThatThrownBy(() -> new Money(Long.MAX_VALUE, "INR").plus(new Money(1, "INR")))
                .isInstanceOf(ArithmeticException.class);
        assertThatThrownBy(() -> new Money(Long.MIN_VALUE, "INR").minus(new Money(1, "INR")))
                .isInstanceOf(ArithmeticException.class);
    }

    private EventCodec.Decoded decode(String json) {
        return codec.decode(json.getBytes(StandardCharsets.UTF_8));
    }
}
