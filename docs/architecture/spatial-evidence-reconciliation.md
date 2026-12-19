# Spatial Evidence Reconciliation

**Status:** Metadata and externally computed comparison evidence validation only. No geometry engine, national geometry import, or identity decisions are implemented.

## Purpose

Preserve auditable evidence when independently sourced administrative or settlement geometries are compared. The module validates metadata and reported metrics from an external GIS process; it does not parse GeoJSON, calculate intersections, validate topology or decide that two records identify the same place.

## Required provenance

Each observation identifies two independent source records, private geometry references, SHA-256 digests, geometry type, coordinate reference system, horizontal accuracy, validity intervals, comparison method, software version, licensing evidence and timezone-aware capture time.

The initial CRS allowlist includes WGS84 (EPSG:4326) and the common Kenya / UTM 37S and 36S grids (EPSG:32737 and EPSG:32736 should be explicitly selected when supported by the source metadata; EPSG:21037/21036 are legacy Arc 1960 / UTM zone references and must not be silently substituted). CRS transformations must be documented by the external GIS process.

## Metrics are not identity

Intersection-over-union and directional coverage ratios are accepted only as reported metrics between zero and one. No threshold automatically confirms identity. Overlap may result from boundary generalisation, differing capture dates, scale, positional accuracy, projection or genuinely overlapping administrative concepts.

A spatial observation must be reviewed alongside legal classification, source authority, temporal validity, parent references and documentary evidence. Point proximity is not proof that two places are the same. A census EA polygon is not a village polygon by default.

## Licensing and privacy

Geometry references must point to controlled private evidence storage. The manifest records licence status separately from privacy class. Public republication is prohibited unless redistribution permission is explicitly established. Household points, homestead coordinates and private residential entrances must not be loaded into this administrative boundary comparison workflow.

## Limitations

No geometry bytes are ingested or parsed here. The validator does not independently recompute metrics, inspect geometry validity, enforce actual CRS transformations, or verify licences. It does not create permanent Anwani IDs, crosswalk relationships or public geometry endpoints. The staging registry is empty.
