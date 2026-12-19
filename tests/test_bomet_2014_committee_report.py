import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Bomet2014CommitteeReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sources = json.loads((ROOT / "data/metadata/sources.json").read_text(encoding="utf-8"))["sources"]
        cls.source = next(s for s in sources if s["source_id"] == "SRC-036")
        cls.doc = (ROOT / "docs/operations/bomet-2014-committee-report-retrieval.md").read_text(encoding="utf-8")

    def test_original_committee_report_is_distinct_primary_source(self):
        self.assertEqual(self.source["publication_date"], "2014-04-23")
        self.assertEqual(self.source["source_type"], "primary_county_assembly_committee_report")

    def test_pdf_not_claimed_to_be_extracted(self):
        self.assertIn("not_yet_extracted", self.source["verification_status"])
        self.assertIn("has not yet been extracted", self.source["notes"])

    def test_report_not_substituted_for_final_law(self):
        self.assertIn("does not establish the final wording", self.doc)
        self.assertIn("never substitute committee recommendations for enacted law", self.doc)


if __name__ == "__main__":
    unittest.main()
