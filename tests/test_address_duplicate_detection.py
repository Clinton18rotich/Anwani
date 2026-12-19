import unittest

from scripts.address_duplicate_detection import (
    DuplicateDetectionError, generate_duplicate_candidates,
)


def address(address_id, feature="residence", lat=-0.675, lon=35.35, accuracy=8):
    return {"address_id": address_id, "feature_type": feature, "latitude": lat,
            "longitude": lon, "horizontal_accuracy_m": accuracy}


class AddressDuplicateDetectionTests(unittest.TestCase):
    def test_nearby_same_type_is_priority_review_when_within_accuracy_buffer(self):
        result = generate_duplicate_candidates([
            address("ANW-00000001"), address("ANW-00000002", lon=35.35005)
        ])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["review_tier"], "priority_review")
        self.assertFalse(result[0]["automatic_merge"])

    def test_nearby_same_type_outside_accuracy_buffer_is_standard_review(self):
        result = generate_duplicate_candidates([
            address("ANW-00000001", accuracy=2),
            address("ANW-00000002", lon=35.3505, accuracy=2)
        ], search_radius_m=100)
        self.assertEqual(result[0]["review_tier"], "standard_review")

    def test_missing_accuracy_is_cautious_not_zero_accuracy(self):
        result = generate_duplicate_candidates([
            address("ANW-00000001", accuracy=None),
            address("ANW-00000002", accuracy=None, lon=35.35005)
        ])
        self.assertEqual(result[0]["review_tier"], "cautious_review")
        self.assertIn("horizontal_accuracy_incomplete", result[0]["reason_codes"])

    def test_different_addressable_feature_types_are_not_duplicates(self):
        result = generate_duplicate_candidates([
            address("ANW-00000001", "apartment_unit"),
            address("ANW-00000002", "building", lon=35.35001)
        ])
        self.assertEqual(result, [])

    def test_building_and_entrance_are_related_not_duplicates(self):
        result = generate_duplicate_candidates([
            address("ANW-00000001", "building"),
            address("ANW-00000002", "building_entrance", lon=35.35001)
        ])
        self.assertEqual(result[0]["candidate_type"], "possible_related_feature")
        self.assertEqual(result[0]["relationship_hint"], "possible_entrance_of")

    def test_far_apart_records_are_omitted(self):
        result = generate_duplicate_candidates([
            address("ANW-00000001"), address("ANW-00000002", lon=35.36)
        ])
        self.assertEqual(result, [])

    def test_output_never_contains_coordinates_or_accuracy(self):
        result = generate_duplicate_candidates([
            address("ANW-00000001"), address("ANW-00000002", lon=35.35005)
        ])
        for key in ("latitude", "longitude", "horizontal_accuracy_m"):
            self.assertNotIn(key, result[0])

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(DuplicateDetectionError):
            generate_duplicate_candidates([address("ANW-00000001"), address("ANW-00000001")])

    def test_invalid_coordinates_and_radius_rejected(self):
        with self.assertRaises(DuplicateDetectionError):
            generate_duplicate_candidates([address("ANW-00000001", lat=91)])
        with self.assertRaises(DuplicateDetectionError):
            generate_duplicate_candidates([], search_radius_m=1001)

    def test_unbounded_batch_rejected(self):
        with self.assertRaises(DuplicateDetectionError):
            generate_duplicate_candidates([address(f"ANW-{i:08d}") for i in range(5001)])


if __name__ == "__main__":
    unittest.main()
