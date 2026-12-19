import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/staging/bomet-subward-candidates-2026-addendum.json"

class BometSubward2026AddendumTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(DATA.read_text(encoding="utf-8"))
        cls.rows = cls.data["candidates"]

    def test_four_additional_posts_are_separate_from_base(self):
        self.assertEqual(self.data["base_advertised_positions"], 182)
        self.assertEqual(self.data["additional_positions"], 4)
        self.assertEqual(self.data["combined_advertised_positions_if_additive"], 186)
        self.assertEqual(len(self.rows), 4)

    def test_exact_addendum_tuples_are_preserved(self):
        actual = [(x["raw_sub_county_label"], x["raw_parent_ward_label"], x["raw_sub_ward_label"]) for x in self.rows]
        self.assertEqual(actual, [
            ("Chepalungu", "Siongiroi", "Siongiroi"),
            ("Sotik", "Kapletundo", "Lelechwet"),
            ("Konoin", "Kimulot", "Mugenyi"),
            ("Bomet East", "Kembu", "Mogoma"),
        ])

    def test_records_remain_unverified_and_have_no_geometry(self):
        self.assertTrue(all(x["permanent_anwani_id"] is None for x in self.rows))
        self.assertTrue(all(x["geometry_status"] == "NO_BOUNDARY_DATA" for x in self.rows))
        self.assertTrue(all(x["legal_status"] == "STAFFING_ADDENDUM_ONLY_NOT_BOUNDARY_PROOF" for x in self.rows))

    def test_addendum_does_not_mutate_base_182_row_dataset(self):
        base = json.loads((ROOT / "data/staging/bomet-subward-candidates-2026.json").read_text(encoding="utf-8"))
        self.assertEqual(len(base["candidates"]), 182)
        self.assertEqual(base["advertised_positions"], 182)

if __name__ == "__main__":
    unittest.main()
