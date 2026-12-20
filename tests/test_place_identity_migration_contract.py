import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "db" / "migrations" / "003_place_identity_registry.sql"


class PlaceIdentityMigrationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")

    def test_migration_is_explicitly_draft(self):
        self.assertIn("-- This file is a DRAFT.", self.sql)

    def test_permanent_opaque_place_identity(self):
        self.assertIn("place_id VARCHAR(80) PRIMARY KEY", self.sql)
        self.assertIn("^ANW-[A-Z0-9-]{8,72}$", self.sql)

    def test_identity_versioning_is_sequential_and_deferred(self):
        self.assertIn("DEFERRABLE INITIALLY DEFERRED", self.sql)
        self.assertIn("Place versions must be added sequentially", self.sql)
        self.assertIn("FOR UPDATE", self.sql)

    def test_names_relationships_and_external_ids_are_separate(self):
        for table in ("place_names", "place_relationships", "external_place_identifiers"):
            self.assertIn(f"CREATE TABLE kg_place.{table}", self.sql)

    def test_spatial_features_are_versioned_and_privacy_classified(self):
        self.assertIn("CREATE TABLE kg_place.spatial_feature_versions", self.sql)
        self.assertIn("geometry(Geometry, 4326)", self.sql)
        self.assertIn("private_residential", self.sql)
        self.assertIn("confidential_access", self.sql)
        self.assertIn("horizontal_accuracy_m", self.sql)

    def test_no_property_ownership_or_postal_authority_claim(self):
        self.assertIn("A place identity is not proof of ownership", self.sql)
        self.assertNotIn("ownership_verified", self.sql)
        self.assertNotIn("official_postal_address", self.sql)

    def test_all_evidence_tables_reject_update_delete_and_truncate(self):
        for table in (
            "place_record_versions", "place_names", "place_relationships",
            "external_place_identifiers", "spatial_feature_versions", "place_events",
        ):
            self.assertIsNotNone(re.search(
                rf"CREATE TRIGGER trg_.* ON kg_place\.{table}\s+FOR EACH ROW EXECUTE FUNCTION kg_place\.reject_place_history_mutation\(\)",
                self.sql, re.S,
            ))
            self.assertIsNotNone(re.search(
                rf"CREATE TRIGGER trg_.* ON kg_place\.{table}\s+FOR EACH STATEMENT EXECUTE FUNCTION kg_place\.reject_place_history_mutation\(\)",
                self.sql, re.S,
            ))

        self.assertIn("trg_place_records_identity_immutable", self.sql)
        self.assertIn("BEFORE UPDATE OF place_id, created_by_principal_ref, created_at", self.sql)
        self.assertIn("trg_place_records_no_delete", self.sql)
        self.assertIn("trg_place_records_no_truncate", self.sql)


if __name__ == "__main__":
    unittest.main()
