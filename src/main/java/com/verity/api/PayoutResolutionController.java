package com.verity.api;

import com.verity.matching.PayoutResolutions;
import java.security.Principal;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("api")
@RequestMapping("/api/v1/payouts/{ref}/resolutions")
class PayoutResolutionController {
    private final PayoutResolutions resolutions;

    PayoutResolutionController(PayoutResolutions resolutions) {
        this.resolutions = resolutions;
    }

    @GetMapping
    List<PayoutResolutions.Entry> history(Principal principal, @PathVariable String ref,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) OffsetDateTime after,
            @RequestParam(required = false) UUID cursor, @RequestParam(defaultValue = "50") int limit) {
        return resolutions.history(ApiSecurity.tenant(principal.getName()), ref, after, cursor, Math.clamp(limit, 1, 200));
    }

    @PostMapping
    PayoutResolutions.Entry propose(Principal principal, @PathVariable String ref,
                                   @RequestBody PayoutResolutions.Proposal proposal) {
        return resolutions.propose(ApiSecurity.tenant(principal.getName()), ref, principal.getName(), proposal);
    }

    @PostMapping("/{id}/review")
    PayoutResolutions.Entry review(Principal principal, @PathVariable String ref, @PathVariable UUID id,
                                  @RequestBody PayoutResolutions.Review review) {
        return resolutions.review(ApiSecurity.tenant(principal.getName()), ref, id, principal.getName(), review);
    }
}
