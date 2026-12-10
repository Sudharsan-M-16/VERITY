package com.verity.api;

import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("api")
@ConditionalOnProperty(name = "VERITY_CONSOLE_ENABLED", havingValue = "true")
class ConsoleIdentityController {
    record Identity(String username, String tenant, List<String> roles) {}
    private enum Projection { PAYMENT, PAYOUT }
    private final JdbcTemplate jdbc;

    ConsoleIdentityController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/api/v1/console/identity")
    Identity identity(Authentication authentication) {
        return new Identity(authentication.getName(), ApiSecurity.tenant(authentication.getName()),
                authentication.getAuthorities().stream()
                        .map(GrantedAuthority::getAuthority)
                        .map(role -> role.substring("ROLE_".length()))
                        .toList());
    }

    @GetMapping("/api/v1/console/payment-approvals")
    List<Map<String, Object>> paymentApprovals(Authentication authentication,
            @RequestParam(required = false) UUID after, @RequestParam(defaultValue = "25") int limit) {
        return jdbc.queryForList("""
                SELECT p.proposal_id AS "proposalId",p.payment_ref AS "paymentRef",p.maker,p.reason,
                    p.decision_id AS "decisionVersion"
                FROM payment_case_proposals p
                WHERE p.tenant_id=? AND (?::uuid IS NULL OR p.proposal_id>?)
                  AND p.decision_id=(SELECT max(d.decision_id) FROM payment_decisions d
                      WHERE (d.tenant_id,d.payment_ref)=(p.tenant_id,p.payment_ref))
                  AND NOT EXISTS (SELECT 1 FROM payment_case_reviews r
                      WHERE (r.tenant_id,r.proposal_id)=(p.tenant_id,p.proposal_id)
                         OR (r.tenant_id,r.decision_id)=(p.tenant_id,p.decision_id) AND r.verdict='APPROVED')
                ORDER BY p.proposal_id LIMIT ?
                """, ApiSecurity.tenant(authentication.getName()), after, after, Math.clamp(limit, 1, 100));
    }

    @GetMapping("/api/v1/console/payments")
    List<Map<String, Object>> payments(Authentication authentication, @RequestParam(defaultValue = "") String after,
            @RequestParam(defaultValue = "") String prefix, @RequestParam(defaultValue = "") String status,
            @RequestParam(defaultValue = "25") int limit) {
        return projections(Projection.PAYMENT, authentication, after, prefix, status, limit);
    }

    @GetMapping("/api/v1/console/payouts")
    List<Map<String, Object>> payouts(Authentication authentication, @RequestParam(defaultValue = "") String after,
            @RequestParam(defaultValue = "") String prefix, @RequestParam(defaultValue = "") String status,
            @RequestParam(defaultValue = "25") int limit) {
        return projections(Projection.PAYOUT, authentication, after, prefix, status, limit);
    }

    private List<Map<String, Object>> projections(Projection projection, Authentication authentication, String after,
                                                  String prefix, String status, int limit) {
        String entity = projection == Projection.PAYMENT ? "payment" : "payout";
        return jdbc.queryForList("""
                SELECT reference,status,currency FROM (
                    SELECT DISTINCT ON (%1$s_ref) %1$s_ref AS reference,status,details->>'currency' AS currency
                    FROM %1$s_decisions
                    WHERE tenant_id=? AND %1$s_ref>? AND starts_with(%1$s_ref,?)
                    ORDER BY %1$s_ref,decision_id DESC
                ) heads
                WHERE (?='' OR status=?) ORDER BY reference LIMIT ?
                """.formatted(entity), ApiSecurity.tenant(authentication.getName()), after, prefix,
                status, status, Math.clamp(limit, 1, 100));
    }

    @GetMapping("/api/v1/console/audit")
    List<Map<String, Object>> audit(Authentication authentication,
            @RequestParam(defaultValue = "0") long after, @RequestParam(defaultValue = "") String action,
            @RequestParam(defaultValue = "25") int limit) {
        return jdbc.queryForList("""
                SELECT audit_id AS "auditId",event_id AS "eventId",action,actor,
                    correlation_id AS "correlationId",recorded_at AS "recordedAt"
                FROM audit_events
                WHERE tenant_id=? AND audit_id>? AND starts_with(action,?)
                ORDER BY audit_id LIMIT ?
                """, ApiSecurity.tenant(authentication.getName()), Math.max(after, 0), action, Math.clamp(limit, 1, 100));
    }
}
