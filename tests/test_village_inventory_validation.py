import copy
import unittest

from scripts.validate_village_inventory import (
    VillageInventoryError,
    load,
    validate_village_inventory,
    ROOT,
)


class VillageInventoryValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counties = load(ROOT / "data/master/counties.json")
        cls.sources = load(ROOT / "data/metadata/sources.json")
        cls.tracker = load(ROOT / "data/staging/village-source-inventory.json")

    def test_national_acquisition_tracker_is_valid_without_claiming_coverage(self):
        result = validate_village_inventory(self.counties, self.sources, self.tracker)
        self.assertEqual(result["counties"], 47)
        self.assertEqual(result["village_records_loaded"], 0)
        self.assertFalse(result["national_coverage_claimed"])

    def test_rejects_inferred_village_policy(self):
        tracker = copy.deepcopy(self.tracker)
        tracker["policy"]["no_inferred_villages"] = False
        with self.assertRaisesRegex(VillageInventoryError, "no_inferred_villages"):
            validate_village_inventory(self.counties, self.sources, tracker)

    def test_rejects_missing_county_workstream(self):
        tracker = copy.deepcopy(self.tracker)
        tracker["county_workstreams"].pop()
        with self.assertRaisesRegex(VillageInventoryError, "exactly 47"):
            validate_village_inventory(self.counties, self.sources, tracker)

    def test_rejects_duplicate_county_workstream(self):
        tracker = copy.deepcopy(self.tracker)
        tracker["county_workstreams"][1]["county_id"] = tracker["county_workstreams"][0]["county_id"]
        with self.assertRaisesRegex(VillageInventoryError, "duplicate county workstream"):
            validate_village_inventory(self.counties, self.sources, tracker)

    def test_rejects_unregistered_source(self):
        tracker = copy.deepcopy(self.tracker)
        tracker["priority_sources"][0]["source_ref"] = "SRC-UNKNOWN"
        with self.assertRaisesRegex(VillageInventoryError, "unknown source"):
            validate_village_inventory(self.counties, self.sources, tracker)

    def test_rejects_premature_coverage_claim(self):
        tracker = copy.deepcopy(self.tracker)
        tracker["policy"]["national_coverage_claimed"] = True
        with self.assertRaisesRegex(VillageInventoryError, "national_coverage_claimed"):
            validate_village_inventory(self.counties, self.sources, tracker)


if __name__ == "__main__":
    unittest.main()
