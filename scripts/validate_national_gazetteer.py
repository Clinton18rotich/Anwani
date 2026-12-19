#!/usr/bin/env python3
"""Validate source observations in the national historical gazetteer."""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data/staging/national-historical-gazetteer.json"
SOURCES = ROOT / "data/metadata/sources.json"

CLASS_NAMESPACE = {
    "national_admin_county": "national_government_register",
    "national_admin_sub_county": "national_government_register",
    "national_admin_location": "national_government_register",
    "national_admin_sub_location": "national_government_register",
    "national_admin_village": "national_government_register",
    "county_admin_county": "county_government_register",
    "county_admin_sub_county": "county_government_register",
    "county_admin_ward": "county_government_register",
    "county_admin_village_unit": "county_government_register",
    "county_admin_zone": "county_government_register",
    "county_admin_area": "county_government_register",
    "locally_recognised_settlement": "local_community_record",
    "census_enumeration_area": "census_cartography",
    "census_village_reference": "census_cartography",
    "electoral_constituency": "electoral_register",
    "electoral_ward": "electoral_register",
    "operational_staffing_area_reference": "operational_staffing_record",
}
STATUSES = {"transcribed_candidate", "source_verified", "disputed", "rejected", "superseded"}
PRIVACY = {"public_source_reviewed", "restricted_source", "personal_data_excluded", "pending_review"}
LICENCES = {"redistribution_permitted", "permission_required", "reference_only", "restricted", "pending_review"}


class GazetteerError(ValueError):
    pass


def load(path):
    try:
        with path.open(encoding="utf-8") as stream:
            return json.load(stream)
    except (OSError, json.JSONDecodeError) as exc:
        raise GazetteerError(f"Cannot load {path.relative_to(ROOT)}: {exc}") from exc


def _date(value, label, nullable=True):
    if value is None and nullable:
        return None
    if not isinstance(value, str):
        raise GazetteerError(f"{label} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise GazetteerError(f"{label} must be an ISO date") from exc


def validate_gazetteer(registry, sources_doc):
    policy = registry.get("policy")
    expected_policy = {
        "national_coverage_claimed": False,
        "no_name_only_identity_matching": True,
        "source_names_preserved_verbatim": True,
        "administrative_namespaces_separate": True,
        "no_geometry_inferred": True,
        "no_household_level_census_data": True,
        "no_unlicensed_source_republication": True,
    }
    if not isinstance(policy, dict):
        raise GazetteerError("policy must be an object")
    for key, expected in expected_policy.items():
        if policy.get(key) is not expected:
            raise GazetteerError(f"policy.{key} must be {expected}")
    records = registry.get("records")
    relationships = registry.get("relationships")
    if not isinstance(records, list) or not isinstance(relationships, list):
        raise GazetteerError("records and relationships must be arrays")
    if policy.get("place_records_loaded") != len(records):
        raise GazetteerError("place_records_loaded must match the actual record count")
    if policy.get("permanent_anwani_ids_assigned") != 0:
        raise GazetteerError("permanent Anwani IDs remain unassigned until controlled promotion")
    if relationships:
        raise GazetteerError("cross-system relationships require the separately reviewed crosswalk workflow")

    sources = {
        item.get("source_id"): item
        for item in sources_doc.get("sources", [])
        if isinstance(item, dict) and isinstance(item.get("source_id"), str)
    }
    seen = set()
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise GazetteerError(f"records[{index}] must be an object")
        required = (
            "source_record_ref", "source_ref", "source_namespace",
            "record_classification", "source_name", "source_status",
            "captured_at", "evidence_location", "privacy_assessment",
        )
        for field in required:
            if field not in record:
                raise GazetteerError(f"records[{index}] missing {field}")
        key = (record["source_ref"], record["source_record_ref"])
        if key in seen:
            raise GazetteerError(f"duplicate source record reference: {key}")
        seen.add(key)
        if record["source_ref"] not in sources:
            raise GazetteerError(f"records[{index}] uses unregistered source {record['source_ref']}")
        classification = record["record_classification"]
        if classification not in CLASS_NAMESPACE:
            raise GazetteerError(f"records[{index}] has unsupported classification")
        if record["source_namespace"] not in {
            CLASS_NAMESPACE[classification], "historical_gazette_notice"
        }:
            raise GazetteerError(f"records[{index}] classification/namespace mismatch")
        if not isinstance(record["source_name"], str) or not record["source_name"].strip():
            raise GazetteerError(f"records[{index}] source_name must preserve a non-empty source string")
        if record["source_status"] not in STATUSES:
            raise GazetteerError(f"records[{index}] has invalid source_status")
        if record["privacy_assessment"] not in PRIVACY:
            raise GazetteerError(f"records[{index}] has invalid privacy_assessment")
        if record.get("licence_assessment") not in LICENCES:
            raise GazetteerError(f"records[{index}] has invalid licence_assessment")
        start = _date(record.get("effective_from"), f"records[{index}].effective_from")
        end = _date(record.get("effective_to"), f"records[{index}].effective_to")
        if start and end and end < start:
            raise GazetteerError(f"records[{index}] effective_to precedes effective_from")
        try:
            datetime.fromisoformat(record["captured_at"].replace("Z", "+00:00"))
        except (TypeError, ValueError, AttributeError) as exc:
            raise GazetteerError(f"records[{index}].captured_at must be ISO date-time") from exc
        if not isinstance(record["evidence_location"], str) or not record["evidence_location"].strip():
            raise GazetteerError(f"records[{index}] requires a page, notice, row or other evidence location")
        if record.get("anwani_place_id") is not None:
            raise GazetteerError(f"records[{index}] cannot assign a permanent Anwani ID during source staging")
        if record.get("geometry_ref") and not record.get("geometry_source_ref"):
            raise GazetteerError(f"records[{index}] geometry requires its own source reference")
        if record.get("geometry_source_ref") and record["geometry_source_ref"] not in sources:
            raise GazetteerError(f"records[{index}] geometry source is not registered")
        parents = record.get("source_parent_refs", [])
        if not isinstance(parents, list) or any(not isinstance(item, str) or not item for item in parents):
            raise GazetteerError(f"records[{index}] source_parent_refs must be non-empty strings")
        if len(set(parents)) != len(parents):
            raise GazetteerError(f"records[{index}] has duplicate source parent references")
        if classification == "census_enumeration_area" and record.get("anwani_place_id") is not None:
            raise GazetteerError("census enumeration areas cannot be silently promoted to village identities")

    return {
        "records": len(records),
        "relationships": len(relationships),
        "registered_sources": len(sources),
        "national_coverage_claimed": False,
        "status": "valid",
    }


def validate_all():
    return validate_gazetteer(load(REGISTRY), load(SOURCES))


if __name__ == "__main__":
    try:
        print(json.dumps(validate_all(), indent=2))
    except GazetteerError as error:
        print(f"NATIONAL GAZETTEER ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
