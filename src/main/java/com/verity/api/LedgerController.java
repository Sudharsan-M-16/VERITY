
package com.verity.api;

import java.security.Principal;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("api")
@RequestMapping("/api/v1/ledger")
class LedgerController {
    private final JdbcTemplate jdbc;

    LedgerController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/accounts")
    List<Map<String, Object>> accounts(Principal principal) {
        return jdbc.queryForList("""
                SELECT account_code AS "accountCode",currency,normal_side AS "normalSide"
                FROM ledger_accounts WHERE tenant_id=? ORDER BY account_code
                """, ApiSecurity.tenant(principal));
    }

    @GetMapping("/accounts/{id}/balance")
    ResponseEntity<Map<String, Object>> balance(@PathVariable String id,
            @RequestParam(required = false) OffsetDateTime cutoff, Principal principal) {
        var asOf = cutoff == null ? OffsetDateTime.now(ZoneOffset.UTC) : cutoff.withOffsetSameInstant(ZoneOffset.UTC);
        return ResponseEntity.of(jdbc.queryForList("""
                SELECT a.account_code AS "accountCode",a.currency,a.normal_side AS "normalSide",
                    coalesce(sum(CASE WHEN l.side=a.normal_side THEN l.amount_minor::numeric
                        ELSE -l.amount_minor::numeric END) FILTER (WHERE j.journal_id IS NOT NULL), 0) AS "balanceMinor",
                    ?::timestamptz AS "effectiveCutoff"
                FROM ledger_accounts a LEFT JOIN journal_lines l USING (tenant_id,account_code,currency)
                LEFT JOIN journals j ON j.tenant_id=l.tenant_id AND j.journal_id=l.journal_id AND j.effective_at<=?
                WHERE a.tenant_id=? AND a.account_code=? GROUP BY a.account_code,a.currency,a.normal_side
                """, asOf, asOf, ApiSecurity.tenant(principal), id).stream().findFirst());
    }

    @GetMapping("/journals")
    List<Map<String, Object>> journals(@RequestParam(required = false) UUID after,
            @RequestParam(required = false) UUID journalId, @RequestParam(required = false) UUID eventId,
            @RequestParam(required = false) UUID reverses,
            @RequestParam(defaultValue = "50") int limit, Principal principal) {
        return jdbc.queryForList("""
                WITH page AS (
                    SELECT * FROM journals
                    WHERE tenant_id=? AND (?::uuid IS NULL OR journal_id>?)
                      AND (?::uuid IS NULL OR journal_id=?) AND (?::uuid IS NULL OR event_id=?)
                      AND (?::uuid IS NULL OR reversal_of=?)
                    ORDER BY journal_id LIMIT ?
                )
                SELECT j.journal_id AS "journalId",j.economic_effect_key AS "economicEffectKey",j.currency,
                    j.event_id AS "eventId",j.adjustment_id AS "adjustmentId",j.reversal_of AS "reversalOf",
                    j.shortfall_reversal_id AS "shortfallReversalId",j.rule_version AS "ruleVersion",
                    j.effective_at AS "effectiveAt",j.posted_at AS "postedAt",e.event_type AS "eventType",
                    e.source,e.source_event_id AS "sourceEventId",e.payment_ref AS "paymentRef",
                    coalesce(e.payout_ref,a.payout_ref,r.payout_ref) AS "payoutRef",
                    lines.debit,lines.credit,lines.amount AS "amountMinor",lines.dr::text AS "debitMinor",
                    lines.cr::text AS "creditMinor",lines.n=2 AND coalesce(lines.dr=lines.cr,false) AS balanced
                FROM page j
                LEFT JOIN source_events e ON (e.tenant_id,e.event_id)=(j.tenant_id,j.event_id)
                LEFT JOIN payout_shortfall_adjustments a ON (a.tenant_id,a.proposal_id)=(j.tenant_id,j.adjustment_id)
                LEFT JOIN shortfall_reversal_proposals r ON (r.tenant_id,r.proposal_id)=(j.tenant_id,j.shortfall_reversal_id)
                CROSS JOIN LATERAL (
                    SELECT count(*) AS n,max(l.amount_minor) AS amount,
                        max(l.account_code) FILTER (WHERE l.side='DEBIT') AS debit,
                        max(l.account_code) FILTER (WHERE l.side='CREDIT') AS credit,
                        sum(l.amount_minor) FILTER (WHERE l.side='DEBIT') AS dr,
                        sum(l.amount_minor) FILTER (WHERE l.side='CREDIT') AS cr
                    FROM journal_lines l
                    WHERE (l.tenant_id,l.journal_id,l.currency)=(j.tenant_id,j.journal_id,j.currency)
                ) lines
                ORDER BY j.journal_id
                """, ApiSecurity.tenant(principal), after, after, journalId, journalId, eventId, eventId, reverses, reverses,
                Math.clamp(limit, 1, 200));
    }
}
