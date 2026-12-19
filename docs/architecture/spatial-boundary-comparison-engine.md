# Spatial boundary comparison engine

## Purpose

This engine calculates reproducible comparison metrics for two independently
sourced, topology-valid Polygon or MultiPolygon geometries. It complements the
spatial evidence ledger: the engine computes measurements; the ledger retains
source records, geometry references and digests, licensing, accuracy metadata,
effective dates, comparison method and reviewer status.

## Processing

- Inputs are RFC 7946 WGS84 longitude/latitude geometry (EPSG:4326).
- Both inputs must pass the GEOS topology assessment first.
- Coordinates are transformed with PROJ/pyproj into an explicitly selected
  Kenya projected CRS: EPSG:32736, EPSG:32737, EPSG:21036 or EPSG:21037.
- The target CRS must have projected metre axes.
- The engine calculates each area, intersection and union area, intersection
  over union (IoU), each source's coverage by the other, and boundary Hausdorff
  distance.
- It records Shapely, GEOS, pyproj and PROJ versions and canonical input digests.

## Interpretation

IoU and coverage ratios describe spatial similarity, not legal identity.
Hausdorff distance is a maximum boundary separation measure in the selected
projection, not a survey accuracy or confidence interval. CRS choice and source
accuracy affect interpretation. The output is not a substitute for cadastral
survey, official gazettement, or source-authority confirmation.

The engine deliberately does not infer duplicate identity, split/merge events,
administrative succession, or boundary transfer. It does not repair, simplify,
or mutate input geometries; merge source records; publish restricted geometry;
or promote a candidate. A reviewer must consider source independence, validity
dates, licence, accuracy, legal classification and documentary evidence.

## Limits

- A maximum of 500,000 coordinate positions per geometry is enforced.
- Only the listed Kenya projected CRS identifiers are accepted.
- No automatic CRS selection, metric buffering, geometry repair, simplification,
  raster analysis, or historical event creation is performed.
- The caller must preserve the original file-level digest and provenance
  alongside the canonical geometry digest returned here.
- Run only in the isolated GIS worker, never as part of the standard API server.
