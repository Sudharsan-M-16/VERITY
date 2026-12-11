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
import java.util.Comparator;
import java.util.stream.Stream;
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
    public record KeyState(String keyId, Source source, boolean revoked, boolean managed) {}
    public record Provision(String keyId, Source source, String secret) {}
    public record Rotation(String keyId, String secret) {}

    @Transactional(timeout = 10)
    public int rewrap(String tenant, String actor, String targetVersion, int limit) {
        return store.rewrap(tenant, actor, targetVersion, Math.clamp(limit, 1, 100));
    }
    private final Map<String, Key> keys;
    private final JdbcTemplate jdbc;
    private final EventCodec codec;
    private final Receipts receipts;
    private final SourceKeyStore store;

    public SignedIngestion(@Value("${VERITY_SIGNING_KEYS:}") String configuration,
                           JdbcTemplate jdbc, EventCodec codec, Receipts receipts, SourceKeyStore store) {
        this.jdbc = jdbc;
        this.codec = codec;
        this.receipts = receipts;
        this.store = store;
        keys = parseKeys(configuration);
    }

    @Transactional(timeout = 10)
    public Receipts.Receipt accept(String keyId, String seconds, String nonceText, String signature, byte[] raw, UUID correlation) {
        if (!validKeyId(keyId) || !seconds.matches("[0-9]{1,10}") || !signature.matches("[a-f0-9]{64}")) {
            throw unauthorized();
        }
        Key key = keyForAdmission(keyId);
        if (key == null) throw unauthorized();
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
        if (isRevoked(keyId)) throw unauthorized();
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
        var configured = keys.get(keyId);
        var stored = configured == null ? store.get(keyId) : null;
        String owner = configured != null ? configured.tenant() : stored != null ? stored.scope().tenant() : null;
        if (!tenant.equals(owner)) {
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
        var revoked = page.isEmpty() ? List.<String>of() : jdbc.queryForList("""
                SELECT key_id FROM signed_ingest_revocations WHERE tenant_id=? AND key_id=ANY(?::text[])
                """, String.class, tenant, page.stream().map(Map.Entry::getKey).toArray(String[]::new));
        return Stream.concat(page.stream()
                        .map(item -> new KeyState(item.getKey(), item.getValue().source(), revoked.contains(item.getKey()), false)),
                        store.inventory(tenant, after, limit).stream())
                .sorted(Comparator.comparing(KeyState::keyId)).limit(limit).toList();
    }

    @Transactional(timeout = 5)
    public KeyState provision(String tenant, String actor, Provision draft) {
        if (draft.source() == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Source is required");
        return create(draft.keyId(), new SourceKeyStore.Scope(tenant, draft.source()), draft.secret(), null, actor);
    }

    @Transactional(timeout = 5)
    public KeyState rotate(String tenant, String actor, String current, Rotation draft) {
        if (!validKeyId(current) || !validKeyId(draft.keyId()) || current.equals(draft.keyId())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Rotation requires a distinct replacement ID");
        }
        // Both keys use the same lock order even for competing rotations.
        boolean currentFirst = current.compareTo(draft.keyId()) < 0;
        lock(currentFirst ? current : draft.keyId(), true);
        lock(currentFirst ? draft.keyId() : current, true);
        var old = store.get(current);
        if (old == null || !tenant.equals(old.scope().tenant())) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Unknown managed signing key");
        }
        if (isRevoked(current)) throw new ResponseStatusException(HttpStatus.CONFLICT, "Signing key is revoked");
        return create(draft.keyId(), old.scope(), draft.secret(), current, actor);
    }

    private KeyState create(String id, SourceKeyStore.Scope scope, String secret, String replaces, String actor) {
        if (!validKeyId(id)) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid signing key ID");
        if (replaces == null) lock(id, true);
        if (keys.containsKey(id) || isRevoked(id)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Signing key ID is already reserved");
        }
        store.insert(id, scope, secret, replaces, actor);
        return new KeyState(id, scope.source(), false, true);
    }

    private Key keyForAdmission(String id) {
        Key key = keys.get(id);
        if (key != null) return key;
        var stored = store.get(id);
        return stored == null ? null : new Key(stored.scope().tenant(), stored.scope().source(), store.unwrap(id, stored));
    }

    private boolean isRevoked(String id) {
        return Boolean.TRUE.equals(jdbc.queryForObject(
                "SELECT EXISTS(SELECT 1 FROM signed_ingest_revocations WHERE key_id=?)", Boolean.class, id));
    }

    private static boolean validKeyId(String value) {
        return value != null && value.matches("[A-Za-z0-9][A-Za-z0-9_-]{0,63}");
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
                if (fields.length != 4 || !validKeyId(fields[0]) || !EventCodec.validId(fields[1])) {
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
