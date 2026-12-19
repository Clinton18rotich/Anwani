import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/staging/bomet-subward-candidates-2026.json"

class BometSubward2026Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(DATA.read_text(encoding="utf-8"))
        cls.rows = cls.data["candidates"]

    def test_all_182_source_rows_are_transcribed(self):
        self.assertEqual(self.data["advertised_positions"], 182)
        self.assertEqual(len(self.rows), 182)
        self.assertEqual([x["item_number"] for x in self.rows], list(range(1, 183)))

    def test_source_provenance_pages_are_preserved(self):
        self.assertEqual(set(x["source_pdf_page"] for x in self.rows), {25, 26, 27, 28})
        self.assertTrue(all(x["source_ref"] == "SRC-029" for x in self.rows))

    def test_blank_parent_cells_are_not_guessed(self):
        unresolved = [x for x in self.rows if x["raw_parent_ward_label"] is None]
        self.assertGreater(len(unresolved), 0)
        self.assertTrue(all(x["parent_relationship_status"] == "parent_cell_blank_in_source_table_unresolved" for x in unresolved))

    def test_source_item_names_are_unique_by_item_number_not_assumed_place_identity(self):
        self.assertEqual(len({x["source_record_id"] for x in self.rows}), 182)
        self.assertTrue(all(x["permanent_anwani_id"] is None for x in self.rows))

    def test_no_boundary_or_legal_equivalence_is_inferred(self):
        p = self.data["policy"]
        self.assertTrue(p["no_village_equivalence_inferred"])
        self.assertTrue(p["no_national_sub_location_boundary_equivalence_inferred"])
        self.assertTrue(p["no_boundaries_or_coordinates_invented"])
        self.assertTrue(p["blank_parent_cells_remain_null"])

    def test_rows_remain_unverified_staffing_references(self):
        self.assertTrue(all(x["legal_status"] == "STAFFING_SCHEDULE_ONLY_NOT_BOUNDARY_PROOF" for x in self.rows))
        self.assertTrue(all(x["verification_status"] == "SOURCE_TRANSCRIBED_UNVERIFIED" for x in self.rows))

if __name__ == "__main__":
    unittest.main()
