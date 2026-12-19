# Canonical Place and Address Schema Redesign

**Status:** Approved design baseline; SQL implementation and security review pending.
**Applies to:** Draft migrations 002 and 003, place/address repositories, capture workflow and Chukua disclosure integration.

## 1. Identity authority

`kg_place.place_records` and `kg_place.place_record_versions` are the sole permanent identity and version authority. Every address-capable destination uses that same `place_id`. There is no independently generated `address_id`.

An address is a capability attached to a place, not a second identity system. The consolidated migration must add:
- `kg_place.address_profiles`: one row per place with an address capability, keyed by `place_id` (PK + FK to `place_records`); feature/destination type, current address-capability status and creation metadata.
- `kg_place.address_profile_versions`: append-only sequential versions keyed by `(place_id, version)`, linked to the corresponding place version; registration state, deliverability preferences, address-specific verification scope and provenance.
- `kg_place.address_disclosure_grants`: purpose-bound grants referencing `place_id`, exact place version, requesting client, shipment, participant/role, permitted fields, expiry and revocation.
- Address lifecycle events in the canonical place event stream, or a dedicated append-only address event table with a strict FK to the same place/version.

An address profile cannot exist without a place. A place can exist without an address profile. A place can be reclassified or gain an address capability without changing its permanent ID. A genuinely distinct entrance/unit/collection point gets a distinct place ID and explicit relationship.

## 2. Atomic creation and idempotency

One repository transaction must create the place identity, version 1, optional address profile/version, initial spatial observations and creation event. The operation uses a caller-scoped idempotency key protected by a unique database constraint. The idempotency record stores a canonical request hash and result place ID:
- same key + same canonical request returns the original result;
- same key + different request returns an idempotency conflict;
- concurrent requests with the same key serialize at the unique constraint/transaction boundary;
- a failed transaction leaves no partial identity, version or event.

ID generation must use cryptographically secure randomness. The ID is not derived from a name, coordinate, administrative code, phone number or owner.

## 3. Spatial privacy boundary

A privacy label on a geometry row is not a security boundary. The current draft's single GiST-indexed `geometry` column must not contain exact private residential/farm entrances or confidential access paths.

The consolidated design separates:
1. **Public/coarse spatial features:** only features explicitly classified `public_reference` or `public_listing` may be stored as PostGIS geometry in the generally queryable spatial feature table. The database must enforce this with a CHECK constraint, not rely on application filtering. Coarse geometry must be deliberately generalised before insertion; it must not be a copy of the exact point.
2. **Private precise spatial payloads:** exact coordinates, precise entrance geometry and access paths are stored as application-encrypted ciphertext in a separate table with no PostGIS geometry column or general-purpose spatial index. Store ciphertext, nonce, authentication tag, key reference/version, algorithm metadata, place/feature/version binding and recorded time. Encryption uses authenticated encryption and binds the ciphertext to the place ID, feature ID and version as associated data.
3. **Restricted access:** revoke all access to private payloads from public/API read roles. Only a narrowly scoped trusted service role may retrieve ciphertext. The application decrypts only after validating an active, unexpired, purpose-bound disclosure grant; reads are audited and response fields are minimised. Key material stays outside PostgreSQL in a KMS/secret manager and supports rotation.
4. **Duplicate discovery:** public/coarse candidates may use PostGIS indexes. Private candidates are considered only in a trusted discovery operation after the required discovery consent and authorisation. Exact values are decrypted only in process memory for the bounded comparison; they are never copied into logs, analytics, generic SQL query results or public search indexes. A discovery result is advisory, not proof of identity.

The private payload table needs its own row-level security policy, explicit grants/revokes and integration tests using a non-owner, non-BYPASSRLS runtime role. Table ownership by the runtime role is prohibited. A security-definer function is not a substitute unless separately reviewed and narrowly scoped.

## 4. Disclosure grant semantics

A disclosure grant is bound to all of:
- canonical `place_id` and immutable place/address version;
- requesting platform/client (for example Chukua);
- shipment reference;
- participant identity and role;
- explicit purpose;
- exact allowed field set;
- grantor/consent evidence reference;
- issue time and expiry;
- revocation state.

Grant creation must validate consent in the service boundary and persist the grant/event atomically. Revocation is append-only and immediately prevents future reads. A read operation must check and consume/validate the grant in the same database transaction as the protected payload lookup; no check-then-read race. Expired, revoked, wrong-shipment, wrong-client, wrong-participant, wrong-version or wrong-purpose grants deny access. Reusing an Anwani ID is never consent.

## 5. Migration restructuring

Neither draft migration has been deployed. Therefore:
- migration 002's independent `kg_registry.address_records` model is retired and must not be run;
- migration 003 remains the base place identity draft, but its current unprotected geometry design is not approved;
- the migration set must be consolidated before database provisioning, with one canonical place identity and the address capability tables above;
- the migration runner must fail closed if a superseded migration is selected, and migration tests must prove that no second ID registry can be created;
- do not add a forward migration that assumes the conflicting draft tables exist; do not treat the DRAFT files as applied history.

The final consolidated SQL requires static review, isolated PostgreSQL/PostGIS execution tests, concurrency tests, RLS tests under the real runtime role, encryption/decryption and key-rotation tests, grant expiry/revocation tests, and a privacy review before deployment approval.

## 6. Required integration invariants

- One real deliverable destination has one canonical place ID, regardless of which capture or partner workflow discovered it.
- Address ID aliases, if exposed in an API, equal the canonical place ID exactly.
- Place versions and address capability versions are append-only; historic shipment references remain resolvable.
- A new address capability does not imply public discoverability or private disclosure.
- No public database role can select exact private spatial payloads.
- Chukua stores a shipment-scoped encrypted operational snapshot after a valid disclosure; it never writes back to Anwani's permanent place registry.
- An outage or stale dataset cannot mutate an existing shipment's pinned place/version reference.
