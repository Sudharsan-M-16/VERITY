package com.verity.api;

import com.verity.matching.PayoutPolicies;
import com.verity.matching.Reconciliation;
import java.security.Principal;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.Set;
import org.springframework.context.annotation.Profile;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.core.JacksonException;
import tools.jackson.core.StreamReadFeature;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

@RestController
@Profile("api")
@RequestMapping("/api/v1/reconciliation")
class PayoutPolicyController {
    private static final int MAX_DRAFT_BYTES = 4_096;
    private final JsonMapper json = JsonMapper.builder().enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS).build();

    private final PayoutPolicies policies;

    PayoutPolicyController(PayoutPolicies policies) {
        this.policies = policies;
    }

    @GetMapping("/payout-policies/{version}")
    PayoutPolicies.Policy get(Principal principal, @PathVariable int version) {
        return policies.get(ApiSecurity.tenant(principal.getName()), version);
    }

    @GetMapping("/payout-replay")
    Reconciliation.Payout replay(Principal principal, @RequestParam String payoutRef,
                                  @RequestParam int version,
                                  @RequestParam @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) OffsetDateTime asOf) {
        return policies.replay(ApiSecurity.tenant(principal.getName()), payoutRef, version, asOf);
    }

    @PostMapping("/payout-policies/preview")
    PayoutPolicies.Preview preview(Principal principal, @RequestBody byte[] body) {
        return policies.preview(ApiSecurity.tenant(principal.getName()), draft(parse(body)));
    }

    @PostMapping("/payout-policies")
    @ResponseStatus(HttpStatus.CREATED)
    PayoutPolicies.Policy publish(Principal principal, @RequestBody byte[] body) {
        JsonNode request = parse(body);
        var digest = request.path("previewDigest");
        if (!request.isObject() || !Set.copyOf(request.propertyNames()).equals(Set.of("draft", "previewDigest"))
                || !digest.isString() || !digest.asString().matches("[a-f0-9]{64}")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Publication requires a draft and preview digest");
        }
        return policies.publish(ApiSecurity.tenant(principal.getName()), principal.getName(), draft(request.path("draft")),
                digest.asString());
    }

    private JsonNode parse(byte[] body) {
        if (body.length > MAX_DRAFT_BYTES) {
            throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "Policy request exceeds 4096 bytes");
        }
        try {
            return json.readTree(body);
        } catch (JacksonException error) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Malformed or duplicate policy fields");
        }
    }

    private static PayoutPolicies.Draft draft(JsonNode body) {
        var expected = body.path("expectedVersion");
        var limit = body.path("maxBankCandidates");
        var ref = body.path("payoutRef");
        var asOf = body.path("asOf");
        if (!body.isObject() || !Set.copyOf(body.propertyNames()).equals(Set.of("expectedVersion", "maxBankCandidates", "payoutRef", "asOf"))
                || !expected.isIntegralNumber() || !expected.canConvertToInt() || !limit.isIntegralNumber() || !limit.canConvertToInt()
                || !ref.isString() || !asOf.isString()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Unexpected or invalid policy fields");
        }
        try {
            return new PayoutPolicies.Draft(expected.asInt(), limit.asInt(), ref.asString(), OffsetDateTime.parse(asOf.asString()));
        } catch (DateTimeParseException error) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Policy cutoff must be an offset timestamp");
        }
    }
}
