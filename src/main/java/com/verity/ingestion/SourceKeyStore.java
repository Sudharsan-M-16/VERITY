package com.verity.ingestion;

import com.verity.domain.Event.Source;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
@Profile("api")
final class SourceKeyStore {
    record Scope(String tenant, Source source) {}
    record Stored(Scope scope, byte[] wrapped, String version) {}
    private record Rotation(String id, Stored stored) {}
    private final JdbcTemplate jdbc;
    private final String activeVersion;
    private final Map<String, SecretKeySpec> wrappingKeys;
    private final SecureRandom random = new SecureRandom();

    SourceKeyStore(JdbcTemplate jdbc, @Value("${VERITY_SOURCE_KEY_WRAP:}") String wrap,
            @Value("${VERITY_SOURCE_KEY_WRAP_ID:legacy}") String version,
            @Value("${VERITY_SOURCE_KEY_WRAP_PREVIOUS_ID:}") String previousVersion,
            @Value("${VERITY_SOURCE_KEY_WRAP_PREVIOUS:}") String previous) {
        this.jdbc = jdbc;
        activeVersion = version;
        if (!version.matches("[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
                || previous.isBlank() != previousVersion.isBlank()
                || (!previous.isBlank() && (wrap.isBlank() || version.equals(previousVersion)
                    || !previousVersion.matches("[A-Za-z0-9][A-Za-z0-9_-]{0,63}")))) {
            throw new IllegalArgumentException("Invalid source key wrapping versions");
        }
        wrappingKeys = wrap.isBlank() ? Map.of() : previous.isBlank()
                ? Map.of(version, decodeWrappingKey(wrap))
                : Map.of(version, decodeWrappingKey(wrap), previousVersion, decodeWrappingKey(previous));
    }

    private static SecretKeySpec decodeWrappingKey(String wrap) {
        byte[] bytes;
        try {
            bytes = Base64.getDecoder().decode(wrap);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Invalid source key wrapping configuration");
        }
        try {
            if (bytes.length != 32) throw new IllegalArgumentException("Invalid source key wrapping configuration");
            return new SecretKeySpec(bytes, "AES");
        } finally {
            Arrays.fill(bytes, (byte) 0);
        }
    }

    Stored get(String id) {
        if (wrappingKeys.isEmpty()) return null;
        return jdbc.query("SELECT tenant_id,source,wrapped_secret,wrapping_key_id FROM provisioned_source_keys WHERE key_id=?",
                (rs, n) -> new Stored(new Scope(rs.getString(1), Source.valueOf(rs.getString(2))), rs.getBytes(3), rs.getString(4)),
                id).stream().findFirst().orElse(null);
    }

    List<SignedIngestion.KeyState> inventory(String tenant, String after, int limit) {
        return jdbc.query("""
                SELECT k.key_id,k.source,r.key_id IS NOT NULL
                FROM provisioned_source_keys k LEFT JOIN signed_ingest_revocations r USING (key_id)
                WHERE k.tenant_id=? AND k.key_id COLLATE "C">?
                ORDER BY k.key_id COLLATE "C" LIMIT ?
                """, (rs, n) -> new SignedIngestion.KeyState(rs.getString(1), Source.valueOf(rs.getString(2)),
                rs.getBoolean(3), true), tenant, after, limit);
    }

    void insert(String id, Scope scope, String encoded, String replaces, String actor) {
        requireWrappingKey();
        byte[] secret;
        try {
            secret = Base64.getDecoder().decode(encoded == null ? "" : encoded);
        } catch (IllegalArgumentException invalid) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "A 32-byte producer key is required");
        }
        try {
            if (secret.length != 32) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "A 32-byte producer key is required");
            if (jdbc.update("""
                    INSERT INTO provisioned_source_keys(key_id,tenant_id,source,wrapped_secret,replaces_key_id,created_by,wrapping_key_id)
                    VALUES (?,?,?,?,?,?,?) ON CONFLICT DO NOTHING
                    """, id, scope.tenant(), scope.source().name(), seal(id, scope, secret), replaces, actor, activeVersion) != 1) {
                throw new ResponseStatusException(HttpStatus.CONFLICT, "Key ID or rotation already exists");
            }
        } finally {
            Arrays.fill(secret, (byte) 0);
        }
    }

    SecretKeySpec unwrap(String id, Stored stored) {
        byte[] plain = unseal(id, stored);
        try {
            return new SecretKeySpec(plain, "HmacSHA256");
        } finally {
            Arrays.fill(plain, (byte) 0);
        }
    }

    int rewrap(String tenant, String actor, String targetVersion, int limit) {
        requireWrappingKey();
        if (!activeVersion.equals(targetVersion)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "This API instance uses a different active wrapping key");
        }
        var batch = jdbc.query("""
                SELECT key_id,source,wrapped_secret,wrapping_key_id FROM provisioned_source_keys
                WHERE tenant_id=? AND wrapping_key_id<>? ORDER BY key_id LIMIT ? FOR UPDATE SKIP LOCKED
                """, (rs, n) -> new Rotation(rs.getString(1), new Stored(
                new Scope(tenant, Source.valueOf(rs.getString(2))), rs.getBytes(3), rs.getString(4))),
                tenant, activeVersion, limit);
        for (var row : batch) {
            byte[] plain = unseal(row.id(), row.stored());
            try {
                jdbc.update("UPDATE provisioned_source_keys SET wrapped_secret=?, wrapping_key_id=? WHERE key_id=?",
                        seal(row.id(), row.stored().scope(), plain), activeVersion, row.id());
                jdbc.update("""
                        INSERT INTO source_key_rewraps(key_id,previous_key_id,wrapping_key_id,operator_id)
                        VALUES (?,?,?,?)
                        """, row.id(), row.stored().version(), activeVersion, actor);
            } finally {
                Arrays.fill(plain, (byte) 0);
            }
        }
        return batch.size();
    }

    private void requireWrappingKey() {
        if (wrappingKeys.isEmpty()) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Source key store disabled");
    }

    private byte[] seal(String id, Scope scope, byte[] plain) {
        byte[] nonce = new byte[12];
        random.nextBytes(nonce);
        byte[] sealed = crypt(Cipher.ENCRYPT_MODE, id, scope, activeVersion, nonce, plain);
        byte[] wrapped = Arrays.copyOf(nonce, nonce.length + sealed.length);
        System.arraycopy(sealed, 0, wrapped, nonce.length, sealed.length);
        return wrapped;
    }

    private byte[] unseal(String id, Stored stored) {
        return crypt(Cipher.DECRYPT_MODE, id, stored.scope(), stored.version(), Arrays.copyOf(stored.wrapped(), 12),
                Arrays.copyOfRange(stored.wrapped(), 12, stored.wrapped().length));
    }

    private byte[] crypt(int mode, String id, Scope scope, String version, byte[] nonce, byte[] payload) {
        SecretKeySpec key = wrappingKeys.get(version);
        if (key == null) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Source wrapping key unavailable");
        try {
            var cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(mode, key, new GCMParameterSpec(128, nonce));
            cipher.updateAAD((id + "\n" + scope.tenant() + "\n" + scope.source().name()).getBytes(StandardCharsets.UTF_8));
            return cipher.doFinal(payload);
        } catch (GeneralSecurityException failure) {
            throw new IllegalStateException("Unable to process protected source key");
        }
    }
}
