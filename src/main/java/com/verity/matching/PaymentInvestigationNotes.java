package com.verity.matching;

import com.verity.ingestion.EventCodec;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class PaymentInvestigationNotes {
    public record Draft(UUID noteId, long decisionVersion, UUID eventId, String note) {}
    public record Entry(UUID noteId, long decisionVersion, UUID eventId, String actor, String note, OffsetDateTime recordedAt) {}
    private static final String READ = """
            SELECT note_id,decision_id,event_id,actor,note,recorded_at FROM payment_investigation_notes
            WHERE tenant_id=? AND payment_ref=?
            """;
    private final JdbcTemplate jdbc;

    public PaymentInvestigationNotes(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(timeout = 5)
    public Entry append(String tenant, String ref, String actor, Draft draft) {
        if (!EventCodec.validId(ref) || draft.noteId() == null || draft.eventId() == null || draft.decisionVersion() < 1
                || draft.note() == null || draft.note().isBlank() || draft.note().strip().length() > 500) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Provide a decision version, evidence, note ID and bounded text");
        }
        String text = draft.note().strip();
        jdbc.update("""
                INSERT INTO payment_investigation_notes (tenant_id,note_id,payment_ref,decision_id,event_id,actor,note)
                SELECT tenant_id,?,payment_ref,decision_id,event_id,?,? FROM payment_evidence
                WHERE tenant_id=? AND payment_ref=? AND decision_id=? AND event_id=?
                ON CONFLICT DO NOTHING
                """, draft.noteId(), actor, text, tenant, ref, draft.decisionVersion(), draft.eventId());
        return read(READ + " AND note_id=?", tenant, ref, draft.noteId()).stream()
                .filter(result -> result.actor().equals(actor) && result.note().equals(text)
                        && result.eventId().equals(draft.eventId()) && result.decisionVersion() == draft.decisionVersion())
                .findFirst().orElseThrow(() -> new ResponseStatusException(HttpStatus.CONFLICT,
                        "The note ID is already bound or the evidence does not belong to the decision"));
    }

    @Transactional(readOnly = true, timeout = 5)
    public List<Entry> history(String tenant, String ref, UUID after, int limit) {
        if (!EventCodec.validId(ref) || limit < 1 || limit > 200) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid notes page");
        }
        return read(READ + " AND (?::uuid IS NULL OR note_id>?) ORDER BY note_id LIMIT ?", tenant, ref, after, after, limit);
    }

    private List<Entry> read(String sql, Object... params) {
        return jdbc.query(sql, (rs, row) -> new Entry(rs.getObject(1, UUID.class), rs.getLong(2),
                rs.getObject(3, UUID.class), rs.getString(4), rs.getString(5), rs.getObject(6, OffsetDateTime.class)), params);
    }
}
