import unittest
from scripts.crosswalk_decision_ledger import InMemoryDecisionLedger
from scripts.crosswalk_query_service import CrosswalkQueryError, CrosswalkQueryService


def event(**overrides):
    value = {
        "decision_id":"DEC-001", "relationship_id":"REL-001",
        "from_source_ref":"SRC-003", "from_record_ref":"VILL-1",
        "to_source_ref":"SRC-004", "to_record_ref":"WARD-1",
        "relationship_type":"part_of", "decision":"corroborate",
        "resulting_status":"corroborated", "reviewer_ref":"reviewer-1",
        "reviewer_role":"senior_geography_reviewer",
        "reason":"Two independent records support this parent relationship.",
        "evidence_refs":[{"source_ref":"SRC-003","source_record_ref":"NOTICE-1","evidence_location":"page 14"}],
        "valid_from":"2020-01-01", "valid_to":None,
        "recorded_at":"2026-12-19T08:00:00Z",
    }
    value.update(overrides)
    return value


class CrosswalkQueryServiceTests(unittest.TestCase):
    def setUp(self):
        self.ledger = InMemoryDecisionLedger({"SRC-003", "SRC-004"})
        self.ledger.append(event(valid_from='2022-01-01'))
        self.records = [
            {"source_ref":"SRC-003","source_record_ref":"VILL-1","namespace":"national_administrative",
             "classification":"national_admin_village","official_name":"Example Village",
             "valid_from":"2020-01-01","valid_to":None},
            {"source_ref":"SRC-004","source_record_ref":"WARD-1","namespace":"county_administrative",
             "classification":"county_admin_ward","official_name":"Example Ward",
             "valid_from":"2013-03-04","valid_to":None},
        ]
        self.service = CrosswalkQueryService(self.records, self.ledger)

    def test_exact_source_key_returns_record_and_relationship(self):
        result = self.service.get_record("SRC-003", "VILL-1")
        self.assertTrue(result["found"])
        self.assertEqual(result["source_record"]["official_name"], "Example Village")
        self.assertEqual(result["relationships"][0]["current_assertion_status"], "corroborated")
        self.assertFalse(result["identity_inferred"])
        self.assertFalse(result["namespaces_merged"])

    def test_reverse_endpoint_lookup_returns_same_relationship(self):
        result = self.service.get_record("SRC-004", "WARD-1")
        self.assertEqual(result["relationship_count"], 1)
        self.assertEqual(result["relationships"][0]["relationship_type"], "part_of")

    def test_unknown_source_record_does_not_fuzzy_match_name(self):
        result = self.service.get_record("SRC-003", "VILL-OTHER")
        self.assertFalse(result["found"])
        self.assertEqual(result["relationship_count"], 0)

    def test_as_of_date_excludes_relationship_outside_validity(self):
        result = self.service.get_record("SRC-003", "VILL-1", as_of_date="2021-01-01")
        self.assertTrue(result["found"])
        self.assertEqual(result["relationship_count"], 0)

    def test_known_as_of_excludes_later_decision(self):
        result = self.service.get_record("SRC-003", "VILL-1", known_as_of="2025-01-01T00:00:00Z")
        self.assertEqual(result["relationship_count"], 0)

    def test_record_validity_is_respected(self):
        result = self.service.get_record("SRC-003", "VILL-1", as_of_date="2010-01-01")
        self.assertFalse(result["found"])
        self.assertTrue(result["outside_valid_time"])

    def test_duplicate_source_keys_rejected(self):
        with self.assertRaisesRegex(CrosswalkQueryError, "duplicate"):
            CrosswalkQueryService(self.records + [dict(self.records[0])], self.ledger)

    def test_reversed_source_validity_rejected(self):
        bad = dict(self.records[0], valid_from="2025-01-01", valid_to="2020-01-01")
        with self.assertRaisesRegex(CrosswalkQueryError, "reversed"):
            CrosswalkQueryService([bad], self.ledger)

    def test_returned_record_is_a_copy(self):
        result = self.service.get_record("SRC-003", "VILL-1")
        result["source_record"]["official_name"] = "Changed"
        again = self.service.get_record("SRC-003", "VILL-1")
        self.assertEqual(again["source_record"]["official_name"], "Example Village")

    def test_query_never_converts_census_namespace_to_village(self):
        census = {"source_ref":"SRC-003","source_record_ref":"EA-1","namespace":"census_enumeration_area",
                  "classification":"census_enumeration_area","official_name":"EA 1"}
        service = CrosswalkQueryService([census], self.ledger)
        result = service.get_record("SRC-003", "EA-1")
        self.assertEqual(result["source_record"]["namespace"], "census_enumeration_area")
        self.assertNotEqual(result["source_record"]["classification"], "national_admin_village")
        self.assertFalse(result["namespaces_merged"])


if __name__ == "__main__":
    unittest.main()
