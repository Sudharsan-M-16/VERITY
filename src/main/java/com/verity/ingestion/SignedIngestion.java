package com.verity.ingestion;

import com.verity.domain.Event.Source;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.List;
import java.util.UUID;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
@Profile("api")
public class SignedIngestion {
    private record Key(String tenant, Source source, SecretKeySpec secret) {}
    public record KeyState(String keyId, Source source, boolean revoked) {}
    private final Map<String, Key> keys;
    private final JdbcTemplate jdbc;
    private final EventCodec codec;
    private final Receipts receipts;

    public SignedIngestion(@Value("${VERITY_SIGNING_KEYS:}") String configuration,
                           JdbcTemplate jdbc, EventCodec codec, Receipts receipts) {
        this.jdbc = jdbc;
        this.codec = codec;
        this.receipts = receipts;
        keys = parseKeys(configuration);
    }

    @Transactional(timeout = 10)
    public Receipts.Receipt accept(String keyId, String seconds, String nonceText, String signature, byte[] raw, UUID correlation) {
        Key key = keys.get(keyId);
        if (key == null || !seconds.matches("[0-9]{1,10}") || !signature.matches("[a-f0-9]{64}")) {
            throw unauthorized();
        }
        UUID nonce;
        try {
            nonce = UUID.fromString(nonceText);
            if (!nonce.toString().equals(nonceText)) throw unauthorized();
        } catch (IllegalArgumentException error) {
            throw unauthorized();
        }
        long epoch = Long.parseLong(seconds);
        if (!Long.toString(epoch).equals(seconds)) throw unauthorized();
        if (!validSignature(key, keyId, seconds, nonceText, signature, raw)) throw unauthorized();

        lock(keyId, false);
        if (Boolean.TRUE.equals(jdbc.queryForObject("""
                SELECT EXISTS(SELECT 1 FROM signed_ingest_revocations WHERE key_id=?)
                """, Boolean.class, keyId))) throw unauthorized();
        long now = jdbc.queryForObject("SELECT floor(extract(epoch FROM clock_timestamp()))::bigint", Long.class);
        if (Math.abs(now - epoch) > 300) throw unauthorized();

        var decoded = codec.decode(raw);
        if (!key.tenant().equals(decoded.event().tenantId()) || key.source() != decoded.event().source()) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "SIGNING_SCOPE_DENIED");
        }
        if (jdbc.update("""
                INSERT INTO signed_ingest_nonces (key_id,nonce,tenant_id,source,request_time)
                VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING
                """, keyId, nonce, key.tenant(), key.source().name(), Instant.ofEpochSecond(epoch).atOffset(ZoneOffset.UTC)) == 0) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "SIGNING_NONCE_REPLAY");
        }
        return receipts.accept(decoded, raw, "signing:" + keyId, correlation);
    }

    @Transactional(timeout = 10)
    public void revoke(String tenant, String keyId, String actor) {
        var key = keys.get(keyId);
        if (key == null || !key.tenant().equals(tenant)) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Unknown signing key");
        }
        lock(keyId, true);
        jdbc.update("""
                INSERT INTO signed_ingest_revocations (key_id,tenant_id,revoked_by) VALUES (?,?,?) ON CONFLICT DO NOTHING
                """, keyId, tenant, actor);
    }

    @Transactional(readOnly = true, timeout = 5)
    public List<KeyState> inventory(String tenant, String after, int limit) {
        var page = keys.entrySet().stream().filter(item -> item.getValue().tenant().equals(tenant)
                        && item.getKey().compareTo(after) > 0)
                .sorted(Map.Entry.comparingByKey()).limit(limit).toList();
        if (page.isEmpty()) return List.of();
        var revoked = jdbc.queryForList("""
                SELECT key_id FROM signed_ingest_revocations WHERE tenant_id=? AND key_id=ANY(?::text[])
                """, String.class, tenant, page.stream().map(Map.Entry::getKey).toArray(String[]::new));
        return page.stream()
                .map(item -> new KeyState(item.getKey(), item.getValue().source(), revoked.contains(item.getKey())))
                .toList();
    }

    private void lock(String id, boolean exclusive) {
        String function = exclusive ? "pg_advisory_xact_lock" : "pg_advisory_xact_lock_shared";
        jdbc.query("SELECT " + function + "(hashtextextended(?,962041))", rs -> {}, id);
    }

    private static boolean validSignature(Key key, String keyId, String timestamp, String nonce, String signature, byte[] raw) {
        try {
            Mac hmac = Mac.getInstance("HmacSHA256");
            hmac.init(key.secret());
            hmac.update(("verity-ingest-v1\n" + keyId + "\n" + key.tenant() + "\n" + key.source().name()
                    + "\n" + timestamp + "\n" + nonce + "\n").getBytes(StandardCharsets.UTF_8));
            return MessageDigest.isEqual(hmac.doFinal(raw), HexFormat.of().parseHex(signature));
        } catch (GeneralSecurityException failure) {
            throw new IllegalStateException("HMAC-SHA256 unavailable");
        }
    }

    private static Map<String, Key> parseKeys(String config) {
        var result = new HashMap<String, Key>();
        if (config.isBlank()) return Map.of();
        try {
            for (String item : config.split(";", -1)) {
                String[] fields = item.split(":", -1);
                if (fields.length != 4 || !fields[0].matches("[A-Za-z0-9][A-Za-z0-9_-]{0,63}") || !EventCodec.validId(fields[1])) {
                    throw new IllegalArgumentException();
                }
                byte[] key = Base64.getDecoder().decode(fields[3]);
                try {
                    if (key.length != 32) throw new IllegalArgumentException();
                    if (result.putIfAbsent(fields[0], new Key(fields[1], Source.valueOf(fields[2]),
                            new SecretKeySpec(key, "HmacSHA256"))) != null) throw new IllegalArgumentException();
                } finally {
                    java.util.Arrays.fill(key, (byte) 0);
                }
            }
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Invalid signed-ingest key configuration");
        }
        return Map.copyOf(result);
    }

    private static ResponseStatusException unauthorized() {
        return new ResponseStatusException(HttpStatus.UNAUTHORIZED, "SIGNATURE_INVALID_OR_EXPIRED");
    }
}
