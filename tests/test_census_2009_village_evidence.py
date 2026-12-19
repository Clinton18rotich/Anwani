import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Census2009VillageEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = json.loads((ROOT / "data/metadata/sources.json").read_text(encoding="utf-8"))["sources"]
        cls.sources = {r["source_id"]: r for r in rows}
        cls.doc = (ROOT / "docs/operations/2009-census-village-data-acquisition.md").read_text(encoding="utf-8")

    def test_four_distinct_census_sources_registered(self):
        for source_id in ("SRC-037", "SRC-038", "SRC-039", "SRC-040"):
            self.assertIn(source_id, self.sources)

    def test_questionnaire_village_field_is_not_overclaimed(self):
        self.assertIn("Village field", self.sources["SRC-038"]["notes"])
        self.assertIn("not prove a nationally published", self.sources["SRC-038"]["notes"])

    def test_published_tables_distinguished_from_unpublished_ea_village_data(self):
        self.assertIn("unpublished EA/Village-level data", self.sources["SRC-037"]["notes"])
        self.assertIn("not villages", self.sources["SRC-039"]["notes"])

    def test_confidential_household_data_excluded(self):
        self.assertIn("Do **not** request household names", self.doc)

    def test_2009_is_historical_not_current_master(self):
        self.assertIn("historical 2009 observation", self.doc)
        self.assertIn("not automatically as a current village register", self.doc)


if __name__ == "__main__":
    unittest.main()
