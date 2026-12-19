import unittest
from scripts.geometry_validation import GeometryValidationError, assess_polygon_topology


def square():
    return {"type": "Polygon", "coordinates": [[
        [36.0, -1.0], [36.1, -1.0], [36.1, -1.1],
        [36.0, -1.1], [36.0, -1.0]
    ]]}


class GeometryTopologyTests(unittest.TestCase):
    def test_valid_polygon_has_engine_provenance_and_no_promotion(self):
        report = assess_polygon_topology(square())
        self.assertTrue(report["valid"])
        self.assertEqual(report["engine"], "GEOS")
        self.assertTrue(report["engine_version"])
        self.assertEqual(report["crs"], "EPSG:4326")
        self.assertIsNone(report["metric_measurements"])
        self.assertFalse(report["repaired"])
        self.assertFalse(report["promoted"])

    def test_self_intersection_is_reported_not_repaired(self):
        geometry = {"type": "Polygon", "coordinates": [[
            [0, 0], [2, 2], [0, 2], [2, 0], [0, 0]
        ]]}
        report = assess_polygon_topology(geometry)
        self.assertFalse(report["valid"])
        self.assertTrue(report["reason"])
        self.assertFalse(report["repaired"])

    def test_hole_outside_shell_is_invalid(self):
        geometry = {"type": "Polygon", "coordinates": [
            [[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]],
            [[5, 5], [6, 5], [6, 6], [5, 6], [5, 5]]
        ]}
        self.assertFalse(assess_polygon_topology(geometry)["valid"])

    def test_multipolygon_component_count(self):
        first = square()["coordinates"]
        second = [[
            [37, -1], [37.1, -1], [37.1, -1.1], [37, -1.1], [37, -1]
        ]]
        report = assess_polygon_topology({"type": "MultiPolygon", "coordinates": [first, second]})
        self.assertTrue(report["valid"])
        self.assertEqual(report["component_count"], 2)

    def test_rejects_wrong_geometry_type(self):
        with self.assertRaises(GeometryValidationError):
            assess_polygon_topology({"type": "Point", "coordinates": [0, 0]})

    def test_coordinate_limit_is_enforced_before_engine(self):
        with self.assertRaisesRegex(GeometryValidationError, "limit"):
            assess_polygon_topology(square(), max_coordinates=4)

    def test_invalid_limit_rejected(self):
        with self.assertRaises(GeometryValidationError):
            assess_polygon_topology(square(), max_coordinates=True)


if __name__ == "__main__":
    unittest.main()
