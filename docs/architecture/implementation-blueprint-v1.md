# Anwani Implementation Blueprint v1

Status: execution baseline; national data completeness and production address service are not established.

## Boundary
Anwani owns canonical geographical identities, administrative relationships, provenance, immutable dataset releases, permanent address profiles and supported geocoding. It does not own live tracking, shipment execution, property ownership or proof of physical presence.

## Preserve
County/admin reference data; canonical place identity and temporal relationships; source evidence and dataset releases; position validation; provisional address capture; PostgreSQL API foundations; private spatial protection and Chukua disclosure contracts.

## Build sequence
1. Validate identifiers, hierarchy, historical changes, duplicate candidates, licensing and provenance. Never promote uncertain candidates as verified villages.
2. Capture user-confirmed device position or manual pin/landmark with source, accuracy, timestamp and consent; mark provisional and keep private coordinates out of public place data.
3. Create immutable, versioned address profiles linked to canonical places; support idempotency, duplicate review and safe supersession.
4. Implement bounded paginated search across approved administrative units, places and address profiles with release metadata.
5. Implement forward/reverse resolution with ranked candidates, provenance and confidence; distinguish centroids from actual entrances.
6. Integrate Chukua using permanent address IDs/versions and explicit authorised disclosure; Chukua retains live GPS and shipment instructions.
7. Expand village data county by county through licensed sources, reconciliation and quality gates; publish coverage and gaps honestly.
8. Complete release approvals, credential rotation, distributed limits, backups and correction operations.

## Shared event envelope
Required fields: event_id, event_type, event_version, occurred_at, producer, tenant_id, aggregate_type, aggregate_id, aggregate_version, correlation_id, idempotency_key, data. Deduplicate by producer + tenant + event_id. Never include private coordinates, resident identity, phone numbers or access instructions.

## Events
anwani.address.registered.v1; anwani.address.versioned.v1; anwani.place.release_published.v1; anwani.address.resolution_unavailable.v1.

## Acceptance
Test capture provenance, coordinate bounds, consent, provisional status, idempotent registration, duplicate detection, immutable versioning, exact-release search, pagination, provenance, ambiguous results, private-field exclusion, cached-release outage behaviour and Chukua disclosure authorisation.

## Dependencies
Chukua consumes permanent address references but owns live GPS. FarmDirect may capture provisional addresses but cannot promote them into verified national master data. Village completeness is a measured data-acquisition programme, not a code-only milestone.
