import unittest
from datetime import datetime, timedelta, timezone

from scripts.address_disclosure_service import AddressDisclosureService, DisclosureError


NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


class IdempotencyConflict(Exception):
    code = "IDEMPOTENCY_CONFLICT"


class FakeGrantRepository:
    def __init__(self):
        self.grants = {}
        self.keys = {}
        self.events = []

    def create_grant(self, grant):
        key = (grant["client_id"], grant["idempotency_key"])
        if key in self.keys:
            existing = self.keys[key]
            if existing["request_sha256"] != grant["request_sha256"]:
                raise IdempotencyConflict()
            return existing["grant_id"]
        self.grants[grant["grant_id"]] = dict(grant)
        self.keys[key] = dict(grant)
        return grant["grant_id"]

    def get_grant(self, grant_id):
        grant = self.grants.get(grant_id)
        if not grant:
            return None
        result = dict(grant)
        result["revoked_at"] = next((
            event["occurred_at"] for event in self.events
            if event["grant_id"] == grant_id and event["event_type"] == "revoked"
        ), None)
        return result

    def authorize_access(self, *, grant_id, client_id, shipment_reference,
                         participant_ref, participant_role, purpose, fields,
                         actor_principal_ref, now):
        grant = self.get_grant(grant_id)
        if not grant:
            raise ValueError("DISCLOSURE_NOT_FOUND")
        if (grant["client_id"] != client_id or grant["shipment_reference"] != shipment_reference
                or grant["participant_ref"] != participant_ref
                or grant["participant_role"] != participant_role or grant["purpose"] != purpose):
            raise ValueError("DISCLOSURE_SCOPE_MISMATCH")
        if grant["revoked_at"] is not None:
            raise ValueError("DISCLOSURE_REVOKED")
        if grant["expires_at"] <= now:
            raise ValueError("DISCLOSURE_EXPIRED")
        if not fields or any(field not in grant["fields"] for field in fields):
            raise ValueError("FIELD_NOT_PERMITTED")
        self.append_event({
            "event_id": "access-" + grant_id, "grant_id": grant_id,
            "event_type": "accessed", "actor_principal_ref": actor_principal_ref,
            "reason_code": None, "occurred_at": now, "request_reference": None,
        })
        return grant

    def revoke_grant(self, *, grant_id, actor_principal_ref, reason_code, now):
        grant = self.get_grant(grant_id)
        if not grant:
            raise ValueError("DISCLOSURE_NOT_FOUND")
        if actor_principal_ref not in {grant["granted_by_principal_ref"], grant["participant_ref"]}:
            raise ValueError("DISCLOSURE_SCOPE_MISMATCH")
        if grant["revoked_at"] is not None:
            return False
        self.append_event({
            "event_id": "revoke-" + grant_id, "grant_id": grant_id,
            "event_type": "revoked", "actor_principal_ref": actor_principal_ref,
            "reason_code": reason_code, "occurred_at": now, "request_reference": None,
        })
        return True

    def append_event(self, event):
        if event["event_type"] == "revoked" and any(
            item["grant_id"] == event["grant_id"] and item["event_type"] == "revoked"
            for item in self.events
        ):
            raise ValueError("duplicate revocation")
        self.events.append(dict(event))


class AddressDisclosureServiceTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeGrantRepository()
        self.consent_bindings = []
        self.read_calls = []
        self.service = AddressDisclosureService(
            grant_repository=self.repository,
            consent_verifier=self.verify_consent,
            actor_authorizer=lambda context: context["actor_principal_ref"] in {
                "driver:1", "user:recipient-1"
            },
            private_field_reader=self.read_fields,
            clock=lambda: NOW,
        )

    def verify_consent(self, assertion, binding):
        self.consent_bindings.append((assertion, dict(binding)))
        if assertion != "signed-consent-token":
            return False
        return {
            "evidence_ref": "consent-evidence:abc123",
            "binding": dict(binding),
            "principal_ref": "user:recipient-1",
        }

    def read_fields(self, **kwargs):
        self.read_calls.append(kwargs)
        return {"precise_point": {"lat": -1.2, "lon": 35.3}}

    def issue(self, **overrides):
        values = {
            "client_id": "chukua",
            "address_id": "ANW-PLACE-001",
            "address_version": 3,
            "shipment_reference": "CHU-SHIP-100",
            "participant_ref": "user:recipient-1",
            "participant_role": "recipient",
            "purpose": "parcel_delivery",
            "fields": ["precise_point"],
            "consent_assertion": "signed-consent-token",
            "granted_by_principal_ref": "user:recipient-1",
            "expires_at": NOW + timedelta(hours=2),
            "idempotency_key": "disclosure-req-001",
        }
        values.update(overrides)
        return self.service.issue(**values)

    def test_revoke_requires_authorised_actor(self):
        grant = self.issue()
        with self.assertRaises(DisclosureError) as caught:
            self.service.revoke(
                grant_id=grant["grant_id"], actor_principal_ref="unrelated-user:9",
                reason_code="CONSENT_WITHDRAWN",
            )
        self.assertEqual(caught.exception.code, "ACTOR_NOT_AUTHORISED")
        self.assertIsNone(self.repository.get_grant(grant["grant_id"])["revoked_at"])

    def test_issue_binds_consent_to_exact_address_shipment_participant_and_fields(self):
        result = self.issue()
        self.assertEqual(result["address_id"], "ANW-PLACE-001")
        self.assertEqual(result["address_version"], 3)
        self.assertEqual(result["shipment_reference"], "CHU-SHIP-100")
        self.assertEqual(self.consent_bindings[0][1]["fields"], ["precise_point"])
        grant = self.repository.grants[result["grant_id"]]
        self.assertEqual(grant["consent_evidence_ref"], "consent-evidence:abc123")

    def test_same_idempotency_key_returns_original_grant_and_changed_request_conflicts(self):
        first = self.issue()
        retry = self.issue()
        self.assertEqual(first["grant_id"], retry["grant_id"])
        self.assertEqual(len(self.repository.grants), 1)
        with self.assertRaises(DisclosureError) as caught:
            self.issue(fields=["access_path"])
        self.assertEqual(caught.exception.code, "IDEMPOTENCY_CONFLICT")

    def test_unverified_or_scope_mismatched_consent_never_creates_grant(self):
        with self.assertRaises(DisclosureError) as caught:
            self.issue(consent_assertion="unsigned")
        self.assertEqual(caught.exception.code, "CONSENT_SCOPE_MISMATCH")
        self.assertEqual(self.repository.grants, {})

    def test_private_fields_cannot_be_requested_through_unknown_names(self):
        with self.assertRaises(DisclosureError) as caught:
            self.issue(fields=["precise_point", "recipient_phone"])
        self.assertEqual(caught.exception.code, "FIELD_NOT_PERMITTED")
        self.assertEqual(self.repository.grants, {})

    def test_expiry_is_bounded_and_must_be_in_future(self):
        with self.assertRaises(DisclosureError):
            self.issue(expires_at=NOW + timedelta(days=2))
        with self.assertRaises(DisclosureError):
            self.issue(expires_at=NOW)

    def test_read_requires_exact_grant_binding_and_audits_access_without_payload(self):
        grant = self.issue()
        with self.assertRaises(DisclosureError) as caught:
            self.service.read(
                grant_id=grant["grant_id"], client_id="other-platform",
                shipment_reference="CHU-SHIP-100", participant_ref="user:recipient-1",
                participant_role="recipient", purpose="parcel_delivery",
                fields=["precise_point"], actor_principal_ref="driver:1",
            )
        self.assertEqual(caught.exception.code, "DISCLOSURE_SCOPE_MISMATCH")
        self.assertEqual(self.read_calls, [])

        result = self.service.read(
            grant_id=grant["grant_id"], client_id="chukua",
            shipment_reference="CHU-SHIP-100", participant_ref="user:recipient-1",
            participant_role="recipient", purpose="parcel_delivery",
            fields=["precise_point"], actor_principal_ref="driver:1",
        )
        self.assertEqual(result["precise_point"]["lat"], -1.2)
        self.assertEqual(len(self.repository.events), 1)
        self.assertEqual(self.repository.events[0]["event_type"], "accessed")
        self.assertNotIn("lat", str(self.repository.events[0]))

    def test_read_rejects_unknown_duplicate_and_non_list_fields_before_repository_access(self):
        grant = self.issue()
        for fields in (["recipient_phone"], ["precise_point", "precise_point"], "precise_point"):
            with self.assertRaises(DisclosureError) as caught:
                self.service.read(
                    grant_id=grant["grant_id"], client_id="chukua",
                    shipment_reference="CHU-SHIP-100", participant_ref="user:recipient-1",
                    participant_role="recipient", purpose="parcel_delivery",
                    fields=fields, actor_principal_ref="driver:1",
                )
            self.assertEqual(caught.exception.code, "FIELD_NOT_PERMITTED")
        self.assertEqual(self.read_calls, [])
        self.assertEqual(
            [event["event_type"] for event in self.repository.events],
            [],
        )

    def test_read_rejects_actor_without_trusted_shipment_participant_authorisation(self):
        grant = self.issue()
        with self.assertRaises(DisclosureError) as caught:
            self.service.read(
                grant_id=grant["grant_id"], client_id="chukua",
                shipment_reference="CHU-SHIP-100", participant_ref="user:recipient-1",
                participant_role="recipient", purpose="parcel_delivery",
                fields=["precise_point"], actor_principal_ref="unrelated-user:9",
            )
        self.assertEqual(caught.exception.code, "ACTOR_NOT_AUTHORISED")
        self.assertEqual(self.read_calls, [])

    def test_consent_verifier_must_return_exact_binding_and_grantor(self):
        self.service.verify_consent = lambda assertion, binding: {
            "evidence_ref": "consent-evidence:wrong-scope",
            "binding": {**binding, "shipment_reference": "CHU-SHIP-OTHER"},
            "principal_ref": "user:recipient-1",
        }
        with self.assertRaises(DisclosureError) as caught:
            self.issue()
        self.assertEqual(caught.exception.code, "CONSENT_SCOPE_MISMATCH")
        self.assertEqual(self.repository.grants, {})

    def test_grantor_cannot_be_asserted_by_api_caller(self):
        with self.assertRaises(DisclosureError) as caught:
            self.issue(granted_by_principal_ref="user:attacker")
        self.assertEqual(caught.exception.code, "CONSENT_PRINCIPAL_MISMATCH")
        self.assertEqual(self.repository.grants, {})

    def test_private_field_reader_cannot_return_unrequested_fields(self):
        grant = self.issue()
        self.service.read_private_fields = lambda **kwargs: {
            "precise_point": {"lat": -1.2, "lon": 35.3},
            "recipient_phone": "+254700000000",
        }
        with self.assertRaises(DisclosureError) as caught:
            self.service.read(
                grant_id=grant["grant_id"], client_id="chukua",
                shipment_reference="CHU-SHIP-100", participant_ref="user:recipient-1",
                participant_role="recipient", purpose="parcel_delivery",
                fields=["precise_point"], actor_principal_ref="driver:1",
            )
        self.assertEqual(caught.exception.code, "PRIVATE_DATA_UNAVAILABLE")

    def test_read_cannot_expand_field_set_or_change_purpose(self):
        grant = self.issue()
        with self.assertRaises(DisclosureError) as caught:
            self.service.read(
                grant_id=grant["grant_id"], client_id="chukua",
                shipment_reference="CHU-SHIP-100", participant_ref="user:recipient-1",
                participant_role="recipient", purpose="service_visit",
                fields=["access_instructions"], actor_principal_ref="driver:1",
            )
        self.assertEqual(caught.exception.code, "DISCLOSURE_SCOPE_MISMATCH")
        self.assertEqual(self.read_calls, [])

    def test_revocation_blocks_all_later_reads_and_is_append_only(self):
        grant = self.issue()
        revoked = self.service.revoke(
            grant_id=grant["grant_id"],
            actor_principal_ref="user:recipient-1",
            reason_code="CONSENT_WITHDRAWN",
        )
        self.assertEqual(revoked["status"], "revoked")
        with self.assertRaises(DisclosureError) as caught:
            self.service.read(
                grant_id=grant["grant_id"], client_id="chukua",
                shipment_reference="CHU-SHIP-100", participant_ref="user:recipient-1",
                participant_role="recipient", purpose="parcel_delivery",
                fields=["precise_point"], actor_principal_ref="driver:1",
            )
        self.assertEqual(caught.exception.code, "DISCLOSURE_REVOKED")
        self.assertEqual(len(self.repository.events), 1)

    def test_only_grantor_or_bound_participant_can_revoke(self):
        grant = self.issue()
        with self.assertRaises(DisclosureError) as caught:
            self.service.revoke(
                grant_id=grant["grant_id"], actor_principal_ref="random:user",
                reason_code="REQUESTED",
            )
        self.assertEqual(caught.exception.code, "DISCLOSURE_SCOPE_MISMATCH")
        self.assertEqual(self.repository.events, [])

    def test_expired_grant_cannot_be_read(self):
        grant = self.issue()
        self.service.clock = lambda: NOW + timedelta(hours=3)
        with self.assertRaises(DisclosureError) as caught:
            self.service.read(
                grant_id=grant["grant_id"], client_id="chukua",
                shipment_reference="CHU-SHIP-100", participant_ref="user:recipient-1",
                participant_role="recipient", purpose="parcel_delivery",
                fields=["precise_point"], actor_principal_ref="driver:1",
            )
        self.assertEqual(caught.exception.code, "DISCLOSURE_EXPIRED")
        self.assertEqual(self.read_calls, [])


if __name__ == "__main__":
    unittest.main()
