import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "db" / "migrations" / "004_canonical_address_capability.sql"


class CanonicalAddressMigrationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")

    def test_migration_is_draft_and_uses_place_id_as_only_identity(self):
        self.assertIn("-- This file is a DRAFT.", self.sql)
        self.assertIn("place_id VARCHAR(80) PRIMARY KEY", self.sql)
        self.assertNotRegex(self.sql, r"\baddress_id\b")

    def test_address_capability_is_optional_and_versioned(self):
        self.assertIn("CREATE TABLE kg_place.address_profiles", self.sql)
        self.assertIn("CREATE TABLE kg_place.address_profile_versions", self.sql)
        self.assertIn("REFERENCES kg_place.place_records(place_id)", self.sql)
        self.assertIn("REFERENCES kg_place.place_record_versions(place_id, version)", self.sql)
        self.assertIn("Address profile versions must be sequential", self.sql)
        self.assertIn("DEFERRABLE INITIALLY DEFERRED", self.sql)

    def test_public_geometry_cannot_hold_private_locations(self):
        self.assertIn("chk_public_spatial_geometry_only", self.sql)
        self.assertIn("CHECK (privacy_class IN ('public_reference', 'public_listing'))", self.sql)
        self.assertIn("CREATE TABLE kg_place.private_spatial_payloads", self.sql)
        private_table = self.sql.split("CREATE TABLE kg_place.private_spatial_payloads", 1)[1].split(");", 1)[0]
        self.assertNotRegex(private_table, r"\bgeometry\s*\(")
        self.assertIn("ciphertext BYTEA NOT NULL", private_table)
        self.assertIn("authentication_tag BYTEA NOT NULL", private_table)

    def test_private_feature_identity_is_not_forced_into_public_spatial_registry(self):
        private_table = self.sql.split("CREATE TABLE kg_place.private_spatial_payloads", 1)[1].split(");", 1)[0]
        self.assertIn("feature_version BIGINT NOT NULL CHECK (feature_version > 0)", private_table)
        self.assertNotIn("REFERENCES kg_place.spatial_feature_versions", private_table)
        self.assertIn("UNIQUE (place_id, place_version, feature_id, feature_version, payload_kind)", private_table)

    def test_disclosure_grants_have_idempotency_and_full_audit_event_vocabulary(self):
        self.assertIn("idempotency_key VARCHAR(160) NOT NULL", self.sql)
        self.assertIn("request_sha256 CHAR(64)", self.sql)
        self.assertIn("UNIQUE (requesting_client_id, idempotency_key)", self.sql)
        self.assertIn("('issued', 'accessed', 'denied', 'expired', 'revoked')", self.sql)

    def test_private_payload_table_defaults_to_deny(self):
        self.assertIn("REVOKE ALL ON kg_place.private_spatial_payloads FROM PUBLIC", self.sql)
        self.assertIn("ENABLE ROW LEVEL SECURITY", self.sql)
        self.assertIn("FORCE ROW LEVEL SECURITY", self.sql)
        self.assertNotRegex(self.sql, r"CREATE POLICY\s+\w+\s+ON\s+kg_place\.private_spatial_payloads")

    def test_disclosure_is_version_and_shipment_bound_with_append_only_revocation(self):
        for field in (
            "place_version", "requesting_client_id", "shipment_reference",
            "participant_ref", "participant_role", "purpose",
            "permitted_fields", "consent_evidence_ref", "expires_at",
        ):
            self.assertIn(field, self.sql)
        self.assertIn("CREATE TABLE kg_place.address_disclosure_events", self.sql)
        self.assertIn("uq_address_disclosure_single_revocation", self.sql)
        self.assertIn("trg_address_disclosure_events_no_update_delete", self.sql)

    def test_creation_idempotency_is_scoped_to_client_and_key(self):
        self.assertIn("CREATE TABLE kg_place.place_creation_idempotency", self.sql)
        self.assertIn("PRIMARY KEY (client_id, idempotency_key)", self.sql)
        self.assertIn("request_sha256 CHAR(64)", self.sql)
        self.assertIn("REFERENCES kg_place.place_records(place_id)", self.sql)


if __name__ == "__main__":
    unittest.main()
