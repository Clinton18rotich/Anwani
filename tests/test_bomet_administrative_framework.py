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

    def test_county_id_matches_bomet_in_master_namespace(self):
        self.assertEqual(self.data["county_id"], "KG-CTY-0036")
        self.assertEqual(self.data["county_name"], "Bomet")

    def test_each_reported_subcounty_breakdown_sums_to_its_source_total(self):
        for key in ("county_adp_2020_2021", "county_adp_2023_2024", "county_cidp_2023_2027"):
            observation = self.data["source_observations"][key]
            breakdown = observation["sub_county_breakdown"]
            self.assertEqual(sum(row["villages"] for row in breakdown), observation["reported_villages"])
            self.assertEqual(sum(row["locations"] for row in breakdown), observation["reported_locations"])
            self.assertEqual(sum(row["sub_locations"] for row in breakdown), observation["reported_sub_locations"])

    def test_approved_and_earlier_cidp_versions_are_distinguished(self):
        approved = self.data["source_observations"]["county_cidp_2023_2027"]
        earlier = self.data["source_observations"]["county_cidp_assembly_copy"]
        self.assertEqual(approved["document_date"], "2023-03-01")
        self.assertEqual(approved["reported_villages"], 1275)
        self.assertEqual(earlier["document_date"], "2022-09-23")
        self.assertEqual(earlier["reported_villages"], 2027)
        self.assertTrue(self.data["policy"]["earlier_assembly_hosted_cidp_is_not_assumed_to_be_approved_final_version"])

    def test_aggregate_counts_are_not_misrepresented_as_village_records(self):
        self.assertTrue(self.data["policy"]["aggregate_counts_not_village_identity_records"])
        self.assertTrue(self.data["validation"]["reported_aggregate_totals_are_not_cross_source_equivalent"])

    def test_source_count_discrepancies_remain_open(self):
        self.assertEqual(self.data["source_observations"]["county_government_webpage"]["reported_villages"], 1977)
        self.assertEqual(self.data["source_observations"]["county_cidp_assembly_copy"]["reported_villages"], 2027)
        self.assertTrue(self.data["policy"]["locations_sub_locations_and_village_counts_remain_unresolved"])


if __name__ == "__main__":
    unittest.main()
