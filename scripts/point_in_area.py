"""Source-aware point-in-area resolution over supplied versioned boundaries.

This is a domain engine, not a public API or a source of national coverage.
It never assigns place identity or treats an administrative polygon as proof
of ownership, address, or delivery reachability.
"""
from __future__ import annotations

from datetime import date
import math

class PointInAreaError(ValueError):
    pass

MAX_BOUNDARIES = 5000
MAX_ACCURACY_M = 100000.0

def _dependencies():
    try:
        from pyproj import Geod
        from shapely.geometry import Point, Polygon, shape
        from shapely.prepared import prep
    except ImportError as exc:
        raise PointInAreaError("point-in-area requires the isolated GIS dependencies in requirements-geo.txt") from exc
    return Geod, Point, shape, prep

def _number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PointInAreaError(f"{name} must be a finite number")
    try:
        valid = math.isfinite(value) and low <= value <= high
    except (OverflowError, TypeError):
        valid = False
    if not valid:
        raise PointInAreaError(f"{name} is outside the supported range")
    return float(value)

def _date(value, name, required=False):
    if value is None and not required:
        return None
    if not isinstance(value, str):
        raise PointInAreaError(f"{name} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise PointInAreaError(f"{name} must be an ISO date") from exc

def _uncertainty_geometry(lon, lat, radius_m, geod, point):
    if radius_m == 0:
        return point
    ring = []
    for bearing in range(0, 360, 5):
        x, y, _ = geod.fwd(lon, lat, bearing, radius_m)
        ring.append((x, y))
    ring.append(ring[0])
    from shapely.geometry import Polygon
    return Polygon(ring)

def resolve_point_in_areas(*, latitude, longitude, horizontal_accuracy_m, as_of_date,
                           boundaries, max_boundaries=MAX_BOUNDARIES):
    """Resolve candidates intersecting a geodesic accuracy area.

    Boundary records must contain source_ref, source_record_ref, namespace,
    classification, source_release, valid_from, optional valid_to, and a
    GeoJSON Polygon/MultiPolygon. Ingestion must validate topology/licensing.
    """
    lat = _number(latitude, "latitude", -90, 90)
    lon = _number(longitude, "longitude", -180, 180)
    accuracy = _number(horizontal_accuracy_m, "horizontal_accuracy_m", 0, MAX_ACCURACY_M)
    cutoff = _date(as_of_date, "as_of_date", required=True)
    if not isinstance(max_boundaries, int) or isinstance(max_boundaries, bool) or not 1 <= max_boundaries <= MAX_BOUNDARIES:
        raise PointInAreaError("max_boundaries must be between 1 and 5000")
    if not isinstance(boundaries, (list, tuple)) or len(boundaries) > max_boundaries:
        raise PointInAreaError(f"boundaries must be a list of at most {max_boundaries} records")

    Geod, Point, shape, prep = _dependencies()
    geod = Geod(ellps="WGS84")
    point = Point(lon, lat)
    uncertainty = _uncertainty_geometry(lon, lat, accuracy, geod, point)
    matches, seen = [], set()
    for index, item in enumerate(boundaries):
        if not isinstance(item, dict):
            raise PointInAreaError(f"boundary {index} must be an object")
        for field in ("source_ref", "source_record_ref", "namespace", "classification", "source_release"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise PointInAreaError(f"boundary {index} requires {field}")
        key = (item["source_ref"], item["source_record_ref"])
        if key in seen:
            raise PointInAreaError("duplicate source boundary record reference")
        seen.add(key)
        start = _date(item.get("valid_from"), f"boundary {index} valid_from", required=True)
        end = _date(item.get("valid_to"), f"boundary {index} valid_to")
        if end is not None and end < start:
            raise PointInAreaError(f"boundary {index} has a reversed validity interval")
        if cutoff < start or (end is not None and cutoff > end):
            continue
        geometry = item.get("geometry")
        if not isinstance(geometry, dict) or geometry.get("type") not in {"Polygon", "MultiPolygon"}:
            raise PointInAreaError(f"boundary {index} geometry must be Polygon or MultiPolygon")
        try:
            polygon = shape(geometry)
            if polygon.is_empty or not polygon.is_valid or polygon.area <= 0:
                raise PointInAreaError(f"boundary {index} geometry is empty, invalid or has no area")
            prepared = prep(polygon)
            exact = bool(prepared.covers(point))
            possible = bool(prepared.intersects(uncertainty))
        except PointInAreaError:
            raise
        except Exception as exc:
            raise PointInAreaError(f"boundary {index} geometry could not be evaluated: {type(exc).__name__}") from exc
        if exact or possible:
            matches.append({
                "source_ref": item["source_ref"],
                "source_record_ref": item["source_record_ref"],
                "namespace": item["namespace"],
                "classification": item["classification"],
                "source_release": item["source_release"],
                "valid_from": start.isoformat(),
                "valid_to": end.isoformat() if end else None,
                "spatial_relation": "point_on_or_within_boundary" if exact else "uncertainty_area_intersects_boundary",
                "resolution_status": "coordinate_within_boundary" if exact and accuracy == 0 else ("possible_area_due_to_accuracy" if not exact else "point_with_accuracy_area"),
            })
    matches.sort(key=lambda row: (row["namespace"], row["classification"], row["source_ref"], row["source_record_ref"]))
    return {
        "query": {"coordinate_reference_system": "EPSG:4326", "coordinate_order": "latitude_longitude",
                  "horizontal_accuracy_m": accuracy, "as_of_date": cutoff.isoformat()},
        "matches": matches,
        "match_count": len(matches),
        "resolution": "no_matching_boundary" if not matches else ("ambiguous" if len(matches) > 1 else "single_candidate"),
        "coverage_complete": False,
        "identity_assigned": False,
        "legal_jurisdiction_determined": False,
        "ownership_established": False,
        "address_or_entrance_resolved": False,
        "delivery_reachability_determined": False,
    }
