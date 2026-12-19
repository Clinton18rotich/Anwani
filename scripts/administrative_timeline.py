"""Evidence-preserving administrative timeline projection.

This is a read-model builder only. It never joins source namespaces by name,
promotes observations, or turns census enumeration areas into villages.
"""
from __future__ import annotations

from datetime import date, datetime


class AdministrativeTimelineError(ValueError):
    pass


def _parse_date(value, field, nullable=False):
    if value is None and nullable:
        return None
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise AdministrativeTimelineError(f"{field} must be an ISO date") from exc


def _within_valid_time(valid_from, valid_to, cutoff):
    """Return whether a date falls inside an inclusive valid-time interval."""
    if cutoff is None:
        return True
    if valid_from is not None and valid_from > cutoff:
        return False
    if valid_to is not None and valid_to < cutoff:
        return False
    return True


def _parse_timestamp(value, field):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
        return parsed
    except (AttributeError, TypeError, ValueError) as exc:
        raise AdministrativeTimelineError(f"{field} must be a timezone-aware ISO date-time") from exc


def build_administrative_timeline(
    place_id,
    *,
    historical_events=(),
    boundary_observations=(),
    place_versions=(),
    source_classifications=(),
    as_of_date=None,
    known_as_of=None,
    include_non_authoritative=False,
):
    """Build a timeline for one permanent ID while retaining distinct evidence types.

    source_classifications are explicit reviewed assertions supplied by the
    caller; they are not inferred from place names, coordinates or census EAs.
    """
    if not isinstance(place_id, str) or not place_id.startswith("ANW-"):
        raise AdministrativeTimelineError("a permanent Anwani place ID is required")
    cutoff = _parse_date(as_of_date, "as_of_date", nullable=True)
    known_cutoff = _parse_timestamp(known_as_of, "known_as_of") if known_as_of is not None else None
    items = []

    for index, event in enumerate(historical_events):
        if not isinstance(event, dict):
            raise AdministrativeTimelineError(f"historical_events[{index}] must be an object")
        subjects = event.get("subject_place_ids")
        successors = event.get("successor_place_ids")
        if not isinstance(subjects, list) or not isinstance(successors, list):
            raise AdministrativeTimelineError(f"historical_events[{index}] has invalid identity references")
        if place_id not in subjects and place_id not in successors:
            continue
        status = event.get("status")
        if status != "authoritatively_confirmed" and not include_non_authoritative:
            continue
        valid_from = _parse_date(event.get("valid_from"), f"historical_events[{index}].valid_from")
        valid_to = _parse_date(event.get("valid_to"), f"historical_events[{index}].valid_to", nullable=True)
        recorded = _parse_timestamp(event.get("recorded_at"), f"historical_events[{index}].recorded_at")
        if valid_to and valid_to < valid_from:
            raise AdministrativeTimelineError(f"historical_events[{index}] has reversed validity")
        if not _within_valid_time(valid_from, valid_to, cutoff):
            continue
        if known_cutoff and recorded > known_cutoff:
            continue
        items.append({
            "timeline_item_id": event.get("event_id"),
            "kind": "historical_identity_event",
            "event_type": event.get("event_type"),
            "place_id": place_id,
            "subject_place_ids": subjects,
            "successor_place_ids": successors,
            "valid_from": valid_from.isoformat(),
            "valid_to": valid_to.isoformat() if valid_to else None,
            "recorded_at": recorded.isoformat(),
            "status": status,
            "evidence_refs": event.get("evidence_refs", []),
            "source_namespace": event.get("source_namespace", "historical_identity_registry"),
            "legal_effect_confirmed": status == "authoritatively_confirmed",
        })

    for index, observation in enumerate(boundary_observations):
        if not isinstance(observation, dict):
            raise AdministrativeTimelineError(f"boundary_observations[{index}] must be an object")
        if observation.get("place_id") != place_id:
            continue
        valid_from = _parse_date(observation.get("current_valid_from"), f"boundary_observations[{index}].current_valid_from")
        valid_to = _parse_date(observation.get("current_valid_to"), f"boundary_observations[{index}].current_valid_to", nullable=True)
        recorded = _parse_timestamp(observation.get("recorded_at"), f"boundary_observations[{index}].recorded_at")
        if not _within_valid_time(valid_from, valid_to, cutoff):
            continue
        if known_cutoff and recorded > known_cutoff:
            continue
        items.append({
            "timeline_item_id": observation.get("observation_id"),
            "kind": "spatial_boundary_observation",
            "event_type": observation.get("classification", "boundary_comparison"),
            "place_id": place_id,
            "valid_from": valid_from.isoformat(),
            "valid_to": valid_to.isoformat() if valid_to else None,
            "recorded_at": recorded.isoformat(),
            "status": observation.get("status", "spatial_evidence_only"),
            "source_refs": [
                observation.get("previous_source_ref"),
                observation.get("current_source_ref"),
            ],
            "metrics": observation.get("metrics"),
            "legal_effect_confirmed": False,
            "identity_decision": None,
        })

    for index, version in enumerate(place_versions):
        if not isinstance(version, dict):
            raise AdministrativeTimelineError(f"place_versions[{index}] must be an object")
        if version.get("place_id") != place_id:
            continue
        valid_from = _parse_date(version.get("valid_from"), f"place_versions[{index}].valid_from", nullable=True)
        valid_to = _parse_date(version.get("valid_to"), f"place_versions[{index}].valid_to", nullable=True)
        recorded = _parse_timestamp(version.get("recorded_at"), f"place_versions[{index}].recorded_at")
        if valid_from and valid_to and valid_to < valid_from:
            raise AdministrativeTimelineError(f"place_versions[{index}] has reversed validity")
        if not _within_valid_time(valid_from, valid_to, cutoff):
            continue
        if known_cutoff and recorded > known_cutoff:
            continue
        items.append({
            "timeline_item_id": version.get("version_ref"),
            "kind": "place_record_version",
            "event_type": "place_version_recorded",
            "place_id": place_id,
            "version": version.get("version"),
            "place_class": version.get("place_class"),
            "lifecycle_status": version.get("lifecycle_status"),
            "verification_status": version.get("verification_status"),
            "valid_from": valid_from.isoformat() if valid_from else None,
            "valid_to": valid_to.isoformat() if valid_to else None,
            "recorded_at": recorded.isoformat(),
            "source_refs": version.get("source_refs", []),
        })

    for index, assertion in enumerate(source_classifications):
        if not isinstance(assertion, dict):
            raise AdministrativeTimelineError(f"source_classifications[{index}] must be an object")
        if assertion.get("place_id") != place_id:
            continue
        namespace = assertion.get("namespace")
        if namespace not in {
            "national_administrative", "county_administrative",
            "locally_recognised", "census_enumeration_area",
            "electoral", "operational_staffing",
        }:
            raise AdministrativeTimelineError(f"source_classifications[{index}] has an unknown namespace")
        valid_from = _parse_date(assertion.get("valid_from"), f"source_classifications[{index}].valid_from", nullable=True)
        valid_to = _parse_date(assertion.get("valid_to"), f"source_classifications[{index}].valid_to", nullable=True)
        recorded = _parse_timestamp(assertion.get("recorded_at"), f"source_classifications[{index}].recorded_at")
        if valid_from and valid_to and valid_to < valid_from:
            raise AdministrativeTimelineError(f"source_classifications[{index}] has reversed validity")
        if not _within_valid_time(valid_from, valid_to, cutoff):
            continue
        if known_cutoff and recorded > known_cutoff:
            continue
        items.append({
            "timeline_item_id": assertion.get("assertion_id"),
            "kind": "administrative_classification_assertion",
            "event_type": "classification_asserted",
            "place_id": place_id,
            "namespace": namespace,
            "classification": assertion.get("classification"),
            "source_ref": assertion.get("source_ref"),
            "source_record_ref": assertion.get("source_record_ref"),
            "valid_from": valid_from.isoformat() if valid_from else None,
            "valid_to": valid_to.isoformat() if valid_to else None,
            "recorded_at": recorded.isoformat(),
            "status": assertion.get("status"),
            "is_census_enumeration_area": namespace == "census_enumeration_area",
            "is_village_assertion": namespace in {"national_administrative", "county_administrative", "locally_recognised"},
        })

    def order(item):
        return (item["valid_from"] or "0001-01-01", item["recorded_at"], item["kind"], str(item["timeline_item_id"]))

    items.sort(key=order)
    return {
        "place_id": place_id,
        "timeline": items,
        "timeline_count": len(items),
        "as_of_date": cutoff.isoformat() if cutoff else None,
        "known_as_of": known_cutoff.isoformat() if known_cutoff else None,
        "includes_non_authoritative": bool(include_non_authoritative),
        "identity_inferred": False,
        "source_namespaces_merged": False,
        "census_ea_treated_as_village": False,
        "destination_redirected": False,
    }
