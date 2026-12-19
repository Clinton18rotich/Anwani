"""WGS 84 geodesic measurement and accuracy-aware proximity evidence.

Requires the isolated GIS dependencies in requirements-geo.txt. Results are
measurements, not proof of access, identity, or statistical confidence.
"""
from __future__ import annotations

import math


class GeospatialMeasurementError(ValueError):
    pass


def _coordinate(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise GeospatialMeasurementError(f"{name} must be a finite number")
    try:
        valid = math.isfinite(value) and low <= value <= high
    except (OverflowError, TypeError):
        valid = False
    if not valid:
        raise GeospatialMeasurementError(f"{name} is outside the supported range")
    return float(value)


def _accuracy(value, name):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise GeospatialMeasurementError(f"{name} must be a finite non-negative number")
    try:
        valid = math.isfinite(value) and 0 <= value <= 100000
    except (OverflowError, TypeError):
        valid = False
    if not valid:
        raise GeospatialMeasurementError(f"{name} must be between 0 and 100000 metres")
    return float(value)


def _geod():
    try:
        from pyproj import Geod
    except ImportError as exc:
        raise GeospatialMeasurementError(
            "geodesic measurement requires the isolated GIS dependencies in requirements-geo.txt"
        ) from exc
    return Geod(ellps="WGS84")


def measure_distance(*, from_latitude, from_longitude, to_latitude, to_longitude):
    """Return ellipsoidal WGS 84 inverse-geodesic distance and azimuths."""
    lat1 = _coordinate(from_latitude, "from_latitude", -90, 90)
    lon1 = _coordinate(from_longitude, "from_longitude", -180, 180)
    lat2 = _coordinate(to_latitude, "to_latitude", -90, 90)
    lon2 = _coordinate(to_longitude, "to_longitude", -180, 180)
    forward_azimuth, back_azimuth, distance = _geod().inv(lon1, lat1, lon2, lat2)
    if not all(math.isfinite(v) for v in (forward_azimuth, back_azimuth, distance)) or distance < 0:
        raise GeospatialMeasurementError("geodesic calculation returned invalid measurements")
    return {
        "distance_m": float(distance),
        "initial_bearing_deg": float((forward_azimuth + 360) % 360),
        "final_bearing_deg": float((back_azimuth + 360) % 360),
        "ellipsoid": "WGS84",
        "method": "ellipsoidal_inverse_geodesic",
        "is_road_distance": False,
        "is_route_or_eta": False,
    }


def assess_proximity(*, distance_m, origin_accuracy_m=None, candidate_accuracy_m=None, search_radius_m):
    """Classify proximity while treating reported accuracy as metadata only.

    The combined accuracy buffer is a review heuristic, not a confidence
    interval or guaranteed error bound.
    """
    distance = _coordinate(distance_m, "distance_m", 0, 100000000)
    radius = _coordinate(search_radius_m, "search_radius_m", 1, 1000000)
    left = _accuracy(origin_accuracy_m, "origin_accuracy_m")
    right = _accuracy(candidate_accuracy_m, "candidate_accuracy_m")
    if distance > radius:
        relation = "outside_search_radius"
    elif left is None or right is None:
        relation = "nearby_accuracy_incomplete"
    elif distance <= left + right:
        relation = "within_reported_accuracy_buffer"
    else:
        relation = "nearby_outside_reported_accuracy_buffer"
    return {
        "nominal_distance_m": distance,
        "search_radius_m": radius,
        "proximity_class": relation,
        "reported_accuracy_buffer_m": (left + right) if left is not None and right is not None else None,
        "accuracy_interpretation": "reported_device_metadata_not_a_confidence_interval",
        "place_identity_inferred": False,
        "entrance_reachability_inferred": False,
    }
