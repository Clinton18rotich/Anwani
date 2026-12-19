# Place Identity Registry — Database Design and Rollout

**Status:** Draft migration and contract tests only. Not approved for execution.
**Migration:** `db/migrations/003_place_identity_registry.sql`

## 1. Why a separate place registry

The existing provisional address registry in migration 002 models an address capture workflow. The new `kg_place` registry models the durable identity of a real-world place across administrative, community, rural, built-environment, transport-access and indoor classifications.

They are related but not interchangeable:
- A place may have several address representations.
- A building may have multiple entrances.
- A farm may contain several homesteads, fields and loading points.
- An address record can describe a destination without proving ownership or official postal recognition.
- An external map or government ID remains an external reference, not an Anwani identity.

Migration 003 therefore does not rename, drop or silently repurpose the existing address tables.

## 2. Tables in the draft

| Table | Responsibility |
|---|---|
| `place_records` | Permanent opaque identity and current version pointer |
| `place_record_versions` | Versioned classification, lifecycle, privacy, verification, valid time and provenance |
| `place_names` | Official/common/local/historical/alias/transliteration names by language and version |
| `place_relationships` | Typed, evidence-backed links between places |
| `external_place_identifiers` | Namespaced IDs from government, census, postal and map sources |
| `spatial_feature_versions` | Versioned points, lines and polygons, with capture method, accuracy and privacy |
| `place_events` | Append-only audit timeline |

## 3. Version and integrity rules

- Place IDs use the permanent opaque `ANW-` namespace.
- The first version is version 1; subsequent versions must be sequential.
- A row lock serialises concurrent version creation for the same place.
- The current-version foreign key is deferred so the identity and first version can be inserted in one transaction.
- Names and relationships point to the place version that introduced the assertion.
- Corrections are new records or versions; evidence rows cannot be updated, deleted or truncated.
- Place identities are deactivated or superseded, never deleted.
- Geometry is stored in WGS 84 (SRID 4326), with accuracy, method, provenance, verification and privacy metadata.

## 4. Security boundary

The migration deliberately does not store raw access instructions, household names, phone numbers, identity documents or unencrypted photographs. Exact geometry is classified independently from the place record. Public search must use privacy-filtered projections; database access to private geometry must be restricted to an authorised service role.

The migration alone does not implement row-level security, API authorisation, consent grants or encryption-key management. Those are required before production access is enabled. Chukua must receive shipment-scoped minimum-necessary disclosure through an Anwani API, never direct database access.

## 5. Important limitations

This draft does not:
- create a national gazetteer or import village records;
- establish that every Kenyan place has an ID;
- infer official parentage from point-in-polygon;
- prove land ownership, tenancy, building legality or postal status;
- implement geocoding, reverse geocoding, routing or address search APIs;
- enable public access to residential coordinates.

## 6. Required validation before activation

1. Review table and relationship semantics against the place identity model.
2. Run migration 001 and the complete active migration sequence in an isolated PostgreSQL/PostGIS database.
3. Test first-version and concurrent-version transactions, deferred constraints and append-only triggers.
4. Test SRID, geometry-type, empty geometry and invalid-coordinate handling.
5. Add role grants and row-level/column-level access controls; prove public clients cannot read private geometries.
6. Add purpose-bound disclosure and revocation integration.
7. Run backup/restore and migration rollback/recovery rehearsals.
8. Complete privacy, security and legal review.
9. Only then remove the DRAFT marker under explicit release approval.

The existing migration runner intentionally refuses draft migrations. Do not bypass that guard.


## 7. Domain service boundary (implementation slice)

The first domain-service slice is in `scripts/place_registry.py`. It provides:
- opaque ID issuance;
- candidate payload validation;
- name/language/type and validity checks;
- authority-confirmed evidence requirement;
- create/read scope checks;
- a separate private-place read scope;
- an injected repository protocol so persistence is not coupled to the HTTP layer.

The service deliberately has no database connection and is not yet mounted on the public WSGI API. A repository adapter must implement atomic identity + first-version + names insertion and must enforce unique IDs in the database. The current in-memory test repository is only a unit-test double, not production storage.

The next implementation slice is a PostgreSQL repository adapter with transaction/concurrency tests, followed by authenticated HTTP routes. Do not advertise place create/read endpoints until both layers and privacy tests are integrated.


## 8. PostgreSQL repository adapter (implementation slice)

`scripts/place_repository_postgres.py` implements the injected repository contract using a caller-supplied PostgreSQL DB-API connection factory (for example, a configured psycopg connection pool).

- Creates the place identity, first version, all initial names and creation event within one transaction.
- Uses parameterised SQL throughout.
- Reads only the current place version and its names; it does not return spatial geometry or confidential access material.
- Relies on the database sequential-version trigger, deferred current-version foreign key and append-only evidence triggers.
- Leaves credentials, TLS, connection pooling, role grants and deployment configuration to the application composition layer.

Unit tests use a fake DB-API connection to verify the transaction boundary, insert set, current-version lookup and rollback on a simulated constraint error. These tests do not replace integration tests against a real PostgreSQL/PostGIS instance.

**Not yet implemented:** append-version and relationship persistence, geometry repository operations, SQL role/row-level security policies, HTTP routes and live database integration tests. Do not enable the adapter in production until those gates pass.


## 9. Versioned mutations and relationship assertions

The PostgreSQL repository now adds:
- optimistic version checks under `SELECT ... FOR UPDATE`;
- sequential attribute revisions, with the previous version's names copied into the new snapshot;
- append-only name additions tied to the current version;
- typed relationship assertions tied to the source version;
- audit events for revisions, names and relationships.

The domain service exposes separately scoped operations for attribute revision, name addition and relationship assertion. Relationship assertions default to `candidate`; they do not establish legal or administrative truth. Self-links, unsupported relationship types, malformed target IDs and stale version preconditions are rejected.

The repository's row lock serialises competing writes. A caller holding an old version receives a conflict rather than silently overwriting newer state. The migration remains DRAFT. Real PostgreSQL/PostGIS concurrency and trigger tests are still required; fake DB-API unit tests are not proof of database correctness.


## 10. Historical read/query layer

Added `scripts/place_history_postgres.py` and `scripts/place_history_service.py`.

The repository supports:
- selecting the place-version snapshot valid on a requested date;
- constraining results to assertions recorded by a supplied `known_as_of` timestamp;
- returning names and typed relationships valid for the same date/version;
- exact-name lookup that returns separate candidate identities rather than merging them;
- place event timeline retrieval.

The service requires explicit history/search scopes and filters private residential, restricted operational and confidential-access place candidates unless the caller also has `places:private:read`.

**Important model limitation:** `place_events.occurred_at` records event occurrence and is not a second recorded-time clock. The timeline therefore does not claim a bitemporal “what Anwani knew at time T” view. Version and name assertions use their own `recorded_at` fields for `known_as_of` filtering. The current schema also does not yet implement the full dedicated rename/split/merge/abolition event model specified in `historical-place-identity.md`; these queries provide bitemporal version/name snapshots and typed relationship reads, not a complete historical legal gazetteer.

No public HTTP route is enabled by this slice. Real database integration, permission-boundary tests against PostgreSQL, and a dedicated historical event schema remain required.


## 11. Dedicated historical identity events

The draft migration now includes `kg_place.historical_place_events`, separate from the operational audit timeline. It records event type, predecessor/subject IDs, successor IDs, valid-time interval, recorded time, evidence references, review status and reviewer metadata.

Database checks enforce:
- event-specific cardinality for split, merge, rename and abolition;
- unique subject and successor IDs;
- references to existing permanent Anwani place identities;
- rename continuity (the same place ID before and after);
- new identities for split/merge successors;
- non-empty evidence references and a valid date interval;
- reviewer role and timestamp for authoritative confirmation.

Rows are append-only. The Python staging validator independently applies matching continuity rules and checks source references against the registered source catalogue.

The SQL stores source references as identifiers but does not itself establish that the source catalogue entry is authentic, licensed for redistribution or competent to prove the event. The application must validate source registry membership and reviewers must assess legal effect. No event data has been loaded, and migration 003 remains DRAFT.
