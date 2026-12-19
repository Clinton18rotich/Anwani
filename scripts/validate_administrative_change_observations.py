#!/usr/bin/env python3
"""Validate source-level administrative change observations before identity review.

These observations refer to source records, not permanent Anwani place IDs.
They must never be promoted automatically into historical identity events.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/staging/administrative-change-observations.json"
SOURCES = ROOT / "data/metadata/sources.json"

EVENT_TYPES = {
    "created", "renamed", "split", "merged", "abolished", "transferred",
    "boundary_adjusted", "administrative_reclassified", "status_changed",
}
STATUSES = {"transcribed_candidate", "source_verified", "disputed", "rejected", "superseded"}


class AdministrativeChangeObservationError(ValueError):
    pass


def _iso_date(value, label, nullable=False):
    if value is None and nullable:
        return None
    if not isinstance(value, str):
        raise AdministrativeChangeObservationError(f"{label} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise AdministrativeChangeObservationError(f"{label} must be an ISO date") from exc


def validate(doc, sources_doc):
    policy = doc.get("policy")
    expected = {
        "no_name_only_identity_matching": True,
        "source_record_references_required": True,
        "legal_effect_not_inferred": True,
        "identity_events_require_separate_review": True,
        "permanent_anwani_ids_assigned": 0,
    }
    if not isinstance(policy, dict):
        raise AdministrativeChangeObservationError("policy must be an object")
    for key, value in expected.items():
        if policy.get(key) is not value:
            raise AdministrativeChangeObservationError(f"policy.{key} must be {value!r}")
    observations = doc.get("observations")
    if not isinstance(observations, list):
        raise AdministrativeChangeObservationError("observations must be a list")
    if policy.get("observations_loaded") != len(observations):
        raise AdministrativeChangeObservationError("observations_loaded must equal observation count")

    known_sources = {
        item.get("source_id") for item in sources_doc.get("sources", [])
        if isinstance(item, dict) and isinstance(item.get("source_id"), str)
    }
    seen = set()
    for index, item in enumerate(observations):
        label = f"observations[{index}]"
        if not isinstance(item, dict):
            raise AdministrativeChangeObservationError(f"{label} must be an object")
        observation_id = item.get("observation_id", "")
        if not isinstance(observation_id, str) or not re.fullmatch(r"ACO-[A-Z0-9-]{8,}", observation_id):
            raise AdministrativeChangeObservationError(f"{label}.observation_id is invalid")
        if observation_id in seen:
            raise AdministrativeChangeObservationError(f"duplicate observation_id: {observation_id}")
        seen.add(observation_id)
        if item.get("event_type") not in EVENT_TYPES:
            raise AdministrativeChangeObservationError(f"{label}.event_type is invalid")
        if item.get("status") not in STATUSES:
            raise AdministrativeChangeObservationError(f"{label}.status is invalid")
        source_ref = item.get("source_ref")
        if source_ref not in known_sources:
            raise AdministrativeChangeObservationError(f"{label} uses unknown source {source_ref!r}")
        refs = item.get("subject_source_record_refs")
        successors = item.get("related_source_record_refs")
        for field, values in (("subject_source_record_refs", refs), ("related_source_record_refs", successors)):
            if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
                raise AdministrativeChangeObservationError(f"{label}.{field} must be an array of non-empty source references")
            if len(values) != len(set(values)):
                raise AdministrativeChangeObservationError(f"{label}.{field} contains duplicate references")
        if not refs:
            raise AdministrativeChangeObservationError(f"{label} requires at least one subject source record")
        if item["event_type"] == "split" and len(successors) < 2:
            raise AdministrativeChangeObservationError(f"{label} split requires at least two related source records")
        if item["event_type"] == "merged" and len(refs) < 2:
            raise AdministrativeChangeObservationError(f"{label} merge requires at least two subject source records")
        if item["event_type"] == "renamed" and len(refs) != 1:
            raise AdministrativeChangeObservationError(f"{label} rename requires one subject source record")
        start = _iso_date(item.get("effective_from"), f"{label}.effective_from", nullable=True)
        end = _iso_date(item.get("effective_to"), f"{label}.effective_to", nullable=True)
        if start and end and end < start:
            raise AdministrativeChangeObservationError(f"{label}.effective_to precedes effective_from")
        recorded_at = item.get("recorded_at")
        try:
            parsed = datetime.fromisoformat(recorded_at.replace("Z", "+00:00"))
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                raise ValueError("timezone required")
        except (AttributeError, TypeError, ValueError) as exc:
            raise AdministrativeChangeObservationError(f"{label}.recorded_at must be timezone-aware ISO date-time") from exc
        evidence_location = item.get("evidence_location")
        if not isinstance(evidence_location, str) or not evidence_location.strip():
            raise AdministrativeChangeObservationError(f"{label}.evidence_location is required")
        if item.get("anwani_place_ids") not in (None, []):
            raise AdministrativeChangeObservationError(f"{label} cannot assign permanent Anwani place IDs")
        note = item.get("observation_note")
        if not isinstance(note, str) or len(note.strip()) < 10:
            raise AdministrativeChangeObservationError(f"{label}.observation_note must explain the source observation")
    return {"observations": len(observations), "registered_sources": len(known_sources), "status": "valid"}


def validate_all():
    return validate(
        json.loads(DATA.read_text(encoding="utf-8")),
        json.loads(SOURCES.read_text(encoding="utf-8")),
    )


if __name__ == "__main__":
    try:
        print(json.dumps(validate_all(), indent=2))
    except (AdministrativeChangeObservationError, OSError, json.JSONDecodeError) as exc:
        print(f"ADMINISTRATIVE CHANGE OBSERVATION ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
