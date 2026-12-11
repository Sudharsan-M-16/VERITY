package com.verity.api;

import java.util.List;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.oidc.IdTokenClaimNames;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;
import org.springframework.security.oauth2.core.oidc.user.DefaultOidcUser;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
@Profile("api")
class OperatorIdentity {
    record Grant(UUID operatorId, String tenant, String role) implements java.io.Serializable {}
    enum HumanRole { ANALYST, REVIEWER, AUDITOR }
    record Draft(String subject, HumanRole role) {}
    record Access(UUID id, String subject, String role, boolean revoked) {}

    static final class Operator extends DefaultOidcUser {
        private final Grant grant;

        Operator(Grant grant, OidcIdToken token) {
            super(List.of(new SimpleGrantedAuthority("ROLE_" + grant.role())), token, IdTokenClaimNames.SUB);
            this.grant = grant;
        }

        String tenant() { return grant.tenant(); }
        UUID operatorId() { return grant.operatorId(); }
        @Override public String getName() { return "oidc:" + operatorId(); }
    }

    private final JdbcTemplate jdbc;

    private final String privilegedAcr;

    OperatorIdentity(JdbcTemplate jdbc,
            @org.springframework.beans.factory.annotation.Value("${VERITY_OIDC_PRIVILEGED_ACR:}") String privilegedAcr) {
        this.jdbc = jdbc;
        this.privilegedAcr = privilegedAcr;
    }

    Operator authenticate(OidcIdToken token) {
        return jdbc.query("""
                SELECT g.operator_id,g.tenant_id,g.role FROM operator_grants g
                LEFT JOIN operator_revocations r USING (operator_id)
                WHERE g.issuer=? AND g.subject=? AND r.operator_id IS NULL
                """, (rs, index) -> new Grant(rs.getObject(1, UUID.class), rs.getString(2), rs.getString(3)),
                token.getIssuer().toExternalForm(), token.getSubject()).stream()
                .findFirst().filter(grant -> allowedAssurance(grant, token)).map(grant -> new Operator(grant, token))
                .orElseThrow(() -> new OAuth2AuthenticationException(new OAuth2Error("operator_access_denied")));
    }

    private boolean allowedAssurance(Grant grant, OidcIdToken token) {
        return privilegedAcr.isBlank() || !List.of("ADMIN", "REVIEWER").contains(grant.role())
                || privilegedAcr.equals(token.getClaimAsString("acr"));
    }

    boolean active(Operator operator) {
        return operator.getIdToken().getExpiresAt().isAfter(java.time.Instant.now())
                && Boolean.TRUE.equals(jdbc.queryForObject("""
                SELECT NOT EXISTS (SELECT 1 FROM operator_revocations WHERE operator_id=?)
                """, Boolean.class, operator.operatorId()));
    }

    List<Access> list(Operator actor, UUID after, int limit) {
        return jdbc.query("""
                SELECT g.operator_id,g.subject,g.role,r.operator_id IS NOT NULL
                FROM operator_grants g LEFT JOIN operator_revocations r USING (operator_id)
                WHERE g.tenant_id=? AND g.issuer=? AND (?::uuid IS NULL OR g.operator_id>?)
                ORDER BY g.operator_id LIMIT ?
                """, (rs, index) -> new Access(rs.getObject(1, UUID.class), rs.getString(2), rs.getString(3), rs.getBoolean(4)),
                actor.tenant(), actor.getIdToken().getIssuer().toExternalForm(), after, after, limit);
    }

    Access grant(Operator actor, Draft draft) {
        if (draft.subject() == null || draft.subject().isBlank() || draft.subject().length() > 255
                || draft.subject().codePoints().anyMatch(Character::isISOControl) || draft.role() == null) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "An exact operator subject and non-admin role are required");
        }
        String issuer = actor.getIdToken().getIssuer().toExternalForm();
        return jdbc.query("""
                INSERT INTO operator_grants(issuer,subject,tenant_id,role,granted_by)
                VALUES (?,?,?,?,?) ON CONFLICT (issuer,subject) DO NOTHING RETURNING operator_id
                """, (rs, index) -> new Access(rs.getObject(1, UUID.class), draft.subject(), draft.role().name(), false),
                issuer, draft.subject(), actor.tenant(), draft.role().name(), actor.getName()).stream()
                .findFirst().orElseThrow(() -> new ResponseStatusException(HttpStatus.CONFLICT, "Operator subject already assigned"));
    }

    void revoke(Operator actor, UUID id) {
        int found = jdbc.update("""
                INSERT INTO operator_revocations(operator_id,revoked_by)
                SELECT operator_id,? FROM operator_grants
                WHERE operator_id=? AND tenant_id=? AND issuer=? AND role<>'ADMIN'
                ON CONFLICT (operator_id) DO NOTHING
                """, actor.getName(), id, actor.tenant(), actor.getIdToken().getIssuer().toExternalForm());
        if (found == 0 && !Boolean.TRUE.equals(jdbc.queryForObject("""
                SELECT EXISTS(SELECT 1 FROM operator_grants g JOIN operator_revocations r USING (operator_id)
                    WHERE g.operator_id=? AND g.tenant_id=? AND g.issuer=? AND g.role<>'ADMIN')
                """, Boolean.class, id, actor.tenant(), actor.getIdToken().getIssuer().toExternalForm()))) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Operator grant not found");
        }
    }
}
