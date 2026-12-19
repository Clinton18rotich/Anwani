# WGS 84 Geospatial Measurement Primitives

**Status:** Implemented domain primitives; not yet exposed through the public API.

`scripts/geospatial_measurement.py` provides two deliberately narrow operations:

1. `measure_distance(...)` calculates ellipsoidal inverse-geodesic distance and azimuths on the WGS 84 ellipsoid using the isolated `pyproj` GIS dependency.
2. `assess_proximity(...)` classifies a measured distance against a caller-supplied search radius and reports whether both observations supplied horizontal-accuracy metadata.

## Measurement rules

- Inputs are WGS 84 latitude/longitude in degrees; output distance is metres.
- The result is a geodesic, not a road/path distance, route or ETA.
- The implementation does not subtract coordinate degrees or assume a single UTM zone for Kenya.
- Accuracy values are reported metadata. Their sum is only a review heuristic, not a confidence interval or guaranteed error bound.
- Missing accuracy remains unknown; it is never converted to zero.
- Proximity does not establish place identity, legal boundaries, entrance location or physical reachability.

The GIS dependency remains isolated from the standard-library WSGI API runtime. Tests are in `tests/test_geospatial_measurement.py` and the data-quality workflow runs them after installing `requirements-geo.txt`.
