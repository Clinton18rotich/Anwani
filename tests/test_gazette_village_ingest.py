import copy
import unittest

from scripts.gazette_village_ingest import (
    GazetteIngestError,
    ingest_rows,
    load_json,
    to_gazetteer_observations,
    ROOT,
)
from scripts.validate_national_gazetteer import validate_gazetteer


class GazetteVillageIngestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counties = load_json(ROOT / "data/master/counties.json")
        cls.sources = load_json(ROOT / "data/metadata/sources.json")

    def row(self, **overrides):
        row = {
            "source_id": "SRC-003",
            "source_record_ref": "GN-1766-P1-ROW1",
            "record_classification": "national_admin_village",
            "official_name": "Example Village",
            "county_id": "KG-CTY-0036",
            "source_page": "Gazette Notice 1766, page 1",
            "gazette_notice_no": "1766",
            "gazette_date": "2024-02-14",
            "effective_from": "",
            "parent_admin_subcounty_ref": "",
            "parent_division_ref": "",
            "parent_location_ref": "",
            "parent_sub_location_ref": "",
            "parent_county_subcounty_ref": "",
            "parent_ward_ref": "",
            "source_table": "",
            "geometry_ref": "",
            "source_notes": "",
        }
        row.update(overrides)
        return row

    def test_creates_discovered_staging_candidate_without_verification(self):
        result = ingest_rows([self.row()], self.counties, self.sources)
        candidate = result["candidates"][0]
        self.assertEqual(result["status"], "STAGING_ONLY")
        self.assertFalse(result["records_are_verified"])
        self.assertEqual(candidate["verification"]["status"], "DISCOVERED")
        self.assertTrue(candidate["review_required"])
        self.assertEqual(candidate["county_id"], "KG-CTY-0036")

    def test_missing_parent_relationship_is_flagged_not_inferred(self):
        result = ingest_rows([self.row()], self.counties, self.sources)
        self.assertEqual(result["exceptions"][0]["code"], "PARENT_SUB_LOCATION_UNRESOLVED")
        self.assertIsNone(result["candidates"][0]["parent_refs"]["parent_sub_location_ref"])

    def test_county_village_unit_requires_source_backed_ward_reference(self):
        row = self.row(record_classification="county_village_unit")
        result = ingest_rows([row], self.counties, self.sources)
        self.assertEqual(result["exceptions"][0]["code"], "PARENT_WARD_UNRESOLVED")

    def test_duplicate_names_are_flagged_but_not_merged(self):
        first = self.row(source_record_ref="NOTICE-P1-ROW1", official_name="Kapsaos")
        second = self.row(source_record_ref="NOTICE-P2-ROW9", official_name=" kapsaos ")
        result = ingest_rows([first, second], self.counties, self.sources)
        self.assertEqual(len(result["candidates"]), 2)
        self.assertEqual(len(result["duplicate_candidates"]), 1)
        self.assertEqual(
            result["duplicate_candidates"][0]["decision"],
            "REVIEW_REQUIRED_NO_AUTOMATIC_MERGE",
        )

    def test_same_source_reference_cannot_be_ingested_twice(self):
        with self.assertRaisesRegex(GazetteIngestError, "duplicate source_record_ref"):
            ingest_rows([self.row(), self.row()], self.counties, self.sources)

    def test_unknown_source_is_rejected(self):
        with self.assertRaisesRegex(GazetteIngestError, "unregistered source_id"):
            ingest_rows([self.row(source_id="SRC-FAKE")], self.counties, self.sources)

    def test_unknown_county_is_rejected(self):
        with self.assertRaisesRegex(GazetteIngestError, "unknown county_id"):
            ingest_rows([self.row(county_id="KG-CTY-9999")], self.counties, self.sources)

    def test_invalid_date_is_rejected(self):
        with self.assertRaisesRegex(GazetteIngestError, "YYYY-MM-DD"):
            ingest_rows([self.row(gazette_date="14/02/2024")], self.counties, self.sources)

    def test_census_classification_remains_separate(self):
        row = self.row(
            source_id="SRC-009",
            record_classification="census_village_reference",
            source_record_ref="KNBS-MAP-REF-0001",
        )
        result = ingest_rows([row], self.counties, self.sources)
        self.assertEqual(result["candidates"][0]["record_classification"], "census_village_reference")

    def test_converts_to_gazetteer_observations_without_assigning_identity(self):
        staging = ingest_rows([self.row()], self.counties, self.sources)
        result = to_gazetteer_observations(
            staging, "2026-12-19T10:00:00Z",
            "public_source_reviewed", "reference_only"
        )
        record = result["records"][0]
        self.assertEqual(record["source_namespace"], "national_government_register")
        self.assertEqual(record["record_classification"], "national_admin_village")
        self.assertEqual(record["source_name"], "Example Village")
        self.assertEqual(record["source_status"], "transcribed_candidate")
        self.assertIsNone(record["anwani_place_id"])
        self.assertEqual(result["relationships"], [])
        self.assertFalse(result["policy"]["national_coverage_claimed"])
        self.assertEqual(validate_gazetteer(result, self.sources)["records"], 1)

    def test_census_extract_keeps_census_namespace(self):
        row = self.row(
            source_id="SRC-009",
            record_classification="census_village_reference",
            source_record_ref="KNBS-MAP-REF-0001",
        )
        staging = ingest_rows([row], self.counties, self.sources)
        result = to_gazetteer_observations(
            staging, "2026-12-19T10:00:00Z",
            "pending_review", "reference_only"
        )
        self.assertEqual(result["records"][0]["source_namespace"], "census_cartography")
        self.assertEqual(result["records"][0]["record_classification"], "census_village_reference")

    def test_census_enumeration_area_is_not_converted_to_village(self):
        row = self.row(
            source_id="SRC-009",
            record_classification="census_enumeration_area",
            source_record_ref="KNBS-EA-REF-0001",
        )
        staging = ingest_rows([row], self.counties, self.sources)
        result = to_gazetteer_observations(
            staging, "2026-12-19T10:00:00Z",
            "pending_review", "reference_only"
        )
        record = result["records"][0]
        self.assertEqual(record["record_classification"], "census_enumeration_area")
        self.assertEqual(record["source_namespace"], "census_cartography")
        self.assertIsNone(record["anwani_place_id"])
        self.assertEqual(validate_gazetteer(result, self.sources)["records"], 1)

    def test_conversion_requires_timezone_and_explicit_rights(self):
        staging = ingest_rows([self.row()], self.counties, self.sources)
        with self.assertRaisesRegex(GazetteIngestError, "timezone"):
            to_gazetteer_observations(staging, "2026-12-19T10:00:00",
                                      "pending_review", "reference_only")
        with self.assertRaisesRegex(GazetteIngestError, "licence_assessment"):
            to_gazetteer_observations(staging, "2026-12-19T10:00:00Z",
                                      "pending_review", "unknown")

    def test_stable_candidate_id_uses_source_reference_not_name(self):
        first = self.row(official_name="Name One")
        second = self.row(official_name="Name Corrected")
        a = ingest_rows([first], self.counties, self.sources)["candidates"][0]["candidate_id"]
        b = ingest_rows([second], self.counties, self.sources)["candidates"][0]["candidate_id"]
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
