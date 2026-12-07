package com.verity.api;

import com.verity.matching.PayoutReleases;
import java.security.Principal;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("api")
@RequestMapping("/api/v1/payouts/{ref}/allocation-releases")
class PayoutReleaseController {
    record Review(String reason) {}
    private final PayoutReleases releases;

    PayoutReleaseController(PayoutReleases releases) {
        this.releases = releases;
    }

    @PostMapping
    PayoutReleases.Entry propose(@PathVariable String ref, @RequestBody PayoutReleases.Draft draft, Principal user) {
        return releases.propose(ApiSecurity.tenant(user.getName()), ref, user.getName(), draft);
    }

    @GetMapping("/{id}")
    PayoutReleases.Entry get(@PathVariable String ref, @PathVariable UUID id, Principal user) {
        return releases.get(ApiSecurity.tenant(user.getName()), ref, id);
    }

    @PostMapping("/{id}/approve")
    PayoutReleases.Entry approve(@PathVariable String ref, @PathVariable UUID id, @RequestBody Review review, Principal user) {
        return releases.approve(ApiSecurity.tenant(user.getName()), ref, id, user.getName(), review.reason());
    }
}
