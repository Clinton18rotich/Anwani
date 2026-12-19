# Source-aware Point-in-Area Resolution

**Status:** Implemented domain engine; not connected to the public API or a national boundary dataset.

`scripts/point_in_area.py` accepts a coordinate, reported horizontal accuracy, an as-at date and a bounded collection of source-backed, versioned GeoJSON Polygon/MultiPolygon boundaries.

## Resolution behavior

- Uses WGS 84 coordinates in GeoJSON longitude/latitude order.
- Tests the reported point against each valid boundary.
- Builds a geodesic uncertainty area from reported horizontal accuracy and tests whether it intersects a boundary.
- Filters boundary versions by inclusive valid-time dates.
- Preserves each source reference, source-native record reference, namespace, classification and dataset release.
- Returns multiple candidates as ambiguous; it does not pick a winner based on name, source order or administrative assumptions.
- Keeps administrative, county, local-settlement and census namespaces distinct.
- Bounds one query to 5,000 supplied boundary records and reported accuracy to 100 km.

## Trust and coverage limits

A point within a polygon is only a spatial relationship. It does not establish legal jurisdiction, land ownership, a physical address, an entrance or delivery reachability. Reported horizontal accuracy is not necessarily a statistical confidence interval or guaranteed error bound.

The engine reports `coverage_complete: false` even when one candidate matches. No match means only that no supplied, temporally valid boundary matched; it does not prove the place is outside Kenya or outside every administrative area.

Input boundaries must already have source/licence provenance and pass the repository's GeoJSON intake and GIS topology review. This engine checks geometry validity at evaluation time but does not acquire, certify or promote datasets.

## Not yet implemented

- PostGIS repository, spatial indexes or private database access.
- County/ward/village boundary imports.
- Public or authenticated HTTP endpoint.
- Reverse-geocoding over a searchable place gazetteer.
- Address, building, entrance or routing resolution.

Tests: `tests/test_point_in_area.py`; the data-quality workflow runs them with the isolated GIS dependencies.
