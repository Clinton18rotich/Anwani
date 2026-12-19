"""Protect the legal status distinctions in the Bomet source review."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "data/metadata/sources.json"
REVIEW = ROOT / "docs/operations/bomet-county-administration-legal-source-review.md"


class BometLegalSourceReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = json.loads(SOURCES.read_text(encoding="utf-8"))["sources"]
        cls.by_id = {row["source_id"]: row for row in cls.sources}
        cls.review = REVIEW.read_text(encoding="utf-8")

    def test_2024_bill_no_2_is_registered_as_unreviewed_lead(self):
        source = self.by_id["SRC-032"]
        self.assertIn("Bills No. 2", source["document"])
        self.assertIn("not_extracted", source["verification_status"])
        self.assertIn("no legislative stage", source["notes"])

    def test_2019_bill_is_not_treated_as_enacted(self):
        source = self.by_id["SRC-024"]
        self.assertIn("enactment_not_established", source["verification_status"])

    def test_principal_act_schedules_remain_unverified(self):
        source = self.by_id["SRC-023"]
        self.assertIn("full_primary_text_still_to_extract", source["verification_status"])
        self.assertIn("schedules have not yet been extracted", self.review)

    def test_distinct_administrative_namespaces_are_preserved(self):
        for term in (
            "county administrative village",
            "County village unit",
            "national-government locations",
            "Census village references",
            "sub-ward operational/staffing references",
        ):
            self.assertIn(term.lower(), self.review.lower())


if __name__ == "__main__":
    unittest.main()
