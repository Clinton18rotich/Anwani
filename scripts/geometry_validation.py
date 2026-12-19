"""Optional Shapely/GEOS topology assessment for quarantined GeoJSON polygons.

This module never repairs, simplifies, measures, promotes, or assigns identity.
Input must already have passed the structural/provenance intake checks.
"""
from __future__ import annotations

MAX_COORDINATES = 500_000


class GeometryValidationError(ValueError):
    pass


def _coordinate_count(value):
    if isinstance(value, (list, tuple)):
        if len(value) >= 2 and all(
            isinstance(item, (int, float)) and not isinstance(item, bool)
            for item in value[:2]
        ):
            return 1
        return sum(_coordinate_count(item) for item in value)
    return 0


def assess_polygon_topology(geometry, *, max_coordinates=MAX_COORDINATES):
    """Return a reproducible topology report; invalid geometry is never repaired."""
    if not isinstance(max_coordinates, int) or isinstance(max_coordinates, bool) or not 1 <= max_coordinates <= MAX_COORDINATES:
        raise GeometryValidationError("max_coordinates must be between 1 and 500000")
    if not isinstance(geometry, dict) or geometry.get("type") not in ("Polygon", "MultiPolygon"):
        raise GeometryValidationError("geometry must be a Polygon or MultiPolygon")
    coordinates = geometry.get("coordinates")
    count = _coordinate_count(coordinates)
    if count < 4:
        raise GeometryValidationError("geometry contains too few coordinate positions")
    if count > max_coordinates:
        raise GeometryValidationError("geometry exceeds the coordinate processing limit")
    try:
        import shapely
        from shapely import is_valid, is_valid_reason
        from shapely.geometry import shape
    except ImportError as exc:
        raise GeometryValidationError(
            "topology engine unavailable; install requirements-geo.txt in the isolated GIS worker"
        ) from exc
    try:
        parsed = shape(geometry)
        valid = bool(is_valid(parsed))
        reason = str(is_valid_reason(parsed))
        components = int(shapely.get_num_geometries(parsed))
        parsed_count = int(shapely.get_num_coordinates(parsed))
    except Exception as exc:
        raise GeometryValidationError(f"geometry engine could not assess input: {type(exc).__name__}") from exc
    if parsed_count != count:
        raise GeometryValidationError("geometry engine coordinate count differs from intake count")
    return {
        "valid": valid,
        "reason": reason,
        "geometry_type": geometry["type"],
        "component_count": components,
        "coordinate_count": parsed_count,
        "engine": "GEOS",
        "engine_version": str(shapely.geos_version_string),
        "library": "Shapely",
        "library_version": str(shapely.__version__),
        "crs": "EPSG:4326",
        "metric_measurements": None,
        "repaired": False,
        "promoted": False,
    }
