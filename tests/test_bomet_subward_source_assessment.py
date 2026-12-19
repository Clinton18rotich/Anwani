import json
import unittest
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ASSESSMENT = ROOT / "data/staging/bomet-subward-source-assessment.json"
CANDIDATES = ROOT / "data/staging/bomet-subward-candidates-2021.json"


class BometSubwardSourceAssessmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(ASSESSMENT.read_text(encoding="utf-8"))
        cls.candidates = json.loads(CANDIDATES.read_text(encoding="utf-8"))

    def test_source_register_has_unique_source_ids(self):
        from pathlib import Path
        sources = json.loads((Path(__file__).resolve().parents[1] / "data/metadata/sources.json").read_text(encoding="utf-8"))["sources"]
        ids = [item["source_id"] for item in sources]
        self.assertEqual(len(ids), len(set(ids)))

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

    def test_2014_act_assent_and_structure_are_separately_recorded(self):
        finding = next(item for item in self.data["findings"] if item["id"] == "BOM-SW-F007")
        self.assertEqual(finding["status"], "ASSENT_AND_COMMENCEMENT_CONFIRMED_STRUCTURE_PARTIALLY_CORROBORATED")

    def test_80_candidates_match_printed_source_total(self):
        self.assertEqual(self.candidates["source_printed_total"], 80)
        self.assertEqual(self.candidates["transcribed_candidate_count"], 80)
        self.assertEqual(len(self.candidates["candidates"]), 80)
        self.assertEqual(len({x["source_record_id"] for x in self.candidates["candidates"]}), 80)

    def test_candidate_source_pages_match_two_page_table(self):
        counts = Counter(x["source_page"] for x in self.candidates["candidates"])
        self.assertEqual(counts, {10: 44, 11: 36})

    def test_page_break_continuation_is_preserved_as_kapletundo(self):
        rows = self.candidates["candidates"]
        names = [x for x in rows if x["raw_official_name"] in {"KAMUNG’EI", "KAMBIRA", "SIROIN"}]
        self.assertEqual(len(names), 3)
        self.assertTrue(all(x["raw_parent_ward_label"] == "KAPLETUNDO" for x in names))
        self.assertTrue(all(x["source_page"] == 11 for x in names))

    def test_raw_koinon_spelling_is_not_silently_corrected(self):
        rows = [x for x in self.candidates["candidates"] if x["raw_sub_county_label"] == "KOINON"]
        self.assertEqual(len(rows), 22)
        self.assertTrue(all(x["canonical_sub_county_id"] is None for x in rows))

    def test_2025_and_2026_staffing_snapshots_are_not_boundary_proof(self):
        finding = next(item for item in self.data["findings"] if item["id"] == "BOM-SW-F009")
        self.assertEqual(finding["status"], "OFFICIAL_OPERATIONAL_SNAPSHOTS_NOT_LEGAL_BOUNDARY_PROOF")
        self.assertIn("SRC-028", self.data["source_refs"])
        self.assertIn("SRC-029", self.data["source_refs"])

    def test_2026_schedule_is_a_separate_later_operational_snapshot(self):
        finding = next(item for item in self.data["findings"] if item["id"] == "BOM-SW-F010")
        self.assertEqual(finding["status"], "182_ROWS_TRANSCRIBED_PARENT_GAPS_PRESERVED_NOT_LEGAL_BOUNDARY_PROOF")
        self.assertIn("SRC-029", self.data["source_refs"])

    def test_2025_job_indent_and_public_advert_are_distinct_source_types(self):
        finding = next(item for item in self.data["findings"] if item["id"] == "BOM-SW-F011")
        self.assertEqual(finding["status"], "DISTINCT_JOB_INDENT_AND_RECRUITMENT_AD_DOCUMENTS_NOT_LEGAL_BOUNDARY_PROOF")
        self.assertIn("SRC-028", self.data["source_refs"])
        self.assertIn("SRC-030", self.data["source_refs"])

    def test_2026_advert_explicitly_supersedes_2025_public_advert(self):
        finding = next(item for item in self.data["findings"] if item["id"] == "BOM-SW-F013")
        self.assertEqual(finding["status"], "SUPERSESSION_EXPLICIT_IN_2026_ADVERTISEMENT")

    def test_no_legal_or_geographic_status_is_invented(self):
        policy = self.candidates["policy"]
        self.assertTrue(policy["no_village_equivalence_inferred"])
        self.assertTrue(policy["no_national_sublocation_equivalence_inferred"])
        self.assertTrue(policy["no_boundaries_or_coordinates_invented"])
        self.assertTrue(policy["no_permanent_anwani_ids_assigned"])
        self.assertTrue(all(x["permanent_anwani_id"] is None for x in self.candidates["candidates"]))
        self.assertTrue(all(x["geometry_status"] == "NO_BOUNDARY_DATA" for x in self.candidates["candidates"]))


if __name__ == "__main__":
    unittest.main()
