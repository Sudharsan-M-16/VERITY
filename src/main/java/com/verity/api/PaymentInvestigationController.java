package com.verity.api;

import com.verity.matching.PaymentInvestigationNotes;
import com.verity.matching.PaymentCaseReviews;
import java.security.Principal;
import java.util.List;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("api")
@RequestMapping("/api/v1/payments/{ref}/investigation")
class PaymentInvestigationController {
    private final PaymentInvestigationNotes notes;
    private final PaymentCaseReviews reviews;

    PaymentInvestigationController(PaymentInvestigationNotes notes, PaymentCaseReviews reviews) {
        this.notes = notes;
        this.reviews = reviews;
    }

    @GetMapping("/notes")
    List<PaymentInvestigationNotes.Entry> history(@PathVariable String ref, @RequestParam(required = false) UUID after,
            @RequestParam(defaultValue = "50") int limit, Principal principal) {
        return notes.history(ApiSecurity.tenant(principal.getName()), ref, after, limit);
    }

    @PostMapping("/notes")
    PaymentInvestigationNotes.Entry append(@PathVariable String ref, @RequestBody PaymentInvestigationNotes.Draft draft,
                                          Principal principal) {
        return notes.append(ApiSecurity.tenant(principal.getName()), ref, principal.getName(), draft);
    }

    @GetMapping("/proposals")
    List<PaymentCaseReviews.Entry> proposals(@PathVariable String ref, @RequestParam(required = false) UUID after,
            @RequestParam(defaultValue = "50") int limit, Principal principal) {
        return reviews.history(ApiSecurity.tenant(principal.getName()), ref, after, limit);
    }

    @PostMapping("/proposals")
    PaymentCaseReviews.Entry propose(@PathVariable String ref, @RequestBody PaymentCaseReviews.Draft draft,
            Principal principal) {
        return reviews.propose(ApiSecurity.tenant(principal.getName()), ref, principal.getName(), draft);
    }

    @PostMapping("/proposals/{id}/review")
    PaymentCaseReviews.Entry review(@PathVariable String ref, @PathVariable UUID id,
            @RequestBody PaymentCaseReviews.Review review, Principal principal) {
        return reviews.review(ApiSecurity.tenant(principal.getName()), ref, principal.getName(), id, review);
    }
}
