import unittest

from scripts.validate_bomet_subward_staging import BometStagingError, validate


class BometSubwardStagingValidationTests(unittest.TestCase):
    def test_repository_staging_snapshots_reconcile(self):
        result = validate()
        self.assertEqual(result["historical_2021_candidates"], 80)
        self.assertEqual(result["2026_base_candidates"], 182)
        self.assertEqual(result["2026_additional_candidates"], 4)
        self.assertEqual(result["combined_2026_recruitment_posts_if_additive"], 186)
        self.assertEqual(result["permanent_ids_assigned"], 0)
        self.assertEqual(result["boundary_geometries_invented"], 0)
        self.assertEqual(result["status"], "valid")


if __name__ == "__main__":
    unittest.main()
