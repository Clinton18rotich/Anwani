# Administrative Crosswalk Query Service

**Status:** Read-only domain service foundation; not a deployed HTTP API.

## Purpose

The query service provides exact lookup of a source-scoped geographic record and its reviewed crosswalk decision history. It is designed to let a researcher inspect the evidence behind a proposed relationship without turning separate government, county, census, electoral or operational registers into one hierarchy.

## Lookup contract

A lookup requires both `source_ref` and `source_record_ref`. It does not search by name, use fuzzy matching, infer identity from coordinates, or silently redirect to a successor. Unknown source keys return `found: false`.

For a found record, the response preserves the original source record and returns relationships that explicitly reference that exact source key, in either direction. Each relationship contains its source-scoped endpoints, relationship type, latest assertion status, full decision history and evidence references.

## Temporal queries

- `as_of_date` filters source-record and relationship valid-time intervals inclusively.
- `known_as_of` filters decision events by their recorded timestamp.
- The two clocks are independent: when a relationship was valid is not the same as when Anwani learned or reviewed it.

## Integrity and namespace safeguards

- Duplicate source-scoped record keys are rejected at service construction.
- Original source namespace and classification are returned unchanged.
- Census enumeration areas remain census records; they are not converted to villages.
- No names are merged and no permanent Anwani IDs are assigned by this service.
- Decision history is returned as evidence, not as a guarantee that the underlying relationship is legally correct.
- The service depends on a decision-ledger interface. The current in-memory ledger is a test/domain adapter, not durable production storage.

## Not yet implemented

This is not an HTTP endpoint, database-backed query service, public dataset or national coverage claim. Production requires the reviewed PostgreSQL persistence layer, authenticated source registry, source-record ingestion, reviewer authority checks, access policy, audit logging and API contract tests. The Bomet crosswalk remains empty of asserted equivalences.
