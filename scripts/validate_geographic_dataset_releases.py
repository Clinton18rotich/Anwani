"""Validate immutable, provenance-rich geographic dataset release manifests.

A release manifest records a received dataset package; it does not assert that
its records are legally authoritative, nationally complete, or publishable.
"""
from __future__ import annotations

from datetime import date, datetime
import hashlib
import json
import re
import sys
from pathlib import Path

RELEASE_RE = re.compile(r"^ANW-REL-[A-Z0-9-]{4,64}$")
SOURCE_RE = re.compile(r"^SRC-[0-9]{3}$")
SHA_RE = re.compile(r"^[a-f0-9]{64}$")
NAMESPACES = {
    "national_government_register", "county_government_register",
    "census_cartography", "electoral_register", "local_community_record",
    "operational_staffing_record", "historical_gazette_notice",
    "public_facility_register", "road_network_dataset",
}
CLASSIFICATIONS = {
    "administrative_geography", "national_admin_village",
    "county_admin_village_unit", "locally_recognised_settlement",
    "census_village_reference", "census_enumeration_area",
    "electoral_geography", "public_facility", "road_network",
    "building_footprint", "address_point", "other",
}
LICENCES = {"redistribution_permitted", "permission_required",
            "reference_only", "restricted", "unknown", "public_domain"}
PRIVACY = {"public_source_reviewed", "restricted_source",
           "personal_data_excluded", "pending_review"}
STATES = {"quarantined", "technical_review", "source_review",
          "approved_for_internal_use", "approved_for_publication", "rejected"}


class ReleaseManifestError(ValueError):
    pass


def _instant(value, field):
    if not isinstance(value, str):
        raise ReleaseManifestError(f"{field} must be a timezone-aware ISO date-time")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ReleaseManifestError(f"{field} must be a timezone-aware ISO date-time") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ReleaseManifestError(f"{field} must include a timezone")
    return parsed


def _date(value, field):
    if value is None:
        return
    if not isinstance(value, str):
        raise ReleaseManifestError(f"{field} must be an ISO date or null")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ReleaseManifestError(f"{field} must be an ISO date or null") from exc


def validate_release(item, known_sources):
    if not isinstance(item, dict):
        raise ReleaseManifestError("release must be an object")
    required = (
        "release_id", "dataset_name", "dataset_version", "source_ref",
        "source_namespace", "record_classification", "source_release",
        "source_release_date", "sha256", "byte_size", "feature_count",
        "media_type", "received_at", "storage_ref", "licence_status",
        "licence_evidence_ref", "privacy_assessment", "release_state",
        "national_coverage_claimed",
    )
    for field in required:
        if field not in item:
            raise ReleaseManifestError(f"missing {field}")
    if not isinstance(item["release_id"], str) or not RELEASE_RE.fullmatch(item["release_id"]):
        raise ReleaseManifestError("invalid release_id")
    for field in ("dataset_name", "dataset_version", "source_release",
                  "licence_evidence_ref"):
        value = item[field]
        if not isinstance(value, str) or not value.strip() or len(value) > 300:
            raise ReleaseManifestError(f"{field} is required")
    if not isinstance(item["source_ref"], str) or not SOURCE_RE.fullmatch(item["source_ref"]) or item["source_ref"] not in known_sources:
        raise ReleaseManifestError("source_ref is not registered")
    if item["source_namespace"] not in NAMESPACES:
        raise ReleaseManifestError("unsupported source_namespace")
    if item["record_classification"] not in CLASSIFICATIONS:
        raise ReleaseManifestError("unsupported record_classification")
    if item["licence_status"] not in LICENCES:
        raise ReleaseManifestError("invalid licence_status")
    if item["privacy_assessment"] not in PRIVACY:
        raise ReleaseManifestError("invalid privacy_assessment")
    if item["release_state"] not in STATES:
        raise ReleaseManifestError("invalid release_state")
    if not isinstance(item["sha256"], str) or not SHA_RE.fullmatch(item["sha256"]):
        raise ReleaseManifestError("sha256 must be lowercase SHA-256")
    for field in ("byte_size", "feature_count"):
        value = item[field]
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ReleaseManifestError(f"{field} must be a non-negative integer")
    if item["feature_count"] == 0 and item["release_state"] != "rejected":
        raise ReleaseManifestError("non-rejected dataset release must contain at least one feature")
    media = item["media_type"]
    if not isinstance(media, str) or not re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+", media):
        raise ReleaseManifestError("invalid media_type")
    _instant(item["received_at"], "received_at")
    _date(item["source_release_date"], "source_release_date")
    _date(item.get("effective_from"), "effective_from")
    _date(item.get("effective_to"), "effective_to")
    if item.get("effective_from") and item.get("effective_to") and item["effective_to"] < item["effective_from"]:
        raise ReleaseManifestError("effective_to precedes effective_from")
    storage = item["storage_ref"]
    if not isinstance(storage, str) or not storage.startswith("private://") or ".." in storage.split("/"):
        raise ReleaseManifestError("storage_ref must be a private:// reference without traversal")
    if not isinstance(item["national_coverage_claimed"], bool):
        raise ReleaseManifestError("national_coverage_claimed must be boolean")
    if item["national_coverage_claimed"] and item["release_state"] not in {"approved_for_internal_use", "approved_for_publication"}:
        raise ReleaseManifestError("national coverage cannot be claimed by an unapproved release")
    if item["release_state"] in {"approved_for_internal_use", "approved_for_publication"}:
        if not item.get("source_review_ref") or not item.get("reviewed_by") or not item.get("reviewed_at"):
            raise ReleaseManifestError("approved release requires source review evidence and reviewer")
        _instant(item["reviewed_at"], "reviewed_at")
    if item["release_state"] == "approved_for_publication":
        if item["licence_status"] not in {"redistribution_permitted", "public_domain"}:
            raise ReleaseManifestError("publication requires redistribution_permitted or public_domain licence")
        if item["privacy_assessment"] not in {"public_source_reviewed", "personal_data_excluded"}:
            raise ReleaseManifestError("publication requires public privacy review")
        if not item.get("publication_review_ref"):
            raise ReleaseManifestError("publication requires publication_review_ref")
    prohibited = {"household_names", "national_id_numbers", "personal_phone_numbers",
                  "household_questionnaires", "identifiable_household_coordinates",
                  "personal_elder_records", "payment_details"}
    found = set(item.get("detected_data_classes", [])) & prohibited
    if found:
        raise ReleaseManifestError("prohibited personal-data classes detected: " + ", ".join(sorted(found)))
    return item


def validate_registry(document, known_sources):
    if not isinstance(document, dict) or document.get("registry") != "Anwani Geographic Dataset Releases":
        raise ReleaseManifestError("invalid registry header")
    releases = document.get("releases")
    if not isinstance(releases, list):
        raise ReleaseManifestError("releases must be a list")
    seen = set()
    for release in releases:
        validate_release(release, known_sources)
        if release["release_id"] in seen:
            raise ReleaseManifestError("duplicate release_id")
        seen.add(release["release_id"])
    if document.get("release_count") != len(releases):
        raise ReleaseManifestError("release_count does not match releases")
    return len(releases)


def main():
    root = Path(__file__).resolve().parents[1]
    sources = json.loads((root / "data/sources/source-registry.json").read_text(encoding="utf-8"))
    known = {item["source_ref"] for item in sources["sources"]}
    registry = json.loads((root / "data/staging/geographic-dataset-releases.json").read_text(encoding="utf-8"))
    count = validate_registry(registry, known)
    print(f"Validated {count} geographic dataset release manifests; no national coverage implied.")


if __name__ == "__main__":
    main()
