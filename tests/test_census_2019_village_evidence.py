import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Census2019VillageEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = json.loads((ROOT / "data/metadata/sources.json").read_text(encoding="utf-8"))["sources"]
        cls.sources = {r["source_id"]: r for r in rows}
        cls.doc = (ROOT / "docs/operations/2019-census-village-mapping-acquisition.md").read_text(encoding="utf-8")

    def test_knbs_mapping_sources_registered(self):
        for source_id in ("SRC-041", "SRC-042", "SRC-043", "SRC-044"):
            self.assertIn(source_id, self.sources)

    def test_ea_is_not_assumed_to_be_village(self):
        self.assertIn("group of villages or part of a village", self.sources["SRC-043"]["notes"])
        self.assertIn("not a village polygon by default", self.doc)

    def test_confidential_household_data_excluded(self):
        self.assertIn("household names", self.sources["SRC-041"]["notes"])
        self.assertIn("Explicit exclusions", self.doc)
        self.assertIn("household-level coordinates", self.doc)

    def test_village_layer_request_is_distinct_from_ea_and_household_data(self):
        self.assertIn("village boundary polygons", self.doc)
        self.assertIn("Village-to-EA crosswalk", self.doc)
        self.assertIn("non-confidential", self.doc)


if __name__ == "__main__":
    unittest.main()
