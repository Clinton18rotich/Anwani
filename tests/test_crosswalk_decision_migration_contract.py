import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "db" / "migrations" / "003_place_identity_registry.sql"


class CrosswalkDecisionMigrationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")

    def test_migration_remains_draft(self):
        self.assertIn("-- This file is a DRAFT.", self.sql)

    def test_decision_table_contains_temporal_and_evidence_fields(self):
        start = self.sql.index("CREATE TABLE kg_place.crosswalk_decision_events")
        end = self.sql.index("CREATE INDEX idx_crosswalk_decisions_relationship_time", start)
        table = self.sql[start:end]
        for field in ("decision_id", "relationship_id", "reviewer_principal_ref",
                      "reviewer_role", "evidence_refs", "valid_from", "valid_to",
                      "recorded_at", "authority_basis", "supersedes_decision_id"):
            self.assertIn(field, table)

    def test_append_only_guards_exist(self):
        self.assertIn("trg_crosswalk_decisions_no_update_delete", self.sql)
        self.assertIn("trg_crosswalk_decisions_no_truncate", self.sql)

    def test_concurrent_ordering_is_serialised_per_relationship(self):
        self.assertIn("pg_advisory_xact_lock(hashtextextended(NEW.relationship_id, 0))", self.sql)
        self.assertIn("Crosswalk decision recorded_at cannot move backwards", self.sql)

    def test_authoritative_confirmation_has_database_constraints(self):
        self.assertIn("chk_crosswalk_authoritative_confirmation", self.sql)
        self.assertIn("competent_authority_representative", self.sql)

    def test_evidence_reference_shape_is_checked(self):
        self.assertIn("Crosswalk evidence requires source_ref, source_record_ref and evidence_location", self.sql)


if __name__ == "__main__": unittest.main()
