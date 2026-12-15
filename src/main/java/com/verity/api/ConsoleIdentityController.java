package com.verity.api;

import com.verity.ingestion.SignedIngestion;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("api")
@ConditionalOnProperty(name = "VERITY_CONSOLE_ENABLED", havingValue = "true")
class ConsoleIdentityController {
    record Identity(String username, String tenant, List<String> roles) {}
    record Session(String username, String tenant, List<String> roles, String csrfToken) {}
    private final JdbcTemplate jdbc;
    private final SignedIngestion signedIngestion;
    private final InMemoryUserDetailsManager principals;
    private final boolean oidc;
    private final int dashboardPort;

    ConsoleIdentityController(JdbcTemplate jdbc, SignedIngestion signedIngestion, InMemoryUserDetailsManager principals,
                              @Value("${VERITY_OIDC_ENABLED:false}") boolean oidc,
                              @Value("${VERITY_CONSOLE_DASHBOARD_PORT:0}") int dashboardPort) {
        this.jdbc = jdbc;
        this.signedIngestion = signedIngestion;
        this.principals = principals;
        this.oidc = oidc;
        this.dashboardPort = dashboardPort;
    }

    @GetMapping("/api/v1/console/login-mode")
    Map<String, String> loginMode() {
        return Map.of("mode", oidc ? "oidc" : "basic");
    }

    @GetMapping("/api/v1/console/identity")
    Session identity(Authentication authentication, jakarta.servlet.http.HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(CsrfToken.class.getName());
        return new Session(authentication.getName(), ApiSecurity.tenant(authentication),
                authentication.getAuthorities().stream()
                        .map(GrantedAuthority::getAuthority)
                        .filter(role -> role.startsWith("ROLE_"))
                        .map(role -> role.substring("ROLE_".length()))
                        .toList(), authentication.getPrincipal() instanceof OperatorIdentity.Operator && token != null
                                ? token.getToken() : null);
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
                """, ApiSecurity.tenant(authentication), after, after, Math.clamp(limit, 1, 100));
    }

    @GetMapping("/api/v1/console/payout-approvals")
    List<Map<String, Object>> payoutApprovals(Authentication authentication,
            @RequestParam(required = false) UUID after, @RequestParam(defaultValue = "25") int limit) {
        return jdbc.queryForList("""
                SELECT p.proposal_id AS "proposalId",p.payout_ref AS "payoutRef",p.maker,p.reason,
                       p.decision_id AS "decisionVersion",p.shortfall_minor AS "shortfallMinor"
                FROM payout_resolution_proposals p
                WHERE p.tenant_id=? AND (?::uuid IS NULL OR p.proposal_id>?)
                  AND p.decision_id=(SELECT CASE WHEN d.status NOT IN ('PENDING','MATCHED') THEN d.decision_id END
                      FROM payout_decisions d WHERE (d.tenant_id,d.payout_ref)=(p.tenant_id,p.payout_ref)
                      ORDER BY d.decision_id DESC LIMIT 1)
                  AND NOT EXISTS (SELECT 1 FROM payout_resolution_reviews r WHERE r.tenant_id=p.tenant_id
                      AND (r.proposal_id=p.proposal_id OR
                           (r.payout_ref,r.decision_id)=(p.payout_ref,p.decision_id) AND r.verdict='APPROVED'))
                ORDER BY p.proposal_id LIMIT ?
                """, ApiSecurity.tenant(authentication), after, after, Math.clamp(limit, 1, 100));
    }

    @GetMapping("/api/v1/console/admin/signing-keys")
    List<SignedIngestion.KeyState> keys(Authentication authentication, @RequestParam(defaultValue = "") String after,
                                        @RequestParam(defaultValue = "25") int limit) {
        return signedIngestion.inventory(ApiSecurity.tenant(authentication), after, Math.clamp(limit, 1, 100));
    }

    @GetMapping("/api/v1/console/admin/principals")
    List<Identity> localPrincipals(Authentication authentication) {
        String tenant = ApiSecurity.tenant(authentication);
        return List.of("administrator", "analyst", "auditor", "auditor-two", "ingestor", "ingestor-two", "reviewer")
                .stream().filter(name -> ApiSecurity.tenant(name).equals(tenant) && principals.userExists(name))
                .map(principals::loadUserByUsername)
                .map(user -> new Identity(user.getUsername(), tenant, user.getAuthorities().stream()
                        .map(GrantedAuthority::getAuthority).map(role -> role.substring("ROLE_".length())).toList()))
                .toList();
    }

    @GetMapping("/api/v1/console/admin/queue")
    List<Map<String, Object>> queue(Authentication authentication, jakarta.servlet.http.HttpServletResponse response) {
        if (dashboardPort >= 1024 && dashboardPort <= 65535) {
            response.setIntHeader("X-Verity-Dashboard-Port", dashboardPort);
        }
        return jdbc.queryForList("""
                SELECT w.status,count(*) AS count,
                    min(e.received_at) FILTER (WHERE w.status NOT IN ('DONE','QUARANTINED')) AS "oldestPendingReceivedAt"
                FROM work_items w JOIN source_events e USING (tenant_id,event_id)
                WHERE w.tenant_id=? GROUP BY w.status ORDER BY w.status
                """, ApiSecurity.tenant(authentication));
    }

    @GetMapping("/api/v1/console/operator-audit")
    List<Map<String, Object>> operatorAudit(Authentication authentication,
            @RequestParam(required = false) java.time.OffsetDateTime before,
            @RequestParam(defaultValue = "") String cursor, @RequestParam(defaultValue = "") String action,
            @RequestParam(defaultValue = "25") int limit) {
        String tenant = ApiSecurity.tenant(authentication);
        return jdbc.queryForList("""
                WITH scope AS (SELECT ?::text AS tenant), activity AS (
                    SELECT 'PAYMENT_PROPOSED' AS action,payment_ref AS reference,maker AS actor,
                        proposed_at AS at,'payment-proposal:' || proposal_id AS id FROM payment_case_proposals WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'PAYMENT_' || verdict,payment_ref,reviewer,reviewed_at,'payment-review:' || proposal_id
                        FROM payment_case_reviews WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'PAYOUT_PROPOSED',payout_ref,maker,proposed_at,'payout-proposal:' || proposal_id
                        FROM payout_resolution_proposals WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'PAYOUT_' || verdict,payout_ref,reviewer,reviewed_at,'payout-review:' || proposal_id
                        FROM payout_resolution_reviews WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'PAYMENT_NOTE',payment_ref,actor,recorded_at,'payment-note:' || note_id
                        FROM payment_investigation_notes WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'ALLOCATION_RECOMMENDED',payout_ref,created_by,created_at,
                        'recommendation:' || recommendation_id FROM payout_recommendations WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'ALLOCATION_APPROVED',payout_ref,reviewer,approved_at,
                        'approval:' || recommendation_id FROM payout_recommendation_approvals WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'RELEASE_PROPOSED',payout_ref,maker,proposed_at,
                        'release-proposal:' || release_id FROM payout_release_proposals WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'ALLOCATION_RELEASED',payout_ref,reviewer,released_at,
                        'release:' || release_id FROM payout_allocation_releases WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'REVERSAL_PROPOSED',payout_ref,maker,proposed_at,
                        'reversal-proposal:' || proposal_id FROM shortfall_reversal_proposals WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'REVERSAL_APPROVED',p.payout_ref,r.reviewer,r.approved_at,
                        'reversal:' || r.proposal_id FROM shortfall_reversal_approvals r
                        JOIN shortfall_reversal_proposals p USING (tenant_id,proposal_id) WHERE r.tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'RUN_ACCEPTED',run_id::text,requested_by,accepted_at,'run:' || run_id
                        FROM reconciliation_runs WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'POLICY_PUBLISHED',version::text,published_by,published_at,'policy:' || version
                        FROM payout_policies WHERE tenant_id=(SELECT tenant FROM scope) AND version>1
                    UNION ALL SELECT 'KEY_REVOKED',key_id,revoked_by,revoked_at,'signing-key:' || key_id
                        FROM signed_ingest_revocations WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT CASE WHEN replaces_key_id IS NULL THEN 'KEY_PROVISIONED' ELSE 'KEY_ROTATED' END,
                        key_id,created_by,created_at,'managed-key:' || key_id
                        FROM provisioned_source_keys WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'OPERATOR_GRANTED',operator_id::text,granted_by,granted_at,'operator-grant:' || operator_id
                        FROM operator_grants WHERE tenant_id=(SELECT tenant FROM scope)
                    UNION ALL SELECT 'OPERATOR_REVOKED',r.operator_id::text,r.revoked_by,r.revoked_at,'operator-revoke:' || r.operator_id
                        FROM operator_revocations r JOIN operator_grants g USING (operator_id) WHERE g.tenant_id=(SELECT tenant FROM scope)
                )
                SELECT action,reference,actor,to_char(at AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"') AS at,id
                FROM activity
                WHERE (?::timestamptz IS NULL OR (at,id)<(?,?)) AND starts_with(action,?)
                ORDER BY activity.at DESC,id DESC LIMIT ?
                """, tenant,
                before, before, cursor, action, Math.clamp(limit, 1, 100));
    }

    @GetMapping("/api/v1/console/{collection:payments|payouts}/{reference}/lifecycle")
    List<Map<String, Object>> lifecycle(Authentication authentication, @PathVariable String collection,
            @PathVariable String reference, @RequestParam(defaultValue = "0") long after,
            @RequestParam(defaultValue = "25") int limit) {
        String refColumn = collection.equals("payments") ? "payment_ref" : "payout_ref";
        return jdbc.queryForList("""
                SELECT a.audit_id AS "auditId",e.event_id AS "eventId",e.source,
                    e.source_event_id AS "sourceEventId",e.event_type AS "eventType",a.action,
                    e.payment_ref AS "paymentRef",e.payout_ref AS "payoutRef",
                    e.amount_minor AS "amountMinor",e.currency,e.occurred_at AS "occurredAt",a.recorded_at AS "recordedAt"
                FROM source_events e JOIN audit_events a USING (tenant_id,event_id)
                WHERE e.tenant_id=? AND e.%s=? AND a.audit_id>?
                ORDER BY a.audit_id LIMIT ?
                """.formatted(refColumn), ApiSecurity.tenant(authentication), reference,
                Math.max(after, 0), Math.clamp(limit, 1, 100));
    }

    @GetMapping("/api/v1/console/audit")
    List<Map<String, Object>> audit(Authentication authentication,
            @RequestParam(defaultValue = "0") long after, @RequestParam(defaultValue = "") String action,
            @RequestParam(defaultValue = "25") int limit) {
        return jdbc.queryForList("""
                SELECT a.audit_id AS "auditId",a.event_id AS "eventId",a.action,a.actor,
                    a.correlation_id AS "correlationId",a.recorded_at AS "recordedAt",
                    e.payment_ref AS "paymentRef",e.payout_ref AS "payoutRef",
                    e.source,e.event_type AS "eventType",e.source_event_id AS "sourceEventId"
                FROM audit_events a LEFT JOIN source_events e USING (tenant_id,event_id)
                WHERE a.tenant_id=? AND a.audit_id>? AND starts_with(a.action,?)
                ORDER BY audit_id LIMIT ?
                """, ApiSecurity.tenant(authentication), Math.max(after, 0), action, Math.clamp(limit, 1, 100));
    }
}
