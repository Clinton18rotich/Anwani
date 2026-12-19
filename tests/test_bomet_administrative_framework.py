import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "data/staging/bomet-administrative-framework.json"


class BometAdministrativeFrameworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(PROFILE.read_text(encoding="utf-8"))

    def test_five_groups_and_twenty_five_wards(self):
        self.assertEqual(len(self.data["groups"]), 5)
        self.assertEqual(sum(len(group["wards"]) for group in self.data["groups"]), 25)

    def test_ward_names_are_unique_in_source_extract(self):
        names = [ward for group in self.data["groups"] for ward in group["wards"]]
        self.assertEqual(len(names), len(set(name.casefold() for name in names)))

    def test_no_villages_or_geometries_are_invented(self):
        policy = self.data["policy"]
        self.assertTrue(policy["no_village_names_or_records_inferred"])
        self.assertTrue(policy["no_geometry_or_boundary_claimed"])
        self.assertTrue(policy["no_official_stable_ward_codes_claimed"])

    def test_national_and_county_hierarchies_are_not_conflated(self):
        self.assertTrue(self.data["policy"]["groups_are_not_asserted_to_be_national_government_sub_counties"])
        self.assertTrue(self.data["policy"]["requires_cross_check_against_current_iebc_gazette_and_county_legislation"])

    def test_ward_name_variants_are_preserved_without_auto_aliasing(self):
        variants = self.data["ward_name_variants"]
        self.assertGreaterEqual(len(variants), 5)
        self.assertTrue(all(item["decision"] == "UNRESOLVED" for item in variants))
        self.assertTrue(self.data["policy"]["ward_name_variants_preserved_without_automatic_aliasing"])

    def test_source_count_discrepancies_remain_open(self):
        self.assertEqual(self.data["source_observations"]["county_government_webpage"]["reported_villages"], 1977)
        self.assertEqual(self.data["source_observations"]["county_cidp_assembly_copy"]["reported_villages"], 2027)
        self.assertTrue(self.data["policy"]["locations_sub_locations_and_village_counts_remain_unresolved"])


if __name__ == "__main__":
    unittest.main()
