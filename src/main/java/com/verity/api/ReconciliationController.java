
package com.verity.api;

import com.verity.matching.Decisions;
import java.security.Principal;
import java.util.List;
import org.springframework.context.annotation.Profile;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;

@RestController
@Profile("api")
@RequestMapping("/api/v1")
class ReconciliationController {
    private final Decisions decisions;

    ReconciliationController(Decisions decisions) {
        this.decisions = decisions;
    }

    @GetMapping("/payments/{ref}")
    ResponseEntity<JsonNode> payment(@PathVariable String ref, Principal principal) {
        return ResponseEntity.of(decisions.payment(ApiSecurity.tenant(principal), ref));
    }

    @GetMapping("/payouts/{ref}")
    ResponseEntity<JsonNode> payout(@PathVariable String ref, Principal principal) {
        return ResponseEntity.of(decisions.payout(ApiSecurity.tenant(principal), ref));
    }

    @GetMapping("/cases")
    List<JsonNode> cases(@RequestParam(defaultValue = "") String after, @RequestParam(defaultValue = "50") int limit,
                         @RequestParam(defaultValue = "") String status,
                         @RequestParam(defaultValue = "") String reason,
                         @RequestParam(defaultValue = "") String prefix,
                         @RequestParam(defaultValue = "") String attention, Principal principal) {
        if (!java.util.Set.of("", "shortfall", "excess", "unknown", "ambiguous").contains(attention)) {
            throw new org.springframework.web.server.ResponseStatusException(
                    org.springframework.http.HttpStatus.BAD_REQUEST, "Invalid case attention filter");
        }
        return decisions.cases(ApiSecurity.tenant(principal), after, Math.clamp(limit, 1, 200), status, reason, prefix, attention);
    }

    @GetMapping("/cases/{ref}")
    ResponseEntity<JsonNode> caseDetail(@PathVariable String ref, @RequestParam(defaultValue = "0") long after,
                                        @RequestParam(defaultValue = "50") int limit, Principal principal) {
        return ResponseEntity.of(decisions.caseDetail(ApiSecurity.tenant(principal), ref,
                Math.max(after, 0), Math.clamp(limit, 1, 200)));
    }
}
