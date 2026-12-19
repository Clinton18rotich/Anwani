"""Strict, dependency-free intake checks for public GeoJSON boundary candidates.

This is not a topology engine and never promotes geometry into place identity.
RFC 7946 GeoJSON coordinates are WGS84 longitude/latitude. Reprojected source
coordinates must be transformed by a documented GIS workflow before intake.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import date, datetime
from pathlib import Path

MAX_BYTES = 50 * 1024 * 1024
ALLOWED_LICENCES = {"redistribution_permitted", "permission_required", "reference_only", "restricted", "unknown"}
SOURCE_REF = re.compile(r"^SRC-[0-9]{3}$")
RECORD_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$")


class GeoJSONIntakeError(ValueError):
    pass


def _position(value, label):
    if not isinstance(value, list) or len(value) not in (2, 3):
        raise GeoJSONIntakeError(f"{label} must contain exactly longitude, latitude, and an optional altitude")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in value):
        raise GeoJSONIntakeError(f"{label} contains a non-finite or non-numeric ordinate")
    lon, lat = value[0], value[1]
    if not -180 <= lon <= 180 or not -90 <= lat <= 90:
        raise GeoJSONIntakeError(f"{label} is outside WGS84 longitude/latitude bounds")


def _ring(ring, label):
    if not isinstance(ring, list) or len(ring) < 4:
        raise GeoJSONIntakeError(f"{label} must contain at least four positions")
    for index, position in enumerate(ring):
        _position(position, f"{label}[{index}]")
    if ring[0] != ring[-1]:
        raise GeoJSONIntakeError(f"{label} must be closed (first and last positions equal)")
    vertices = [tuple(position[:2]) for position in ring[:-1]]
    if len(set(vertices)) < 3:
        raise GeoJSONIntakeError(f"{label} must contain at least three distinct horizontal vertices")
    if any(vertices[index] == vertices[index - 1] for index in range(1, len(vertices))):
        raise GeoJSONIntakeError(f"{label} contains consecutive duplicate positions")
    twice_area = sum(
        vertices[index][0] * vertices[(index + 1) % len(vertices)][1]
        - vertices[(index + 1) % len(vertices)][0] * vertices[index][1]
        for index in range(len(vertices))
    )
    if twice_area == 0:
        raise GeoJSONIntakeError(f"{label} has zero planar area")


def _polygon(coordinates, label):
    if not isinstance(coordinates, list) or not coordinates:
        raise GeoJSONIntakeError(f"{label} must contain at least one linear ring")
    for index, ring in enumerate(coordinates):
        _ring(ring, f"{label}[{index}]")


def _geometry(geometry, label):
    if not isinstance(geometry, dict):
        raise GeoJSONIntakeError(f"{label} geometry must be an object")
    kind = geometry.get("type")
    coords = geometry.get("coordinates")
    if kind == "Polygon":
        _polygon(coords, label + ".coordinates")
    elif kind == "MultiPolygon":
        if not isinstance(coords, list) or not coords:
            raise GeoJSONIntakeError(f"{label} MultiPolygon must contain polygons")
        for index, polygon in enumerate(coords):
            _polygon(polygon, f"{label}.coordinates[{index}]")
    else:
        raise GeoJSONIntakeError(f"{label} must be Polygon or MultiPolygon")


def _iso_date(value, label):
    if value is None:
        return
    if not isinstance(value, str):
        raise GeoJSONIntakeError(f"{label} must be an ISO date or null")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise GeoJSONIntakeError(f"{label} must be an ISO date or null") from exc


def validate_feature_collection(payload, *, known_sources, licence_status, licence_evidence_ref,
                                source_release, captured_at, max_bytes=MAX_BYTES):
    if not isinstance(max_bytes, int) or isinstance(max_bytes, bool) or not 1 <= max_bytes <= MAX_BYTES:
        raise GeoJSONIntakeError("max_bytes must be a positive integer no greater than 50 MiB")
    if not isinstance(payload, (bytes, bytearray)):
        raise GeoJSONIntakeError("payload must be bytes")
    if not payload or len(payload) > max_bytes:
        raise GeoJSONIntakeError("GeoJSON payload is empty or exceeds the configured size limit")
    if licence_status not in ALLOWED_LICENCES:
        raise GeoJSONIntakeError("licence_status is invalid")
    if not isinstance(licence_evidence_ref, str) or not licence_evidence_ref.strip():
        raise GeoJSONIntakeError("licence_evidence_ref is required")
    if not isinstance(source_release, str) or not source_release.strip():
        raise GeoJSONIntakeError("source_release is required")
    try:
        stamp = datetime.fromisoformat(captured_at.replace("Z", "+00:00"))
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError("timezone required")
    except (AttributeError, TypeError, ValueError) as exc:
        raise GeoJSONIntakeError("captured_at must be timezone-aware") from exc
    try:
        document = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GeoJSONIntakeError("payload is not valid UTF-8 GeoJSON") from exc
    if not isinstance(document, dict) or document.get("type") != "FeatureCollection":
        raise GeoJSONIntakeError("GeoJSON root must be a FeatureCollection")
    if "crs" in document:
        raise GeoJSONIntakeError("legacy GeoJSON crs member is not accepted; RFC 7946 uses WGS84")
    features = document.get("features")
    if not isinstance(features, list) or not features:
        raise GeoJSONIntakeError("FeatureCollection must contain at least one feature")
    seen, output = set(), []
    for index, feature in enumerate(features):
        label = f"features[{index}]"
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            raise GeoJSONIntakeError(f"{label} must be a GeoJSON Feature")
        props = feature.get("properties")
        if not isinstance(props, dict):
            raise GeoJSONIntakeError(f"{label}.properties must be an object")
        source_ref, record_ref = props.get("source_ref"), props.get("source_record_ref")
        if not isinstance(source_ref, str) or not SOURCE_REF.fullmatch(source_ref) or source_ref not in known_sources:
            raise GeoJSONIntakeError(f"{label} has an unregistered source_ref")
        if not isinstance(record_ref, str) or not RECORD_REF.fullmatch(record_ref):
            raise GeoJSONIntakeError(f"{label} has an invalid source_record_ref")
        key = (source_ref, record_ref)
        if key in seen:
            raise GeoJSONIntakeError(f"{label} duplicates a source record reference")
        seen.add(key)
        _geometry(feature.get("geometry"), label)
        _iso_date(props.get("effective_from"), label + ".effective_from")
        _iso_date(props.get("effective_to"), label + ".effective_to")
        start, end = props.get("effective_from"), props.get("effective_to")
        if start and end and date.fromisoformat(end) < date.fromisoformat(start):
            raise GeoJSONIntakeError(f"{label} effective_to precedes effective_from")
        output.append({
            "source_ref": source_ref,
            "source_record_ref": record_ref,
            "source_release": source_release,
            "geometry_type": feature["geometry"]["type"],
            "crs": "EPSG:4326",
            "sha256": hashlib.sha256(payload).hexdigest(),
            "byte_size": len(payload),
            "licence_status": licence_status,
            "licence_evidence_ref": licence_evidence_ref,
            "captured_at": stamp.isoformat(),
            "status": "quarantined_candidate",
            "topology_validated": False,
            "identity_decision": None,
            "permanent_anwani_id_assigned": False,
        })
    return {"feature_count": len(output), "features": output, "status": "validated_intake_metadata_only"}


def intake_file(path, **kwargs):
    path = Path(path)
    try:
        size = path.stat().st_size
        if size <= 0 or size > MAX_BYTES:
            raise GeoJSONIntakeError("GeoJSON file is empty or exceeds 50 MiB")
        payload = path.read_bytes()
    except OSError as exc:
        raise GeoJSONIntakeError(f"cannot read GeoJSON file: {exc}") from exc
    return validate_feature_collection(payload, **kwargs)
