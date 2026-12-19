import unittest
from scripts.spatial_reconciliation import SpatialEvidenceError, validate

SOURCE = {"sources": [{"source_id": "SRC-001"}, {"source_id": "SRC-002"}]}
BASE = {
    "observation_id": "ASO-2026-00000001",
    "left": {"source_ref": "SRC-001", "source_record_ref": "MAP-A-1"},
    "right": {"source_ref": "SRC-002", "source_record_ref": "MAP-B-2"},
    "left_geometry_ref": "vault://evidence/geometry-a",
    "right_geometry_ref": "vault://evidence/geometry-b",
    "left_geometry_sha256": "a" * 64,
    "right_geometry_sha256": "b" * 64,
    "geometry_type": "MultiPolygon",
    "crs": "EPSG:4326",
    "comparison_method": "planar intersection after documented projection",
    "software_version": "GIS-engine 1.2.0",
    "left_accuracy_m": 5.0,
    "right_accuracy_m": 8.0,
    "intersection_over_union": 0.72,
    "left_coverage_ratio": 0.9,
    "right_coverage_ratio": 0.8,
    "left_valid_from": "2000-01-01",
    "left_valid_to": "2020-12-31",
    "right_valid_from": "2000-01-01",
    "right_valid_to": "2020-12-31",
    "licence_status": "permission_required",
    "licence_evidence_ref": "AEV-00000001",
    "public_republication_allowed": False,
    "recorded_at": "2026-12-19T10:00:00Z",
    "identity_decision": "human_review_required"
}


def doc(row=None):
    return {
        "policy": {
            "observations_loaded": 1, "spatial_identity_decisions": 0,
            "no_geometry_implied_identity": True, "licence_review_required": True,
            "geometry_provenance_required": True
        },
        "observations": [dict(BASE if row is None else row)]
    }


class SpatialReconciliationTests(unittest.TestCase):
    def test_valid_spatial_evidence_is_not_identity(self):
        result = validate(doc(), SOURCE)
        self.assertEqual(result["identity_decisions"], 0)

    def test_unregistered_source_rejected(self):
        row = dict(BASE)
        row["left"] = {"source_ref": "SRC-999", "source_record_ref": "X"}
        with self.assertRaises(SpatialEvidenceError):
            validate(doc(row), SOURCE)

    def test_same_source_is_not_independent_corroboration(self):
        row = dict(BASE)
        row["right"] = {"source_ref": "SRC-001", "source_record_ref": "Y"}
        with self.assertRaises(SpatialEvidenceError):
            validate(doc(row), SOURCE)

    def test_bad_digest_rejected(self):
        row = dict(BASE, left_geometry_sha256="not-a-digest")
        with self.assertRaises(SpatialEvidenceError):
            validate(doc(row), SOURCE)

    def test_invalid_ratio_rejected(self):
        row = dict(BASE, intersection_over_union=1.2)
        with self.assertRaises(SpatialEvidenceError):
            validate(doc(row), SOURCE)

    def test_unknown_crs_rejected(self):
        row = dict(BASE, crs="LOCAL-GRID")
        with self.assertRaises(SpatialEvidenceError):
            validate(doc(row), SOURCE)

    def test_licence_blocks_public_republication(self):
        row = dict(BASE, public_republication_allowed=True)
        with self.assertRaises(SpatialEvidenceError):
            validate(doc(row), SOURCE)

    def test_naive_timestamp_rejected(self):
        row = dict(BASE, recorded_at="2026-12-19T10:00:00")
        with self.assertRaises(SpatialEvidenceError):
            validate(doc(row), SOURCE)

    def test_identity_decision_rejected(self):
        row = dict(BASE, identity_decision="same_entity")
        with self.assertRaises(SpatialEvidenceError):
            validate(doc(row), SOURCE)


if __name__ == "__main__":
    unittest.main()
