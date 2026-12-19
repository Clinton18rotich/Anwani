import unittest

from scripts.position_observation import (
    PositionObservationError, validate_position_observation,
)


def observation(**changes):
    value = {
        "latitude": -0.675,
        "longitude": 35.35,
        "position_source": "multi_gnss",
        "observed_at": "2026-12-19T06:30:00Z",
        "horizontal_accuracy_m": 6.5,
        "fix_type": "autonomous",
        "satellites_used": 11,
    }
    value.update(changes)
    return value


class PositionObservationTests(unittest.TestCase):
    def test_valid_multi_gnss_observation_preserves_provenance(self):
        result = validate_position_observation(observation())
        self.assertEqual(result["position_source"], "multi_gnss")
        self.assertEqual(result["horizontal_accuracy_m"], 6.5)
        self.assertEqual(result["coordinate_reference_system"], "EPSG:4326")
        self.assertEqual(result["trust_status"], "device_or_client_reported_unverified")
        self.assertFalse(result["proves_physical_presence"])
        self.assertEqual(result["spoofing_assessment"], "not_performed")

    def test_altitude_requires_explicit_vertical_reference(self):
        with self.assertRaises(PositionObservationError) as error:
            validate_position_observation(observation(altitude_m=1700))
        self.assertEqual(error.exception.code, "ALTITUDE_REFERENCE_REQUIRED")
        result = validate_position_observation(observation(
            altitude_m=1700, altitude_reference="ellipsoidal", vertical_accuracy_m=12,
        ))
        self.assertEqual(result["altitude_reference"], "ellipsoidal")

    def test_network_source_cannot_claim_rtk_or_satellites(self):
        with self.assertRaises(PositionObservationError) as error:
            validate_position_observation(observation(
                position_source="wifi", fix_type="rtk_fixed", satellites_used=8,
            ))
        self.assertEqual(error.exception.code, "INCONSISTENT_POSITION_METADATA")

    def test_manual_pin_is_not_claimed_as_gnss(self):
        result = validate_position_observation(observation(
            position_source="manual_pin", fix_type="unknown", satellites_used=None,
        ))
        self.assertEqual(result["position_source"], "manual_pin")
        self.assertEqual(result["fix_type"], "unknown")

    def test_rejects_invalid_coordinates_and_accuracy(self):
        for changes, code in [
            ({"latitude": 91}, "INVALID_LATITUDE"),
            ({"longitude": float("nan")}, "INVALID_LONGITUDE"),
            ({"horizontal_accuracy_m": -1}, "INVALID_HORIZONTAL_ACCURACY_M"),
            ({"horizontal_accuracy_m": True}, "INVALID_HORIZONTAL_ACCURACY_M"),
        ]:
            with self.subTest(changes=changes):
                with self.assertRaises(PositionObservationError) as error:
                    validate_position_observation(observation(**changes))
                self.assertEqual(error.exception.code, code)

    def test_requires_timezone_aware_observation_time(self):
        with self.assertRaises(PositionObservationError) as error:
            validate_position_observation(observation(observed_at="2026-12-19T06:30:00"))
        self.assertEqual(error.exception.code, "TIMEZONE_REQUIRED")

    def test_rejects_boolean_satellite_count_and_bad_bearing(self):
        with self.assertRaises(PositionObservationError) as error:
            validate_position_observation(observation(satellites_used=True))
        self.assertEqual(error.exception.code, "INVALID_SATELLITES_USED")
        with self.assertRaises(PositionObservationError) as error:
            validate_position_observation(observation(bearing_deg=361))
        self.assertEqual(error.exception.code, "INVALID_BEARING_DEG")

    def test_altitude_metadata_cannot_exist_without_altitude(self):
        with self.assertRaises(PositionObservationError) as error:
            validate_position_observation(observation(vertical_accuracy_m=4))
        self.assertEqual(error.exception.code, "ALTITUDE_METADATA_WITHOUT_ALTITUDE")


if __name__ == "__main__":
    unittest.main()
