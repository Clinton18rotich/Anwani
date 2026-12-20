"""Purpose-bound, fail-closed address disclosure domain service.

Persistence, consent verification and private-field decryption are injected. This
module deliberately does not provide a default verifier or plaintext storage.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4
import re
import hashlib
import json


ALLOWED_PURPOSES = frozenset({"parcel_delivery", "service_visit", "emergency_response"})
ALLOWED_ROLES = frozenset({"requester", "sender", "recipient", "driver", "service_provider"})
ALLOWED_FIELDS = frozenset({
    "precise_point", "entrance_geometry", "access_path", "access_instructions",
})
MAX_GRANT_HOURS = 24


class DisclosureError(Exception):
    def __init__(self, code: str, status: int = 400):
        super().__init__(code)
        self.code = code
        self.status = status


class AddressDisclosureService:
    """Issues, reads and revokes shipment-bound disclosure grants."""

    def __init__(self, *, grant_repository, consent_verifier, private_field_reader,
                 clock=lambda: datetime.now(timezone.utc), max_grant_hours=MAX_GRANT_HOURS):
        if not callable(getattr(grant_repository, "create_grant", None)):
            raise TypeError("grant_repository.create_grant is required")
        if not callable(getattr(grant_repository, "get_grant", None)):
            raise TypeError("grant_repository.get_grant is required")
        if not callable(getattr(grant_repository, "append_event", None)):
            raise TypeError("grant_repository.append_event is required")
        if not callable(consent_verifier) or not callable(private_field_reader):
            raise TypeError("trusted consent verifier and private field reader are required")
        if not isinstance(max_grant_hours, int) or not 1 <= max_grant_hours <= 24:
            raise ValueError("max_grant_hours must be between 1 and 24")
        self.repository = grant_repository
        self.verify_consent = consent_verifier
        self.read_private_fields = private_field_reader
        self.clock = clock
        self.max_grant_hours = max_grant_hours

    @staticmethod
    def _required_text(value, field, maximum=160):
        if not isinstance(value, str) or not value.strip() or len(value) > maximum:
            raise DisclosureError("INVALID_REQUEST")
        return value.strip()

    def issue(self, *, client_id, address_id, address_version, shipment_reference,
              participant_ref, participant_role, purpose, fields, consent_assertion,
              granted_by_principal_ref, expires_at, idempotency_key):
        client_id = self._required_text(client_id, "client_id", 100)
        address_id = self._required_text(address_id, "address_id", 80)
        shipment_reference = self._required_text(shipment_reference, "shipment_reference")
        participant_ref = self._required_text(participant_ref, "participant_ref")
        granted_by_principal_ref = self._required_text(granted_by_principal_ref, "granted_by")
        idempotency_key = self._required_text(idempotency_key, "idempotency_key", 160)
        if not isinstance(address_version, int) or isinstance(address_version, bool) or address_version < 1:
            raise DisclosureError("INVALID_REQUEST")
        if participant_role not in ALLOWED_ROLES or purpose not in ALLOWED_PURPOSES:
            raise DisclosureError("INVALID_REQUEST")
        if not isinstance(fields, (list, tuple)) or not fields or len(fields) > len(ALLOWED_FIELDS):
            raise DisclosureError("INVALID_REQUEST")
        if any(not isinstance(field, str) or field not in ALLOWED_FIELDS for field in fields):
            raise DisclosureError("FIELD_NOT_PERMITTED", 403)
        if len(set(fields)) != len(fields):
            raise DisclosureError("INVALID_REQUEST")
        if not isinstance(consent_assertion, str) or not consent_assertion or len(consent_assertion) > 4096:
            raise DisclosureError("CONSENT_INVALID", 403)
        now = self.clock()
        if now.tzinfo is None or now.utcoffset() is None:
            raise RuntimeError("clock must return an aware timestamp")
        if not isinstance(expires_at, datetime) or expires_at.tzinfo is None or expires_at.utcoffset() is None:
            raise DisclosureError("INVALID_REQUEST")
        expiry = expires_at.astimezone(timezone.utc)
        now = now.astimezone(timezone.utc)
        if expiry <= now or expiry > now + timedelta(hours=self.max_grant_hours):
            raise DisclosureError("INVALID_EXPIRY")
        binding = {
            "client_id": client_id, "address_id": address_id,
            "address_version": address_version, "shipment_reference": shipment_reference,
            "participant_ref": participant_ref, "participant_role": participant_role,
            "purpose": purpose, "fields": sorted(fields),
        }
        try:
            verified = self.verify_consent(consent_assertion, binding)
        except Exception:
            verified = False
        if not isinstance(verified, dict):
            raise DisclosureError("CONSENT_SCOPE_MISMATCH", 403)
        evidence_ref = verified.get("evidence_ref")
        if not isinstance(evidence_ref, str) or not evidence_ref or len(evidence_ref) > 200:
            raise DisclosureError("CONSENT_INVALID", 403)
        grant = {
            "grant_id": str(uuid4()), **binding,
            "consent_evidence_ref": evidence_ref,
            "granted_by_principal_ref": granted_by_principal_ref,
            "granted_at": now, "expires_at": expiry,
            "idempotency_key": idempotency_key,
        }
        digest_payload = {
            key: grant[key] for key in (
                "client_id", "address_id", "address_version", "shipment_reference",
                "participant_ref", "participant_role", "purpose", "fields",
                "consent_evidence_ref", "granted_by_principal_ref", "expires_at",
            )
        }
        grant["request_sha256"] = hashlib.sha256(
            json.dumps(digest_payload, sort_keys=True, separators=(",", ":"), default=str).encode()
        ).hexdigest()
        try:
            persisted_id = self.repository.create_grant(grant)
            persisted = self.repository.get_grant(persisted_id)
            if not persisted:
                raise RuntimeError("grant repository did not persist the issued grant")
        except Exception as error:
            if getattr(error, "code", None) == "IDEMPOTENCY_CONFLICT":
                raise DisclosureError("IDEMPOTENCY_CONFLICT", 409) from error
            raise
        return {key: persisted[key] for key in (
            "grant_id", "client_id", "address_id", "address_version",
            "shipment_reference", "participant_ref", "participant_role",
            "purpose", "fields", "granted_at", "expires_at",
        )}

    def read(self, *, grant_id, client_id, shipment_reference, participant_ref,
             participant_role, purpose, fields, actor_principal_ref):
        grant_id = self._required_text(grant_id, "grant_id", 80)
        actor_principal_ref = self._required_text(actor_principal_ref, "actor", 160)
        grant = self.repository.get_grant(grant_id)
        if not grant:
            raise DisclosureError("DISCLOSURE_NOT_FOUND", 404)
        now = self.clock().astimezone(timezone.utc)
        if grant["client_id"] != client_id or grant["shipment_reference"] != shipment_reference:
            raise DisclosureError("DISCLOSURE_SCOPE_MISMATCH", 403)
        if grant["participant_ref"] != participant_ref or grant["participant_role"] != participant_role:
            raise DisclosureError("DISCLOSURE_SCOPE_MISMATCH", 403)
        if grant["purpose"] != purpose:
            raise DisclosureError("DISCLOSURE_SCOPE_MISMATCH", 403)
        if grant.get("revoked_at") is not None:
            raise DisclosureError("DISCLOSURE_REVOKED", 403)
        if grant["expires_at"] <= now:
            raise DisclosureError("DISCLOSURE_EXPIRED", 403)
        if not isinstance(fields, (list, tuple)) or not fields or any(
            not isinstance(field, str) or field not in grant["fields"] for field in fields
        ):
            raise DisclosureError("FIELD_NOT_PERMITTED", 403)
        try:
            payload = self.read_private_fields(
                address_id=grant["address_id"], address_version=grant["address_version"],
                fields=tuple(fields), grant=grant,
            )
        except Exception:
            raise DisclosureError("PRIVATE_DATA_UNAVAILABLE", 503) from None
        self.repository.append_event({
            "event_id": str(uuid4()), "grant_id": grant_id,
            "event_type": "accessed", "actor_principal_ref": actor_principal_ref,
            "reason_code": None, "occurred_at": now,
            "request_reference": None,
        })
        return payload

    def revoke(self, *, grant_id, actor_principal_ref, reason_code):
        grant_id = self._required_text(grant_id, "grant_id", 80)
        actor = self._required_text(actor_principal_ref, "actor", 160)
        reason = self._required_text(reason_code, "reason_code", 80)
        grant = self.repository.get_grant(grant_id)
        if not grant:
            raise DisclosureError("DISCLOSURE_NOT_FOUND", 404)
        if actor not in {grant["granted_by_principal_ref"], grant["participant_ref"]}:
            raise DisclosureError("DISCLOSURE_SCOPE_MISMATCH", 403)
        if grant.get("revoked_at") is not None:
            return {"grant_id": grant_id, "status": "already_revoked"}
        now = self.clock().astimezone(timezone.utc)
        self.repository.append_event({
            "event_id": str(uuid4()), "grant_id": grant_id,
            "event_type": "revoked", "actor_principal_ref": actor,
            "reason_code": reason, "occurred_at": now,
            "request_reference": None,
        })
        return {"grant_id": grant_id, "status": "revoked", "revoked_at": now}
