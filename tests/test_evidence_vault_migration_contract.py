import unittest
from pathlib import Path

SQL=(Path(__file__).resolve().parents[1]/"db/migrations/003_place_identity_registry.sql").read_text(encoding="utf-8")

class EvidenceVaultMigrationContractTests(unittest.TestCase):
    def test_migration_remains_draft(self):
        self.assertIn("-- This file is a DRAFT.",SQL)
    def test_private_evidence_metadata_table(self):
        self.assertIn("CREATE TABLE kg_place.evidence_objects",SQL)
        self.assertIn("sha256 CHAR(64)",SQL)
        self.assertIn("storage_ref VARCHAR(200)",SQL)
    def test_licence_and_privacy_are_separate(self):
        self.assertIn("privacy_class VARCHAR(24)",SQL)
        self.assertIn("licence_status VARCHAR(32)",SQL)
    def test_privacy_and_licence_are_independent_dimensions(self):
        self.assertIn("privacy_class VARCHAR(24)",SQL)
        self.assertIn("licence_status VARCHAR(32)",SQL)
        self.assertNotIn("privacy_class NOT IN ('restricted'",SQL)
    def test_supersession_preserves_prior_record(self):
        self.assertIn("supersedes_evidence_id",SQL)
        self.assertIn("ON DELETE RESTRICT",SQL)
    def test_audit_events_are_append_only(self):
        self.assertIn("CREATE TABLE kg_place.evidence_events",SQL)
        self.assertIn("trg_evidence_events_no_update_delete",SQL)
        self.assertIn("trg_evidence_events_no_truncate",SQL)
    def test_event_order_uses_latest_prior_event_timestamp(self):
        self.assertIn("SELECT max(e.recorded_at)",SQL)
        self.assertIn("GREATEST(",SQL)
    def test_evidence_lifecycle_has_explicit_allowed_transitions(self):
        self.assertIn("previous_state = 'quarantined' AND NEW.resulting_status IN ('reviewed','rejected')",SQL)
        self.assertIn("Invalid evidence status transition",SQL)
    def test_registration_function_uses_valid_dollar_quoting(self):
        self.assertIn("LANGUAGE plpgsql\nAS $evidence_registration$\nBEGIN",SQL)
        self.assertIn("END;\n$evidence_registration$;\n\nCREATE TRIGGER trg_record_evidence_registration",SQL)
    def test_disputed_evidence_can_be_resolved_after_review(self):
        self.assertIn("previous_state = 'disputed' AND NEW.resulting_status IN ('reviewed','accepted','rejected')",SQL)
    def test_registration_is_automatically_audited(self):
        self.assertIn("CREATE TRIGGER trg_record_evidence_registration",SQL)
        self.assertIn("'registered'",SQL)
    def test_concurrent_events_are_serialised(self):
        self.assertIn("pg_advisory_xact_lock(hashtextextended(NEW.evidence_id, 2))",SQL)

if __name__=="__main__": unittest.main()
