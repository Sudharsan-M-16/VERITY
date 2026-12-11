package com.verity.api;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;

@Configuration
@Profile("api")
@ConditionalOnProperty(name = "VERITY_OIDC_ENABLED", havingValue = "true")
class OperatorOidc {
    @Bean
    InMemoryClientRegistrationRepository operatorClient(
            @Value("${VERITY_OIDC_ISSUER}") String issuer,
            @Value("${VERITY_OIDC_AUTHORIZATION_URI}") String authorize,
            @Value("${VERITY_OIDC_TOKEN_URI}") String token,
            @Value("${VERITY_OIDC_JWK_URI}") String jwks,
            @Value("${VERITY_OIDC_CLIENT_ID}") String clientId) {
        return new InMemoryClientRegistrationRepository(ClientRegistration.withRegistrationId("operator")
                .clientId(clientId).clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
                .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
                .redirectUri("{baseUrl}/login/oauth2/code/{registrationId}")
                .issuerUri(issuer).authorizationUri(authorize).tokenUri(token).jwkSetUri(jwks)
                .scope("openid").build());
    }
}
