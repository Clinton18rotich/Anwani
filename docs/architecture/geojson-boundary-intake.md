# GeoJSON Boundary Intake

**Status:** Dependency-free RFC 7946 intake validation and metadata quarantine. No topology validation, spatial analysis, database persistence or publication.

## Intake contract

The first supported file format is GeoJSON FeatureCollection with Polygon or MultiPolygon features. Input is UTF-8 JSON and limited to 50 MiB. RFC 7946 coordinate order is longitude, latitude in WGS84 (EPSG:4326); legacy `crs` members are rejected. Other coordinate systems must be transformed by a documented GIS process before intake, with original source files retained separately.

Each feature must carry registered `source_ref` and unique source-native `source_record_ref` properties. Optional effective dates are checked. Every ring must have at least four positions, finite numeric ordinates, exactly two or three ordinates per position, valid longitude/latitude ranges and matching first/last positions. Rings must also contain at least three distinct horizontal vertices, have no consecutive duplicate horizontal positions, and have non-zero planar signed area.

## Quarantine and provenance

The intake result records source release, SHA-256 digest of the original payload, byte size, geometry type, CRS, capture time, licence status and licence evidence reference. Every accepted feature is labelled `quarantined_candidate`; no Anwani ID or relationship is created.

## What this does not validate

This dependency-free stage performs only basic ring-structure checks; its zero-planar-area rejection is not a topology proof. It does not establish polygon topology, hole containment, self-intersection, ring orientation, overlap, geodesic area, or boundary accuracy. It does not inspect binary shapefiles or GeoPackages. Those formats require a separately reviewed GIS adapter (for example GDAL/OGR) with pinned versions and isolated processing.

A structurally valid GeoJSON file may still contain invalid geometry. Do not treat intake acceptance as spatial validity or legal boundary verification. Geometry bytes should remain in controlled private evidence storage with malware scanning, immutable versions, and access audit before any production use.
