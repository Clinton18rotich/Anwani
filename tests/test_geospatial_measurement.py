import unittest

from scripts.geospatial_measurement import (
    GeospatialMeasurementError, assess_proximity, measure_distance,
)


class GeospatialMeasurementTests(unittest.TestCase):
    def test_wgs84_inverse_geodesic_returns_ellipsoidal_metres(self):
        result = measure_distance(
            from_latitude=-0.675, from_longitude=35.35,
            to_latitude=-0.676, to_longitude=35.351,
        )
        self.assertGreater(result["distance_m"], 0)
        self.assertLess(result["distance_m"], 200)
        self.assertEqual(result["ellipsoid"], "WGS84")
        self.assertEqual(result["method"], "ellipsoidal_inverse_geodesic")
        self.assertFalse(result["is_road_distance"])
        self.assertFalse(result["is_route_or_eta"])

    def test_identical_points_have_zero_distance(self):
        result = measure_distance(
            from_latitude=0, from_longitude=0, to_latitude=0, to_longitude=0,
        )
        self.assertAlmostEqual(result["distance_m"], 0, places=6)

    def test_antimeridian_short_path(self):
        result = measure_distance(
            from_latitude=0, from_longitude=179.9,
            to_latitude=0, to_longitude=-179.9,
        )
        self.assertLess(result["distance_m"], 23000)

    def test_accuracy_buffer_is_explicitly_not_confidence(self):
        result = assess_proximity(
            distance_m=12, origin_accuracy_m=8, candidate_accuracy_m=5,
            search_radius_m=100,
        )
        self.assertEqual(result["proximity_class"], "within_reported_accuracy_buffer")
        self.assertEqual(result["reported_accuracy_buffer_m"], 13)
        self.assertEqual(result["accuracy_interpretation"], "reported_device_metadata_not_a_confidence_interval")
        self.assertFalse(result["place_identity_inferred"])

    def test_missing_accuracy_is_not_treated_as_zero(self):
        result = assess_proximity(
            distance_m=12, origin_accuracy_m=None, candidate_accuracy_m=5,
            search_radius_m=100,
        )
        self.assertEqual(result["proximity_class"], "nearby_accuracy_incomplete")
        self.assertIsNone(result["reported_accuracy_buffer_m"])

    def test_outside_radius(self):
        result = assess_proximity(
            distance_m=101, origin_accuracy_m=5, candidate_accuracy_m=5,
            search_radius_m=100,
        )
        self.assertEqual(result["proximity_class"], "outside_search_radius")

    def test_rejects_invalid_coordinate_and_boolean(self):
        for kwargs in (
            dict(from_latitude=91, from_longitude=0, to_latitude=0, to_longitude=0),
            dict(from_latitude=True, from_longitude=0, to_latitude=0, to_longitude=0),
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(GeospatialMeasurementError):
                measure_distance(**kwargs)

    def test_rejects_invalid_accuracy(self):
        with self.assertRaises(GeospatialMeasurementError):
            assess_proximity(
                distance_m=1, origin_accuracy_m=-1, candidate_accuracy_m=2,
                search_radius_m=10,
            )


if __name__ == "__main__":
    unittest.main()
