
package com.verity.ingestion;

import com.verity.domain.Event;
import com.verity.domain.Money;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.regex.Pattern;
import org.springframework.stereotype.Component;
import tools.jackson.core.StreamReadFeature;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

@Component
public class EventCodec {
    public static final int MAX_BYTES = 65_536;
    private static final Pattern ID = Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,127}");
    private static final Set<String> FIELDS = Set.of("schemaVersion", "tenantId", "source", "sourceEventId",
            "sourceRecordId", "eventType", "paymentRef", "orderRef", "payoutRef", "relatedRecordRef",
            "amountMinor", "currency", "occurredAt", "sourceSequence", "attributes");
    private final JsonMapper mapper = JsonMapper.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS).build();

    public record Decoded(Event event, byte[] canonical, String hash) {}

    public static final class Invalid extends RuntimeException {
        public final int status;

        public Invalid(int status, String code) {
            super(code);
            this.status = status;
        }
    }

    public static boolean validId(String id) {
        return id != null && ID.matcher(id).matches();
    }

    public Decoded decode(byte[] raw) {
        if (raw.length > MAX_BYTES) {
            throw new Invalid(413, "PAYLOAD_TOO_LARGE");
        }
        JsonNode root;
        try {
            root = mapper.readTree(raw);
        } catch (tools.jackson.core.JacksonException ex) {
            throw new Invalid(400, "INVALID_JSON");
        }
        if (root == null || !root.isObject() || !FIELDS.containsAll(root.propertyNames())) {
            throw new Invalid(400, "INVALID_EVENT_FIELDS");
        }
        long version = integral(root.path("schemaVersion"));
        if (version != 1) {
            throw new Invalid(422, "UNSUPPORTED_SCHEMA_VERSION");
        }
        var source = choice(Event.Source.class, text(root, "source"));
        var type = choice(Event.Type.class, text(root, "eventType"));
        if (source != type.source) {
            throw new Invalid(422, "SOURCE_TYPE_MISMATCH");
        }
        long amount = integral(root.path("amountMinor"));
        String currency = text(root, "currency");
        try {
            new Money(amount, currency);
        } catch (IllegalArgumentException ex) {
            throw new Invalid(422, "UNSUPPORTED_CURRENCY");
        }
        boolean zeroAllowed = type == Event.Type.CAPTURE_FAILED || type == Event.Type.PAYOUT_DECLARED;
        if (type.closure() ? amount != 0
                : type.negative ? amount >= 0 || amount == Long.MIN_VALUE : amount < 0 || amount == 0 && !zeroAllowed) {
            throw new Invalid(422, "INVALID_AMOUNT_SIGN");
        }
        Instant occurredAt;
        try {
            occurredAt = Instant.parse(text(root, "occurredAt"));
            if (occurredAt.getNano() % 1_000 != 0 || occurredAt.isBefore(Instant.parse("1900-01-01T00:00:00Z"))
                    || !occurredAt.isBefore(Instant.parse("2200-01-01T00:00:00Z"))) {
                throw new Invalid(422, "UNSUPPORTED_EVENT_TIME");
            }
        } catch (DateTimeParseException ex) {
            throw new Invalid(400, "INVALID_EVENT_TIME");
        }
        JsonNode seq = root.get("sourceSequence");
        Long sequence = seq == null || seq.isNull() ? null : integral(seq);
        if (sequence != null && sequence < 0) {
            throw new Invalid(422, "INVALID_SEQUENCE");
        }
        var event = new Event(1, ref(root, "tenantId", true), source, ref(root, "sourceEventId", true),
                ref(root, "sourceRecordId", true), type, ref(root, "paymentRef", type.needsPayment),
                ref(root, "orderRef", type == Event.Type.ORDER_CREATED), ref(root, "payoutRef", type.needsPayout),
                ref(root, "relatedRecordRef", type.needsRelated), amount, currency, occurredAt, sequence);
        Map<String, Object> canonical = new TreeMap<>();
        for (String field : FIELDS) {
            JsonNode node = root.get(field);
            canonical.put(field, node == null || node.isNull() ? null : node);
        }
        canonical.put("occurredAt", occurredAt.toString());
        canonical.put("attributes", attributes(root.get("attributes")));
        byte[] bytes = mapper.writeValueAsBytes(canonical);
        try {
            return new Decoded(event, bytes, HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes)));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }

    private Map<String, String> attributes(JsonNode attrs) {
        Map<String, String> sorted = new TreeMap<>();
        if (attrs == null) {
            return sorted;
        }
        if (!attrs.isObject() || attrs.size() > 32) {
            throw new Invalid(400, "INVALID_ATTRIBUTES");
        }
        for (String key : attrs.propertyNames()) {
            String value = attrs.path(key).textValue();
            if (!validId(key) || value == null || value.length() > 256 || value.indexOf(0) >= 0
                    || !java.nio.charset.StandardCharsets.UTF_8.newEncoder().canEncode(value)) {
                throw new Invalid(400, "INVALID_ATTRIBUTES");
            }
            sorted.put(key, value);
        }
        return sorted;
    }

    private static long integral(JsonNode node) {
        if (!node.isIntegralNumber() || !node.canConvertToLong()) {
            throw new Invalid(400, "INTEGER_MINOR_UNITS_REQUIRED");
        }
        return node.longValue();
    }

    private static String text(JsonNode root, String field) {
        String value = root.path(field).textValue();
        if (value == null) {
            throw new Invalid(400, "INVALID_" + field);
        }
        return value;
    }

    private static String ref(JsonNode root, String field, boolean required) {
        JsonNode node = root.path(field);
        if (!required && (node.isMissingNode() || node.isNull())) {
            return null;
        }
        String value = text(root, field);
        if (!validId(value)) {
            throw new Invalid(400, "INVALID_" + field);
        }
        return value;
    }

    private static <T extends Enum<T>> T choice(Class<T> type, String value) {
        try {
            return Enum.valueOf(type, value);
        } catch (IllegalArgumentException ex) {
            throw new Invalid(422, "UNSUPPORTED_" + type.getSimpleName().toUpperCase(java.util.Locale.ROOT));
        }
    }
}
