import unittest

from scripts.point_in_area import PointInAreaError, resolve_point_in_areas

def boundary(ref, coordinates, **changes):
    value = {
        "source_ref": "SRC-001",
        "source_record_ref": ref,
        "namespace": "constitutional_administration",
        "classification": "county",
        "source_release": "2026.1",
        "valid_from": "2010-08-27",
        "valid_to": None,
        "geometry": {"type": "Polygon", "coordinates": [coordinates]},
    }
    value.update(changes)
    return value

BOX = [[35.0, -1.0], [36.0, -1.0], [36.0, 0.0], [35.0, 0.0], [35.0, -1.0]]

class PointInAreaTests(unittest.TestCase):
    def test_exact_point_match_preserves_source_and_release(self):
        result = resolve_point_in_areas(
            latitude=-0.5, longitude=35.5, horizontal_accuracy_m=0,
            as_of_date="2026-12-19", boundaries=[boundary("county-1", BOX)],
        )
        self.assertEqual(result["resolution"], "single_candidate")
        self.assertEqual(result["matches"][0]["source_record_ref"], "county-1")
        self.assertEqual(result["matches"][0]["source_release"], "2026.1")
        self.assertEqual(result["matches"][0]["resolution_status"], "coordinate_within_boundary")
        self.assertFalse(result["identity_assigned"])
        self.assertFalse(result["coverage_complete"])

    def test_accuracy_area_can_intersect_without_point_inside(self):
        result = resolve_point_in_areas(
            latitude=-0.5, longitude=34.99995, horizontal_accuracy_m=20,
            as_of_date="2026-12-19", boundaries=[boundary("county-1", BOX)],
        )
        self.assertEqual(result["match_count"], 1)
        self.assertEqual(result["matches"][0]["spatial_relation"], "uncertainty_area_intersects_boundary")
        self.assertEqual(result["matches"][0]["resolution_status"], "possible_area_due_to_accuracy")

    def test_two_overlapping_sources_are_reported_as_ambiguous(self):
        second = boundary("other-source-record", BOX, source_ref="SRC-002",
                          namespace="county_administration", classification="county_unit")
        result = resolve_point_in_areas(
            latitude=-0.5, longitude=35.5, horizontal_accuracy_m=0,
            as_of_date="2026-12-19", boundaries=[boundary("county-1", BOX), second],
        )
        self.assertEqual(result["resolution"], "ambiguous")
        self.assertEqual(result["match_count"], 2)

    def test_valid_time_filters_old_boundary_version(self):
        old = boundary("old", BOX, valid_from="2000-01-01", valid_to="2010-08-26")
        result = resolve_point_in_areas(
            latitude=-0.5, longitude=35.5, horizontal_accuracy_m=0,
            as_of_date="2026-12-19", boundaries=[old],
        )
        self.assertEqual(result["resolution"], "no_matching_boundary")

    def test_invalid_geometry_is_rejected(self):
        invalid = boundary("bad", [[35, -1], [36, 0], [36, -1], [35, 0], [35, -1]])
        with self.assertRaises(PointInAreaError):
            resolve_point_in_areas(
                latitude=-0.5, longitude=35.5, horizontal_accuracy_m=0,
                as_of_date="2026-12-19", boundaries=[invalid],
            )

    def test_duplicate_source_record_is_rejected(self):
        item = boundary("same", BOX)
        with self.assertRaises(PointInAreaError):
            resolve_point_in_areas(
                latitude=-0.5, longitude=35.5, horizontal_accuracy_m=0,
                as_of_date="2026-12-19", boundaries=[item, item],
            )

    def test_bad_query_and_limit_are_rejected(self):
        with self.assertRaises(PointInAreaError):
            resolve_point_in_areas(latitude=91, longitude=35, horizontal_accuracy_m=5,
                                   as_of_date="2026-12-19", boundaries=[])
        with self.assertRaises(PointInAreaError):
            resolve_point_in_areas(latitude=0, longitude=35, horizontal_accuracy_m=-1,
                                   as_of_date="2026-12-19", boundaries=[])
        with self.assertRaises(PointInAreaError):
            resolve_point_in_areas(latitude=0, longitude=35, horizontal_accuracy_m=5,
                                   as_of_date="2026-12-19", boundaries=[], max_boundaries=0)

    def test_cross_namespace_records_are_not_collapsed(self):
        village = boundary("village-1", BOX, namespace="local_settlement",
                           classification="locally_recognised_village")
        county = boundary("county-1", BOX, namespace="constitutional_administration",
                          classification="county")
        result = resolve_point_in_areas(
            latitude=-0.5, longitude=35.5, horizontal_accuracy_m=0,
            as_of_date="2026-12-19", boundaries=[village, county],
        )
        self.assertEqual({m["namespace"] for m in result["matches"]},
                         {"local_settlement", "constitutional_administration"})
        self.assertEqual(result["resolution"], "ambiguous")

if __name__ == "__main__":
    unittest.main()
