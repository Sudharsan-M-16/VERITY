package com.verity.api;

import com.verity.matching.ShortfallReversals;
import java.security.Principal;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("api")
@RequestMapping("/api/v1/payouts/{ref}/shortfall-reversals")
class ShortfallReversalController {
    record Review(String reason) {}
    private final ShortfallReversals reversals;

    ShortfallReversalController(ShortfallReversals reversals) {
        this.reversals = reversals;
    }

    @PostMapping
    ShortfallReversals.Entry propose(@PathVariable String ref, @RequestBody ShortfallReversals.Draft draft, Principal user) {
        return reversals.propose(ApiSecurity.tenant(user.getName()), ref, user.getName(), draft);
    }

    @GetMapping("/{id}")
    ShortfallReversals.Entry get(@PathVariable String ref, @PathVariable UUID id, Principal user) {
        return reversals.get(ApiSecurity.tenant(user.getName()), ref, id);
    }

    @PostMapping("/{id}/approve")
    ShortfallReversals.Entry approve(@PathVariable String ref, @PathVariable UUID id, @RequestBody Review review, Principal user) {
        return reversals.approve(ApiSecurity.tenant(user.getName()), ref, id, user.getName(), review.reason());
    }
}
