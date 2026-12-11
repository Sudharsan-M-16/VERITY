package com.verity.ingestion;

import com.verity.domain.Event.Source;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;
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
    record Stored(Scope scope, byte[] wrapped) {}
    private final JdbcTemplate jdbc;
    private final SecretKeySpec wrappingKey;
    private final SecureRandom random = new SecureRandom();

    SourceKeyStore(JdbcTemplate jdbc, @Value("${VERITY_SOURCE_KEY_WRAP:}") String wrap) {
        this.jdbc = jdbc;
        wrappingKey = wrap.isBlank() ? null : decodeWrappingKey(wrap);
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
        if (wrappingKey == null) return null;
        return jdbc.query("SELECT tenant_id,source,wrapped_secret FROM provisioned_source_keys WHERE key_id=?",
                (rs, n) -> new Stored(new Scope(rs.getString(1), Source.valueOf(rs.getString(2))), rs.getBytes(3)),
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
        if (wrappingKey == null) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Source key store disabled");
        byte[] secret;
        try {
            secret = Base64.getDecoder().decode(encoded == null ? "" : encoded);
        } catch (IllegalArgumentException invalid) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "A 32-byte producer key is required");
        }
        try {
            if (secret.length != 32) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "A 32-byte producer key is required");
            byte[] nonce = new byte[12];
            random.nextBytes(nonce);
            byte[] sealed = crypt(Cipher.ENCRYPT_MODE, id, scope, nonce, secret);
            byte[] wrapped = Arrays.copyOf(nonce, nonce.length + sealed.length);
            System.arraycopy(sealed, 0, wrapped, nonce.length, sealed.length);
            if (jdbc.update("""
                    INSERT INTO provisioned_source_keys(key_id,tenant_id,source,wrapped_secret,replaces_key_id,created_by)
                    VALUES (?,?,?,?,?,?) ON CONFLICT DO NOTHING
                    """, id, scope.tenant(), scope.source().name(), wrapped, replaces, actor) != 1) {
                throw new ResponseStatusException(HttpStatus.CONFLICT, "Key ID or rotation already exists");
            }
        } finally {
            Arrays.fill(secret, (byte) 0);
        }
    }

    SecretKeySpec unwrap(String id, Stored stored) {
        byte[] plain = crypt(Cipher.DECRYPT_MODE, id, stored.scope(), Arrays.copyOf(stored.wrapped(), 12),
                Arrays.copyOfRange(stored.wrapped(), 12, stored.wrapped().length));
        try {
            return new SecretKeySpec(plain, "HmacSHA256");
        } finally {
            Arrays.fill(plain, (byte) 0);
        }
    }

    private byte[] crypt(int mode, String id, Scope scope, byte[] nonce, byte[] payload) {
        try {
            var cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(mode, wrappingKey, new GCMParameterSpec(128, nonce));
            cipher.updateAAD((id + "\n" + scope.tenant() + "\n" + scope.source().name()).getBytes(StandardCharsets.UTF_8));
            return cipher.doFinal(payload);
        } catch (GeneralSecurityException failure) {
            throw new IllegalStateException("Unable to process protected source key");
        }
    }
}
