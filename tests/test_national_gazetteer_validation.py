import copy
import unittest

from scripts.validate_national_gazetteer import (
    GazetteerError, load, validate_gazetteer, ROOT
)


class NationalGazetteerValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = load(ROOT / "data/staging/national-historical-gazetteer.json")
        cls.sources = load(ROOT / "data/metadata/sources.json")

    def test_empty_foundation_is_valid_and_makes_no_coverage_claim(self):
        result = validate_gazetteer(self.registry, self.sources)
        self.assertEqual(result["records"], 0)
        self.assertEqual(result["relationships"], 0)
        self.assertFalse(result["national_coverage_claimed"])

    def sample(self):
        registry = copy.deepcopy(self.registry)
        registry["records"].append({
            "source_record_ref": "GAZ-ROW-001",
            "source_ref": "SRC-003",
            "source_namespace": "national_government_register",
            "record_classification": "national_admin_village",
            "source_name": "Example source spelling",
            "source_language": "en",
            "source_parent_refs": [],
            "source_status": "transcribed_candidate",
            "effective_from": "2010-01-01",
            "effective_to": None,
            "captured_at": "2026-12-19T10:00:00+03:00",
            "evidence_location": "Gazette notice 12, page 4, row 7",
            "geometry_ref": None,
            "geometry_source_ref": None,
            "privacy_assessment": "public_source_reviewed",
            "licence_assessment": "reference_only",
            "anwani_place_id": None,
            "notes": "Illustrative test record only."
        })
        registry["policy"]["place_records_loaded"] = 1
        return registry

    def test_accepts_sourced_candidate_without_assigning_identity(self):
        result = validate_gazetteer(self.sample(), self.sources)
        self.assertEqual(result["records"], 1)

    def test_rejects_unregistered_source(self):
        registry = self.sample()
        registry["records"][0]["source_ref"] = "SRC-999"
        with self.assertRaisesRegex(GazetteerError, "unregistered source"):
            validate_gazetteer(registry, self.sources)

    def test_rejects_namespace_classification_mismatch(self):
        registry = self.sample()
        registry["records"][0]["record_classification"] = "census_enumeration_area"
        with self.assertRaisesRegex(GazetteerError, "namespace mismatch"):
            validate_gazetteer(registry, self.sources)


    def test_accepts_gazette_notice_as_historical_evidence_namespace(self):
        registry = self.sample()
        registry["records"][0]["source_namespace"] = "historical_gazette_notice"
        result = validate_gazetteer(registry, self.sources)
        self.assertEqual(result["records"], 1)

    def test_rejects_duplicate_source_record_reference(self):
        registry = self.sample()
        registry["records"].append(copy.deepcopy(registry["records"][0]))
        registry["policy"]["place_records_loaded"] = 2
        with self.assertRaisesRegex(GazetteerError, "duplicate source record"):
            validate_gazetteer(registry, self.sources)

    def test_rejects_premature_permanent_id(self):
        registry = self.sample()
        registry["records"][0]["anwani_place_id"] = "ANW-PLACE000001"
        with self.assertRaisesRegex(GazetteerError, "cannot assign a permanent"):
            validate_gazetteer(registry, self.sources)

    def test_rejects_geometry_without_provenance(self):
        registry = self.sample()
        registry["records"][0]["geometry_ref"] = "geom-001"
        with self.assertRaisesRegex(GazetteerError, "geometry requires"):
            validate_gazetteer(registry, self.sources)

    def test_rejects_invalid_validity_interval(self):
        registry = self.sample()
        registry["records"][0]["effective_from"] = "2022-01-01"
        registry["records"][0]["effective_to"] = "2021-01-01"
        with self.assertRaisesRegex(GazetteerError, "precedes"):
            validate_gazetteer(registry, self.sources)

    def test_rejects_unreviewed_crosswalk_relationships(self):
        registry = copy.deepcopy(self.registry)
        registry["relationships"].append({"relationship_id": "not-reviewed"})
        with self.assertRaisesRegex(GazetteerError, "separately reviewed crosswalk"):
            validate_gazetteer(registry, self.sources)


if __name__ == "__main__":
    unittest.main()
