import unittest
from datetime import datetime, timezone

from scripts.address_registration_workflow import (
    AddressRegistrationWorkflow, AddressRegistrationWorkflowError,
)
from scripts.provisional_address_capture import ProvisionalAddressCaptureService


def payload(**changes):
    value = {
        "feature_type": "residence",
        "capture_method": "device_gps",
        "latitude": -0.675,
        "longitude": 35.35,
        "horizontal_accuracy_m": 8,
        "captured_at": "2026-12-19T06:30:00Z",
        "entrance_confirmed": False,
        "consent_record_ref": "CONSENT-1",
    }
    value.update(changes)
    return value


class Repository:
    def __init__(self, nearby=None):
        self.nearby = nearby or []
        self.records = []
        self.calls = []

    def find_nearby_addresses(self, principal, lat, lon, radius, limit):
        self.calls.append((principal, lat, lon, radius, limit))
        return self.nearby

    def create_address_with_event(self, record, event_type, actor):
        self.records.append((record, event_type, actor))


class AddressRegistrationWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.repo = Repository()
        self.service = ProvisionalAddressCaptureService(
            self.repo,
            lambda: "ANW-12345678ABCDEF",
            lambda principal, consent, purpose: (
                principal == "user:1" and consent == "CONSENT-1"
                and purpose in {"address_registration", "address_discovery"}
            ),
            clock=lambda: datetime(2026, 12, 19, 6, 31, tzinfo=timezone.utc),
        )
        self.workflow = AddressRegistrationWorkflow(self.service, self.repo)

    def test_preview_uses_bounded_repository_lookup_and_returns_safe_match(self):
        self.repo.nearby = [{
            "address_id": "ANW-00000001",
            "feature_type": "residence",
            "latitude": -0.675,
            "longitude": 35.35005,
            "horizontal_accuracy_m": 8,
            "landmark_text": "Private family home",
        }]
        result = self.workflow.preview("user:1", payload())
        self.assertEqual(result["discovery_status"], "completed")
        self.assertFalse(result["coverage_complete"])
        self.assertEqual(len(result["possible_matches"]), 1)
        match = result["possible_matches"][0]
        self.assertEqual(match["address_id"], "ANW-00000001")
        self.assertEqual(match["review_tier"], "priority_review")
        self.assertNotIn("latitude", match)
        self.assertNotIn("landmark_text", match)
        self.assertEqual(self.repo.calls[0][0], "user:1")
        self.assertEqual(self.repo.calls[0][-1], 250)

    def test_discovery_consent_is_separate_from_registration_consent(self):
        service = ProvisionalAddressCaptureService(
            self.repo, lambda: "ANW-12345678ABCDEF",
            lambda principal, consent, purpose: purpose == "address_registration",
        )
        workflow = AddressRegistrationWorkflow(service, self.repo)
        with self.assertRaises(AddressRegistrationWorkflowError) as error:
            workflow.preview("user:1", payload())
        self.assertEqual(error.exception.code, "DISCOVERY_CONSENT_NOT_CONFIRMED")
        self.assertEqual(self.repo.calls, [])

    def test_manual_description_can_proceed_without_spatial_lookup(self):
        result = self.workflow.preview("user:1", payload(
            capture_method="manual_description",
            latitude=None, longitude=None, horizontal_accuracy_m=None,
            captured_at=None,
        ))
        self.assertEqual(result["discovery_status"], "not_spatially_resolved")
        self.assertFalse(result["search_performed"])
        self.assertTrue(result["registration_allowed"])
        self.assertEqual(self.repo.calls, [])

    def test_registration_returns_preview_until_explicit_confirmation(self):
        result = self.workflow.register("user:1", payload())
        self.assertEqual(result["registration_status"], "confirmation_required")
        self.assertIsNone(result["address"])
        self.assertEqual(result["preview"]["discovery_status"], "completed")
        self.assertEqual(self.repo.records, [])

    def test_manual_description_needs_no_spatial_discovery_consent(self):
        service = ProvisionalAddressCaptureService(
            self.repo, lambda: "ANW-12345678ABCDEF",
            lambda principal, consent, purpose: purpose == "address_registration",
        )
        workflow = AddressRegistrationWorkflow(service, self.repo)
        result = workflow.register("user:1", payload(
            capture_method="manual_description",
            latitude=None, longitude=None, horizontal_accuracy_m=None,
            captured_at=None,
        ), confirm_new_address=True)
        self.assertEqual(result["discovery_status"], "not_spatially_resolved")
        self.assertEqual(len(self.repo.records), 1)
        self.assertEqual(self.repo.calls, [])

    def test_explicit_confirmation_creates_provisional_address(self):
        result = self.workflow.register("user:1", payload(), confirm_new_address=True)
        self.assertEqual(result["address_id"], "ANW-12345678ABCDEF")
        self.assertTrue(result["duplicate_review_acknowledged"])
        self.assertEqual(result["possible_match_count"], 0)
        self.assertEqual(len(self.repo.records), 1)

    def test_possible_match_does_not_block_but_requires_acknowledgement(self):
        self.repo.nearby = [{
            "address_id": "ANW-00000001", "feature_type": "residence",
            "latitude": -0.675, "longitude": 35.35005,
            "horizontal_accuracy_m": 8,
        }]
        preview = self.workflow.register("user:1", payload())
        self.assertEqual(preview["registration_status"], "confirmation_required")
        self.assertEqual(len(preview["preview"]["possible_matches"]), 1)
        self.assertEqual(len(self.repo.records), 0)
        result = self.workflow.register("user:1", payload(), confirm_new_address=True)
        self.assertEqual(result["possible_match_count"], 1)
        self.assertEqual(len(self.repo.records), 1)

    def test_invalid_repository_result_fails_closed(self):
        self.repo.nearby = [None]
        with self.assertRaises(AddressRegistrationWorkflowError) as error:
            self.workflow.preview("user:1", payload())
        self.assertEqual(error.exception.code, "DISCOVERY_DATA_INVALID")

    def test_repository_cannot_return_unbounded_result_set(self):
        self.repo.nearby = [{}] * 251
        with self.assertRaises(AddressRegistrationWorkflowError) as error:
            self.workflow.preview("user:1", payload())
        self.assertEqual(error.exception.code, "DISCOVERY_RESULT_LIMIT")

    def test_invalid_acknowledgement_type_rejected(self):
        with self.assertRaises(AddressRegistrationWorkflowError) as error:
            self.workflow.register("user:1", payload(), confirm_new_address="yes")
        self.assertEqual(error.exception.code, "INVALID_DUPLICATE_ACKNOWLEDGEMENT")


if __name__ == "__main__":
    unittest.main()
