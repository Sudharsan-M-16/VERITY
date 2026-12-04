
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
                """, ApiSecurity.tenant(principal.getName()));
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
                """, asOf, asOf, ApiSecurity.tenant(principal.getName()), id).stream().findFirst());
    }

    @GetMapping("/journals")
    List<Map<String, Object>> journals(@RequestParam(required = false) UUID after,
                                     @RequestParam(defaultValue = "50") int limit, Principal principal) {
        return jdbc.queryForList("""
                SELECT j.journal_id AS "journalId",j.economic_effect_key AS "economicEffectKey",j.currency,
                    j.event_id AS "eventId",j.adjustment_id AS "adjustmentId",j.reversal_of AS "reversalOf",j.rule_version AS "ruleVersion",
                    j.effective_at AS "effectiveAt",
                    max(l.account_code) FILTER (WHERE l.side='DEBIT') AS debit,
                    max(l.account_code) FILTER (WHERE l.side='CREDIT') AS credit,
                    max(l.amount_minor) AS "amountMinor"
                FROM journals j JOIN journal_lines l USING (tenant_id,journal_id,currency)
                WHERE j.tenant_id=? AND (?::uuid IS NULL OR j.journal_id>?) GROUP BY j.tenant_id,j.journal_id
                ORDER BY j.journal_id LIMIT ?
                """, ApiSecurity.tenant(principal.getName()), after, after, Math.clamp(limit, 1, 200));
    }
}
