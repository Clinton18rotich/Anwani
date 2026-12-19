"""Measured comparison of two independently sourced Kenya boundary geometries.

The engine produces spatial evidence only. It never assigns identity, merges
records, changes source geometry, or promotes a candidate.
"""
from __future__ import annotations

import hashlib
import json
import math

from scripts.geometry_validation import GeometryValidationError, assess_polygon_topology

MAX_COORDINATES = 500_000
ALLOWED_PROJECTED_CRS = {"EPSG:32736", "EPSG:32737", "EPSG:21036", "EPSG:21037"}


class SpatialComparisonError(ValueError):
    pass


def _canonical_digest(geometry):
    encoded = json.dumps(geometry, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _dependencies():
    try:
        import pyproj
        import shapely
        from pyproj import CRS, Transformer
        from shapely.geometry import shape
        from shapely.ops import transform
    except ImportError as exc:
        raise SpatialComparisonError(
            "spatial comparison requires the isolated GIS dependencies in requirements-geo.txt"
        ) from exc
    return pyproj, shapely, CRS, Transformer, shape, transform


def compare_boundaries(left_geometry, right_geometry, *, projected_crs, max_coordinates=MAX_COORDINATES):
    """Compare two valid EPSG:4326 polygons in an explicitly selected metre CRS."""
    if projected_crs not in ALLOWED_PROJECTED_CRS:
        raise SpatialComparisonError("projected_crs must be an approved Kenya projected CRS")
    if not isinstance(max_coordinates, int) or isinstance(max_coordinates, bool) or not 1 <= max_coordinates <= MAX_COORDINATES:
        raise SpatialComparisonError("max_coordinates must be between 1 and 500000")
    try:
        left_topology = assess_polygon_topology(left_geometry, max_coordinates=max_coordinates)
        right_topology = assess_polygon_topology(right_geometry, max_coordinates=max_coordinates)
    except GeometryValidationError as exc:
        raise SpatialComparisonError(str(exc)) from exc
    if not left_topology["valid"] or not right_topology["valid"]:
        raise SpatialComparisonError("both geometries must pass topology validation before comparison")

    pyproj, shapely, CRS, Transformer, shape, transform = _dependencies()
    try:
        target = CRS.from_user_input(projected_crs)
        if not target.is_projected or not target.axis_info or any(
            not math.isclose(axis.unit_conversion_factor or 0, 1.0, rel_tol=0, abs_tol=1e-12)
            for axis in target.axis_info[:2]
        ):
            raise SpatialComparisonError("comparison CRS must use projected metre axes")
        transformer = Transformer.from_crs("EPSG:4326", target, always_xy=True)
        left = transform(transformer.transform, shape(left_geometry))
        right = transform(transformer.transform, shape(right_geometry))
        if not all(math.isfinite(value) for value in (*left.bounds, *right.bounds)):
            raise SpatialComparisonError("coordinate transformation produced non-finite bounds")
    except SpatialComparisonError:
        raise
    except Exception as exc:
        raise SpatialComparisonError(f"could not transform geometry: {type(exc).__name__}") from exc

    if left.is_empty or right.is_empty or left.area <= 0 or right.area <= 0:
        raise SpatialComparisonError("both projected geometries must have positive area")
    intersection_area = float(left.intersection(right).area)
    union_area = float(left.union(right).area)
    if not math.isfinite(union_area) or union_area <= 0:
        raise SpatialComparisonError("spatial union has no measurable area")
    left_area, right_area = float(left.area), float(right.area)
    iou = intersection_area / union_area
    left_coverage = intersection_area / left_area
    right_coverage = intersection_area / right_area
    hausdorff = float(left.boundary.hausdorff_distance(right.boundary))
    values = (left_area, right_area, intersection_area, union_area, iou,
              left_coverage, right_coverage, hausdorff)
    if any(not math.isfinite(value) for value in values):
        raise SpatialComparisonError("spatial comparison produced a non-finite metric")

    return {
        "left_geometry_sha256": _canonical_digest(left_geometry),
        "right_geometry_sha256": _canonical_digest(right_geometry),
        "input_crs": "EPSG:4326",
        "comparison_crs": target.to_string(),
        "left_area_m2": left_area,
        "right_area_m2": right_area,
        "intersection_area_m2": intersection_area,
        "union_area_m2": union_area,
        "intersection_over_union": iou,
        "left_coverage_ratio": left_coverage,
        "right_coverage_ratio": right_coverage,
        "boundary_hausdorff_distance_m": hausdorff,
        "software": {
            "shapely": str(shapely.__version__),
            "geos": str(shapely.geos_version_string),
            "pyproj": str(pyproj.__version__),
            "proj": str(pyproj.proj_version_str),
        },
        "status": "spatial_evidence_only",
        "identity_decision": None,
        "records_merged": False,
        "source_geometry_modified": False,
        "candidate_promoted": False,
    }
