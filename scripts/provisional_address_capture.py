"""Validate and register provisional physical-address capture submissions.

This domain layer is repository-agnostic. It does not expose a public API,
persist coordinates itself, or claim that a submitted location is verified.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
import re


class AddressCaptureError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


FEATURE_TYPES = {
    "residence", "building", "building_entrance", "apartment_unit",
    "farm", "farm_entrance", "business", "warehouse",
    "institution", "collection_point", "other",
}
CAPTURE_METHODS = {"device_gps", "device_network", "manual_pin", "manual_description"}
ADDRESS_ID_RE = re.compile(r"^ANW-[A-Z0-9-]{8,72}$")


def _timestamp(value, field):
    if not isinstance(value, str):
        raise AddressCaptureError("INVALID_TIMESTAMP", f"{field} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AddressCaptureError("INVALID_TIMESTAMP", f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise AddressCaptureError("TIMEZONE_REQUIRED", f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def validate_address_capture(payload):
    if not isinstance(payload, dict):
        raise AddressCaptureError("INVALID_CAPTURE", "capture must be an object")
    feature = payload.get("feature_type")
    if not isinstance(feature, str) or feature not in FEATURE_TYPES:
        raise AddressCaptureError("INVALID_FEATURE_TYPE", "unsupported address feature type")
    method = payload.get("capture_method")
    if not isinstance(method, str) or method not in CAPTURE_METHODS:
        raise AddressCaptureError("INVALID_CAPTURE_METHOD", "unsupported location capture method")
    consent_ref = payload.get("consent_record_ref")
    if not isinstance(consent_ref, str) or not consent_ref.strip():
        raise AddressCaptureError("CONSENT_REQUIRED", "an explicit consent record is required")

    captured_at = payload.get("captured_at")
    latitude, longitude = payload.get("latitude"), payload.get("longitude")
    accuracy = payload.get("horizontal_accuracy_m")
    if method == "manual_description":
        if latitude is not None or longitude is not None or accuracy is not None or captured_at is not None:
            raise AddressCaptureError("LOCATION_METHOD_MISMATCH", "manual description must not contain fabricated coordinates or device capture metadata")
    else:
        if isinstance(latitude, bool) or not isinstance(latitude, (int, float)):
            raise AddressCaptureError("INVALID_LATITUDE", "latitude must be a finite WGS84 value from -90 to 90")
        try:
            latitude_finite = math.isfinite(latitude)
        except (OverflowError, TypeError):
            latitude_finite = False
        if not latitude_finite or not -90 <= latitude <= 90:
            raise AddressCaptureError("INVALID_LATITUDE", "latitude must be a finite WGS84 value from -90 to 90")
        if isinstance(longitude, bool) or not isinstance(longitude, (int, float)):
            raise AddressCaptureError("INVALID_LONGITUDE", "longitude must be a finite WGS84 value from -180 to 180")
        try:
            longitude_finite = math.isfinite(longitude)
        except (OverflowError, TypeError):
            longitude_finite = False
        if not longitude_finite or not -180 <= longitude <= 180:
            raise AddressCaptureError("INVALID_LONGITUDE", "longitude must be a finite WGS84 value from -180 to 180")
        if isinstance(accuracy, bool) or not isinstance(accuracy, (int, float)):
            raise AddressCaptureError("INVALID_ACCURACY", "horizontal accuracy must be a finite value from 0 to 100000 metres")
        try:
            accuracy_finite = math.isfinite(accuracy)
        except (OverflowError, TypeError):
            accuracy_finite = False
        if not accuracy_finite or not 0 <= accuracy <= 100000:
            raise AddressCaptureError("INVALID_ACCURACY", "horizontal accuracy must be a finite value from 0 to 100000 metres")
        captured_at = _timestamp(captured_at, "captured_at").isoformat().replace("+00:00", "Z")

    landmark = payload.get("landmark_text")
    if landmark is not None and (not isinstance(landmark, str) or len(landmark) > 1000):
        raise AddressCaptureError("INVALID_LANDMARK", "landmark text must be at most 1000 characters")
    entrance_confirmed = payload.get("entrance_confirmed", False)
    if not isinstance(entrance_confirmed, bool):
        raise AddressCaptureError("INVALID_ENTRANCE_CONFIRMATION", "entrance_confirmed must be a boolean")
    if entrance_confirmed and method == "manual_description":
        raise AddressCaptureError("ENTRANCE_LOCATION_REQUIRED", "an entrance cannot be confirmed without a location pin")

    return {
        "feature_type": feature,
        "capture_method": method,
        "latitude": float(latitude) if latitude is not None else None,
        "longitude": float(longitude) if longitude is not None else None,
        "horizontal_accuracy_m": float(accuracy) if accuracy is not None else None,
        "captured_at": captured_at,
        "entrance_confirmed": entrance_confirmed,
        "landmark_text": landmark.strip() if isinstance(landmark, str) else None,
        "consent_record_ref": consent_ref.strip(),
        "verification_status": "device_location_captured" if method in {"device_gps", "device_network"} else "provisional",
        "lifecycle_status": "active",
        "source_metadata": {
            "coordinate_reference_system": "EPSG:4326",
            "submitter_asserted": True,
            "independent_verification": False,
        },
    }


class ProvisionalAddressCaptureService:
    def __init__(self, repository, issue_address_id, consent_verifier, clock=None):
        if not callable(issue_address_id) or not callable(consent_verifier):
            raise AddressCaptureError("INVALID_CONFIGURATION", "ID issuer and consent verifier are required")
        if repository is None or not callable(getattr(repository, "create_address_with_event", None)):
            raise AddressCaptureError("INVALID_CONFIGURATION", "an address repository with atomic audit-event creation is required")
        self.repository = repository
        self.issue_address_id = issue_address_id
        self.consent_verifier = consent_verifier
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def create(self, principal_ref, payload):
        if not isinstance(principal_ref, str) or not principal_ref.strip():
            raise AddressCaptureError("AUTHENTICATION_REQUIRED", "authenticated submitter is required")
        capture = validate_address_capture(payload)
        if not self.consent_verifier(principal_ref, capture["consent_record_ref"], "address_registration"):
            raise AddressCaptureError("CONSENT_NOT_CONFIRMED", "consent could not be confirmed for this submitter and purpose")
        address_id = self.issue_address_id()
        if not isinstance(address_id, str) or not ADDRESS_ID_RE.fullmatch(address_id):
            raise AddressCaptureError("INVALID_ISSUED_ID", "ID issuer returned an invalid Anwani address ID")
        now = self.clock()
        if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
            raise AddressCaptureError("INVALID_CLOCK", "service clock must return a timezone-aware datetime")
        record = {
            "address_id": address_id,
            **capture,
            "created_by_principal_ref": principal_ref,
            "submitted_by_principal_ref": principal_ref,
            "submitted_at": now.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
            "privacy_class": "private_residential" if capture["feature_type"] in {"residence", "building", "building_entrance", "apartment_unit", "farm", "farm_entrance"} else "restricted_operational",
        }
        # Repository contract: create_address_with_event(record, event_type, actor)
        # must persist the record and its audit event atomically.
        self.repository.create_address_with_event(record, "created", principal_ref)
        return {
            "address_id": address_id,
            "feature_type": capture["feature_type"],
            "capture_method": capture["capture_method"],
            "verification_status": capture["verification_status"],
            "lifecycle_status": "active",
            "entrance_confirmed": capture["entrance_confirmed"],
            "submitted_at": record["submitted_at"],
            "privacy_class": record["privacy_class"],
            "official_postal_address": False,
            "ownership_verified": False,
            "independently_verified": False,
        }
