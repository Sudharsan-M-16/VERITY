package com.verity.matching;

import com.verity.domain.Event.Type;
import com.verity.ingestion.EventCodec;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.OffsetDateTime;
import java.util.HexFormat;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.json.JsonMapper;

@Service
public class PayoutPolicies {
    private static final int MAX_REPLAY_EVIDENCE = 2_000;

    public record Policy(int version, Integer maxBankCandidates, String publishedBy, OffsetDateTime publishedAt,
                         String previewDigest, String previewPayoutRef, OffsetDateTime previewAsOf) {}
    public record Draft(int expectedVersion, int maxBankCandidates, String payoutRef, OffsetDateTime asOf) {}
    public record Preview(Draft draft, Reconciliation.Payout decision, String digest) {}

    private final JdbcTemplate jdbc;
    private final JsonMapper json = JsonMapper.builder().build();

    public PayoutPolicies(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Policy current(String tenant) {
        return select(tenant, null);
    }

    public Policy get(String tenant, int version) {
        return select(tenant, version);
    }

    private Policy select(String tenant, Integer version) {
        String sql = """
                SELECT version,max_bank_candidates,published_by,published_at,preview_digest,preview_payout_ref,preview_as_of
                FROM payout_policies WHERE tenant_id=?
                """;
        Object[] parameters = version == null ? new Object[] {tenant} : new Object[] {tenant, version};
        sql += version == null ? " ORDER BY version DESC LIMIT 1" : " AND version=?";
        return jdbc.query(sql, (rs, n) -> new Policy(rs.getInt(1), rs.getObject(2, Integer.class),
                rs.getString(3), rs.getObject(4, OffsetDateTime.class), rs.getString(5), rs.getString(6),
                rs.getObject(7, OffsetDateTime.class)), parameters)
                .stream().findFirst().orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Policy version is unknown"));
    }

    @Transactional(readOnly = true)
    public Reconciliation.Payout replay(String tenant, String payoutRef, int version, OffsetDateTime asOf) {
        validateScope(payoutRef, asOf);
        Policy policy = get(tenant, version);
        return Reconciliation.payout(payoutRef, evidence(tenant, payoutRef, asOf), policy.version(), policy.maxBankCandidates());
    }

    @Transactional(readOnly = true)
    public Preview preview(String tenant, Draft draft) {
        validateScope(draft.payoutRef(), draft.asOf());
        if (draft.maxBankCandidates() < 1 || draft.maxBankCandidates() > 100
                || draft.expectedVersion() < 1 || draft.expectedVersion() == Integer.MAX_VALUE) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Expected a valid version and 1 to 100 bank candidates");
        }
        if (current(tenant).version() != draft.expectedVersion()) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Policy version has changed");
        }
        var decision = Reconciliation.payout(draft.payoutRef(), evidence(tenant, draft.payoutRef(), draft.asOf()),
                draft.expectedVersion() + 1, draft.maxBankCandidates());
        return new Preview(draft, decision, digest(tenant, draft, decision));
    }

    @Transactional
    public Policy publish(String tenant, String actor, Draft draft, String previewDigest) {
        jdbc.execute("SET LOCAL lock_timeout = '2s'");
        ReconciliationLock.forTenant(jdbc, tenant);
        Preview confirmed = preview(tenant, draft);
        if (!confirmed.digest().equals(previewDigest)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Preview is missing or differs from the publication request");
        }
        int version = confirmed.decision().ruleVersion();
        jdbc.update("""
                INSERT INTO payout_policies
                    (tenant_id,version,max_bank_candidates,published_by,preview_digest,preview_payout_ref,preview_as_of)
                VALUES (?,?,?,?,?,?,?)
                """, tenant, version, draft.maxBankCandidates(), actor, previewDigest, draft.payoutRef(), draft.asOf());
        return get(tenant, version);
    }

    private void validateScope(String payoutRef, OffsetDateTime asOf) {
        if (!EventCodec.validId(payoutRef) || asOf == null
                || asOf.isAfter(jdbc.queryForObject("SELECT clock_timestamp()", OffsetDateTime.class))) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Provide a payout reference and a past evidence cutoff");
        }
    }

    private List<Reconciliation.Input> evidence(String tenant, String payoutRef, OffsetDateTime asOf) {
        var result = jdbc.query("""
                SELECT e.event_id,e.source,e.event_type,e.source_record_id,e.order_ref,e.related_record_ref,
                       e.amount_minor,e.occurred_at,transition.action
                FROM source_events e
                JOIN LATERAL (
                    SELECT a.action FROM audit_events a
                    WHERE a.tenant_id=e.tenant_id AND a.event_id=e.event_id AND a.recorded_at<=?
                        AND (a.action IN ('ACCEPTED','REDRIVEN','DONE')
                            OR split_part(a.action,':',1) IN ('DONE','WAITING','RETRY','QUARANTINED'))
                    ORDER BY a.recorded_at DESC,a.audit_id DESC LIMIT 1
                ) transition ON true
                WHERE e.tenant_id=? AND e.payout_ref=? AND e.received_at<=?
                ORDER BY e.source,e.event_type,e.source_record_id,e.source_event_id LIMIT ?
                """, (rs, n) -> {
                    String[] transition = rs.getString(9).split(":", 2);
                    String status = switch (transition[0]) {
                        case "ACCEPTED" -> "READY";
                        case "REDRIVEN" -> "RETRY";
                        default -> transition[0];
                    };
                    return new Reconciliation.Input(rs.getObject(1, UUID.class), rs.getString(2),
                            Type.valueOf(rs.getString(3)), rs.getString(4), rs.getString(5), rs.getString(6),
                            rs.getLong(7), rs.getObject(8, OffsetDateTime.class), status,
                            transition.length == 2 ? transition[1] : null);
                }, asOf, tenant, payoutRef, asOf, MAX_REPLAY_EVIDENCE + 1);
        if (result.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "No payout evidence at the cutoff");
        }
        if (result.size() > MAX_REPLAY_EVIDENCE) {
            throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_CONTENT, "Replay exceeds the evidence limit");
        }
        return result;
    }

    private String digest(String tenant, Draft draft, Reconciliation.Payout decision) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                    .digest(json.writeValueAsBytes(List.of(tenant, draft, decision))));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
