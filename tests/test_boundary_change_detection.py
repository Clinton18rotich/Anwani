import unittest
from scripts.boundary_change_detection import BoundaryChangeError, detect_boundary_version_change


def square(x=36.0, width=0.01):
    return {"type": "Polygon", "coordinates": [[
        [x, -1], [x + width, -1], [x + width, -1.01],
        [x, -1.01], [x, -1]
    ]]}


def versions(left=None, right=None):
    return (
        {"place_id": "ANW-PLACE-00000001", "version_ref": "v1",
         "source_ref": "SRC-001", "source_record_ref": "gazette:p12",
         "valid_from": "2000-01-01", "geometry": left or square()},
        {"place_id": "ANW-PLACE-00000001", "version_ref": "v2",
         "source_ref": "SRC-002", "source_record_ref": "register:row9",
         "valid_from": "2010-01-01", "geometry": right or square()},
    )


class BoundaryChangeDetectionTests(unittest.TestCase):
    def test_same_geometry_is_not_a_boundary_change(self):
        old, new = versions()
        result = detect_boundary_version_change(old, new, projected_crs="EPSG:32737",
                                                recorded_at="2026-12-19T10:00:00Z")
        self.assertEqual(result["classification"], "same_geometry_snapshot")
        self.assertFalse(result["legal_effect_inferred"])
        self.assertFalse(result["historical_event_created"])

    def test_material_geometry_difference_is_flagged_for_review(self):
        old, new = versions(right=square(x=36.006))
        result = detect_boundary_version_change(old, new, projected_crs="EPSG:32737",
                                                recorded_at="2026-12-19T10:00:00+03:00")
        self.assertEqual(result["classification"], "possible_boundary_adjustment")
        self.assertTrue(result["review_required"])
        self.assertIsNone(result["identity_decision"])

    def test_minor_difference_is_not_claimed_as_official_change(self):
        old, new = versions(right=square(x=36.000001))
        result = detect_boundary_version_change(old, new, projected_crs="EPSG:32737",
                                                recorded_at="2026-12-19T10:00:00Z")
        self.assertEqual(result["classification"], "minor_geometry_variation_review")

    def test_different_place_ids_rejected(self):
        old, new = versions()
        new["place_id"] = "ANW-PLACE-00000002"
        with self.assertRaises(BoundaryChangeError):
            detect_boundary_version_change(old, new, projected_crs="EPSG:32737",
                                           recorded_at="2026-12-19T10:00:00Z")

    def test_reversed_valid_time_rejected(self):
        old, new = versions()
        new["valid_from"] = "1999-01-01"
        with self.assertRaises(BoundaryChangeError):
            detect_boundary_version_change(old, new, projected_crs="EPSG:32737",
                                           recorded_at="2026-12-19T10:00:00Z")

    def test_naive_recorded_time_rejected(self):
        old, new = versions()
        with self.assertRaises(BoundaryChangeError):
            detect_boundary_version_change(old, new, projected_crs="EPSG:32737",
                                           recorded_at="2026-12-19T10:00:00")

    def test_same_source_record_snapshot_rejected(self):
        old, new = versions()
        new["source_record_ref"] = old["source_record_ref"]
        new["source_ref"] = old["source_ref"]
        with self.assertRaises(BoundaryChangeError):
            detect_boundary_version_change(old, new, projected_crs="EPSG:32737",
                                           recorded_at="2026-12-19T10:00:00Z")


if __name__ == "__main__":
    unittest.main()
