"""Domain service for Anwani place identity records.

Persistence and HTTP adapters are intentionally injected. This module does not
open a database, publish records, or expose private geometry by itself.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from datetime import date, datetime, timezone
import re
import secrets
from typing import Protocol


PLACE_ID_RE = re.compile(r"^ANW-[A-Z0-9-]{8,72}$")
CLASS_RE = re.compile(r"^[a-z][a-z0-9_.-]{1,79}$")
PRIVACY_CLASSES = {
    "public_reference", "public_listing", "private_residential",
    "restricted_operational", "confidential_access",
}
LIFECYCLE_STATES = {
    "candidate", "active", "disputed", "inactive", "superseded", "rejected",
}
VERIFICATION_STATES = {
    "UNASSESSED", "USER_SUBMITTED", "DEVICE_CAPTURED", "PHOTO_SUPPORTED",
    "COMMUNITY_CORROBORATED", "FIELD_CHECKED", "AUTHORITY_CONFIRMED",
    "DISPUTED", "INACTIVE", "SUPERSEDED",
}
NAME_TYPES = {"official", "common", "local", "historical", "alias", "transliteration"}
RELATIONSHIP_TYPES = {
    "part_of", "located_within", "administered_by", "member_of",
    "entrance_to", "accesses", "occupies", "successor_to",
    "predecessor_of", "near", "serves",
}


class PlaceRegistryError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class PlaceRepository(Protocol):
    """Transactional persistence contract; implementations must be append-only."""

    def create_place(self, place: dict) -> None: ...
    def get_place(self, place_id: str) -> dict | None: ...
    def append_place_version(self, place_id: str, version: dict) -> None: ...
    def append_name(self, place_id: str, version: int, name: dict) -> None: ...
    def append_relationship(self, place_id: str, version: int, relationship: dict) -> None: ...


@dataclass(frozen=True)
class Principal:
    principal_ref: str
    scopes: frozenset[str]


def _iso_date(value, field: str, nullable: bool = True):
    if value is None and nullable:
        return None
    if not isinstance(value, str):
        raise PlaceRegistryError("INVALID_FIELD", f"{field} must be an ISO date.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise PlaceRegistryError("INVALID_FIELD", f"{field} must be an ISO date.") from exc


def _validate_interval(start, end, label: str):
    start_date = _iso_date(start, f"{label}.valid_from")
    end_date = _iso_date(end, f"{label}.valid_to")
    if start_date and end_date and end_date < start_date:
        raise PlaceRegistryError("INVALID_VALIDITY_INTERVAL", f"{label} valid_to cannot precede valid_from.")


def _validate_name(name: dict):
    if not isinstance(name, dict):
        raise PlaceRegistryError("INVALID_NAME", "Each place name must be an object.")
    value = name.get("value")
    language = name.get("language")
    name_type = name.get("name_type")
    if not isinstance(value, str) or not value.strip() or len(value) > 240:
        raise PlaceRegistryError("INVALID_NAME", "Name value must contain 1–240 characters.")
    if not isinstance(language, str) or not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*", language):
        raise PlaceRegistryError("INVALID_NAME_LANGUAGE", "Language must be a normalised BCP-47-like tag.")
    if name_type not in NAME_TYPES:
        raise PlaceRegistryError("INVALID_NAME_TYPE", "Unsupported place name type.")
    _validate_interval(name.get("valid_from"), name.get("valid_to"), "name")
    return {
        "value": value.strip(), "language": language, "name_type": name_type,
        "source_ref": name.get("source_ref"),
        "valid_from": name.get("valid_from"), "valid_to": name.get("valid_to"),
    }


def validate_place_candidate(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise PlaceRegistryError("INVALID_PLACE", "Place payload must be an object.")
    place_class = payload.get("place_class")
    if not isinstance(place_class, str) or not CLASS_RE.fullmatch(place_class):
        raise PlaceRegistryError("INVALID_PLACE_CLASS", "Place class must be a namespaced lowercase identifier.")
    lifecycle = payload.get("lifecycle_status", "candidate")
    privacy = payload.get("privacy_class", "private_residential")
    verification = payload.get("verification_status", "UNASSESSED")
    if lifecycle not in LIFECYCLE_STATES:
        raise PlaceRegistryError("INVALID_LIFECYCLE_STATUS", "Unsupported lifecycle status.")
    if privacy not in PRIVACY_CLASSES:
        raise PlaceRegistryError("INVALID_PRIVACY_CLASS", "Unsupported privacy classification.")
    if verification not in VERIFICATION_STATES:
        raise PlaceRegistryError("INVALID_VERIFICATION_STATUS", "Unsupported verification status.")
    names = payload.get("names")
    if not isinstance(names, list) or not names:
        raise PlaceRegistryError("PLACE_NAME_REQUIRED", "At least one place name is required.")
    cleaned_names = [_validate_name(name) for name in names]
    sources = payload.get("sources", [])
    if not isinstance(sources, list) or any(not isinstance(x, str) or not x.strip() for x in sources):
        raise PlaceRegistryError("INVALID_SOURCE_REFS", "Sources must be a list of non-empty references.")
    if verification == "AUTHORITY_CONFIRMED" and not sources:
        raise PlaceRegistryError("VERIFICATION_EVIDENCE_REQUIRED", "Authority-confirmed places require source evidence.")
    _validate_interval(payload.get("valid_from"), payload.get("valid_to"), "place")
    return {
        "place_class": place_class,
        "lifecycle_status": lifecycle,
        "privacy_class": privacy,
        "verification_status": verification,
        "verification_scope": payload.get("verification_scope"),
        "names": cleaned_names,
        "sources": list(dict.fromkeys(sources)),
        "valid_from": payload.get("valid_from"),
        "valid_to": payload.get("valid_to"),
    }


def issue_place_id() -> str:
    """Return a collision-resistant opaque ID; callers must still enforce DB uniqueness."""
    return "ANW-" + secrets.token_hex(16).upper()


class PlaceRegistry:
    def __init__(self, repository: PlaceRepository, clock=lambda: datetime.now(timezone.utc)):
        self.repository = repository
        self.clock = clock

    def create_candidate(self, principal: Principal, payload: dict) -> dict:
        if "places:create" not in principal.scopes:
            raise PlaceRegistryError("PERMISSION_DENIED", "This client cannot create places.")
        candidate = validate_place_candidate(payload)
        place_id = issue_place_id()
        recorded_at = self.clock().astimezone(timezone.utc).isoformat()
        record = {
            "place_id": place_id,
            "current_version": 1,
            "created_by_principal_ref": principal.principal_ref,
            "recorded_at": recorded_at,
        }
        version = {
            "version": 1,
            **{key: candidate[key] for key in (
                "place_class", "lifecycle_status", "privacy_class",
                "verification_status", "verification_scope", "sources",
                "valid_from", "valid_to",
            )},
            "recorded_at": recorded_at,
            "recorded_by_principal_ref": principal.principal_ref,
        }
        # The repository contract must commit identity, first version, and names atomically.
        self.repository.create_place({**record, "version_record": version, "names": candidate["names"]})
        return {
            "place_id": place_id,
            "record_version": 1,
            "lifecycle_status": candidate["lifecycle_status"],
            "privacy_class": candidate["privacy_class"],
            "verification_status": candidate["verification_status"],
            "recorded_at": recorded_at,
        }

    def create_candidate_idempotent(self, principal: Principal, payload: dict, idempotency_key: str) -> dict:
        """Create one permanent place identity per authenticated client/key."""
        if "places:create" not in principal.scopes:
            raise PlaceRegistryError("PERMISSION_DENIED", "This client cannot create places.")
        if not isinstance(idempotency_key, str) or not idempotency_key.strip() or len(idempotency_key) > 200:
            raise PlaceRegistryError("IDEMPOTENCY_KEY_REQUIRED", "A valid Idempotency-Key is required.")
        if not callable(getattr(self.repository, "create_place_idempotent", None)):
            raise PlaceRegistryError("IDEMPOTENCY_UNAVAILABLE", "Durable place idempotency is not configured.")
        candidate = validate_place_candidate(payload)
        try:
            canonical = json.dumps(candidate, ensure_ascii=False, sort_keys=True,
                                   separators=(",", ":"), allow_nan=False)
        except (TypeError, ValueError) as error:
            raise PlaceRegistryError("INVALID_PLACE", "Place payload must contain valid JSON values.") from error
        request_digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        place_id = issue_place_id()
        recorded_at = self.clock().astimezone(timezone.utc).isoformat()
        record = {
            "place_id": place_id,
            "current_version": 1,
            "created_by_principal_ref": principal.principal_ref,
            "recorded_at": recorded_at,
            "version_record": {
                "version": 1,
                **{key: candidate[key] for key in (
                    "place_class", "lifecycle_status", "privacy_class",
                    "verification_status", "verification_scope", "sources",
                    "valid_from", "valid_to",
                )},
                "recorded_at": recorded_at,
                "recorded_by_principal_ref": principal.principal_ref,
            },
            "names": candidate["names"],
        }
        try:
            persisted_id = self.repository.create_place_idempotent(
                principal.principal_ref, idempotency_key, request_digest, record
            )
        except Exception as error:
            if isinstance(error, PlaceRegistryError):
                raise
            if str(error) == "IDEMPOTENCY_KEY_REUSED":
                raise PlaceRegistryError("IDEMPOTENCY_CONFLICT", "Idempotency key was already used for a different place request.") from error
            raise PlaceRegistryError("PLACE_PERSISTENCE_UNAVAILABLE", "Place creation could not be persisted.") from error
        if not isinstance(persisted_id, str) or not PLACE_ID_RE.fullmatch(persisted_id):
            raise PlaceRegistryError("PLACE_PERSISTENCE_UNAVAILABLE", "Place repository returned an invalid identity.")
        return {
            "place_id": persisted_id,
            "record_version": 1,
            "lifecycle_status": candidate["lifecycle_status"],
            "privacy_class": candidate["privacy_class"],
            "verification_status": candidate["verification_status"],
            "recorded_at": recorded_at if persisted_id == place_id else None,
            "idempotent_replay": persisted_id != place_id,
        }

    def get_place(self, principal: Principal, place_id: str) -> dict:
        if not ({"places:read", "geography:places:read"} & set(principal.scopes)):
            raise PlaceRegistryError("PERMISSION_DENIED", "This client cannot read places.")
        if not isinstance(place_id, str) or not PLACE_ID_RE.fullmatch(place_id):
            raise PlaceRegistryError("INVALID_PLACE_ID", "Place ID has an invalid format.")
        record = self.repository.get_place(place_id)
        if record is None:
            raise PlaceRegistryError("NOT_FOUND", "Place was not found.")
        privacy = record.get("privacy_class")
        if privacy in {"private_residential", "restricted_operational", "confidential_access"}:
            if "places:private:read" not in principal.scopes:
                raise PlaceRegistryError("PRIVATE_PLACE_ACCESS_DENIED", "This place requires explicit private-place permission.")
        return record

    def revise_place(self, principal: Principal, place_id: str, expected_version: int, changes: dict) -> dict:
        if "places:update" not in principal.scopes:
            raise PlaceRegistryError("PERMISSION_DENIED", "This client cannot revise places.")
        if not isinstance(expected_version, int) or isinstance(expected_version, bool) or expected_version < 1:
            raise PlaceRegistryError("INVALID_VERSION", "expected_version must be a positive integer.")
        current = self.repository.get_place(place_id)
        if current is None:
            raise PlaceRegistryError("NOT_FOUND", "Place was not found.")
        if current.get("record_version") != expected_version:
            raise PlaceRegistryError("PLACE_VERSION_CONFLICT", "The place changed; reload before revising.")
        if not isinstance(changes, dict) or not changes:
            raise PlaceRegistryError("INVALID_REVISION", "At least one revision field is required.")
        allowed = {"place_class", "lifecycle_status", "privacy_class", "verification_status",
                   "verification_scope", "sources", "valid_from", "valid_to"}
        if set(changes) - allowed:
            raise PlaceRegistryError("INVALID_REVISION_FIELD", "Revision contains unsupported fields.")
        candidate = validate_place_candidate({
            "place_class": changes.get("place_class", current["place_class"]),
            "lifecycle_status": changes.get("lifecycle_status", current["lifecycle_status"]),
            "privacy_class": changes.get("privacy_class", current["privacy_class"]),
            "verification_status": changes.get("verification_status", current["verification_status"]),
            "verification_scope": changes.get("verification_scope", current.get("verification_scope")),
            "sources": changes.get("sources", current.get("sources", [])),
            "valid_from": changes.get("valid_from", current.get("valid_from")),
            "valid_to": changes.get("valid_to", current.get("valid_to")),
            "names": current.get("names", []),
        })
        recorded_at = self.clock().astimezone(timezone.utc).isoformat()
        self.repository.append_place_version(place_id, {
            "expected_version": expected_version,
            **{key: candidate[key] for key in (
                "place_class", "lifecycle_status", "privacy_class",
                "verification_status", "verification_scope", "sources",
                "valid_from", "valid_to",
            )},
            "recorded_at": recorded_at,
            "recorded_by_principal_ref": principal.principal_ref,
        })
        return {"place_id": place_id, "record_version": expected_version + 1,
                "lifecycle_status": candidate["lifecycle_status"],
                "privacy_class": candidate["privacy_class"],
                "verification_status": candidate["verification_status"]}

    def add_name(self, principal: Principal, place_id: str, expected_version: int, name: dict) -> dict:
        if "places:names:create" not in principal.scopes:
            raise PlaceRegistryError("PERMISSION_DENIED", "This client cannot add place names.")
        if not isinstance(expected_version, int) or isinstance(expected_version, bool) or expected_version < 1:
            raise PlaceRegistryError("INVALID_VERSION", "expected_version must be a positive integer.")
        cleaned = _validate_name(name)
        current = self.repository.get_place(place_id)
        if current is None:
            raise PlaceRegistryError("NOT_FOUND", "Place was not found.")
        if current.get("record_version") != expected_version:
            raise PlaceRegistryError("PLACE_VERSION_CONFLICT", "The place changed; reload before adding a name.")
        recorded_at = self.clock().astimezone(timezone.utc).isoformat()
        self.repository.append_name(place_id, expected_version, {
            **cleaned, "recorded_at": recorded_at,
            "recorded_by_principal_ref": principal.principal_ref,
        })
        return {"place_id": place_id, "record_version": expected_version, "name_added": True}

    def add_relationship(self, principal: Principal, place_id: str, expected_version: int, relationship: dict) -> dict:
        if "places:relationships:create" not in principal.scopes:
            raise PlaceRegistryError("PERMISSION_DENIED", "This client cannot assert place relationships.")
        if not isinstance(expected_version, int) or isinstance(expected_version, bool) or expected_version < 1:
            raise PlaceRegistryError("INVALID_VERSION", "expected_version must be a positive integer.")
        if not isinstance(relationship, dict):
            raise PlaceRegistryError("INVALID_RELATIONSHIP", "Relationship must be an object.")
        target = relationship.get("target_place_id")
        if not isinstance(target, str) or not PLACE_ID_RE.fullmatch(target) or target == place_id:
            raise PlaceRegistryError("INVALID_RELATIONSHIP_TARGET", "A distinct valid target place ID is required.")
        kind = relationship.get("relationship_type")
        status = relationship.get("relationship_status", "candidate")
        if kind not in RELATIONSHIP_TYPES or status not in {"candidate", "confirmed", "disputed", "rejected"}:
            raise PlaceRegistryError("INVALID_RELATIONSHIP", "Relationship type or status is unsupported.")
        _validate_interval(relationship.get("valid_from"), relationship.get("valid_to"), "relationship")
        sources = relationship.get("sources", [])
        if not isinstance(sources, list) or any(not isinstance(item, str) or not item.strip() for item in sources):
            raise PlaceRegistryError("INVALID_SOURCE_REFS", "Sources must be a list of non-empty references.")
        current = self.repository.get_place(place_id)
        if current is None:
            raise PlaceRegistryError("NOT_FOUND", "Place was not found.")
        if current.get("record_version") != expected_version:
            raise PlaceRegistryError("PLACE_VERSION_CONFLICT", "The place changed; reload before asserting a relationship.")
        recorded_at = self.clock().astimezone(timezone.utc).isoformat()
        self.repository.append_relationship(place_id, expected_version, {
            "target_place_id": target, "relationship_type": kind,
            "relationship_status": status, "valid_from": relationship.get("valid_from"),
            "valid_to": relationship.get("valid_to"), "sources": list(dict.fromkeys(sources)),
            "recorded_by_principal_ref": principal.principal_ref, "recorded_at": recorded_at,
        })
        return {"place_id": place_id, "record_version": expected_version,
                "relationship_status": status}
