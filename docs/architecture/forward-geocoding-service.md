# Forward Geocoding Service

**Status:** Implemented domain service; not deployed as an HTTP endpoint and not populated with national place datasets.

`scripts/forward_geocoding.py` resolves a human-entered place name or explicitly supplied alias to source-backed candidate coordinates. It reuses the source-preserving gazetteer search engine and adds coordinate provenance, valid-time filtering and privacy controls.

## Record requirements

Each candidate record must include:
- Source reference and source-native record reference.
- Source-preserved name, namespace, classification and dataset release.
- Privacy class and discoverability decision.
- WGS 84 latitude/longitude and coordinate provenance.
- Valid-from date and optional valid-to date.
- Optional aliases and reported horizontal accuracy.

Records are supplied by the caller. The service does not invent aliases, coordinates, identities or relationships.

## Search and ambiguity

Search uses Unicode-normalised exact, prefix and substring matching. It does not use fuzzy or phonetic matching. Identical names from different sources remain separate candidates. More than one candidate returns `ambiguous`; the service does not select a destination automatically.

Each result preserves source and coordinate provenance. Coordinates are candidate locations, not necessarily building entrances, gates or parcel handover points.

## Privacy and discoverability

Every record must have an explicit discoverability value:
- `public`: eligible for public search subject to its privacy class.
- `restricted`: excluded unless the caller has an authenticated principal with `places:private:read`.
- `not_discoverable`: never returned by this service.

Private residential, restricted operational and confidential-access records are excluded by default even if a record is incorrectly labelled public. A production API must derive the principal from verified server-side credentials and enforce source licensing and purpose limitation.

## Current limitations

- In-memory records only; no database index or durable repository.
- No HTTP endpoint, authentication middleware or API rate limiting.
- No national gazetteer, village, road, building or entrance dataset loaded.
- No route, ETA, address verification, entrance verification or delivery reachability.
- No national coverage claim.

Tests: `tests/test_forward_geocoding.py`; the data-quality workflow runs the suite.
