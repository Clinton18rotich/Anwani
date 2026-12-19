# Permanent Address Identity and Versioning

**Status:** Approved architecture decision; database migration redesign required before implementation.
**Scope:** Anwani physical-address identity, history and future Chukua references.

## Decision

Anwani issues one permanent opaque `address_id` for each registered deliverable physical destination. The identifier is independent of names, coordinates, village classification, postal designation, property ownership and verification level. It is never recycled, even when the destination is inactive, disputed, demolished, superseded or split into successor destinations.

The identifier is created at the first accepted registration, including a provisional/manual-description registration. It does not wait for official village data, an elder/chief confirmation, a property document or a national address dataset.

A correction creates a new immutable address version under the same ID. A genuinely different physical destination receives a different ID and, where appropriate, an explicit predecessor/successor relationship. Historical shipments continue to reference the exact address ID and version they used.

## Identity versus address attributes

The permanent address identity is not a coordinate and not a formatted string. It is the stable key to a versioned record.

Each address version records:
- feature/destination type (residence, building, entrance, unit, farm, business, warehouse, institution, collection point or other supported type);
- lifecycle and verification state, with the scope of any verification;
- one or more spatial observations with capture method, CRS, accuracy, capture time, provenance and privacy classification;
- human-readable descriptions, language variants and landmarks, each with source and validity/recording times;
- the source/consent references and actor responsible for the submission;
- effective/valid time and system-recorded time.

Names, administrative relationships, postal designations, geometry, access instructions and external identifiers are not interchangeable identity keys. Their corrections must not change the address ID.

## One identity, not two competing registries

The current draft schema contains both `kg_registry.address_records` / `address_record_versions` (migration 002) and the broader `kg_place.place_records` / `place_record_versions` (migration 003). Both currently permit independent `ANW-...` identifiers and overlapping spatial/address concepts.

**This is a known schema-design conflict and neither draft is approved for execution in its current form.** The migration redesign must ensure that one physical deliverable destination cannot accidentally receive two unrelated permanent IDs merely because it was created through two services.

Before either migration is executable, the schema review must choose and enforce one canonical identity model:

1. `kg_place.place_records` is the canonical identity registry for all place identities; an address is a typed address capability/profile attached to that same `place_id`. The address profile must use the same identifier, not issue a second ID. OR
2. `kg_registry.address_records` is the canonical identity for deliverable destinations, while `kg_place.place_records` is restricted to non-address geographic entities and must explicitly link to an address only where they are genuinely distinct.

The implementation review must select one model and encode it with database foreign keys, uniqueness constraints and atomic repository operations. It must not leave this as an application-only convention. Until that review is complete, do not connect the capture service to either draft schema and do not activate either migration.

## Privacy and spatial storage

Private residential/farm coordinates, precise entrances, recipient/occupant details and access instructions must not be exposed by public place/address APIs or search indexes.

The existing drafts place exact geometry in ordinary PostGIS geometry columns while also marking records with privacy classes. A privacy label alone is not access control. Before production, private spatial data must be protected through a reviewed design, including:
- separate public/coarse and private/precise spatial representations where necessary;
- database roles and row/column access controls that prevent public roles from selecting private geometry;
- encryption or an equivalently reviewed protected-storage design for highly sensitive exact coordinates and access instructions;
- purpose-bound disclosure grants and auditable private reads;
- redaction from logs, analytics, public QR payloads and general-purpose exports.

Spatial indexes must not become an indirect disclosure path. Nearby-address duplicate detection must enforce caller-specific visibility inside the repository query and compare private candidates only within an authorised service boundary.

## Version history and temporal model

- The address ID is stable for the lifetime of the identity.
- Address versions are append-only and sequential.
- Each version records both when the fact is asserted to be valid (`valid_from` / `valid_to`) and when Anwani learned/recorded it (`recorded_at`).
- A new version never overwrites the old version or silently changes historical shipment references.
- Names and aliases have their own source, language and validity history.
- A corrected coordinate, entrance, landmark, classification or administrative relationship creates a new version/event according to its scope.
- A disputed or inactive address remains resolvable as a historical identity, but its current status is explicit.
- Merging two records must not erase either ID. The chosen survivor/successor relationship and merge evidence are append-only and reviewable.

## Capture and issuance workflow

1. Authenticate the submitter and obtain explicit `address_registration` consent.
2. Validate device GPS/network, manual pin or manual-description input. A description-only submission is allowed and remains spatially unresolved.
3. If the user separately consents to `address_discovery`, run bounded duplicate discovery using caller-authorised candidate visibility. Discovery is advisory; no match does not prove uniqueness.
4. Require explicit user confirmation before creating a new identity where candidate matches exist.
5. Atomically allocate the opaque ID, persist version 1 and append the creation event. A retry/idempotency key must return the original result rather than issue a second identity.
6. Return the permanent ID and honest provisional status. Do not return exact coordinates or access details in the registration response.
7. Allow later corrections and verification upgrades as new versions/events without changing the ID.

The initial API should expose only a privacy-minimised address projection. Exact location and access details require a separate shipment-scoped disclosure operation under the approved contract in `chukua-address-disclosure-api-contract-v1.md`.

## Chukua compatibility

A Chukua shipment stores:
- Anwani address ID;
- exact address version selected;
- Anwani API version and dataset release;
- provenance/source references and verification state;
- retrieval timestamp;
- customer confirmation and shipment-specific delivery preference.

If a shipment requires exact coordinates or access instructions, those are separately disclosed and stored by Chukua as an encrypted shipment-scoped operational snapshot. The snapshot must retain the source ID/version and disclosure reference. It is not a new Anwani address, must not update Anwani automatically and must not be used beyond its authorised purpose/retention period.

Anwani ID possession does not grant private-data access. Registration consent is not courier-disclosure consent.

## Required schema and release gates

Before implementation:
1. Resolve the duplicate identity model in migrations 002 and 003.
2. Add database-enforced identity/profile linkage and atomic creation semantics.
3. Ensure immutable address versions, events and idempotent create/update operations.
4. Resolve private geometry storage and database access controls; privacy classifications alone are insufficient.
5. Add PostgreSQL/PostGIS integration tests for concurrent creation, retry idempotency, version sequencing, immutable history, access denial, private geometry isolation, authorised disclosure, revocation and historical resolution.
6. Connect the production repository adapter and authenticated API only after schema and privacy reviews.
7. Advertise address-resolution and disclosure capabilities only after deployed endpoints and data releases pass the gates.

Both current migrations remain DRAFT. This document does not authorise applying them or claim that a production address registry/API exists.
