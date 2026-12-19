import unittest
from scripts.crosswalk_decision_ledger import DecisionLedgerError, InMemoryDecisionLedger

def decision(**overrides):
    item = {"decision_id":"DEC-001", "relationship_id":"REL-001",
      "from_source_ref":"SRC-003", "from_record_ref":"VILL-1",
      "to_source_ref":"SRC-004", "to_record_ref":"WARD-1",
      "relationship_type":"part_of", "decision":"corroborate",
      "resulting_status":"corroborated", "reviewer_ref":"reviewer-private-1",
      "reviewer_role":"senior_geography_reviewer", "reason":"Two source documents support this proposed parent relationship.",
      "evidence_refs":[{"source_ref":"SRC-003", "source_record_ref":"NOTICE-1", "evidence_location":"Gazette page 14, notice 123"}],
      "valid_from":"2020-01-01", "valid_to":None, "recorded_at":"2026-12-19T08:00:00Z"}
    item.update(overrides)
    return item

class CrosswalkDecisionLedgerTests(unittest.TestCase):
    def setUp(self): self.ledger = InMemoryDecisionLedger({"SRC-003", "SRC-004"})
    def test_appends_valid_review_event(self):
        self.ledger.append(decision())
        self.assertEqual(len(self.ledger.list_events("REL-001")), 1)
    def test_duplicate_decision_id_rejected(self):
        self.ledger.append(decision())
        with self.assertRaisesRegex(DecisionLedgerError, "already exists"): self.ledger.append(decision(relationship_id="REL-002"))
    def test_unknown_source_rejected(self):
        with self.assertRaisesRegex(DecisionLedgerError, "unregistered"): self.ledger.append(decision(from_source_ref="SRC-999"))
    def test_missing_precise_evidence_location_rejected(self):
        ref = [{"source_ref":"SRC-003", "source_record_ref":"N-1", "evidence_location":""}]
        with self.assertRaisesRegex(DecisionLedgerError, "precise"): self.ledger.append(decision(evidence_refs=ref))
    def test_authoritative_confirmation_requires_competent_authority(self):
        with self.assertRaisesRegex(DecisionLedgerError, "competent authority"):
            self.ledger.append(decision(decision="confirm", resulting_status="authoritatively_confirmed", authority_basis="Gazette notice"))
    def test_authoritative_confirmation_requires_authority_basis(self):
        with self.assertRaisesRegex(DecisionLedgerError, "authority_basis"):
            self.ledger.append(decision(decision="confirm", resulting_status="authoritatively_confirmed", reviewer_role="competent_authority_representative"))
    def test_invalid_valid_time_rejected(self):
        with self.assertRaisesRegex(DecisionLedgerError, "precedes"): self.ledger.append(decision(valid_from="2025-01-01", valid_to="2024-01-01"))
    def test_timezone_required(self):
        with self.assertRaisesRegex(DecisionLedgerError, "timezone"): self.ledger.append(decision(recorded_at="2026-12-19T08:00:00"))
    def test_recorded_time_cannot_go_backwards(self):
        self.ledger.append(decision())
        with self.assertRaisesRegex(DecisionLedgerError, "backwards"): self.ledger.append(decision(decision_id="DEC-002", recorded_at="2026-12-18T08:00:00Z"))
    def test_decision_and_resulting_status_must_agree(self):
        with self.assertRaisesRegex(DecisionLedgerError, "must result in"):
            self.ledger.append(decision(decision="reject", resulting_status="corroborated"))

    def test_supersede_requires_existing_same_relationship_decision(self):
        with self.assertRaisesRegex(DecisionLedgerError, "does not exist"):
            self.ledger.append(decision(decision_id="DEC-002", decision="supersede",
                resulting_status="superseded", supersedes_decision_id="DEC-001"))

    def test_supersede_preserves_relationship_and_requires_later_recording(self):
        self.ledger.append(decision())
        revised=decision(decision_id="DEC-002", decision="supersede", resulting_status="superseded",
            supersedes_decision_id="DEC-001", recorded_at="2026-12-19T09:00:00Z")
        self.ledger.append(revised)
        self.assertEqual(len(self.ledger.list_events("REL-001")),2)

    def test_supersede_cannot_change_relationship_endpoints(self):
        self.ledger.append(decision())
        revised=decision(decision_id="DEC-002", decision="supersede", resulting_status="superseded",
            supersedes_decision_id="DEC-001", to_record_ref="OTHER-1",
            recorded_at="2026-12-19T09:00:00Z")
        with self.assertRaisesRegex(DecisionLedgerError, "preserve relationship endpoints"):
            self.ledger.append(revised)

    def test_decision_cannot_be_superseded_twice(self):
        self.ledger.append(decision())
        self.ledger.append(decision(decision_id="DEC-002", decision="supersede", resulting_status="superseded",
            supersedes_decision_id="DEC-001", recorded_at="2026-12-19T09:00:00Z"))
        with self.assertRaisesRegex(DecisionLedgerError, "already been superseded"):
            self.ledger.append(decision(decision_id="DEC-003", decision="supersede", resulting_status="superseded",
                supersedes_decision_id="DEC-001", recorded_at="2026-12-19T10:00:00Z"))

    def test_returned_records_are_copies(self):
        saved = self.ledger.append(decision())
        saved["reason"] = "tampered"
        self.assertNotEqual(self.ledger.list_events()[0]["reason"], "tampered")

if __name__ == "__main__": unittest.main()