"""Content-aware inspection for GeoJSON geographic packages.

Only structural and coordinate checks are performed. This is not a topology,
authority, completeness, privacy, or licence approval.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from scripts.validate_geographic_dataset_releases import ReleaseManifestError

MAX_GEOJSON_BYTES = 64 * 1024 * 1024

GEOMETRIES = {
    "Point", "MultiPoint", "LineString", "MultiLineString",
    "Polygon", "MultiPolygon", "GeometryCollection",
}
PERSONAL_PROPERTY_TERMS = {
    "name", "full_name", "national_id", "id_number", "phone", "mobile",
    "email", "household", "resident", "owner_name", "personal_number",
}


class GeoJSONInspectionError(ValueError):
    pass


def _position(value):
    if not isinstance(value, list) or len(value) not in (2, 3):
        raise GeoJSONInspectionError("coordinate position must contain two or three ordinates")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in value):
        raise GeoJSONInspectionError("coordinates must be finite numeric WGS84 values")
    lon, lat = value[0], value[1]
    if not -180 <= lon <= 180 or not -90 <= lat <= 90:
        raise GeoJSONInspectionError("coordinates fall outside WGS84 longitude/latitude ranges")


def _line(value, *, ring=False):
    if not isinstance(value, list) or len(value) < (4 if ring else 2):
        raise GeoJSONInspectionError("line must contain at least two positions; rings need at least four")
    for position in value:
        _position(position)
    if ring and value[0] != value[-1]:
        raise GeoJSONInspectionError("GeoJSON polygon rings must be closed")


def _polygon(value):
    if not isinstance(value, list) or not value:
        raise GeoJSONInspectionError("Polygon must contain at least one linear ring")
    for ring in value:
        _line(ring, ring=True)


def _geometry(value):
    if value is None:
        raise GeoJSONInspectionError("features must have a geometry")
    if not isinstance(value, dict) or value.get("type") not in GEOMETRIES:
        raise GeoJSONInspectionError("unsupported or malformed GeoJSON geometry")
    kind = value["type"]
    coordinates = value.get("coordinates")
    if kind == "Point":
        _position(coordinates)
    elif kind == "MultiPoint":
        if not isinstance(coordinates, list) or not coordinates:
            raise GeoJSONInspectionError("MultiPoint must contain positions")
        for position in coordinates:
            _position(position)
    elif kind == "LineString":
        _line(coordinates)
    elif kind == "MultiLineString":
        if not isinstance(coordinates, list) or not coordinates:
            raise GeoJSONInspectionError("MultiLineString must contain lines")
        for line in coordinates:
            _line(line)
    elif kind == "Polygon":
        _polygon(coordinates)
    elif kind == "MultiPolygon":
        if not isinstance(coordinates, list) or not coordinates:
            raise GeoJSONInspectionError("MultiPolygon must contain polygons")
        for polygon in coordinates:
            _polygon(polygon)
    else:
        geometries = value.get("geometries")
        if not isinstance(geometries, list) or not geometries:
            raise GeoJSONInspectionError("GeometryCollection must contain geometries")
        for geometry in geometries:
            _geometry(geometry)


def inspect_geojson(path: Path):
    if path.stat().st_size > MAX_GEOJSON_BYTES:
        raise GeoJSONInspectionError("GeoJSON exceeds the 64 MiB inspection limit")
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GeoJSONInspectionError("package is not valid UTF-8 GeoJSON") from exc
    if not isinstance(document, dict) or document.get("type") != "FeatureCollection":
        raise GeoJSONInspectionError("GeoJSON package must be a FeatureCollection")
    if "crs" in document:
        raise GeoJSONInspectionError("legacy/custom GeoJSON CRS is not accepted; use RFC 7946 WGS84")
    features = document.get("features")
    if not isinstance(features, list) or not features:
        raise GeoJSONInspectionError("FeatureCollection must contain at least one feature")
    personal_keys = set()
    for index, feature in enumerate(features):
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            raise GeoJSONInspectionError(f"feature {index} is not a GeoJSON Feature")
        _geometry(feature.get("geometry"))
        properties = feature.get("properties")
        if properties is not None and not isinstance(properties, dict):
            raise GeoJSONInspectionError(f"feature {index} properties must be an object or null")
        def collect_property_keys(value):
            if isinstance(value, dict):
                for key, nested in value.items():
                    normalised = str(key).strip().lower().replace("-", "_").replace(" ", "_")
                    if normalised in PERSONAL_PROPERTY_TERMS:
                        personal_keys.add(normalised)
                    collect_property_keys(nested)
            elif isinstance(value, list):
                for nested in value:
                    collect_property_keys(nested)
        collect_property_keys(properties or {})
    if personal_keys:
        raise GeoJSONInspectionError(
            "potential personal-data properties detected: " + ", ".join(sorted(personal_keys))
        )
    return {"feature_count": len(features), "detected_data_classes": []}
