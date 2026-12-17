package com.verity.api;

import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.RecoverableDataAccessException;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.transaction.TransactionSystemException;
import org.springframework.transaction.CannotCreateTransactionException;
import org.springframework.web.bind.MissingRequestHeaderException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.server.ResponseStatusException;

@RestControllerAdvice(assignableTypes = {PayoutPolicyController.class, PayoutResolutionController.class,
        PayoutRecommendationController.class, ScopedRunController.class, IntegrityReportController.class,
        PaymentInvestigationController.class, PayoutReleaseController.class, ShortfallReversalController.class,
        SignedIngestController.class, ConsoleIdentityController.class, OperatorAdminController.class,
        ConsoleDecisionController.class, ReconciliationController.class, LedgerController.class})
class ReconciliationProblems {
    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<ProblemDetail> policyOrReview(ResponseStatusException error) {
        return ResponseEntity.of(error.getBody()).build();
    }

    @ExceptionHandler({TransientDataAccessException.class, RecoverableDataAccessException.class,
            DataAccessResourceFailureException.class, TransactionSystemException.class, CannotCreateTransactionException.class})
    ResponseEntity<ProblemDetail> temporaryStorageFailure(RuntimeException failure) {
        return storageResponse(failure);
    }

    static ResponseEntity<ProblemDetail> storageResponse(RuntimeException failure) {
        // A wait hint never asserts that the failed transaction did not commit.
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .header("Retry-After", "2").header("Cache-Control", "no-store")
                .body(storageProblem(failure));
    }

    static ProblemDetail storageProblem(RuntimeException failure) {
        var correlation = java.util.UUID.randomUUID();
        String category = failure instanceof CannotCreateTransactionException ? "acquisition"
                : failure instanceof TransactionSystemException ? "transaction"
                : failure instanceof TransientDataAccessException ? "transient" : "resource";
        org.slf4j.LoggerFactory.getLogger(ReconciliationProblems.class)
                .warn("Storage unavailable category={} correlation={}", category, correlation);
        var body = ProblemDetail.forStatusAndDetail(HttpStatus.SERVICE_UNAVAILABLE,
                "Reconciliation storage temporarily unavailable. Check receipt state before retrying. "
                + "Preserve source identities and payloads.");
        body.setProperty("code", "STORAGE_UNAVAILABLE");
        body.setProperty("correlationId", correlation);
        return body;
    }

    @ExceptionHandler(DataIntegrityViolationException.class)
    ResponseEntity<ProblemDetail> conflictingChange() {
        return ResponseEntity.of(ProblemDetail.forStatusAndDetail(HttpStatus.CONFLICT,
                "Reconciliation evidence or approval conflicts with the current state")).build();
    }
}

@RestControllerAdvice(basePackageClasses = ReconciliationProblems.class)
class ApiInputProblems {
    @ExceptionHandler({HttpMessageNotReadableException.class, MethodArgumentTypeMismatchException.class,
            MissingServletRequestParameterException.class, MissingRequestHeaderException.class})
    ResponseEntity<ProblemDetail> invalidRequest() {
        return ResponseEntity.of(ProblemDetail.forStatusAndDetail(HttpStatus.BAD_REQUEST, "Invalid reconciliation request")).build();
    }
}
