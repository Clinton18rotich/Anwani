"""Validate externally computed spatial comparison evidence without asserting identity.

This module does not parse geometries, calculate intersections, or infer place identity.
It validates provenance and metrics produced by an independently reviewed GIS process.
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/staging/spatial-reconciliation-observations.json"
SOURCES = ROOT / "data/metadata/sources.json"

class SpatialEvidenceError(ValueError):
    pass

ALLOWED_GEOMETRIES = {"Polygon", "MultiPolygon"}
ALLOWED_CRS = {"EPSG:4326", "EPSG:32737", "EPSG:32736", "EPSG:21037", "EPSG:21036"}
ALLOWED_LICENCES = {"redistribution_permitted", "permission_required", "reference_only", "restricted", "unknown"}


def _date(value, field):
    if value is None:
        return None
    if not isinstance(value, str):
        raise SpatialEvidenceError(f"{field} must be an ISO date or null")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise SpatialEvidenceError(f"{field} must be an ISO date or null") from exc


def _ratio(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
        raise SpatialEvidenceError(f"{field} must be a finite ratio between 0 and 1")


def validate(doc, sources_doc):
    policy = doc.get("policy")
    required_policy = {
        "spatial_identity_decisions": 0,
        "no_geometry_implied_identity": True,
        "licence_review_required": True,
        "geometry_provenance_required": True,
    }
    if not isinstance(policy, dict):
        raise SpatialEvidenceError("policy must be an object")
    for key, expected in required_policy.items():
        if policy.get(key) is not expected:
            raise SpatialEvidenceError(f"policy.{key} must be {expected!r}")
    rows = doc.get("observations")
    if not isinstance(rows, list) or policy.get("observations_loaded") != len(rows):
        raise SpatialEvidenceError("observations must be a list and observations_loaded must match")
    known = {x.get("source_id") for x in sources_doc.get("sources", []) if isinstance(x, dict)}
    seen = set()
    for i, row in enumerate(rows):
        label = f"observations[{i}]"
        if not isinstance(row, dict):
            raise SpatialEvidenceError(f"{label} must be an object")
        oid = row.get("observation_id")
        if not isinstance(oid, str) or not re.fullmatch(r"ASO-[A-Z0-9-]{8,}", oid) or oid in seen:
            raise SpatialEvidenceError(f"{label}.observation_id is invalid or duplicated")
        seen.add(oid)
        for side in ("left", "right"):
            ref = row.get(side)
            if not isinstance(ref, dict) or ref.get("source_ref") not in known or not isinstance(ref.get("source_record_ref"), str) or not ref["source_record_ref"].strip():
                raise SpatialEvidenceError(f"{label}.{side} requires a registered source and source record reference")
        if row["left"]["source_ref"] == row["right"]["source_ref"]:
            raise SpatialEvidenceError(f"{label} requires independent source records")
        for field in ("left_geometry_ref", "right_geometry_ref"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise SpatialEvidenceError(f"{label}.{field} is required")
        for field in ("left_geometry_sha256", "right_geometry_sha256"):
            if not isinstance(row.get(field), str) or not re.fullmatch(r"[a-f0-9]{64}", row[field]):
                raise SpatialEvidenceError(f"{label}.{field} must be a SHA-256 digest")
        if row.get("geometry_type") not in ALLOWED_GEOMETRIES:
            raise SpatialEvidenceError(f"{label}.geometry_type must be Polygon or MultiPolygon")
        crs = row.get("crs")
        if crs not in ALLOWED_CRS:
            raise SpatialEvidenceError(f"{label}.crs is unsupported or missing")
        method = row.get("comparison_method")
        if not isinstance(method, str) or len(method.strip()) < 8:
            raise SpatialEvidenceError(f"{label}.comparison_method must identify the GIS method")
        software = row.get("software_version")
        if not isinstance(software, str) or not software.strip():
            raise SpatialEvidenceError(f"{label}.software_version is required")
        for field in ("left_accuracy_m", "right_accuracy_m"):
            value = row.get(field)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise SpatialEvidenceError(f"{label}.{field} must be a finite non-negative number")
        for field in ("intersection_over_union", "left_coverage_ratio", "right_coverage_ratio"):
            _ratio(row.get(field), f"{label}.{field}")
        for field in ("left_valid_from", "left_valid_to", "right_valid_from", "right_valid_to"):
            _date(row.get(field), f"{label}.{field}")
        for prefix in ("left", "right"):
            start, end = _date(row.get(prefix + "_valid_from"), label), _date(row.get(prefix + "_valid_to"), label)
            if start and end and end < start:
                raise SpatialEvidenceError(f"{label}.{prefix} geometry validity interval is reversed")
        licence = row.get("licence_status")
        if licence not in ALLOWED_LICENCES:
            raise SpatialEvidenceError(f"{label}.licence_status is invalid")
        if not isinstance(row.get("licence_evidence_ref"), str) or not row["licence_evidence_ref"].strip():
            raise SpatialEvidenceError(f"{label}.licence_evidence_ref is required")
        if row.get("licence_status") != "redistribution_permitted" and row.get("public_republication_allowed") is not False:
            raise SpatialEvidenceError(f"{label} cannot permit public republication without redistribution permission")
        try:
            recorded = datetime.fromisoformat(row.get("recorded_at", "").replace("Z", "+00:00"))
            if recorded.tzinfo is None or recorded.utcoffset() is None:
                raise ValueError("timezone required")
        except (AttributeError, TypeError, ValueError) as exc:
            raise SpatialEvidenceError(f"{label}.recorded_at must be timezone-aware") from exc
        if row.get("identity_decision") not in (None, "none", "human_review_required"):
            raise SpatialEvidenceError(f"{label} cannot make an identity decision")
    return {"observations": len(rows), "registered_sources": len(known), "status": "valid", "identity_decisions": 0}


def validate_all():
    return validate(json.loads(DATA.read_text(encoding="utf-8")), json.loads(SOURCES.read_text(encoding="utf-8")))


if __name__ == "__main__":
    try:
        print(json.dumps(validate_all(), indent=2))
    except (SpatialEvidenceError, OSError, json.JSONDecodeError) as exc:
        print(f"SPATIAL EVIDENCE ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
