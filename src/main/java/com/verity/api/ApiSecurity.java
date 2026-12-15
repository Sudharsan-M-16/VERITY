
package com.verity.api;

import java.security.Principal;
import java.util.Optional;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.client.oidc.web.logout.OidcClientInitiatedLogoutSuccessHandler;
import org.springframework.security.web.access.intercept.AuthorizationFilter;
import org.springframework.security.web.csrf.CsrfFilter;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.http.HttpMethod;

@Configuration
@Profile("api")
class ApiSecurity {
    @Bean
    InMemoryUserDetailsManager users(@Value("${VERITY_INGEST_PASSWORD:}") String ingest,
                                     @Value("${VERITY_AUDIT_PASSWORD}") String audit,
                                     @Value("${VERITY_SECOND_AUDIT_PASSWORD:}") String second,
                                     @Value("${VERITY_SECOND_INGEST_PASSWORD:}") String secondIngest,
                                     @Value("${VERITY_ADMIN_PASSWORD:}") String admin,
                                     @Value("${VERITY_ANALYST_PASSWORD:}") String analyst,
                                     @Value("${VERITY_REVIEWER_PASSWORD:}") String reviewer,
                                     @Value("${VERITY_MONITOR_PASSWORD:}") String monitor,
                                     @Value("${VERITY_REQUIRE_SIGNED_INGEST:false}") boolean signedOnly,
                                     @Value("${VERITY_OIDC_ENABLED:false}") boolean oidc) {
        var encoder = new BCryptPasswordEncoder();
        var users = new InMemoryUserDetailsManager();
        if (!oidc) {
            users.createUser(User.withUsername("auditor").password(hash(encoder, audit)).roles("AUDITOR").build());
        }
        if (!signedOnly) {
            users.createUser(User.withUsername("ingestor").password(hash(encoder, ingest)).roles("INGESTOR").build());
        }
        if (!oidc && !second.isBlank()) {
            users.createUser(User.withUsername("auditor-two").password(hash(encoder, second)).roles("AUDITOR").build());
        }
        if (!signedOnly && !secondIngest.isBlank()) {
            users.createUser(User.withUsername("ingestor-two").password(hash(encoder, secondIngest)).roles("INGESTOR").build());
        }
        if (!oidc && !admin.isBlank()) {
            users.createUser(User.withUsername("administrator").password(hash(encoder, admin)).roles("ADMIN").build());
        }
        if (!oidc && !analyst.isBlank()) {
            users.createUser(User.withUsername("analyst").password(hash(encoder, analyst)).roles("ANALYST").build());
        }
        if (!oidc && !reviewer.isBlank()) {
            users.createUser(User.withUsername("reviewer").password(hash(encoder, reviewer)).roles("REVIEWER").build());
        }
        if (!monitor.isBlank()) {
            users.createUser(User.withUsername("monitor").password(hash(encoder, monitor)).roles("MONITOR").build());
        }
        return users;
    }

    private String hash(BCryptPasswordEncoder encoder, String password) {
        if (password.isBlank() || password.getBytes(java.nio.charset.StandardCharsets.UTF_8).length > 72) {
            throw new IllegalArgumentException("Demo credential must be nonblank and at most 72 UTF-8 bytes");
        }
        return "{bcrypt}" + encoder.encode(password);
    }

    @Bean
    SecurityFilterChain security(HttpSecurity http, @Value("${VERITY_REQUIRE_SIGNED_INGEST:false}") boolean signedOnly,
                                 @Value("${VERITY_CONSOLE_ENABLED:false}") boolean console,
                                 Optional<InMemoryClientRegistrationRepository> oidc,
                                 OperatorIdentity operators) {
        if (oidc.isPresent()) {
            var registration = oidc.orElseThrow();
            var federatedLogout = new OidcClientInitiatedLogoutSuccessHandler(registration);
            federatedLogout.setPostLogoutRedirectUri("{baseUrl}/console/index.html");
            federatedLogout.setRedirectStrategy((request, response, destination) -> {
                response.setContentType("text/plain;charset=UTF-8");
                response.getWriter().write(destination);
            });
            boolean hasProviderLogout = registration.findByRegistrationId("operator").getProviderDetails()
                    .getConfigurationMetadata().containsKey("end_session_endpoint");
            http.sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED))
                    .requestCache(cache -> cache.disable())
                    .csrf(csrf -> csrf.requireCsrfProtectionMatcher(request -> {
                        var current = SecurityContextHolder.getContext().getAuthentication();
                        return CsrfFilter.DEFAULT_CSRF_MATCHER.matches(request) && current != null
                                && current.getPrincipal() instanceof OperatorIdentity.Operator;
                    }))
                    .oauth2Login(login -> login.clientRegistrationRepository(oidc.orElseThrow())
                        .userInfoEndpoint(info -> info.oidcUserService(request -> operators.authenticate(request.getIdToken())))
                        .defaultSuccessUrl("/console/index.html", true)
                        .failureUrl("/console/index.html?oidc=denied"))
                    .logout(logout -> logout.logoutUrl("/api/v1/console/logout")
                        .logoutSuccessHandler((request, response, authentication) -> {
                            if (hasProviderLogout && authentication != null
                                    && authentication.getPrincipal() instanceof OperatorIdentity.Operator) {
                                federatedLogout.onLogoutSuccess(request, response, authentication);
                            } else {
                                response.setStatus(204);
                            }
                        }))
                    .addFilterBefore(new OperatorSessionGuard(operators), AuthorizationFilter.class);
        } else {
            http.csrf(csrf -> csrf.disable())
                    .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS));
        }
        return http
                .addFilterBefore(new BrowserWriteGuard(), CsrfFilter.class)
                .exceptionHandling(errors -> errors.accessDeniedHandler(
                        (request, response, denied) -> response.setStatus(403)))
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET, "/api/v1/console/login-mode")
                                .access((authentication, context) -> new org.springframework.security.authorization.AuthorizationDecision(console))
                        .requestMatchers(HttpMethod.GET, "/console/index.html", "/console/console.css", "/console/console.js",
                                "/console/ui.js", "/console/shell.js", "/console/workspace.js",
                                "/console/records.js", "/console/insights.js",
                                "/console/InterVariable.woff2", "/console/Inter-OFL.txt")
                                .access((authentication, context) ->
                                        new org.springframework.security.authorization.AuthorizationDecision(console))
                        .requestMatchers(HttpMethod.GET, "/api/v1/console/identity")
                                .hasAnyRole("AUDITOR", "INGESTOR", "ANALYST", "REVIEWER", "ADMIN")
                        .requestMatchers(HttpMethod.GET, "/api/v1/console/payment-approvals", "/api/v1/console/payout-approvals")
                                .hasRole("REVIEWER")
                        .requestMatchers(HttpMethod.GET, "/api/v1/console/payments", "/api/v1/console/payouts",
                                "/api/v1/console/payments/*/lifecycle", "/api/v1/console/payouts/*/lifecycle")
                                .hasAnyRole("AUDITOR", "ANALYST", "REVIEWER")
                        .requestMatchers(HttpMethod.GET, "/api/v1/console/audit", "/api/v1/console/operator-audit").hasRole("AUDITOR")
                        .requestMatchers(HttpMethod.GET, "/api/v1/console/admin/*").hasRole("ADMIN")
                        .requestMatchers("/api/v1/admin/operators", "/api/v1/admin/operators/*/revoke",
                                "/api/v1/admin/source-keys", "/api/v1/admin/source-keys/*/rotate",
                                "/api/v1/admin/source-keys/rewrap").hasRole("ADMIN")
                        .requestMatchers(HttpMethod.GET, "/actuator/health").permitAll()
                        .requestMatchers(HttpMethod.POST, "/api/v1/signed-events").permitAll()
                        .requestMatchers(HttpMethod.POST, "/api/v1/admin/signing-keys/*/revoke").hasRole("ADMIN")
                        .requestMatchers(HttpMethod.POST, "/api/v1/events", "/api/v1/events/batch")
                                .access((authentication, context) -> new org.springframework.security.authorization.AuthorizationDecision(
                                        !signedOnly && authentication.get().getAuthorities().stream()
                                                .anyMatch(a -> a.getAuthority().equals("ROLE_INGESTOR"))))
                        .requestMatchers(HttpMethod.GET, "/api/v1/events/*").hasAnyRole("INGESTOR", "AUDITOR")
                        .requestMatchers(HttpMethod.GET, "/api/v1/ledger/**").hasRole("AUDITOR")
                        .requestMatchers(HttpMethod.GET, "/api/v1/payments/*/investigation/notes",
                                "/api/v1/payments/*/investigation/proposals")
                                .hasAnyRole("AUDITOR", "ANALYST", "REVIEWER")
                        .requestMatchers(HttpMethod.POST, "/api/v1/payments/*/investigation/notes")
                                .hasAnyRole("ANALYST", "REVIEWER")
                        .requestMatchers(HttpMethod.POST, "/api/v1/payments/*/investigation/proposals").hasRole("ANALYST")
                        .requestMatchers(HttpMethod.POST, "/api/v1/payments/*/investigation/proposals/*/review").hasRole("REVIEWER")
                        .requestMatchers(HttpMethod.GET, "/api/v1/reconciliation/runs/*").hasAnyRole("AUDITOR", "ANALYST", "ADMIN")
                        .requestMatchers(HttpMethod.POST, "/api/v1/reconciliation/runs/*/redrive").hasRole("ADMIN")
                        .requestMatchers(HttpMethod.POST, "/api/v1/reconciliation/runs",
                                "/api/v1/reconciliation/runs/*/cancel").hasRole("ANALYST")
                        .requestMatchers(HttpMethod.GET, "/api/v1/reports/integrity",
                                "/api/v1/reports/integrity.csv", "/api/v1/matches").hasRole("AUDITOR")
                        .requestMatchers(HttpMethod.GET, "/api/v1/payments/*", "/api/v1/payouts/*",
                                "/api/v1/cases", "/api/v1/cases/*", "/api/v1/payouts/*/resolutions")
                                .hasAnyRole("AUDITOR", "ANALYST", "REVIEWER")
                        .requestMatchers(HttpMethod.POST, "/api/v1/payouts/*/resolutions").hasRole("ANALYST")
                        .requestMatchers(HttpMethod.POST, "/api/v1/payouts/*/recommendations").hasRole("ANALYST")
                        .requestMatchers(HttpMethod.POST, "/api/v1/payouts/*/allocation-releases",
                                "/api/v1/payouts/*/shortfall-reversals").hasRole("ANALYST")
                        .requestMatchers(HttpMethod.POST, "/api/v1/payouts/*/allocation-releases/*/approve",
                                "/api/v1/payouts/*/shortfall-reversals/*/approve").hasRole("REVIEWER")
                        .requestMatchers(HttpMethod.GET, "/api/v1/payouts/*/allocation-releases/*",
                                "/api/v1/payouts/*/shortfall-reversals/*")
                                .hasAnyRole("AUDITOR", "ANALYST", "REVIEWER")
                        .requestMatchers(HttpMethod.POST, "/api/v1/payouts/*/recommendations/*/approval").hasRole("REVIEWER")
                        .requestMatchers(HttpMethod.GET, "/api/v1/payouts/*/recommendations/*",
                                "/api/v1/payouts/*/recommendations/*/replay",
                                "/api/v1/payouts/*/recommendations/*/approval").hasAnyRole("ANALYST", "REVIEWER", "AUDITOR")
                        .requestMatchers(HttpMethod.POST, "/api/v1/payouts/*/resolutions/*/review").hasRole("REVIEWER")
                        .requestMatchers(HttpMethod.GET, "/api/v1/admin/dead-letter").hasRole("ADMIN")
                        .requestMatchers(HttpMethod.GET, "/api/v1/reconciliation/payout-policies/*",
                                "/api/v1/reconciliation/payout-replay").hasAnyRole("ADMIN", "AUDITOR")
                        .requestMatchers(HttpMethod.POST, "/api/v1/reconciliation/payout-policies",
                                "/api/v1/reconciliation/payout-policies/preview").hasRole("ADMIN")
                        .requestMatchers(HttpMethod.POST, "/api/v1/admin/dead-letter/*/redrive").hasRole("ADMIN")
                        .requestMatchers(HttpMethod.GET, "/actuator/prometheus").hasRole("MONITOR")
                        .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults()).build();
    }

    static String tenant(Principal principal) {
        if (principal instanceof Authentication authentication
                && authentication.getPrincipal() instanceof OperatorIdentity.Operator operator) {
            return operator.tenant();
        }
        return tenant(principal.getName());
    }

    static String tenant(String user) {
        return switch (user) {
            case "ingestor", "auditor", "administrator", "analyst", "reviewer" -> "demo-merchant-01";
            case "auditor-two", "ingestor-two" -> "demo-merchant-02";
            default -> throw new IllegalStateException("Unmapped authenticated user");
        };
    }
}
