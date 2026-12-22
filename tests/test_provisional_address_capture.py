import unittest
from datetime import datetime, timezone

from scripts.provisional_address_capture import (
    AddressCaptureError, ProvisionalAddressCaptureService, validate_address_capture,
)


def payload(**changes):
    value = {
        "feature_type": "residence", "capture_method": "device_gps",
        "latitude": -0.675, "longitude": 35.35, "horizontal_accuracy_m": 8.5,
        "captured_at": "2026-12-19T06:30:00Z", "entrance_confirmed": False,
        "landmark_text": "Near the water tank", "consent_record_ref": "CONSENT-001",
    }
    value.update(changes)
    return value


class Repository:
    def __init__(self):
        self.records = []
    def create_address_with_event(self, record, event_type, actor):
        self.records.append((record, event_type, actor))


class ProvisionalAddressCaptureTests(unittest.TestCase):
    def setUp(self):
        self.repo = Repository()
        self.service = ProvisionalAddressCaptureService(
            self.repo, lambda: "ANW-12345678ABCDEF",
            lambda principal, consent, purpose: (
                principal == "user:1" and consent == "CONSENT-001" and purpose == "address_registration"
            ),
            clock=lambda: datetime(2026, 12, 19, 6, 31, tzinfo=timezone.utc),
        )

    def test_device_gps_creates_private_provisional_record(self):
        result = self.service.create("user:1", payload())
        self.assertEqual(result["verification_status"], "device_location_captured")
        self.assertEqual(result["privacy_class"], "private_residential")
        self.assertFalse(result["independently_verified"])
        record, event, actor = self.repo.records[0]
        self.assertEqual(event, "created")
        self.assertEqual(actor, "user:1")
        self.assertEqual(record["horizontal_accuracy_m"], 8.5)

    def test_manual_pin_is_provisional_and_has_no_device_timestamp_requirement(self):
        result = validate_address_capture(payload(
            capture_method="manual_pin", captured_at="2026-12-19T06:30:00+03:00"
        ))
        self.assertEqual(result["verification_status"], "provisional")
        self.assertEqual(result["capture_method"], "manual_pin")

    def test_manual_description_does_not_accept_fake_coordinates(self):
        result = validate_address_capture(payload(
            capture_method="manual_description", latitude=None, longitude=None,
            horizontal_accuracy_m=None, captured_at=None, entrance_confirmed=False
        ))
        self.assertIsNone(result["latitude"])
        with self.assertRaisesRegex(AddressCaptureError, "fabricated coordinates"):
            validate_address_capture(payload(capture_method="manual_description"))

    def test_naive_timestamp_rejected(self):
        with self.assertRaisesRegex(AddressCaptureError, "timezone"):
            validate_address_capture(payload(captured_at="2026-12-19T06:30:00"))

    def test_invalid_coordinate_and_accuracy_rejected(self):
        for changes, code in [
            ({"latitude": 91}, "INVALID_LATITUDE"),
            ({"longitude": float("nan")}, "INVALID_LONGITUDE"),
            ({"horizontal_accuracy_m": -1}, "INVALID_ACCURACY"),
            ({"horizontal_accuracy_m": True}, "INVALID_ACCURACY"),
        ]:
            with self.subTest(code=code), self.assertRaises(AddressCaptureError) as error:
                validate_address_capture(payload(**changes))
            self.assertEqual(error.exception.code, code)

    def test_consent_is_mandatory_and_independently_checked(self):
        with self.assertRaises(AddressCaptureError) as error:
            self.service.create("user:1", payload(consent_record_ref="OTHER"))
        self.assertEqual(error.exception.code, "CONSENT_NOT_CONFIRMED")
        self.assertEqual(self.repo.records, [])

    def test_missing_submitter_rejected(self):
        with self.assertRaisesRegex(AddressCaptureError, "authenticated"):
            self.service.create("", payload())

    def test_entrance_confirmation_requires_a_pin(self):
        with self.assertRaises(AddressCaptureError) as error:
            validate_address_capture(payload(
                capture_method="manual_description", latitude=None, longitude=None,
                horizontal_accuracy_m=None, captured_at=None, entrance_confirmed=True
            ))
        self.assertEqual(error.exception.code, "ENTRANCE_LOCATION_REQUIRED")

    def test_repository_must_support_atomic_address_and_audit_creation(self):
        with self.assertRaises(AddressCaptureError) as error:
            ProvisionalAddressCaptureService(
                None, lambda: "ANW-12345678ABCDEF", lambda *args: True
            )
        self.assertEqual(error.exception.code, "INVALID_CONFIGURATION")
        with self.assertRaises(AddressCaptureError) as error:
            ProvisionalAddressCaptureService(
                object(), lambda: "ANW-12345678ABCDEF", lambda *args: True
            )
        self.assertEqual(error.exception.code, "INVALID_CONFIGURATION")

    def test_invalid_issued_id_fails_closed(self):
        service = ProvisionalAddressCaptureService(
            self.repo, lambda: "NOT-AN-ANWANI-ID", lambda *args: True
        )
        with self.assertRaises(AddressCaptureError) as error:
            service.create("user:1", payload())
        self.assertEqual(error.exception.code, "INVALID_ISSUED_ID")
        self.assertEqual(self.repo.records, [])

    def test_malformed_unhashable_fields_return_domain_errors(self):
        for changes, code in [
            ({"feature_type": []}, "INVALID_FEATURE_TYPE"),
            ({"capture_method": {}}, "INVALID_CAPTURE_METHOD"),
            ({"latitude": 10 ** 1000}, "INVALID_LATITUDE"),
        ]:
            with self.subTest(code=code), self.assertRaises(AddressCaptureError) as error:
                validate_address_capture(payload(**changes))
            self.assertEqual(error.exception.code, code)

    def test_invalid_feature_type_rejected(self):
        with self.assertRaises(AddressCaptureError) as error:
            validate_address_capture(payload(feature_type="title_deed"))
        self.assertEqual(error.exception.code, "INVALID_FEATURE_TYPE")

    def test_manual_description_can_register_without_device_location(self):
        result = self.service.create("user:1", payload(
            capture_method="manual_description", latitude=None, longitude=None,
            horizontal_accuracy_m=None, captured_at=None, landmark_text="Behind school"
        ))
        self.assertEqual(result["verification_status"], "provisional")
        self.assertEqual(result["capture_method"], "manual_description")


if __name__ == "__main__":
    unittest.main()
