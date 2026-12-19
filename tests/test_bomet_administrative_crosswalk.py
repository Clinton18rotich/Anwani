"""Guard the Bomet crosswalk against unsupported administrative equivalences."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CROSSWALK = ROOT / "data/staging/bomet-administrative-crosswalk.json"
SOURCES = ROOT / "data/metadata/sources.json"


class BometAdministrativeCrosswalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CROSSWALK.read_text(encoding="utf-8"))
        source_doc = json.loads(SOURCES.read_text(encoding="utf-8"))
        cls.source_ids = {row["source_id"] for row in source_doc["sources"]}

    def test_pilot_is_explicitly_unverified(self):
        self.assertEqual(self.data["county_id"], "KG-CTY-0036")
        self.assertEqual(
            self.data["status"],
            "CROSSWALK_FOUNDATION_NO_ASSERTED_EQUIVALENCES",
        )

    def test_namespaces_keep_government_and_census_systems_separate(self):
        namespaces = set(self.data["namespaces"])
        self.assertIn("national_admin_sub_location", namespaces)
        self.assertIn("county_admin_village_unit", namespaces)
        self.assertIn("census_enumeration_area", namespaces)
        self.assertIn("operational_staffing_area_reference", namespaces)

    def test_source_observations_have_registered_sources_and_no_boundary_claim(self):
        for observation in self.data["source_observations"]:
            self.assertIn(observation["source_ref"], self.source_ids)
            self.assertFalse(observation["asserts_legal_boundary"])
            self.assertEqual(observation["classification"], "operational_staffing_area_reference")

    def test_no_unreviewed_relationships_are_fabricated(self):
        self.assertEqual(self.data["relationships"], [])

    def test_safety_policy_is_explicit(self):
        policy = self.data["policy"]
        self.assertTrue(policy["same_name_is_not_identity_proof"])
        self.assertTrue(policy["no_staffing_area_to_sub_location_equivalence_inferred"])
        self.assertTrue(policy["no_staffing_area_to_village_equivalence_inferred"])
        self.assertTrue(policy["no_geometry_inferred_from_staffing_schedule"])
        self.assertTrue(policy["private_verifier_and_household_data_excluded"])


if __name__ == "__main__":
    unittest.main()
