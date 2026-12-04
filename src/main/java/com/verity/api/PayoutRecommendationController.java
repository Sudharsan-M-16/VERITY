package com.verity.api;

import com.verity.matching.PayoutRecommendations;
import java.security.Principal;
import java.util.Set;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.core.JacksonException;
import tools.jackson.core.StreamReadFeature;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.json.JsonMapper;

@RestController
@Profile("api")
@RequestMapping("/api/v1/payouts/{ref}/recommendations")
class PayoutRecommendationController {
    private static final Set<String> INTEGERS = Set.of("expectedRuleVersion", "candidateLimit",
            "amountToleranceMinor", "timeToleranceMinutes");
    private static final Set<String> FIELDS = Set.of("recommendationId", "anchorId", "expectedRuleVersion", "candidateLimit",
            "amountToleranceMinor", "timeToleranceMinutes");
    private final JsonMapper json = JsonMapper.builder().enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS).build();
    private final PayoutRecommendations recommendations;

    PayoutRecommendationController(PayoutRecommendations recommendations) {
        this.recommendations = recommendations;
    }

    @PostMapping(consumes = "application/json")
    PayoutRecommendations.View create(Principal principal, @PathVariable String ref,
                                      jakarta.servlet.http.HttpServletRequest http) throws java.io.IOException {
        byte[] bytes = http.getInputStream().readNBytes(4097);
        if (bytes.length > 4096) {
            throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "Recommendation request exceeds 4096 bytes");
        }
        PayoutRecommendations.Request request;
        try {
            var body = json.readTree(bytes);
            if (body == null || !body.isObject() || !Set.copyOf(body.propertyNames()).equals(FIELDS)
                    || !body.path("recommendationId").isString() || !body.path("anchorId").isString()
                    || INTEGERS.stream().anyMatch(key -> !body.path(key).isIntegralNumber()
                            || !body.path(key).canConvertToInt())) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Unexpected or invalid recommendation fields");
            }
            request = json.treeToValue(body, PayoutRecommendations.Request.class);
        } catch (JacksonException error) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Malformed recommendation request");
        }
        return recommendations.create(ApiSecurity.tenant(principal.getName()), ref, principal.getName(), request);
    }

    @GetMapping("/{id}")
    PayoutRecommendations.View get(Principal principal, @PathVariable String ref, @PathVariable UUID id) {
        return recommendations.get(ApiSecurity.tenant(principal.getName()), ref, id, false);
    }

    @GetMapping("/{id}/replay")
    PayoutRecommendations.View replay(Principal principal, @PathVariable String ref, @PathVariable UUID id) {
        return recommendations.get(ApiSecurity.tenant(principal.getName()), ref, id, true);
    }
}
