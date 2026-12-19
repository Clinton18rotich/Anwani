"""Source-aware reverse geocoding over supplied boundaries and place points.

This is a domain service, not a deployed endpoint or a national dataset. It
returns geographic candidates and never infers a permanent place identity.
"""
from __future__ import annotations

from datetime import date
import math

from scripts.geospatial_measurement import measure_distance
from scripts.point_in_area import PointInAreaError, resolve_point_in_areas

class ReverseGeocodingError(ValueError):
    pass

MAX_PLACE_POINTS = 5000
MAX_RADIUS_M = 100000.0
PRIVACY_CLASSES = {"public_reference", "public_listing", "private_residential", "restricted_operational", "confidential_access"}
PRIVATE_CLASSES = {"private_residential", "restricted_operational", "confidential_access"}

def _number(value, field, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ReverseGeocodingError(f"{field} must be a finite number")
    try:
        valid = math.isfinite(value) and low <= value <= high
    except (OverflowError, TypeError):
        valid = False
    if not valid:
        raise ReverseGeocodingError(f"{field} is outside the supported range")
    return float(value)

def _as_date(value):
    if not isinstance(value, str):
        raise ReverseGeocodingError("as_of_date must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ReverseGeocodingError("as_of_date must be an ISO date") from exc

def reverse_geocode(*, latitude, longitude, horizontal_accuracy_m, as_of_date,
                    boundaries, place_points=(), radius_m=2000, limit=20,
                    include_private=False, principal_scopes=(), max_place_points=MAX_PLACE_POINTS):
    """Resolve administrative boundary candidates and nearby source-backed places.

    Place points require source_ref, source_record_ref, source_name,
    source_namespace, record_classification, source_release, latitude,
    longitude, valid_from, optional valid_to, and privacy_class.
    """
    lat = _number(latitude, "latitude", -90, 90)
    lon = _number(longitude, "longitude", -180, 180)
    accuracy = _number(horizontal_accuracy_m, "horizontal_accuracy_m", 0, 100000)
    radius = _number(radius_m, "radius_m", 1, MAX_RADIUS_M)
    cutoff = _as_date(as_of_date)
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ReverseGeocodingError("limit must be an integer between 1 and 100")
    if not isinstance(include_private, bool):
        raise ReverseGeocodingError("include_private must be a boolean")
    if not isinstance(principal_scopes, (list, tuple, set)) or any(not isinstance(scope, str) for scope in principal_scopes):
        raise ReverseGeocodingError("principal_scopes must be a collection of scope strings")
    if include_private and "places:private:read" not in principal_scopes:
        raise ReverseGeocodingError("private place results require places:private:read")
    if not isinstance(max_place_points, int) or isinstance(max_place_points, bool) or not 1 <= max_place_points <= MAX_PLACE_POINTS:
        raise ReverseGeocodingError("max_place_points must be between 1 and 5000")
    if not isinstance(place_points, (list, tuple)) or len(place_points) > max_place_points:
        raise ReverseGeocodingError(f"place_points must contain at most {max_place_points} records")

    try:
        areas = resolve_point_in_areas(
            latitude=lat, longitude=lon, horizontal_accuracy_m=accuracy,
            as_of_date=cutoff.isoformat(), boundaries=boundaries,
        )
    except PointInAreaError as exc:
        raise ReverseGeocodingError(f"administrative boundary resolution failed: {exc}") from exc

    seen, candidates = set(), []
    for index, raw in enumerate(place_points):
        if not isinstance(raw, dict):
            raise ReverseGeocodingError(f"place_points[{index}] must be an object")
        fields = ("source_ref", "source_record_ref", "source_name", "source_namespace",
                  "record_classification", "source_release", "privacy_class")
        for field in fields:
            if not isinstance(raw.get(field), str) or not raw[field].strip():
                raise ReverseGeocodingError(f"place_points[{index}] requires {field}")
        key = (raw["source_ref"], raw["source_record_ref"])
        if key in seen:
            raise ReverseGeocodingError("duplicate source-scoped place point reference")
        seen.add(key)
        start = _as_date(raw["valid_from"])
        end = _as_date(raw["valid_to"]) if raw.get("valid_to") is not None else None
        if end is not None and end < start:
            raise ReverseGeocodingError(f"place_points[{index}] has reversed validity dates")
        if cutoff < start or (end is not None and cutoff > end):
            continue
        if raw["privacy_class"] not in PRIVACY_CLASSES:
            raise ReverseGeocodingError(f"place_points[{index}] has an unsupported privacy_class")
        if raw["privacy_class"] in PRIVATE_CLASSES and not include_private:
            continue
        point_lat = _number(raw.get("latitude"), f"place_points[{index}].latitude", -90, 90)
        point_lon = _number(raw.get("longitude"), f"place_points[{index}].longitude", -180, 180)
        candidate_accuracy = raw.get("horizontal_accuracy_m")
        if candidate_accuracy is not None:
            candidate_accuracy = _number(candidate_accuracy, f"place_points[{index}].horizontal_accuracy_m", 0, 100000)
        distance = measure_distance(
            from_latitude=lat, from_longitude=lon,
            to_latitude=point_lat, to_longitude=point_lon,
        )["distance_m"]
        if distance > radius:
            continue
        candidates.append({
            "source_ref": raw["source_ref"],
            "source_record_ref": raw["source_record_ref"],
            "name": raw["source_name"],
            "namespace": raw["source_namespace"],
            "classification": raw["record_classification"],
            "source_release": raw["source_release"],
            "privacy_class": raw["privacy_class"],
            "distance_m": round(distance, 1),
            "distance_method": "wgs84_ellipsoidal_geodesic",
            "reported_accuracy_buffer_m": round(accuracy + candidate_accuracy, 1) if candidate_accuracy is not None else None,
            "accuracy_context": "reported_metadata_not_confidence_interval" if candidate_accuracy is not None else "candidate_accuracy_unknown",
            "valid_from": start.isoformat(),
            "valid_to": end.isoformat() if end else None,
        })
    candidates.sort(key=lambda item: (item["distance_m"], item["name"].casefold(),
                                      item["source_ref"], item["source_record_ref"]))
    visible = candidates[:limit]
    return {
        "query": {"latitude": lat, "longitude": lon, "coordinate_reference_system": "EPSG:4326",
                  "coordinate_order": "latitude_longitude", "horizontal_accuracy_m": accuracy,
                  "as_of_date": cutoff.isoformat(), "nearby_radius_m": radius},
        "administrative_areas": areas["matches"],
        "administrative_resolution": areas["resolution"],
        "nearby_places": visible,
        "nearby_place_count": len(visible),
        "nearby_total_matches": len(candidates),
        "has_more_nearby_places": len(candidates) > limit,
        "coverage_complete": False,
        "nearest_place_is_address": False,
        "entrance_resolved": False,
        "route_or_reachability_resolved": False,
        "identity_inferred": False,
        "private_records_included": include_private,
    }
