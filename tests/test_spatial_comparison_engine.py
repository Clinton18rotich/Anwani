import unittest
from scripts.spatial_comparison_engine import SpatialComparisonError, compare_boundaries


def square(x=36.0, y=-1.0, width=0.01):
    return {"type": "Polygon", "coordinates": [[
        [x, y], [x + width, y], [x + width, y + width],
        [x, y + width], [x, y]
    ]]}


class SpatialComparisonEngineTests(unittest.TestCase):
    def test_identical_boundaries_have_full_overlap(self):
        geometry = square()
        result = compare_boundaries(geometry, geometry, projected_crs="EPSG:32737")
        self.assertAlmostEqual(result["intersection_over_union"], 1.0, places=10)
        self.assertAlmostEqual(result["left_coverage_ratio"], 1.0, places=10)
        self.assertAlmostEqual(result["right_coverage_ratio"], 1.0, places=10)
        self.assertAlmostEqual(result["boundary_hausdorff_distance_m"], 0.0, places=6)
        self.assertEqual(result["status"], "spatial_evidence_only")
        self.assertIsNone(result["identity_decision"])
        self.assertFalse(result["records_merged"])
        self.assertFalse(result["candidate_promoted"])

    def test_partial_overlap_reports_asymmetric_coverage(self):
        left, right = square(), square(x=36.005)
        result = compare_boundaries(left, right, projected_crs="EPSG:32737")
        self.assertGreater(result["intersection_over_union"], 0)
        self.assertLess(result["intersection_over_union"], 1)
        self.assertNotEqual(result["left_coverage_ratio"], result["right_coverage_ratio"])
        self.assertGreater(result["boundary_hausdorff_distance_m"], 0)

    def test_disjoint_polygons_have_zero_intersection(self):
        result = compare_boundaries(square(), square(x=37.0), projected_crs="EPSG:32737")
        self.assertEqual(result["intersection_area_m2"], 0)
        self.assertEqual(result["intersection_over_union"], 0)

    def test_invalid_topology_rejected(self):
        bowtie = {"type": "Polygon", "coordinates": [[
            [36, -1], [36.1, -0.9], [36, -0.9], [36.1, -1], [36, -1]
        ]]}
        with self.assertRaises(SpatialComparisonError):
            compare_boundaries(bowtie, square(), projected_crs="EPSG:32737")

    def test_unapproved_crs_rejected(self):
        with self.assertRaises(SpatialComparisonError):
            compare_boundaries(square(), square(), projected_crs="EPSG:4326")

    def test_invalid_coordinate_limit_rejected(self):
        with self.assertRaises(SpatialComparisonError):
            compare_boundaries(square(), square(), projected_crs="EPSG:32737", max_coordinates=True)


if __name__ == "__main__":
    unittest.main()
