package com.verity.api;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.Principal;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@Profile("api")
@RequestMapping("/api/v1")
class IntegrityReportController {
    private static final String PAYOUT_HEADS = """
            SELECT DISTINCT ON (payout_ref) payout_ref,decision_id,status,decided_at,details
            FROM payout_decisions
            WHERE tenant_id=? AND decided_at<=?
            ORDER BY payout_ref,decision_id DESC
            """;
    private final JdbcTemplate jdbc;

    IntegrityReportController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    record Report(OffsetDateTime asOf, List<Map<String, Object>> sources,
                  List<Map<String, Object>> payouts, List<Map<String, Object>> balances,
                  List<Map<String, Object>> adjustments,
                  @JsonInclude(JsonInclude.Include.NON_NULL) List<Map<String, Object>> activity) {
        // A later request can see additional commits even at the same asOf.
        // Fingerprint the bounded CSV represented by these exact, materialized rows.
        @JsonProperty("csvSha256")
        public String csvSha256() {
            var text = new StringWriter();
            writeCsv(new PrintWriter(text), this);
            try {
                var bytes = text.toString().getBytes(StandardCharsets.UTF_8);
                return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
            } catch (NoSuchAlgorithmException ex) {
                throw new IllegalStateException(ex);
            }
        }
    }
    record Match(String payoutRef, Long decisionId, OffsetDateTime decidedAt, String currency, List<UUID> eventIds,
                 String ownership, UUID recommendationId) {}

    @GetMapping("/reports/integrity")
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ, timeout = 15)
    public Report integrity(@RequestParam(required = false) OffsetDateTime asOf,
                            @RequestParam(required = false) Integer activityDays, Principal principal) {
        if (activityDays != null && activityDays != 7 && activityDays != 14 && activityDays != 30) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Choose 7, 14 or 30 UTC days");
        }
        var cutoff = cutoff(asOf);
        String tenant = ApiSecurity.tenant(principal);
        var sources = jdbc.queryForList("""
                SELECT e.source,e.currency,count(*) AS received,
                    count(*) FILTER (WHERE state='DONE') AS completed,
                    count(*) FILTER (WHERE state='QUARANTINED') AS quarantined,
                    count(*) FILTER (WHERE state NOT IN ('DONE','QUARANTINED') OR state IS NULL) AS pending
                FROM source_events e
                LEFT JOIN LATERAL (
                    SELECT split_part(action,':',1) AS state FROM audit_events a
                    WHERE (a.tenant_id,a.event_id)=(e.tenant_id,e.event_id) AND a.recorded_at<=?
                      AND split_part(action,':',1) IN ('ACCEPTED','DONE','WAITING','RETRY','QUARANTINED','REDRIVEN')
                    ORDER BY a.recorded_at DESC,a.audit_id DESC LIMIT 1
                ) progress ON true
                WHERE e.tenant_id=? AND e.received_at<=?
                GROUP BY e.source,e.currency ORDER BY e.source,e.currency
                """, cutoff, tenant, cutoff);
        var payouts = jdbc.queryForList("WITH heads AS (" + PAYOUT_HEADS + """
                )
                SELECT details->>'currency' AS currency,status,count(*) AS payouts,
                    count(*) FILTER (WHERE (details->>'sourceWindowComplete')::boolean) AS "completeWindows",
                    sum((details->>'expectedNetMinor')::numeric) AS "expectedMinor",
                    sum((details->>'observedNetMinor')::numeric) AS "observedMinor",
                    sum(abs((details->>'deltaMinor')::numeric)) FILTER (WHERE status<>'MATCHED') AS "unresolvedAbsoluteDeltaMinor"
                FROM heads GROUP BY currency,status ORDER BY currency,status
                """, tenant, cutoff);
        var balances = jdbc.queryForList("""
                SELECT l.currency,l.account_code AS "accountCode",
                       sum(CASE WHEN l.side=a.normal_side THEN l.amount_minor::numeric
                                ELSE -l.amount_minor::numeric END) AS "balanceMinor"
                FROM journals j JOIN journal_lines l USING (tenant_id,journal_id,currency)
                JOIN ledger_accounts a USING (tenant_id,account_code,currency)
                WHERE j.tenant_id=? AND j.posted_at<=? AND j.effective_at<=?
                GROUP BY l.currency,l.account_code ORDER BY l.currency,l.account_code
                """, tenant, cutoff, cutoff);
        var adjustments = jdbc.queryForList("""
                SELECT j.currency,count(*) AS adjustments,sum(a.amount_minor::numeric) AS "amountMinor"
                FROM journals j JOIN payout_shortfall_adjustments a ON
                    (j.tenant_id,j.adjustment_id)=(a.tenant_id,a.proposal_id)
                WHERE j.tenant_id=? AND j.posted_at<=? AND j.effective_at<=?
                GROUP BY j.currency ORDER BY j.currency
                """, tenant, cutoff, cutoff);
        return new Report(cutoff, sources, payouts, balances, adjustments,
                activityDays == null ? null : activity(tenant, cutoff, activityDays));
    }

    // Show gross inflows by effective UTC day. A reversal is a separate posting,
    // never a negative receipt or an implied reconciliation of this day's captures.
    private List<Map<String, Object>> activity(String tenant, OffsetDateTime cutoff, int days) {
        var start = cutoff.withOffsetSameInstant(ZoneOffset.UTC).toLocalDate().minusDays(days - 1L);
        return jdbc.queryForList("""
                WITH totals AS (
                    SELECT (j.effective_at AT TIME ZONE 'UTC')::date AS day,
                        sum(l.amount_minor) FILTER (WHERE l.account_code='SALES_REVENUE' AND l.side='CREDIT') AS captured,
                        sum(l.amount_minor) FILTER (WHERE l.account_code='BANK_CASH' AND l.side='DEBIT') AS receipts
                    FROM journals j JOIN journal_lines l USING (tenant_id,journal_id,currency)
                    WHERE j.tenant_id=? AND j.currency='INR' AND j.posted_at<=?
                      AND j.effective_at>=? AND j.effective_at<=?
                      AND l.account_code IN ('SALES_REVENUE','BANK_CASH')
                    GROUP BY 1
                )
                SELECT day::text AS day,'INR' AS currency,captured::text AS "capturedMinor",
                    receipts::text AS "receiptsMinor"
                FROM (SELECT ?::date + n AS day FROM generate_series(0, ?::int - 1) n) days
                LEFT JOIN totals USING (day) ORDER BY day
                """, tenant, cutoff, start.atStartOfDay().atOffset(ZoneOffset.UTC), cutoff, start, days);
    }

    @GetMapping(value = "/reports/integrity.csv", produces = "text/csv")
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ, timeout = 15)
    public void csv(@RequestParam(required = false) OffsetDateTime asOf, Principal principal,
                    jakarta.servlet.http.HttpServletResponse response) throws java.io.IOException {
        var report = integrity(asOf, null, principal);
        response.setCharacterEncoding("UTF-8");
        response.setContentType("text/csv");
        response.setHeader("Content-Disposition", "attachment; filename=verity-integrity.csv");
        writeCsv(response.getWriter(), report);
    }

    private static void writeCsv(PrintWriter output, Report report) {
        output.print("asOf,section,dimension,currency,metric,value\r\n");
        write(output, report.asOf(), "source", "source", report.sources());
        write(output, report.asOf(), "payout", "status", report.payouts());
        write(output, report.asOf(), "ledger", "accountCode", report.balances());
        write(output, report.asOf(), "adjustment", null, report.adjustments());
    }

    @GetMapping("/matches")
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ, timeout = 15)
    public List<Match> matches(@RequestParam OffsetDateTime asOf,
            @RequestParam(defaultValue = "") String after, @RequestParam(defaultValue = "50") int limit,
            Principal principal) {
        if (limit < 1 || limit > 200 || after.length() > 128) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid match page");
        }
        String tenant = ApiSecurity.tenant(principal);
        var cutoff = cutoff(asOf);
        return jdbc.query("WITH heads AS (" + PAYOUT_HEADS + """
                ), manual AS (
                    SELECT a.payout_ref,NULL::bigint AS decision_id,a.approved_at AS decided_at,
                           min(e.currency) AS currency,array_agg(o.event_id::text ORDER BY o.event_id) AS event_ids,
                           'MANUAL' AS ownership,a.recommendation_id
                    FROM payout_recommendation_approvals a
                    JOIN payout_manual_movements o USING (tenant_id,payout_ref,recommendation_id)
                    JOIN source_events e USING (tenant_id,event_id,payout_ref)
                    WHERE a.tenant_id=? AND a.approved_at<=? AND a.payout_ref>?
                      AND NOT EXISTS (SELECT 1 FROM payout_allocation_releases r
                          WHERE (r.tenant_id,r.payout_ref)=(a.tenant_id,a.payout_ref) AND r.released_at<=?)
                    GROUP BY a.payout_ref,a.approved_at,a.recommendation_id
                )
                SELECT * FROM manual
                UNION ALL
                SELECT h.payout_ref,h.decision_id,h.decided_at,h.details->>'currency',
                       ARRAY(SELECT jsonb_array_elements_text(h.details->'allocatedEventIds')),
                       'AUTOMATIC',NULL::uuid
                FROM heads h WHERE h.status='MATCHED' AND h.payout_ref>?
                    AND NOT EXISTS (SELECT 1 FROM manual m WHERE m.payout_ref=h.payout_ref)
                ORDER BY payout_ref LIMIT ?
                """, (rs, row) -> {
                    var array = rs.getArray(5);
                    try {
                        var ids = java.util.Arrays.stream((String[]) array.getArray()).map(UUID::fromString).toList();
                        return new Match(rs.getString(1), rs.getObject(2, Long.class), rs.getObject(3, OffsetDateTime.class),
                                rs.getString(4), ids, rs.getString(6), rs.getObject(7, UUID.class));
                    } finally {
                        array.free();
                    }
                }, tenant, cutoff, tenant, cutoff, after, cutoff, after, limit);
    }

    private OffsetDateTime cutoff(OffsetDateTime value) {
        var now = jdbc.queryForObject("SELECT clock_timestamp()", OffsetDateTime.class);
        if (value != null && value.isAfter(now)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "asOf cannot be in the future");
        }
        return value == null ? now : value.withOffsetSameInstant(ZoneOffset.UTC);
    }

    private static void write(PrintWriter output, OffsetDateTime asOf, String section, String dimension,
                              List<Map<String, Object>> rows) {
        for (var row : rows) {
            for (var field : row.entrySet()) {
                if (field.getKey().equals(dimension) || field.getKey().equals("currency")) {
                    continue;
                }
                output.print(String.join(",", cell(asOf), cell(section), cell(row.get(dimension == null ? "" : dimension)),
                        cell(row.get("currency")), cell(field.getKey()), cell(field.getValue())) + "\r\n");
            }
        }
    }

    private static String cell(Object value) {
        String text = value == null ? "" : value.toString();
        if (value instanceof String && !text.isEmpty() && "=+-@\t\r\n".indexOf(text.charAt(0)) >= 0) {
            text = "'" + text;
        }
        return "\"" + text.replace("\"", "\"\"") + "\"";
    }
}
