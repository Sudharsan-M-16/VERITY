package com.verity.api;

import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import tools.jackson.core.JacksonException;
import tools.jackson.core.StreamReadFeature;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.json.JsonMapper;
import org.springframework.web.server.ResponseStatusException;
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
    private static final JsonMapper JSON = JsonMapper.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS).build();
    private final OperatorIdentity operators;

    OperatorAdminController(OperatorIdentity operators) { this.operators = operators; }

    @GetMapping
    List<OperatorIdentity.Access> list(@AuthenticationPrincipal OperatorIdentity.Operator actor,
            @RequestParam(required = false) UUID after, @RequestParam(defaultValue = "25") int limit) {
        return operators.list(actor, after, Math.clamp(limit, 1, 100));
    }

    @PostMapping(consumes = "application/json")
    @ResponseStatus(HttpStatus.CREATED)
    OperatorIdentity.Access grant(@AuthenticationPrincipal OperatorIdentity.Operator actor,
                                  HttpServletRequest request) throws IOException {
        byte[] body = request.getInputStream().readNBytes(4097);
        if (body.length > 4096) {
            throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "Grant exceeds 4096 bytes");
        }
        return operators.grant(actor, parseGrant(body));
    }

    static OperatorIdentity.Draft parseGrant(byte[] body) {
        try {
            var tree = JSON.readTree(body);
            if (tree != null && tree.isObject() && tree.size() == 2
                    && tree.path("subject").isString() && tree.path("role").isString()) {
                return new OperatorIdentity.Draft(tree.path("subject").asString(),
                        OperatorIdentity.HumanRole.valueOf(tree.path("role").asString()));
            }
        } catch (JacksonException | IllegalArgumentException invalid) {
            // Never include the submitted subject or parser details in the response.
        }
        throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid operator grant");
    }

    @PostMapping("/{id}/revoke")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void revoke(@AuthenticationPrincipal OperatorIdentity.Operator actor, @PathVariable UUID id) {
        operators.revoke(actor, id);
    }
}
