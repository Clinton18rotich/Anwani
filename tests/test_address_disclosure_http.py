import unittest
from datetime import datetime, timezone
from unittest.mock import Mock

from scripts.address_disclosure_http import AddressDisclosureHttpHandlers
from scripts.address_disclosure_service import DisclosureError


class AddressDisclosureHttpHandlersTests(unittest.TestCase):
    def setUp(self):
        self.service = Mock()
        self.service.issue.return_value = {"grant_id": "grant-1"}
        self.service.read.return_value = {"precise_point": {"lat": -1.0, "lon": 35.0}}
        self.service.revoke.return_value = {"grant_id": "grant-1", "status": "revoked"}
        self.auth_calls = []
        self.handlers = AddressDisclosureHttpHandlers(
            service=self.service,
            client_authenticator=lambda headers: "chukua",
            actor_authenticator=self.authenticate_actor,
        )

    def authenticate_actor(self, headers, client_id, action):
        self.auth_calls.append((client_id, action))
        if headers.get("X-Actor-Token") != "signed-actor-token":
            raise ValueError("invalid actor token")
        return "user:recipient-1"

    def test_create_uses_authenticated_client_and_actor_not_body_identity(self):
        result = self.handlers.create_grant(
            headers={"X-Actor-Token": "signed-actor-token", "Idempotency-Key": "req-1"},
            body={
                "address_id": "ANW-1", "address_version": 2,
                "shipment_reference": "CHU-1", "participant_ref": "user:recipient-1",
                "participant_role": "recipient", "purpose": "parcel_delivery",
                "fields": ["precise_point"], "consent_assertion": "signed-consent",
                "expires_at": datetime(2026, 12, 21, tzinfo=timezone.utc),
            },
        )
        self.assertEqual(result["status"], 201)
        kwargs = self.service.issue.call_args.kwargs
        self.assertEqual(kwargs["client_id"], "chukua")
        self.assertEqual(kwargs["granted_by_principal_ref"], "user:recipient-1")
        self.assertEqual(kwargs["idempotency_key"], "req-1")

    def test_create_rejects_missing_idempotency_key(self):
        result = self.handlers.create_grant(
            headers={"X-Actor-Token": "signed-actor-token"},
            body={
                "address_id": "ANW-1", "address_version": 2,
                "shipment_reference": "CHU-1", "participant_ref": "user:recipient-1",
                "participant_role": "recipient", "purpose": "parcel_delivery",
                "fields": ["precise_point"], "consent_assertion": "signed-consent",
                "expires_at": "2026-12-21T00:00:00Z",
            },
        )
        self.assertEqual(result["status"], 400)
        self.assertEqual(result["body"]["error"]["code"], "IDEMPOTENCY_KEY_REQUIRED")
        self.service.issue.assert_not_called()

    def test_actor_authentication_is_mandatory_for_reads(self):
        result = self.handlers.read_location(
            headers={}, body={
                "grant_id": "grant-1", "shipment_reference": "CHU-1",
                "participant_ref": "user:recipient-1", "participant_role": "recipient",
                "purpose": "parcel_delivery", "fields": ["precise_point"],
            },
        )
        self.assertEqual(result["status"], 401)
        self.service.read.assert_not_called()

    def test_revoke_identity_comes_from_actor_authenticator(self):
        result = self.handlers.revoke_grant(
            headers={"X-Actor-Token": "signed-actor-token"},
            body={"grant_id": "grant-1", "reason_code": "CONSENT_WITHDRAWN"},
        )
        self.assertEqual(result["status"], 200)
        self.assertEqual(
            self.service.revoke.call_args.kwargs["actor_principal_ref"],
            "user:recipient-1",
        )

    def test_body_cannot_override_authenticated_client_or_actor(self):
        result = self.handlers.create_grant(
            headers={"X-Actor-Token": "signed-actor-token", "Idempotency-Key": "req-1"},
            body={
                "client_id": "attacker", "granted_by_principal_ref": "attacker",
                "address_id": "ANW-1", "address_version": 2,
                "shipment_reference": "CHU-1", "participant_ref": "user:recipient-1",
                "participant_role": "recipient", "purpose": "parcel_delivery",
                "fields": ["precise_point"], "consent_assertion": "signed-consent",
                "expires_at": "2026-12-21T00:00:00Z",
            },
        )
        self.assertEqual(result["status"], 400)
        self.service.issue.assert_not_called()

    def test_authenticated_client_is_rate_limited(self):
        current = [0.0]
        self.handlers = AddressDisclosureHttpHandlers(
            service=self.service,
            client_authenticator=lambda headers: "chukua",
            actor_authenticator=lambda headers, client_id, action: "user:recipient-1",
            requests_per_minute=1, clock=lambda: current[0],
        )
        first = self.handlers.read_location(
            headers={}, body={
                "grant_id": "grant-1", "shipment_reference": "CHU-1",
                "participant_ref": "user:recipient-1", "participant_role": "recipient",
                "purpose": "parcel_delivery", "fields": ["precise_point"],
            },
        )
        second = self.handlers.read_location(
            headers={}, body={
                "grant_id": "grant-1", "shipment_reference": "CHU-1",
                "participant_ref": "user:recipient-1", "participant_role": "recipient",
                "purpose": "parcel_delivery", "fields": ["precise_point"],
            },
        )
        self.assertEqual(first["status"], 200)
        self.assertEqual(second["status"], 429)
        self.assertEqual(second["body"]["error"]["code"], "RATE_LIMITED")

    def test_service_errors_are_sanitised(self):
        self.service.read.side_effect = DisclosureError("DISCLOSURE_EXPIRED", 403)
        result = self.handlers.read_location(
            headers={"X-Actor-Token": "signed-actor-token"},
            body={
                "grant_id": "grant-1", "shipment_reference": "CHU-1",
                "participant_ref": "user:recipient-1", "participant_role": "recipient",
                "purpose": "parcel_delivery", "fields": ["precise_point"],
            },
        )
        self.assertEqual(result["status"], 403)
        self.assertEqual(result["body"], {"error": {"code": "DISCLOSURE_EXPIRED"}})


if __name__ == "__main__":
    unittest.main()
