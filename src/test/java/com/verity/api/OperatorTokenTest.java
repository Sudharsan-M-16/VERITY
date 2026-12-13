package com.verity.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.client.oidc.authentication.OidcIdTokenDecoderFactory;
import org.springframework.security.oauth2.jwt.JwtValidationException;

class OperatorTokenTest {
    private static String token(RSAKey key, String issuer, String audience, Instant expires) throws Exception {
        var claims = new JWTClaimsSet.Builder().issuer(issuer).audience(audience).subject("fixture")
                .issueTime(Date.from(Instant.now().minusSeconds(600))).expirationTime(Date.from(expires)).build();
        var jwt = new SignedJWT(new JWSHeader.Builder(JWSAlgorithm.RS256).keyID(key.getKeyID()).build(), claims);
        jwt.sign(new RSASSASigner(key));
        return jwt.serialize();
    }

    @Test
    void operatorDecoderChecksIssuerAudienceAndLifetimeEvenWithTrustedSignatures() throws Exception {
        var key = new RSAKeyGenerator(2048).keyID("fixture").generate();
        var jwks = new JWKSet(key.toPublicJWK()).toString().getBytes(StandardCharsets.UTF_8);
        var server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/keys", exchange -> {
            try (exchange) {
                exchange.getResponseHeaders().set("Content-Type", "application/json");
                exchange.sendResponseHeaders(200, jwks.length);
                exchange.getResponseBody().write(jwks);
            }
        });
        server.start();
        try {
            String issuer = "http://127.0.0.1:" + server.getAddress().getPort();
            var client = new OperatorOidc().operatorClient(issuer, issuer + "/authorize", issuer + "/token",
                    issuer + "/keys", "console", "").findByRegistrationId("operator");
            var decoder = new OidcIdTokenDecoderFactory().createDecoder(client);
            var future = Instant.now().plusSeconds(300);
            assertThat(decoder.decode(token(key, issuer, "console", future)).getSubject()).isEqualTo("fixture");
            for (String invalid : new String[]{
                    token(key, issuer + "/foreign", "console", future),
                    token(key, issuer, "other", future),
                    token(key, issuer, "console", Instant.now().minusSeconds(300))}) {
                assertThatThrownBy(() -> decoder.decode(invalid)).isInstanceOf(JwtValidationException.class);
            }
        } finally {
            server.stop(0);
        }
    }
}
