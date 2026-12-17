
package com.verity.api;

import com.verity.ingestion.EventCodec;
import com.verity.ingestion.Receipts;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.security.Principal;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.transaction.CannotCreateTransactionException;
import org.springframework.transaction.TransactionSystemException;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("api")
@RequestMapping("/api/v1/events")
class EventController {
    private final EventCodec codec;
    private final Receipts receipts;

    EventController(EventCodec codec, Receipts receipts) {
        this.codec = codec;
        this.receipts = receipts;
    }

    @PostMapping(consumes = "application/json")
    ResponseEntity<?> accept(HttpServletRequest request, Principal principal) throws IOException {
        UUID correlation = UUID.randomUUID();
        try {
            byte[] raw = request.getInputStream().readNBytes(EventCodec.MAX_BYTES + 1);
            var decoded = codec.decode(raw);
            if (!ApiSecurity.tenant(principal).equals(decoded.event().tenantId())) {
                return ResponseEntity.of(problem(403, "TENANT_DENIED", correlation)).build();
            }
            var receipt = receipts.accept(decoded, raw, principal.getName(), correlation);
            if ("IDENTITY_CONFLICT".equals(receipt.disposition())) {
                var body = problem(409, "IDENTITY_CONFLICT", correlation);
                body.setProperty("eventId", receipt.eventId());
                return ResponseEntity.of(body).build();
            }
            return ResponseEntity.status("ACCEPTED".equals(receipt.disposition()) ? 202 : 200).body(receipt);
        } catch (EventCodec.Invalid invalid) {
            return ResponseEntity.of(problem(invalid.status, invalid.getMessage(), correlation)).build();
        }
    }

    private record BatchItem(EventCodec.Decoded decoded, byte[] raw) {}

    @PostMapping(path = "/batch", consumes = "application/x-ndjson")
    ResponseEntity<?> acceptBatch(HttpServletRequest request, Principal principal) throws IOException {
        UUID correlation = UUID.randomUUID();
        final int maxBytes = 1_048_576;
        final int maxEvents = 64;
        byte[] body = request.getInputStream().readNBytes(maxBytes + 1);
        if (body.length > maxBytes) {
            return ResponseEntity.of(problem(413, "BATCH_TOO_LARGE", correlation)).build();
        }
        List<BatchItem> items = new ArrayList<>();
        String tenant = ApiSecurity.tenant(principal);
        try {
            int start = 0;
            for (int at = 0; at <= body.length; at++) {
                if (at < body.length && body[at] != '\n') {
                    continue;
                }
                if (at == body.length && start == at) {
                    break; // A single trailing newline is a framing delimiter.
                }
                if (items.size() == maxEvents) {
                    return ResponseEntity.of(problem(413, "BATCH_TOO_MANY_EVENTS", correlation)).build();
                }
                int end = at > start && body[at - 1] == '\r' ? at - 1 : at;
                byte[] raw = Arrays.copyOfRange(body, start, end);
                var decoded = codec.decode(raw);
                if (!tenant.equals(decoded.event().tenantId())) {
                    return ResponseEntity.of(problem(403, "TENANT_DENIED", correlation)).build();
                }
                items.add(new BatchItem(decoded, raw));
                start = at + 1;
            }
        } catch (EventCodec.Invalid invalid) {
            return ResponseEntity.of(problem(invalid.status, invalid.getMessage(), correlation)).build();
        }
        if (items.isEmpty()) {
            return ResponseEntity.of(problem(400, "BATCH_EMPTY", correlation)).build();
        }
        List<Receipts.Receipt> results = new ArrayList<>(items.size());
        for (BatchItem item : items) {
            results.add(receipts.accept(item.decoded(), item.raw(), principal.getName(), UUID.randomUUID()));
        }
        return ResponseEntity.ok(results);
    }



    @GetMapping("/{id}")
    ResponseEntity<Receipts.Receipt> find(@PathVariable UUID id, Principal principal) {
        return ResponseEntity.of(receipts.find(ApiSecurity.tenant(principal), id, UUID.randomUUID()));
    }

    // A connection lost during rollback can mask the original storage failure.
    // The client must retry the same identity because commit status can be unknown.
    @ExceptionHandler(TransactionSystemException.class)
    ResponseEntity<ProblemDetail> transactionFailure(TransactionSystemException failure) {
        if (failure.getApplicationException() instanceof DataAccessResourceFailureException
                || failure.getApplicationException() instanceof TransientDataAccessException
                || failure.getCause() instanceof java.sql.SQLTransientConnectionException) {
            return unavailable(failure);
        }
        throw failure;
    }

    @ExceptionHandler({DataAccessResourceFailureException.class, TransientDataAccessException.class,
            CannotCreateTransactionException.class})
    ResponseEntity<ProblemDetail> unavailable(RuntimeException failure) {
        return ReconciliationProblems.storageResponse(failure);
    }

    private static ProblemDetail problem(int status, String code, UUID correlation) {
        var problem = ProblemDetail.forStatus(HttpStatusCode.valueOf(status));
        problem.setProperty("code", code);
        problem.setProperty("correlationId", correlation);
        return problem;
    }
}

@RestControllerAdvice(assignableTypes = {EventController.class, SignedIngestController.class})
class AdmissionProblems {
    @ExceptionHandler(Receipts.QueueFull.class)
    ResponseEntity<ProblemDetail> busy(Receipts.QueueFull error) {
        var body = ProblemDetail.forStatusAndDetail(HttpStatus.TOO_MANY_REQUESTS,
                "Processing backlog. Retry the same source identities after the indicated delay. "
                + "Earlier batch rows may already be recorded.");
        body.setProperty("code", "QUEUE_PRESSURE");
        body.setProperty("correlationId", error.correlation());
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS).header("Retry-After", "2")
                .header("Cache-Control", "no-store").body(body);
    }
}
