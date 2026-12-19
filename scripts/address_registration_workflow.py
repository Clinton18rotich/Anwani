"""Orchestrate private address discovery before provisional registration.

The repository must perform an indexed, privacy-authorised nearby lookup. This
module never scans the national registry and never treats a failed lookup as
proof that an address does not exist.
"""
from __future__ import annotations

from scripts.provisional_address_capture import (
    AddressCaptureError,
    validate_address_capture,
)
from scripts.address_duplicate_detection import (
    DuplicateDetectionError,
    generate_duplicate_candidates,
)


MAX_NEARBY_RECORDS = 250
DEFAULT_SEARCH_RADIUS_M = 100.0
NEW_ADDRESS_SENTINEL = "ANW-NEW-CANDIDATE"


class AddressRegistrationWorkflowError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class AddressRegistrationWorkflow:
    """Preview likely matches, then require an explicit new-address decision.

    Repository contract:
      find_nearby_addresses(principal_ref, latitude, longitude,
                            radius_m, limit)
    It must use a spatial index, enforce caller/client discovery permissions,
    exclude records the caller may not discover, and return only the fields
    needed for private duplicate comparison. It must not return these records
    to an unauthorised caller.
    """

    def __init__(self, capture_service, repository, search_radius_m=DEFAULT_SEARCH_RADIUS_M):
        if not callable(getattr(repository, "find_nearby_addresses", None)):
            raise AddressRegistrationWorkflowError(
                "INVALID_CONFIGURATION", "repository must support indexed nearby-address discovery"
            )
        if isinstance(search_radius_m, bool) or not isinstance(search_radius_m, (int, float)):
            raise AddressRegistrationWorkflowError("INVALID_SEARCH_RADIUS", "search radius must be numeric")
        if not 1 <= search_radius_m <= 1000:
            raise AddressRegistrationWorkflowError("INVALID_SEARCH_RADIUS", "search radius must be from 1 to 1000 metres")
        self.capture_service = capture_service
        self.repository = repository
        self.search_radius_m = float(search_radius_m)

    def preview(self, principal_ref, payload):
        if not isinstance(principal_ref, str) or not principal_ref.strip():
            raise AddressRegistrationWorkflowError("AUTHENTICATION_REQUIRED", "authenticated submitter is required")
        try:
            capture = validate_address_capture(payload)
        except AddressCaptureError:
            raise

        if capture["latitude"] is None:
            return {
                "discovery_status": "not_spatially_resolved",
                "search_performed": False,
                "coverage_complete": False,
                "possible_matches": [],
                "registration_allowed": True,
                "message": "No location pin was supplied; a text-described provisional address can still be registered.",
            }

        # Discovery is a distinct purpose. Registration consent alone must not
        # silently authorise a nearby-address lookup.
        consent_ref = capture["consent_record_ref"]
        if not self.capture_service.consent_verifier(
            principal_ref, consent_ref, "address_discovery"
        ):
            raise AddressRegistrationWorkflowError(
                "DISCOVERY_CONSENT_NOT_CONFIRMED",
                "consent could not be confirmed for nearby-address discovery",
            )

        try:
            nearby = self.repository.find_nearby_addresses(
                principal_ref,
                capture["latitude"],
                capture["longitude"],
                self.search_radius_m,
                MAX_NEARBY_RECORDS,
            )
            if not isinstance(nearby, (list, tuple)) or len(nearby) > MAX_NEARBY_RECORDS:
                raise AddressRegistrationWorkflowError(
                    "DISCOVERY_RESULT_LIMIT", "nearby-address repository returned an invalid result set"
                )
            comparisons = []
            for item in nearby:
                if not isinstance(item, dict):
                    raise AddressRegistrationWorkflowError(
                        "DISCOVERY_DATA_INVALID", "nearby-address repository returned a malformed record"
                    )
                comparisons.append({
                    "address_id": item.get("address_id"),
                    "feature_type": item.get("feature_type"),
                    "latitude": item.get("latitude"),
                    "longitude": item.get("longitude"),
                    "horizontal_accuracy_m": item.get("horizontal_accuracy_m"),
                })
            comparisons.append({
                "address_id": NEW_ADDRESS_SENTINEL,
                "feature_type": capture["feature_type"],
                "latitude": capture["latitude"],
                "longitude": capture["longitude"],
                "horizontal_accuracy_m": capture["horizontal_accuracy_m"],
            })
            candidates = generate_duplicate_candidates(
                comparisons, search_radius_m=self.search_radius_m
            )
        except DuplicateDetectionError as error:
            raise AddressRegistrationWorkflowError(
                "DISCOVERY_DATA_INVALID", "nearby-address comparison data failed validation"
            ) from error

        matches = []
        for candidate in candidates:
            if candidate["address_id"] == NEW_ADDRESS_SENTINEL:
                existing_id = candidate["candidate_address_id"]
            elif candidate["candidate_address_id"] == NEW_ADDRESS_SENTINEL:
                existing_id = candidate["address_id"]
            else:
                continue
            matches.append({
                "address_id": existing_id,
                "candidate_type": candidate["candidate_type"],
                "relationship_hint": candidate["relationship_hint"],
                "review_tier": candidate["review_tier"],
                "distance_band": candidate["distance_band"],
                "reason_codes": candidate["reason_codes"],
                "automatic_merge": False,
            })

        return {
            "discovery_status": "completed",
            "search_performed": True,
            "coverage_complete": False,
            "records_examined": len(nearby),
            "possible_matches": matches,
            "registration_allowed": True,
            "message": (
                "Possible existing or related addresses were found. Review them before creating another address."
                if matches else
                "No possible match was found in the authorised nearby records. This does not prove that no address exists."
            ),
        }

    def register(self, principal_ref, payload, *, confirm_new_address=False):
        if not isinstance(confirm_new_address, bool):
            raise AddressRegistrationWorkflowError(
                "INVALID_DUPLICATE_ACKNOWLEDGEMENT", "confirm_new_address must be a boolean"
            )
        preview = self.preview(principal_ref, payload)
        if not confirm_new_address:
            return {
                "registration_status": "confirmation_required",
                "preview": preview,
                "address": None,
            }
        # The preview is advisory, not a reservation or lock. The current
        # repository contract only promises atomic record + event persistence;
        # request idempotency and durable preview/audit linkage remain
        # production release requirements.
        result = self.capture_service.create(principal_ref, payload)
        return {
            **result,
            "discovery_status": preview["discovery_status"],
            "possible_match_count": len(preview["possible_matches"]),
            "duplicate_review_acknowledged": True,
        }
