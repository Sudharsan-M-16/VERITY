package com.verity.api;

import java.security.Principal;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@Profile("api")
@ConditionalOnProperty(name = "VERITY_CONSOLE_ENABLED", havingValue = "true")
class ConsoleDecisionController {
    private enum Projection { PAYMENT, PAYOUT }
    private final JdbcTemplate jdbc;

    ConsoleDecisionController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/api/v1/console/payments")
    List<Map<String, Object>> payments(Principal principal, @RequestParam(defaultValue = "") String after,
            @RequestParam(defaultValue = "") String prefix, @RequestParam(defaultValue = "") String status,
            @RequestParam(defaultValue = "reference_asc") String sort, @RequestParam(required = false) LocalDate from,
            @RequestParam(required = false) LocalDate to, @RequestParam(required = false) OffsetDateTime before,
            @RequestParam(defaultValue = "25") int limit) {
        return list(Projection.PAYMENT, ApiSecurity.tenant(principal), after, prefix, status, sort, from, to, before, limit);
    }

    @GetMapping("/api/v1/console/payouts")
    List<Map<String, Object>> payouts(Principal principal, @RequestParam(defaultValue = "") String after,
            @RequestParam(defaultValue = "") String prefix, @RequestParam(defaultValue = "") String status,
            @RequestParam(defaultValue = "reference_asc") String sort, @RequestParam(required = false) LocalDate from,
            @RequestParam(required = false) LocalDate to, @RequestParam(required = false) OffsetDateTime before,
            @RequestParam(defaultValue = "25") int limit) {
        return list(Projection.PAYOUT, ApiSecurity.tenant(principal), after, prefix, status, sort, from, to, before, limit);
    }

    private static OffsetDateTime midnight(LocalDate date) {
        if (date == null) return null;
        if (date.getYear() < 1 || date.getYear() > 9999) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid UTC date");
        }
        return date.atStartOfDay().atOffset(ZoneOffset.UTC);
    }

    private List<Map<String, Object>> list(Projection scope, String tenant, String after, String prefix,
            String status, String sort, LocalDate from, LocalDate to, OffsetDateTime before, int limit) {
        String entity = scope == Projection.PAYMENT ? "payment" : "payout";
        String order = switch (sort) {
            case "reference_asc" -> "reference";
            case "reference_desc" -> "reference DESC";
            case "newest" -> "decided_at DESC, reference DESC";
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Unsupported order");
        };
        boolean newest = sort.equals("newest");
        if ((before != null) != (newest && !after.isEmpty()) ||
                (from != null && to != null && !from.isBefore(to))) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid cursor or date range");
        }
        // Only reference predicates commute with DISTINCT ON. Applying a time
        // boundary earlier would bring back superseded decisions on later pages.
        String direction = sort.equals("reference_desc") ? "<" : ">";
        return jdbc.queryForList("""
                WITH heads AS (
                    SELECT DISTINCT ON (%1$s_ref) %1$s_ref AS reference, status, details, decided_at, decision_id
                    FROM %1$s_decisions
                    WHERE tenant_id=? AND starts_with(%1$s_ref,?) AND (?='' OR %1$s_ref %2$s ?)
                    ORDER BY %1$s_ref,decision_id DESC
                ), page AS (
                    SELECT * FROM heads
                    WHERE (?='' OR status=?) AND (?::timestamptz IS NULL OR decided_at>=?)
                      AND (?::timestamptz IS NULL OR decided_at<?)
                      AND (?::timestamptz IS NULL OR (decided_at,reference)<(?,?))
                    ORDER BY %3$s LIMIT ?
                )
                SELECT reference,status,details->>'currency' AS currency,details->>'reason' AS reason,
                    to_char(decided_at AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"') AS "decidedAt",
                    decision_id::text AS version,
                    coalesce(details->>'expectedMinor',details->>'expectedNetMinor') AS "expectedMinor",
                    coalesce(details->>'observedMinor',details->>'observedNetMinor') AS "observedMinor",
                    details->>'deltaMinor' AS "deltaMinor",
                    CASE WHEN EXISTS (SELECT 1 FROM %1$s_decisions d
                        WHERE d.tenant_id=? AND d.%1$s_ref=page.reference AND d.status NOT IN ('PENDING','MATCHED'))
                        THEN ? || reference END AS "caseId"
                FROM page ORDER BY %3$s
                """.formatted(entity, direction, order), tenant, prefix, newest ? "" : after, after,
                status, status, midnight(from), midnight(from), midnight(to), midnight(to), before, before, after,
                Math.clamp(limit, 1, 100), tenant, scope == Projection.PAYMENT ? "payment:" : "");
    }
}
