package com.verity.api;

import com.verity.ingestion.EventCodec;
import com.verity.ingestion.SignedIngestion;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.security.Principal;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("api")
class SignedIngestController {
    private final SignedIngestion ingestion;

    SignedIngestController(SignedIngestion ingestion) {
        this.ingestion = ingestion;
    }

    @PostMapping(path = "/api/v1/signed-events", consumes = "application/json")
    ResponseEntity<?> accept(@RequestHeader(name = "X-Verity-Key", defaultValue = "") String key,
            @RequestHeader(name = "X-Verity-Timestamp", defaultValue = "") String timestamp,
            @RequestHeader(name = "X-Verity-Nonce", defaultValue = "") String nonce,
            @RequestHeader(name = "X-Verity-Signature", defaultValue = "") String signature,
            HttpServletRequest request) throws IOException {
        UUID correlation = UUID.randomUUID();
        byte[] raw = request.getInputStream().readNBytes(EventCodec.MAX_BYTES + 1);
        if (raw.length > EventCodec.MAX_BYTES) {
            return ResponseEntity.status(413).body(ProblemDetail.forStatusAndDetail(HttpStatus.PAYLOAD_TOO_LARGE, "PAYLOAD_TOO_LARGE"));
        }
        try {
            var receipt = ingestion.accept(key, timestamp, nonce, signature, raw, correlation);
            return switch (receipt.disposition()) {
                case "ACCEPTED" -> ResponseEntity.accepted().body(receipt);
                case "IDENTITY_CONFLICT" -> ResponseEntity.status(409).body(receipt);
                default -> ResponseEntity.ok(receipt);
            };
        } catch (EventCodec.Invalid invalid) {
            return ResponseEntity.status(invalid.status).body(ProblemDetail.forStatusAndDetail(
                    org.springframework.http.HttpStatusCode.valueOf(invalid.status), invalid.getMessage()));
        }
    }

    @ResponseStatus(HttpStatus.NO_CONTENT)
    @PostMapping("/api/v1/admin/signing-keys/{key}/revoke")
    void revoke(@PathVariable String key, Principal principal) {
        ingestion.revoke(ApiSecurity.tenant(principal), key, principal.getName());
    }

    @ResponseStatus(HttpStatus.CREATED)
    @PostMapping("/api/v1/admin/source-keys")
    SignedIngestion.KeyState provision(
            @org.springframework.security.core.annotation.AuthenticationPrincipal OperatorIdentity.Operator actor,
            @RequestBody SignedIngestion.Provision draft) {
        if (actor == null) throw new org.springframework.web.server.ResponseStatusException(HttpStatus.FORBIDDEN);
        return ingestion.provision(actor.tenant(), actor.getName(), draft);
    }

    @ResponseStatus(HttpStatus.CREATED)
    @PostMapping("/api/v1/admin/source-keys/{key}/rotate")
    SignedIngestion.KeyState rotate(
            @org.springframework.security.core.annotation.AuthenticationPrincipal OperatorIdentity.Operator actor,
            @PathVariable String key, @RequestBody SignedIngestion.Rotation draft) {
        if (actor == null) throw new org.springframework.web.server.ResponseStatusException(HttpStatus.FORBIDDEN);
        return ingestion.rotate(actor.tenant(), actor.getName(), key, draft);
    }

    @PostMapping("/api/v1/admin/source-keys/rewrap")
    java.util.Map<String, Integer> rewrap(
            @org.springframework.security.core.annotation.AuthenticationPrincipal OperatorIdentity.Operator actor,
            @RequestParam String targetVersion,
            @RequestParam(defaultValue = "25") int limit) {
        if (actor == null) throw new org.springframework.web.server.ResponseStatusException(HttpStatus.FORBIDDEN);
        return java.util.Map.of("changed", ingestion.rewrap(actor.tenant(), actor.getName(), targetVersion, limit));
    }
}
