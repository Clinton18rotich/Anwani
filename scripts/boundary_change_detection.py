"""Evidence-only detection of possible administrative boundary changes.

This layer consumes measured spatial comparisons and version metadata. It does
not create historical events, infer legal effect, or assign place identity.
"""
from __future__ import annotations

import math
import re
from datetime import date, datetime

from scripts.spatial_comparison_engine import SpatialComparisonError, compare_boundaries


class BoundaryChangeError(ValueError):
    pass


def _iso_date(value, field):
    if not isinstance(value, str):
        raise BoundaryChangeError(f"{field} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise BoundaryChangeError(f"{field} must be an ISO date") from exc


def _aware_datetime(value, field):
    if not isinstance(value, str):
        raise BoundaryChangeError(f"{field} must be a timezone-aware ISO date-time")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise BoundaryChangeError(f"{field} must be a timezone-aware ISO date-time") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise BoundaryChangeError(f"{field} must be a timezone-aware ISO date-time")
    return parsed


def detect_boundary_version_change(
    previous,
    current,
    *,
    projected_crs,
    recorded_at,
    material_iou_below=0.995,
    material_hausdorff_above_m=10.0,
    material_area_change_above=0.01,
):
    """Assess two dated geometry versions for the same asserted place identity.

    Thresholds are screening settings, not legal or survey standards. The caller
    must supply independently reviewed place/version metadata and source refs.
    """
    if not isinstance(previous, dict) or not isinstance(current, dict):
        raise BoundaryChangeError("previous and current version metadata are required")
    place_id = previous.get("place_id")
    if not isinstance(place_id, str) or not re.fullmatch(r"ANW-[A-Z0-9-]{8,}", place_id):
        raise BoundaryChangeError("place_id must be a permanent Anwani ID")
    if current.get("place_id") != place_id:
        raise BoundaryChangeError("version comparison requires the same asserted place ID")
    for label, row in (("previous", previous), ("current", current)):
        if not isinstance(row.get("source_ref"), str) or not row["source_ref"].strip():
            raise BoundaryChangeError(f"{label}.source_ref is required")
        if not isinstance(row.get("source_record_ref"), str) or not row["source_record_ref"].strip():
            raise BoundaryChangeError(f"{label}.source_record_ref is required")
        if not isinstance(row.get("geometry"), dict):
            raise BoundaryChangeError(f"{label}.geometry is required")
        if not isinstance(row.get("version_ref"), str) or not row["version_ref"].strip():
            raise BoundaryChangeError(f"{label}.version_ref is required")
    if previous["source_ref"] == current["source_ref"] and previous["source_record_ref"] == current["source_record_ref"]:
        raise BoundaryChangeError("versions must cite distinct source records or source snapshots")
    previous_date = _iso_date(previous.get("valid_from"), "previous.valid_from")
    current_date = _iso_date(current.get("valid_from"), "current.valid_from")
    if current_date < previous_date:
        raise BoundaryChangeError("current.valid_from cannot precede previous.valid_from")
    recorded = _aware_datetime(recorded_at, "recorded_at")

    thresholds = (material_iou_below, material_hausdorff_above_m, material_area_change_above)
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in thresholds):
        raise BoundaryChangeError("screening thresholds must be finite numbers")
    if not 0 <= material_iou_below <= 1 or material_hausdorff_above_m < 0 or material_area_change_above < 0:
        raise BoundaryChangeError("screening thresholds are outside their allowed ranges")

    try:
        metrics = compare_boundaries(
            previous["geometry"], current["geometry"], projected_crs=projected_crs
        )
    except SpatialComparisonError as exc:
        raise BoundaryChangeError(str(exc)) from exc

    area_delta = abs(metrics["right_area_m2"] - metrics["left_area_m2"]) / metrics["left_area_m2"]
    same_digest = metrics["left_geometry_sha256"] == metrics["right_geometry_sha256"]
    material_signal = (
        metrics["intersection_over_union"] < material_iou_below
        or metrics["boundary_hausdorff_distance_m"] > material_hausdorff_above_m
        or area_delta > material_area_change_above
    )
    if same_digest:
        classification = "same_geometry_snapshot"
    elif material_signal:
        classification = "possible_boundary_adjustment"
    else:
        classification = "minor_geometry_variation_review"

    return {
        "observation_type": "boundary_version_comparison",
        "place_id": place_id,
        "previous_version_ref": previous["version_ref"],
        "current_version_ref": current["version_ref"],
        "previous_source_ref": previous["source_ref"],
        "previous_source_record_ref": previous["source_record_ref"],
        "current_source_ref": current["source_ref"],
        "current_source_record_ref": current["source_record_ref"],
        "previous_valid_from": previous_date.isoformat(),
        "current_valid_from": current_date.isoformat(),
        "recorded_at": recorded.isoformat(),
        "classification": classification,
        "metrics": metrics,
        "relative_area_change": area_delta,
        "screening_thresholds": {
            "material_iou_below": material_iou_below,
            "material_hausdorff_above_m": material_hausdorff_above_m,
            "material_area_change_above": material_area_change_above,
        },
        "review_required": True,
        "identity_decision": None,
        "legal_effect_inferred": False,
        "historical_event_created": False,
        "source_geometry_modified": False,
        "candidate_promoted": False,
    }
