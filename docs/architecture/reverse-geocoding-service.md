# Reverse Geocoding Service

**Status:** Implemented domain service; not deployed as an HTTP endpoint and not populated with national place datasets.

`scripts/reverse_geocoding.py` combines the source-aware point-in-area resolver with nearby source-backed place-point search.

## Inputs

- WGS 84 latitude/longitude and reported horizontal accuracy.
- An as-at date.
- A bounded collection of versioned administrative boundary records.
- A bounded collection of versioned named place points.
- A nearby search radius and result limit.

Every boundary and place point preserves its source reference, source-native record reference, namespace/classification and dataset release. Valid-time filters exclude records not in force on the requested date.

## Output

The service returns administrative-area candidates separately from nearby named places. Nearby places are ordered by WGS 84 ellipsoidal geodesic distance. It reports source provenance and, when supplied, a review-only combined accuracy buffer.

It does not expose nearby place coordinates, assign permanent Anwani identities, merge administrative namespaces, resolve entrances, or calculate routes and ETAs. It never claims complete geographic coverage.

## Privacy

Private residential, restricted operational and confidential-access records are excluded by default. Including them requires an authenticated `Principal` carrying the `places:private:read` scope. A production API must construct that principal from verified server-side credentials; it must never trust a client-provided identity or scope list.

The domain service is not itself an authentication boundary. Private coordinates and access instructions are not part of the returned nearby-place records.

## Current limitations

- In-memory supplied datasets only; no PostGIS spatial index or durable repository.
- No public or authenticated HTTP endpoint.
- No live national administrative, village, road, building or POI dataset loaded.
- Nearby search uses supplied point records, not building footprints or entrances.
- No forward geocoding, routing, navigation or reachability claim.

Tests: `tests/test_reverse_geocoding.py`; CI runs the suite with the isolated GIS dependencies.
