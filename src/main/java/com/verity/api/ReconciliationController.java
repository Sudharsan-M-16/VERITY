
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
        return ResponseEntity.of(decisions.payment(ApiSecurity.tenant(principal.getName()), ref));
    }

    @GetMapping("/payouts/{ref}")
    ResponseEntity<JsonNode> payout(@PathVariable String ref, Principal principal) {
        return ResponseEntity.of(decisions.payout(ApiSecurity.tenant(principal.getName()), ref));
    }

    @GetMapping("/cases")
    List<JsonNode> cases(@RequestParam(defaultValue = "") String after, @RequestParam(defaultValue = "50") int limit,
                         @RequestParam(defaultValue = "") String status,
                         @RequestParam(defaultValue = "") String reason, Principal principal) {
        return decisions.cases(ApiSecurity.tenant(principal.getName()), after, Math.clamp(limit, 1, 200), status, reason);
    }

    @GetMapping("/cases/{ref}")
    ResponseEntity<JsonNode> caseDetail(@PathVariable String ref, @RequestParam(defaultValue = "0") long after,
                                        @RequestParam(defaultValue = "50") int limit, Principal principal) {
        return ResponseEntity.of(decisions.caseDetail(ApiSecurity.tenant(principal.getName()), ref,
                Math.max(after, 0), Math.clamp(limit, 1, 200)));
    }
}
