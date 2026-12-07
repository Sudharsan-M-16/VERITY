package com.verity.api;

import java.security.Principal;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("api")
@RequestMapping("/api/v1/reconciliation/runs")
class ScopedRunController {
    private final ScopedRuns runs;

    ScopedRunController(ScopedRuns runs) {
        this.runs = runs;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    ScopedRuns.Run create(@RequestHeader("Idempotency-Key") UUID key, @RequestBody ScopedRuns.Scope scope, Principal actor) {
        return runs.accept(ApiSecurity.tenant(actor.getName()), actor.getName(), key, scope);
    }

    @GetMapping("/{id}")
    ScopedRuns.Run get(@PathVariable UUID id, @RequestParam(defaultValue="0") int after,
                       @RequestParam(defaultValue="50") int limit, Principal actor) {
        return runs.get(ApiSecurity.tenant(actor.getName()), id, after, limit);
    }

    @PostMapping("/{id}/cancel")
    ScopedRuns.Run cancel(@PathVariable UUID id, Principal actor) {
        return runs.cancel(ApiSecurity.tenant(actor.getName()), actor.getName(), id);
    }

    @PostMapping("/{id}/redrive")
    @ResponseStatus(HttpStatus.ACCEPTED)
    ScopedRuns.Run redrive(@PathVariable UUID id, @RequestHeader("Idempotency-Key") UUID key, Principal actor) {
        return runs.redrive(ApiSecurity.tenant(actor.getName()), actor.getName(), id, key);
    }
}
