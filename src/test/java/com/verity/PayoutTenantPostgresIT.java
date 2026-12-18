package com.verity;

import static org.assertj.core.api.Assertions.*;
import com.verity.matching.PayoutPolicies;
import com.verity.matching.PayoutRecommendations;
import com.verity.matching.PayoutReleases;
import com.verity.matching.PayoutResolutions;
import com.verity.matching.ShortfallReversals;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.web.server.ResponseStatusException;

/** Authorized callers, same references and amounts, different tenant-owned evidence. */
@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class PayoutTenantPostgresIT extends PostgresFixture {
    private static final String OTHER = "demo-merchant-02";
    private static final String MAKER = "analyst:" + ANALYST_PASSWORD;
    private static final String REVIEWER = "reviewer:" + REVIEWER_PASSWORD;
    private static final String ADMINISTRATOR = "administrator:" + ADMIN_PASSWORD;
    private static final String NOTE = "Checked bank entries";

    // Snapshot both tenants in one statement. Compare the actual rows including versions,
    // movement owners and audit entries, so changing an existing row cannot pass a count test.
    private static final String STATE = List.of("source_events", "work_items", "economic_facts", "audit_events",
            "journals", "journal_lines", "payout_decisions", "payout_evidence", "payout_allocations",
            "payout_recommendations", "payout_recommendation_approvals", "payout_movement_ownership",
            "payout_manual_movements", "payout_release_proposals", "payout_allocation_releases",
            "payout_resolution_proposals", "payout_resolution_reviews", "payout_shortfall_adjustments",
            "shortfall_reversal_proposals", "shortfall_reversal_approvals", "payout_policies").stream()
            .map(table -> "SELECT '" + table + "' || to_jsonb(t)::text FROM " + table + " t")
            .collect(Collectors.joining(" UNION ALL ", "", " ORDER BY 1"));

    private static void denied(String path, String principal, Object body, int expected) throws Exception {
        var before = jdbc.queryForList(STATE, String.class);
        var reply = request("POST", path, principal, JSON.writeValueAsString(body));
        assertThat(reply.statusCode()).as(path).isEqualTo(expected);
        assertThat(reply.body()).doesNotContain(OTHER, "foreign-maker", "private review");
        assertThat(jdbc.queryForList(STATE, String.class)).as(path).isEqualTo(before);
    }

    private static UUID receive(String tenant, String payout, String suffix, String kind, long amount) throws Exception {
        String source = payout + "-" + suffix;
        String payload = event(source, source, kind, kind.equals("CAPTURE") ? payout : null, payout, null, amount);
        String auth = tenant.equals(TENANT) ? "ingestor:" + INGEST : "ingestor-two:" + SECOND_INGEST;
        var reply = request("POST", "/api/v1/events", auth, payload.replace(TENANT, tenant));
        assertThat(reply.statusCode()).as(reply.body()).isEqualTo(202);
        return UUID.fromString(JSON.readTree(reply.body()).path("eventId").asString());
    }

    private static PayoutRecommendations.View split(String tenant, String ref, String actor) throws Exception {
        receive(tenant, ref, "cap", "CAPTURE", 100);
        var anchor = receive(tenant, ref, "decl", "PAYOUT_DECLARED", 100);
        receive(tenant, ref, "a", "BANK_SETTLEMENT", 40);
        receive(tenant, ref, "b", "BANK_SETTLEMENT", 60);
        drain();
        var proposal = app.getBean(PayoutRecommendations.class).create(tenant, ref, actor,
                new PayoutRecommendations.Request(UUID.randomUUID(), anchor, 1, 6, 0, 0));
        assertThat(jdbc.queryForObject("""
                SELECT outcome->>'status' FROM payout_recommendations WHERE tenant_id=? AND recommendation_id=?
                """, String.class, tenant, proposal.recommendationId())).isEqualTo("UNIQUE");
        return proposal;
    }

    private static PayoutRecommendations.ApprovalRequest approval(PayoutRecommendations.View proposal) {
        return new PayoutRecommendations.ApprovalRequest(1, proposal.scopeDigest(), NOTE);
    }

    @Test
    void reviewerCannotApproveTheirOwnAllocationAfterChangingRoles() throws Exception {
        // Call the transaction directly so a role check cannot mask loss of the maker check.
        var proposal = split(TENANT, "prior-role", "reviewer");
        var before = jdbc.queryForList(STATE, String.class);
        var failure = catchThrowable(() -> app.getBean(PayoutRecommendations.class).approve(
                TENANT, proposal.payoutRef(), proposal.recommendationId(), "reviewer", approval(proposal)));
        assertThat(jdbc.queryForList(STATE, String.class)).isEqualTo(before);
        assertThat(failure).as("maker must be refused before the database constraint")
                .isInstanceOfSatisfying(ResponseStatusException.class,
                        denied -> assertThat(denied.getStatusCode().value()).isEqualTo(403));
    }

    @Test
    void recommendationOwnershipAndReleaseAreBoundToTheActingTenant() throws Exception {
        String ref = "same-split";
        String base = "/api/v1/payouts/" + ref;
        String recommendations = base + "/recommendations";
        var local = split(TENANT, ref, "analyst");
        var other = split(OTHER, ref, "foreign-maker");
        denied(recommendations, MAKER, other.request(), 404);
        denied(recommendations + "/" + other.recommendationId() + "/approval", REVIEWER, approval(other), 404);
        denied(recommendations + "/" + local.recommendationId() + "/approval", REVIEWER, approval(other), 409);

        var service = app.getBean(PayoutRecommendations.class);
        var own = service.approve(TENANT, ref, local.recommendationId(), "reviewer", approval(local));
        var foreign = service.approve(OTHER, ref, other.recommendationId(), "foreign-reviewer", approval(other));
        String releases = base + "/allocation-releases";
        UUID foreignId = UUID.randomUUID();
        UUID movement = foreign.movements().getFirst().eventId();
        app.getBean(PayoutReleases.class).propose(OTHER, ref, "foreign-maker",
                new PayoutReleases.Draft(foreignId, foreign.recommendationId(), movement, 1, "private review"));
        denied(releases, MAKER, new PayoutReleases.Draft(UUID.randomUUID(), foreign.recommendationId(),
                own.movements().getFirst().eventId(), 1, NOTE), 409);
        denied(releases, MAKER, new PayoutReleases.Draft(UUID.randomUUID(), own.recommendationId(), movement, 1, NOTE), 409);
        denied(releases + "/" + foreignId + "/approve", REVIEWER, Map.of("reason", NOTE), 404);
    }

    private static ShortfallReversals.Draft shortfall(String tenant, String ref) throws Exception {
        receive(tenant, ref, "cap", "CAPTURE", 100);
        receive(tenant, ref, "decl", "PAYOUT_DECLARED", 100);
        var bank = receive(tenant, ref, "partial", "BANK_SETTLEMENT", 90);
        drain();
        long version = jdbc.queryForObject("""
                SELECT max(decision_id) FROM payout_decisions WHERE tenant_id=? AND payout_ref=?
                """, Long.class, tenant, ref);
        var service = app.getBean(PayoutResolutions.class);
        UUID proposal = UUID.randomUUID();
        service.propose(tenant, ref, "maker", new PayoutResolutions.Proposal(proposal, version, bank, NOTE, true));
        var adjustment = service.review(tenant, ref, proposal, "reviewer",
                new PayoutResolutions.Review(version, PayoutResolutions.Verdict.APPROVED, NOTE));
        assertThat(adjustment.shortfallMinor()).isEqualTo(10);
        assertThat(adjustment.adjustmentJournalId()).isNotNull();
        var late = receive(tenant, ref, "late", "BANK_SETTLEMENT", 10);
        drain();
        return new ShortfallReversals.Draft(UUID.randomUUID(), adjustment.adjustmentJournalId(), late, 1, NOTE);
    }

    @Test
    void reversalCannotBorrowAnotherTenantsAdjustmentEvidenceOrProposal() throws Exception {
        String ref = "same-shortfall";
        String path = "/api/v1/payouts/" + ref + "/shortfall-reversals";
        var local = shortfall(TENANT, ref);
        var other = shortfall(OTHER, ref);
        app.getBean(ShortfallReversals.class).propose(OTHER, ref, "foreign-maker", other);
        denied(path, MAKER, new ShortfallReversals.Draft(UUID.randomUUID(),
                other.originalJournalId(), local.evidenceId(), 1, NOTE), 409);
        denied(path, MAKER, new ShortfallReversals.Draft(UUID.randomUUID(),
                local.originalJournalId(), other.evidenceId(), 1, NOTE), 409);
        denied(path + "/" + other.proposalId() + "/approve", REVIEWER, Map.of("reason", NOTE), 404);
    }

    @Test
    void administratorCannotPublishWithAnotherTenantsPolicyPreview() throws Exception {
        String ref = "same-policy";
        for (String tenant : List.of(TENANT, OTHER)) {
            receive(tenant, ref, "cap", "CAPTURE", 100);
            receive(tenant, ref, "decl", "PAYOUT_DECLARED", 100);
        }
        drain();
        var draft = new PayoutPolicies.Draft(1, 2, ref,
                jdbc.queryForObject("SELECT clock_timestamp()", OffsetDateTime.class));
        var policies = app.getBean(PayoutPolicies.class);
        var other = policies.preview(OTHER, draft);
        var local = policies.preview(TENANT, draft);
        assertThat(other.digest()).isNotEqualTo(local.digest());
        String path = "/api/v1/reconciliation/payout-policies";
        var preview = request("POST", path + "/preview", ADMINISTRATOR, JSON.writeValueAsString(draft));
        assertThat(preview.statusCode()).as(preview.body()).isEqualTo(200);
        assertThat(JSON.readTree(preview.body()).path("digest").asString()).isEqualTo(local.digest());
        denied(path, ADMINISTRATOR, Map.of("draft", draft, "previewDigest", other.digest()), 409);
    }
}
