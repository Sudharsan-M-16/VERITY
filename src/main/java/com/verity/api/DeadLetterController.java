
package com.verity.api;

import com.verity.ingestion.EventCodec;
import com.verity.runtime.DeadLetters;
import java.security.Principal;
import java.util.List;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("api")
@RequestMapping("/api/v1/admin/dead-letter")
class DeadLetterController {
    private final DeadLetters deadLetters;

    DeadLetterController(DeadLetters deadLetters) {
        this.deadLetters = deadLetters;
    }

    @GetMapping
    List<DeadLetters.Entry> list(@RequestParam(defaultValue = "0") long after,
                                 @RequestParam(defaultValue = "50") int limit, Principal principal) {
        return deadLetters.list(ApiSecurity.tenant(principal.getName()), Math.max(0, after), Math.clamp(limit, 1, 200));
    }

    @PostMapping("/{eventId}/redrive")
    ResponseEntity<?> redrive(@PathVariable UUID eventId, @RequestHeader(name = "Idempotency-Key", required = false)
                              String key, Principal principal) {
        if (!EventCodec.validId(key)) {
            var problem = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
            problem.setProperty("code", "INVALID_IDEMPOTENCY_KEY");
            return ResponseEntity.of(problem).build();
        }
        var result = deadLetters.redrive(ApiSecurity.tenant(principal.getName()), eventId, key, principal.getName());
        return switch (result.disposition()) {
            case REDRIVEN -> ResponseEntity.accepted().body(result);
            case DUPLICATE -> ResponseEntity.ok(result);
            case NOT_FOUND -> ResponseEntity.notFound().build();
            case NOT_ELIGIBLE -> ResponseEntity.status(HttpStatus.CONFLICT).body(result);
        };
    }
}
