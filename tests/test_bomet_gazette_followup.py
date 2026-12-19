"""Guard official and secondary Bomet legal-source distinctions."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "data/metadata/sources.json"
DOC = ROOT / "docs/operations/bomet-gazette-and-2024-bill-follow-up.md"


class BometGazetteFollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = json.loads(SOURCES.read_text(encoding="utf-8"))["sources"]
        cls.by_id = {row["source_id"]: row for row in rows}
        cls.doc = DOC.read_text(encoding="utf-8")

    def test_official_county_overview_is_not_misrepresented_as_register(self):
        src = self.by_id["SRC-033"]
        self.assertEqual(src["source_type"], "official_county_government_webpage")
        self.assertIn("not a verified current geospatial register", src["notes"])

    def test_secondary_gazette_claim_is_explicitly_unverified(self):
        src = self.by_id["SRC-034"]
        self.assertIn("secondary_claims_identified_primary_gazette_not_yet_verified", src["verification_status"])
        self.assertIn("research leads only", src["notes"])

    def test_2024_committee_report_is_not_assumed_to_be_law(self):
        src = self.by_id["SRC-032"]
        self.assertIn("not_extracted", src["verification_status"])
        self.assertIn("not evidence of passage or law", self.doc)

    def test_primary_act_schedules_and_gazette_remain_open_tasks(self):
        self.assertIn("complete Act PDF", self.doc)
        self.assertIn("official Gazette", self.doc)
        self.assertIn("schedules", self.doc)

    def test_knbs_census_village_crosswalk_sources_are_registered(self):
        for source_id in ("SRC-045", "SRC-046"):
            self.assertIn(source_id, self.by_id)

    def test_census_ea_and_village_are_not_collapsed(self):
        self.assertIn("an EA may be a village, group of villages or part of a village", self.doc)

    def test_household_coordinates_are_excluded(self):
        self.assertIn("exact household GPS points", self.doc)
        self.assertIn("does not authorise release of household points", self.doc)

    def test_knbs_request_route_and_service_charter_are_registered(self):
        for source_id in ("SRC-047", "SRC-048", "SRC-049"):
            self.assertIn(source_id, self.by_id)

    def test_acquisition_pack_starts_with_free_discovery_request(self):
        pack = (ROOT / "docs/operations/kenya-village-registry-data-acquisition-pack.md").read_text(encoding="utf-8")
        self.assertIn("10-working-day service standard", pack)
        self.assertIn("written request to the Director General", pack)
        self.assertIn("No request has been sent", pack)
        self.assertIn("Only after receiving the written response", pack)


if __name__ == "__main__":
    unittest.main()
