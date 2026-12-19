import unittest
from scripts.reviewer_authority import InMemoryReviewerAuthorityRegistry, ReviewerAuthorityError, authorise_decision


def grant(**overrides):
    row = {"event_id":"GRANT-1", "principal_ref":"PERSON-1",
           "role":"geography_reviewer", "issuer_ref":"ANWANI-REVIEW-ADMIN",
           "grant_basis":"Completed reviewer onboarding and competency assessment.",
           "valid_from":"2026-01-01", "valid_to":"2027-12-31",
           "recorded_at":"2026-12-19T08:00:00Z", "source_refs":["SRC-003"]}
    row.update(overrides)
    return row


class ReviewerAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.registry = InMemoryReviewerAuthorityRegistry()

    def test_active_scoped_grant_authorises_review(self):
        self.registry.grant(grant())
        result = self.registry.authorise("PERSON-1", "corroborate", "2026-12-19", "SRC-003")
        self.assertEqual(result["role"], "geography_reviewer")

    def test_source_scope_is_enforced(self):
        self.registry.grant(grant())
        with self.assertRaisesRegex(ReviewerAuthorityError, "no active grant"):
            self.registry.authorise("PERSON-1", "corroborate", "2026-12-19", "SRC-004")

    def test_role_cannot_confirm_authoritative_relationship(self):
        self.registry.grant(grant())
        with self.assertRaisesRegex(ReviewerAuthorityError, "no active grant"):
            self.registry.authorise("PERSON-1", "confirm", "2026-12-19", "SRC-003")

    def test_competent_authority_requires_mandate(self):
        with self.assertRaisesRegex(ReviewerAuthorityError, "mandate_ref"):
            self.registry.grant(grant(role="competent_authority_representative"))

    def test_competent_authority_grant_can_confirm(self):
        self.registry.grant(grant(role="competent_authority_representative",
                                  mandate_ref="INSTRUMENT-1",
                                  mandate_basis="Written delegation from the competent county authority."))
        result = self.registry.authorise("PERSON-1", "confirm", "2026-12-19", "SRC-003")
        self.assertEqual(result["role"], "competent_authority_representative")

    def test_revocation_blocks_future_authorisation(self):
        self.registry.grant(grant())
        self.registry.revoke({"event_id":"REVOKE-1","grant_event_id":"GRANT-1","principal_ref":"PERSON-1",
                              "revoked_by":"ADMIN-1","reason":"Reviewer appointment ended.",
                              "recorded_at":"2026-12-19T09:00:00Z"})
        with self.assertRaisesRegex(ReviewerAuthorityError, "no active grant"):
            self.registry.authorise("PERSON-1", "corroborate", "2026-12-19", "SRC-003")

    def test_known_as_of_before_revocation_preserves_prior_view(self):
        self.registry.grant(grant())
        self.registry.revoke({"event_id":"REVOKE-1","grant_event_id":"GRANT-1","principal_ref":"PERSON-1",
                              "revoked_by":"ADMIN-1","reason":"Reviewer appointment ended.",
                              "recorded_at":"2026-12-19T09:00:00Z"})
        result = self.registry.authorise("PERSON-1", "corroborate", "2026-12-19", "SRC-003",
                                         "2026-12-19T08:30:00Z")
        self.assertEqual(result["role"], "geography_reviewer")

    def test_grant_cannot_be_revoked_twice(self):
        self.registry.grant(grant())
        event = {"event_id":"REVOKE-1","grant_event_id":"GRANT-1","principal_ref":"PERSON-1",
                 "revoked_by":"ADMIN-1","reason":"Reviewer appointment ended.",
                 "recorded_at":"2026-12-19T09:00:00Z"}
        self.registry.revoke(event)
        with self.assertRaisesRegex(ReviewerAuthorityError, "already been revoked"):
            self.registry.revoke({**event, "event_id":"REVOKE-2"})

    def test_revocation_cannot_target_another_principal(self):
        self.registry.grant(grant())
        with self.assertRaisesRegex(ReviewerAuthorityError, "does not match"):
            self.registry.revoke({"event_id":"REVOKE-1","grant_event_id":"GRANT-1",
                                  "revoked_by":"ADMIN-1","principal_ref":"PERSON-2",
                                  "reason":"Wrong principal was supplied.",
                                  "recorded_at":"2026-12-19T09:00:00Z"})

    def test_revocation_cannot_predate_grant(self):
        self.registry.grant(grant())
        with self.assertRaisesRegex(ReviewerAuthorityError, "predate"):
            self.registry.revoke({"event_id":"REVOKE-1","grant_event_id":"GRANT-1",
                                  "revoked_by":"ADMIN-1","principal_ref":"PERSON-1",
                                  "reason":"Incorrect earlier timestamp.",
                                  "recorded_at":"2025-12-19T09:00:00Z"})

    def test_malformed_source_scope_rejected_cleanly(self):
        with self.assertRaisesRegex(ReviewerAuthorityError, "array of strings"):
            self.registry.grant(grant(source_refs=[{}]))

    def test_decision_authorisation_checks_both_source_records(self):
        self.registry.grant(grant(source_refs=[]))
        decision = {"decision":"corroborate","reviewer_ref":"PERSON-1",
                    "reviewer_role":"geography_reviewer",
                    "from_source_ref":"SRC-003","to_source_ref":"SRC-004",
                    "recorded_at":"2026-12-19T08:30:00Z"}
        self.assertEqual(len(authorise_decision(self.registry, decision)), 2)

    def test_decision_cannot_be_retroactively_authorised(self):
        self.registry.grant(grant(source_refs=[], recorded_at="2026-12-19T09:00:00Z"))
        decision = {"decision":"corroborate","reviewer_ref":"PERSON-1",
                    "reviewer_role":"geography_reviewer",
                    "from_source_ref":"SRC-003","to_source_ref":"SRC-004",
                    "recorded_at":"2026-12-19T08:30:00Z"}
        with self.assertRaisesRegex(ReviewerAuthorityError, "no active grant"):
            authorise_decision(self.registry, decision)

    def test_decision_role_must_match_grant(self):
        self.registry.grant(grant(source_refs=[]))
        decision = {"decision":"corroborate","reviewer_ref":"PERSON-1",
                    "reviewer_role":"senior_geography_reviewer",
                    "from_source_ref":"SRC-003","to_source_ref":"SRC-004",
                    "recorded_at":"2026-12-19T08:30:00Z"}
        with self.assertRaisesRegex(ReviewerAuthorityError, "does not match"):
            authorise_decision(self.registry, decision)

    def test_expired_grant_does_not_authorise(self):
        self.registry.grant(grant(valid_to="2026-06-30"))
        with self.assertRaisesRegex(ReviewerAuthorityError, "no active grant"):
            self.registry.authorise("PERSON-1", "corroborate", "2026-12-19", "SRC-003")

    def test_duplicate_event_id_rejected(self):
        self.registry.grant(grant())
        with self.assertRaisesRegex(ReviewerAuthorityError, "already exists"):
            self.registry.grant(grant())

    def test_events_are_returned_as_copies(self):
        self.registry.grant(grant())
        events = self.registry.events()
        events["grants"][0]["role"] = "competent_authority_representative"
        self.assertEqual(self.registry.events()["grants"][0]["role"], "geography_reviewer")


if __name__ == "__main__": unittest.main()
