package com.verity.api;

import java.util.List;
import java.util.UUID;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("api")
@ConditionalOnProperty(name = "VERITY_OIDC_ENABLED", havingValue = "true")
@RequestMapping("/api/v1/admin/operators")
class OperatorAdminController {
    private final OperatorIdentity operators;

    OperatorAdminController(OperatorIdentity operators) { this.operators = operators; }

    @GetMapping
    List<OperatorIdentity.Access> list(@AuthenticationPrincipal OperatorIdentity.Operator actor,
            @RequestParam(required = false) UUID after, @RequestParam(defaultValue = "25") int limit) {
        return operators.list(actor, after, Math.clamp(limit, 1, 100));
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    OperatorIdentity.Access grant(@AuthenticationPrincipal OperatorIdentity.Operator actor,
                                  @RequestBody OperatorIdentity.Draft draft) {
        return operators.grant(actor, draft);
    }

    @PostMapping("/{id}/revoke")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void revoke(@AuthenticationPrincipal OperatorIdentity.Operator actor, @PathVariable UUID id) {
        operators.revoke(actor, id);
    }
}
