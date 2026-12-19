import unittest
from pathlib import Path


SQL = (Path(__file__).resolve().parents[1] / "db/migrations/003_place_identity_registry.sql").read_text(encoding="utf-8")


class ReviewerAuthorityMigrationContractTests(unittest.TestCase):
    def test_migration_is_still_draft(self):
        self.assertIn("-- This file is a DRAFT.", SQL)

    def test_authority_events_are_append_only(self):
        self.assertIn("CREATE TABLE kg_place.reviewer_authority_events", SQL)
        self.assertIn("trg_reviewer_authority_no_update_delete", SQL)
        self.assertIn("trg_reviewer_authority_no_truncate", SQL)

    def test_competent_authority_requires_mandate(self):
        self.assertIn("chk_reviewer_competent_mandate", SQL)
        self.assertIn("mandate_ref IS NOT NULL AND mandate_basis IS NOT NULL", SQL)

    def test_source_scopes_are_validated(self):
        self.assertIn("Reviewer grant contains invalid source reference", SQL)
        self.assertIn("jsonb_array_elements(NEW.source_refs)", SQL)

    def test_revocation_is_bound_to_same_principal_and_single_use(self):
        self.assertIn("Reviewer revocation must target a grant for the same principal", SQL)
        self.assertIn("Reviewer grant has already been revoked", SQL)

    def test_concurrent_event_order_is_serialised(self):
        self.assertIn("pg_advisory_xact_lock(hashtextextended(NEW.principal_ref, 1))", SQL)
        self.assertIn("Reviewer authority recorded_at cannot move backwards", SQL)


if __name__ == "__main__": unittest.main()
