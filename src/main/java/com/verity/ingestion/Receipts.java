
package com.verity.ingestion;

import java.nio.charset.StandardCharsets;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Optional;
import java.util.UUID;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class Receipts {
    public static final class QueueFull extends RuntimeException {
        private final UUID correlation;

        private QueueFull(UUID correlation, DataAccessException cause) {
            super("Queue admission paused", cause);
            this.correlation = correlation;
        }

        public UUID correlation() {
            return correlation;
        }
    }

    public record Receipt(UUID eventId, String disposition, String processingStatus, String reason,
                          OffsetDateTime receivedAt, UUID correlationId) {}
    private record Stored(UUID id, String hash, byte[] canonical, String status, String reason, OffsetDateTime received) {}

    private final JdbcTemplate jdbc;

    public Receipts(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Receipt accept(EventCodec.Decoded decoded, byte[] raw, String actor, UUID correlation) {
        var e = decoded.event();
        UUID id = UUID.randomUUID();
        String tenant = e.tenantId();
        var received = jdbc.query("""
                INSERT INTO source_events (tenant_id,event_id,source,source_event_id,source_record_id,schema_version,
                    event_type,payment_ref,order_ref,payout_ref,related_record_ref,occurred_at,amount_minor,currency,
                    canonical_payload,canonical_bytes,raw_payload,payload_hash)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?::jsonb,?,?,?)
                ON CONFLICT (tenant_id,source,source_event_id) DO NOTHING RETURNING received_at
                """, (rs, n) -> rs.getObject(1, OffsetDateTime.class), tenant, id, e.source().name(), e.sourceEventId(),
                e.sourceRecordId(), e.schemaVersion(), e.eventType().name(), e.paymentRef(), e.orderRef(), e.payoutRef(),
                e.relatedRecordRef(), e.occurredAt().atOffset(ZoneOffset.UTC), e.amountMinor(), e.currency(),
                new String(decoded.canonical(), StandardCharsets.UTF_8), decoded.canonical(), raw, decoded.hash());
        if (!received.isEmpty()) {
            try {
                jdbc.update("INSERT INTO work_items (tenant_id,event_id) VALUES (?,?)", tenant, id);
            } catch (DataAccessException failure) {
                if (failure.getMostSpecificCause() instanceof SQLException sql && "PV429".equals(sql.getSQLState())) {
                    throw new QueueFull(correlation, failure);
                }
                throw failure;
            }
            audit(tenant, id, "ACCEPTED", actor, correlation);
            return new Receipt(id, "ACCEPTED", "READY", null, received.getFirst(), correlation);
        }

        Stored previous = jdbc.queryForObject("""
                SELECT e.event_id,e.payload_hash,e.canonical_bytes,w.status,w.reason,e.received_at
                FROM source_events e JOIN work_items w USING (tenant_id,event_id)
                WHERE e.tenant_id=? AND e.source=? AND e.source_event_id=?
                """, Receipts::stored, tenant, e.source().name(), e.sourceEventId());
        if (Arrays.equals(previous.canonical(), decoded.canonical())) {
            return receipt(previous, "DUPLICATE", correlation);
        }
        if (jdbc.update("""
                INSERT INTO ingest_conflicts (tenant_id,event_id,original_hash,conflicting_hash,raw_payload)
                VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING
                """, tenant, previous.id(), previous.hash(), decoded.hash(), raw) == 1) {
            audit(tenant, previous.id(), "IDENTITY_CONFLICT", actor, correlation);
        }
        return receipt(previous, "IDENTITY_CONFLICT", correlation);
    }

    @Transactional(readOnly = true)
    public Optional<Receipt> find(String tenant, UUID id, UUID correlation) {
        return jdbc.query("""
                SELECT e.event_id,e.payload_hash,e.canonical_bytes,w.status,w.reason,e.received_at
                FROM source_events e JOIN work_items w USING (tenant_id,event_id)
                WHERE e.tenant_id=? AND e.event_id=?
                """, Receipts::stored, tenant, id).stream().findFirst().map(s -> receipt(s, "RECORDED", correlation));
    }

    private void audit(String tenant, UUID id, String action, String actor, UUID correlation) {
        jdbc.update("INSERT INTO audit_events (tenant_id,event_id,action,actor,correlation_id) VALUES (?,?,?,?,?)",
                tenant, id, action, actor, correlation);
    }

    private static Stored stored(ResultSet rs, int row) throws SQLException {
        return new Stored(rs.getObject(1, UUID.class), rs.getString(2), rs.getBytes(3), rs.getString(4),
                rs.getString(5), rs.getObject(6, OffsetDateTime.class));
    }

    private static Receipt receipt(Stored stored, String disposition, UUID correlation) {
        return new Receipt(stored.id(), disposition, stored.status(), stored.reason(), stored.received(), correlation);
    }
}
