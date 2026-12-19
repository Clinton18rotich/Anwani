# Polygon topology assessment

## Purpose

The GeoJSON intake module performs structural and provenance checks and leaves
all records quarantined. This optional GIS worker adds a GEOS-backed topology
assessment for Polygon and MultiPolygon candidates.

Run the worker environment with `python -m pip install -r requirements-geo.txt`.
The normal Anwani WSGI API remains standard-library-only; do not install this
dependency into its runtime image merely to enable data intake.

## Checks and output

`scripts/geometry_validation.py` reports GEOS/Shapely versions, validity,
the engine's validity reason, component count and coordinate count. GEOS checks
polygon topology including self-intersections, invalid rings and hole placement.
The coordinate limit is enforced before invoking the geometry engine.

An invalid geometry is reported, never silently repaired. This module does not
simplify geometry, calculate area/perimeter, calculate overlap between separate
features, infer boundary accuracy, compare historical boundaries, or assign
Anwani IDs. It emits no identity or promotion decision. Every result must remain
linked to the original quarantined source file digest and source evidence.

## Coordinate and measurement limitations

Input is RFC 7946 WGS84 longitude/latitude (EPSG:4326). GEOS topology validity
is a planar topological assessment of those coordinate values; it is not a
geodesic measurement or a survey-accuracy assessment. Area and perimeter are
intentionally omitted. Any future metric or spatial-comparison workflow must
use a documented, appropriate projected CRS or geodesic method and preserve
the original geometry and transformation provenance.

## Operational safeguards

- Run only in an isolated, resource-limited GIS worker.
- Keep original source files immutable and private according to licence/privacy.
- Record the source digest, source release, licence evidence, worker version and
  assessment output together.
- A valid polygon is not proof of legal boundary status or correct place identity.
- Human/source-authority review is required before any candidate can be promoted.
