import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ASSESSMENT = ROOT / "data/staging/bomet-subward-source-assessment.json"


class BometSubwardSourceAssessmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(ASSESSMENT.read_text(encoding="utf-8"))

    def test_assessment_is_not_a_verified_master(self):
        self.assertEqual(self.data["status"], "SOURCE_ASSESSMENT_NOT_VERIFIED_MASTER")

    def test_bill_and_committee_report_are_not_treated_as_enacted_law(self):
        findings = {item["id"]: item for item in self.data["findings"]}
        self.assertEqual(findings["BOM-SW-F002"]["status"], "ENACTMENT_NOT_ESTABLISHED")
        self.assertEqual(findings["BOM-SW-F004"]["status"], "RECOMMENDATION_ONLY")
        self.assertTrue(self.data["classification_policy"]["bill_and_committee_report_are_not_enacted_law"])

    def test_subwards_are_not_conflated_with_villages_or_sublocations(self):
        policy = self.data["classification_policy"]
        self.assertTrue(policy["sub_ward_is_not_automatically_a_village"])
        self.assertTrue(policy["sub_ward_is_not_automatically_a_national_sub_location"])

    def test_october_2021_printed_total_remains_unresolved(self):
        finding = next(item for item in self.data["findings"] if item["id"] == "BOM-SW-F005")
        self.assertEqual(finding["status"], "STAGING_SOURCE_REQUIRES_LAYOUT_AND_REGISTER_RECONCILIATION")
        self.assertTrue(policy := self.data["classification_policy"]["no_stable_ids_assigned_to_unresolved_names"])

    def test_no_boundaries_or_coordinates_are_inferred(self):
        self.assertTrue(self.data["classification_policy"]["no_boundaries_or_coordinates_inferred"])
        self.assertTrue(self.data["classification_policy"]["no_records_promoted_to_verified_master"])


if __name__ == "__main__":
    unittest.main()
