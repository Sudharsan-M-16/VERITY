package com.verity.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import com.verity.ingestion.EventCodec;
import com.verity.ingestion.Receipts;
import java.sql.SQLException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.transaction.TransactionSystemException;

class EventStorageFailureTest {
    @Test
    @ExtendWith(OutputCaptureExtension.class)
    void failedRollbackDuringShutdownIsUnavailableWithoutExposingSql(CapturedOutput recorded) throws Exception {
        var receipts = mock(Receipts.class);
        var failure = new TransactionSystemException("JDBC rollback failed", new SQLException("closed"));
        failure.initApplicationException(new DataAccessResourceFailureException("private query"));
        when(receipts.accept(any(), any(), any(), any())).thenThrow(failure);
        var mvc = MockMvcBuilders.standaloneSetup(new EventController(new EventCodec(), receipts)).build();
        String event = """
                {"tenantId":"demo-merchant-01","schemaVersion":1,"source":"PROCESSOR","eventType":"CAPTURE",
                "sourceEventId":"t-1","sourceRecordId":"c-1","paymentRef":"p-1","occurredAt":"2026-12-03T10:00:00Z",
                "amountMinor":1000,"currency":"INR","attributes":{}}
                """;
        for (boolean batch : new boolean[]{false, true}) {
            var response = mvc.perform(post(batch ? "/api/v1/events/batch" : "/api/v1/events")
                    .principal(() -> "ingestor").contentType(batch ? "application/x-ndjson" : "application/json")
                    .content(event.replace("\n", ""))).andReturn().getResponse();
            assertThat(response.getStatus()).isEqualTo(503);
            assertThat(response.getHeader("Retry-After")).isEqualTo("2");
            assertThat(response.getHeader("Cache-Control")).isEqualTo("no-store");
            assertThat(response.getContentAsString()).contains("STORAGE_UNAVAILABLE", "correlationId")
                    .doesNotContain("private query", "closed", "rollback", "eventId");
            String correlation = tools.jackson.databind.json.JsonMapper.builder().build()
                    .readTree(response.getContentAsString()).path("correlationId").asString();
            assertThat(recorded.getAll()).contains("category=transaction correlation=" + java.util.UUID.fromString(correlation))
                    .doesNotContain("private query", "demo-merchant-01", "JDBC rollback failed");
        }
    }
}
