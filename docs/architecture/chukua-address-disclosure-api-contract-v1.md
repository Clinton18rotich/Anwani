# Anwani–Chukua address resolution and private disclosure API contract v1

**Status:** Approved contract. Exact-version public address lookup code is implemented behind explicit repository/dataset-release configuration; the default runtime does not advertise or serve it because migration 004 remains DRAFT. A purpose-bound disclosure domain service and PostgreSQL grant/audit repository now exist, but are not wired to HTTP routes or a production consent/private-payload provider. Migration 004 remains DRAFT; no production disclosure endpoint is available.
**Owners:** Anwani (address identity and disclosure authority); Chukua (shipment execution and operational snapshot).
**Scope:** Kenya-first; versioned platform-to-platform integration.

## 1. Authority and separation

Anwani is the only authority for permanent place/address identity, stable address IDs, address versions, geographic relationships, source provenance and verification state.

Chukua is the only authority for shipment-specific operational destination selection, confirmed delivery entrance or handover point, route execution, driver telemetry, custody and proof of delivery.

Chukua must not maintain a competing permanent address register. A Chukua shipment may retain an encrypted, purpose-limited snapshot of data disclosed by Anwani, but that snapshot is a cache/evidence copy for that shipment—not a new address, an address correction or an authoritative record.

## 2. API availability and versioning

The current default Anwani development API exposes county reference and public source metadata only. A gated exact-version public address lookup code path exists but is inactive by default. The disclosure domain service enforces shipment, participant, purpose, field, consent, expiry, idempotency and revocation checks through injected dependencies. Its PostgreSQL repository targets draft migration 004. HTTP endpoints, a trusted consent provider and private-field decryption/key-management adapters remain unconnected; these operations are not production capabilities. Capabilities must not advertise any operation until its own data, migration, security and release gates pass.

All operations use HTTPS, bearer client credentials, explicit scopes, bounded request/response sizes, request IDs and machine-readable errors. Client credentials are issued separately for Chukua and must be revocable independently.

## 3. Public address resolution

### Target operation

`GET /v1/addresses/{addressId}?version={addressVersion}`

Required scope: `geography:addresses:read`.

The response is a non-secret address binding and must include:

- stable `address_id`;
- immutable `address_version`;
- `api_version`;
- `dataset_release`;
- `retrieved_at`;
- address/destination classification;
- customer-safe human-readable description and geographic context, where available;
- explicit resolution/verification status;
- source/provenance references and relevant source status.

The response must not include private coordinates, resident identity, recipient phone, gate codes, entrance/access instructions or other private data. The exact allowlist must be enforced server-side.

The address version is required. A request for an unavailable historical version returns a specific not-found/version-unavailable error; the API must not silently substitute the latest version.

## 4. Purpose-bound private disclosure

### Target operation

`POST /v1/disclosures`

Required scope: `geography:addresses:disclose`.
Required header: `Idempotency-Key`.

The request must bind all of the following:

- address ID and exact address version;
- requesting platform identity (Chukua);
- Chukua shipment reference;
- authenticated participant identity and participant role;
- declared purpose: pickup, delivery, return or authorised support;
- exact requested field set (least privilege);
- a consent assertion issued through an Anwani-controlled consent flow;
- requested expiry, bounded by Anwani policy.

A plain `consent=true`, a user ID, a shipment ID or knowledge of an Anwani ID is not consent. The consent assertion must be verifiable by Anwani, bound to the address/version, shipment, requesting platform, participant, purpose and allowed fields, and protected against replay.

### Successful response

Return only the approved fields and include:

- disclosure/grant reference;
- address ID and exact address version;
- Chukua shipment reference and participant binding;
- granted purpose and field set;
- issued and expiry timestamps;
- retrieval timestamp;
- API version and dataset release;
- provenance/source references and verification state;
- a unique response/request ID.

Private fields are delivered only over authenticated TLS. Chukua must encrypt any retained copy at rest using managed keys, keep the Anwani references and provenance beside the encrypted envelope, and never put private fields in normal shipment summaries, public tracking, analytics or application logs.

### Revocation

Target operation: `POST /v1/disclosures/{disclosureId}/revoke`.

Anwani records revocation as an auditable event. Chukua must stop subsequent access, invalidate its local grant and apply retention rules to any snapshot already lawfully retained for active delivery, dispute or statutory evidence. Revocation does not rewrite shipment history or erase records that must lawfully be retained; access to retained evidence remains separately controlled.

## 5. Chukua snapshot and operational entrance rules

If an authorised disclosure supplies exact location fields, Chukua stores them in a separate encrypted shipment-scoped snapshot. The snapshot metadata must include:

- source system = Anwani;
- address ID and address version;
- API version and dataset release;
- source/provenance references and verification status;
- retrieved and locally captured timestamps;
- disclosure/grant reference;
- shipment reference, purpose, participant and permitted field set;
- encryption key reference and storage status.

The operational entrance or handover point confirmed for a specific delivery is a separate shipment-level observation. It may be more precise than the permanent address record, but it does not silently update Anwani. Any proposal to update the permanent address must go through Anwani's own authorised correction workflow with evidence and version history.

A centroid, village point, building centroid, stale pin or device observation is not proof of a reachable entrance. Chukua must obtain customer confirmation and independently assess serviceability.

## 6. Errors and outage behaviour

The API must distinguish at least:

- `ADDRESS_NOT_FOUND`;
- `ADDRESS_VERSION_NOT_FOUND`;
- `ADDRESS_NOT_DISCLOSABLE`;
- `CONSENT_INVALID`;
- `CONSENT_SCOPE_MISMATCH`;
- `DISCLOSURE_EXPIRED`;
- `DISCLOSURE_REVOKED`;
- `FIELD_NOT_PERMITTED`;
- `IDEMPOTENCY_CONFLICT`;
- `CLIENT_SCOPE_DENIED`;
- `RATE_LIMITED`;
- `SERVICE_UNAVAILABLE`.

Errors must not reveal whether a private address belongs to a named person. Use generic denial responses where existence itself is sensitive.

A temporary Anwani outage must not corrupt a shipment or silently replace its destination. Chukua may continue from a previously authorised, encrypted snapshot while marking the enrichment as stale and respecting its expiry and purpose limits. If no valid snapshot exists, Chukua must ask the customer to reconfirm or use an explicitly agreed alternative; it must not invent an Anwani identity or verification state.

## 7. Event and audit requirements

Anwani audits disclosure issuance, access, denial, expiry and revocation. Chukua audits local grant creation, each private-field read, denied access, snapshot creation, expiry and deletion/retention decision.

Audit records contain references, actors, purposes, field names, outcomes and timestamps—not plaintext coordinates, phone numbers, gate codes or access instructions.

Both platforms use correlation IDs and idempotency keys for cross-platform operations. Retries must be safe. Neither platform depends on synchronous availability of the other for unrelated functions.

## 8. Implementation gates

Before enabling the integration in production:

1. Anwani approves/applies the canonical address/disclosure migration and completes real PostgreSQL integration tests. The exact-version lookup path and disclosure domain/repository foundations exist, but HTTP disclosure endpoints and trusted adapters remain to be built.
2. Anwani publishes these capabilities only after data governance, privacy, licensing and access-control review.
3. Chukua implements the client adapter, strict response validation, immutable shipment binding and encrypted snapshot persistence.
4. Chukua connects its grant service to persistent authorisation, revocation and append-only access auditing.
5. Both sides test consent mismatch, replay, expiry, revocation, idempotency, API outage, stale snapshot, address-version change and historical shipment integrity.
6. Security review verifies key management/rotation, log redaction, least-privilege scopes, tenant isolation and data-retention controls.

No implementation may treat this target contract as evidence that an endpoint, dataset or production capability already exists.


### Disclosure service security requirements (implementation baseline)

The domain service now fails closed unless two independent trusted adapters are injected:

- The consent verifier must return the exact canonical grant binding (client, place/version, shipment, participant, role, purpose and fields), an evidence reference, and the verified grantor principal. Caller-supplied grantor identity must match that verified principal.
- The actor authorizer must independently establish that the authenticated actor is an authorised participant for this shipment and requested participant context. A valid grant ID alone is not actor authentication or membership proof.

The PostgreSQL repository serializes grant access and revocation using a row lock and writes append-only audit events. The service additionally rejects private-field reader responses that contain fields outside the requested allowlist. These adapters are mandatory interfaces, not production integrations; no default verifier, actor authorizer, key provider or HTTP disclosure route is enabled.


### Encrypted private spatial payload reader

An encrypted-payload read adapter now retrieves only the exact place ID, immutable place version and requested private feature kind. It returns ciphertext envelopes from PostgreSQL; plaintext is produced only by an AES-256-GCM reader using an injected managed-key resolver. The reader binds authenticated additional data to place/version, feature/version, payload kind and immutable key reference/version, rejects unsupported algorithms/AAD versions, validates the grant's address/version/field binding, and fails closed on authentication or key errors. Key material is not cached or logged.

This is an adapter foundation, not a live KMS integration. The database migration remains DRAFT and FORCE RLS has no allow policy, so normal database roles cannot access private payload rows. A production service role/policy, KMS/HSM key resolver, consent verifier, shipment actor-authorisation provider and authenticated HTTP routes must be separately provisioned and reviewed before enablement.


### Authenticated handler boundary

Framework-neutral handlers now define create/read/revoke operations. They require two independent injected authenticators: a platform client authenticator and an end-user actor authenticator. The client identity and grantor/actor principal are derived exclusively from those authenticators, never from request-body identity fields. Grant creation requires the HTTP Idempotency-Key header; bodies are strict allowlists; errors are sanitised; responses are private/no-store. The public WSGI API can mount these routes only when a fully configured handler instance is explicitly injected at application construction. The default app does not inject one, does not advertise private disclosure, and returns 405 for POST. When mounted, request bodies are capped at 16 KiB, JSON-only, no-store, strict allowlists, and a per-client 30-request/minute default limiter is applied after authentication. Production mounting requires a reviewed actor-token format, client credential rotation, rate limiting, PostgreSQL role/RLS policy, migration approval and live KMS/consent integrations.
