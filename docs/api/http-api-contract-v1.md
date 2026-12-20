# Anwani HTTP API Contract — Version 1 Design

**Status:** Contract baseline with county-reference endpoints and a capability-gated exact-version public address lookup code path. The address lookup is not active in the default runtime: it requires an injected PostgreSQL repository and an explicitly configured address dataset release. Migration 004 remains DRAFT, so no production address endpoint is available.
**Base path:** `/v1`
**Primary consumers:** FarmDirect Logistics and other separately authorised clients.

This contract defines the boundary before implementation. It does not claim that geocoding, verified boundaries, routing or public API access currently exist.

## 1. Contract principles

- Clients integrate through HTTPS APIs; they never access Anwani's database.
- Every response identifies the dataset release and relevant source/provenance status.
- A geographic reference is not proof of ownership, occupancy, consent, road access or delivery completion.
- Exact operational coordinates supplied by a customer are not automatically public place records.
- Unknown or unsupported results are returned explicitly; the service must not invent a village, boundary or address.
- API versioning is independent of database migration versions.

## 2. Authentication and client isolation

The current development API accepts separate platform credentials through `ANWANI_API_CLIENTS_JSON`. County data and source metadata use separate scopes (`geography:counties:read` and `geography:sources:read`); the source endpoints return an allowlisted public metadata projection and never return raw documents, source URLs or private evidence. Each record contains a unique client ID, a SHA-256 token digest, explicit geography scopes and an active flag. The older single-token `ANWANI_API_TOKEN_SHA256` setting remains a local-development compatibility option. The current service has no credential issuance or rotation endpoint; disabling a client requires protected configuration change and service restart. Production requests must use registered client credentials over TLS. Credentials must be stored hashed, scoped, revocable, rotated and rate-limited. A client may access only products and fields included in its entitlement. The current WSGI process applies a bounded per-client fixed-window request limit (default 120 requests per minute); production must add a shared distributed limit and network-level abuse protection.

Do not place API credentials in query strings. Do not expose privileged source/evidence records through public search endpoints. Development fixtures must use synthetic credentials and data.

## 3. Common response envelope

Successful responses use:

```json
{
  "data": {},
  "meta": {
    "api_version": "v1",
    "dataset_release": "release-id",
    "generated_at": "2026-12-19T00:00:00.000Z"
  }
}
```

Errors use:

```json
{
  "error": {
    "code": "INVALID_COORDINATES",
    "message": "Coordinates are outside the supported range.",
    "request_id": "opaque-request-id"
  }
}
```

Do not include stack traces, SQL details, credentials or private source material in client errors.

## 4. Capability discovery

`GET /v1/capabilities` is a public, no-store endpoint. It reports the current dataset release, service deployment status, authentication expectations, available resource endpoints and explicitly unavailable future services. It is descriptive only and does not grant access to protected data. Clients must not infer that a reserved endpoint exists merely because it appears in the future API design.

## 5. Initial reference endpoints

| Method and path | Purpose | Release gate |
| --- | --- | --- |
| `GET /v1/counties` | List approved county reference records | County source/release validation |
| `GET /v1/counties/{countyId}` | Retrieve one county by stable Anwani ID | County source/release validation |
| `GET /v1/admin-units/{unitId}` | Retrieve an approved administrative unit | Unit type and verification metadata |
| `GET /v1/admin-units/{unitId}/ancestors` | Retrieve explicitly supported parent relationships | Relationship evidence must be approved |
| `GET /v1/admin-units/{unitId}/children` | List supported child relationships | Relationship evidence must be approved |
| `GET /v1/sources` | List public source-register metadata with bounded, signed pagination | Requires `geography:sources:read`; excludes source documents and private evidence |
| `GET /v1/sources/{sourceId}` | Retrieve one public source metadata record | Requires `geography:sources:read`; returns licensing/verification metadata only |\n| `GET /v1/addresses/{addressId}?version={addressVersion}` | Retrieve one exact, immutable public address-profile version | Requires `geography:addresses:read`, an injected address repository, an explicit address dataset release and approved migration 004; private places are excluded |

Do not expose the documentary IEBC registration-centre extraction as verified ward, village or address master data. Preserve EXC-001 and other open exceptions in the data-quality process.

## 6. Versioned public address lookup (gated)\n\nThe WSGI service now contains `GET /v1/addresses/{addressId}?version={addressVersion}`. It requires exactly one positive version parameter and never substitutes the latest version. The capability is advertised only when both an address repository and an explicit address dataset release are configured. The PostgreSQL repository queries the requested address-profile version joined to its canonical place version, and excludes inactive profiles and non-public place privacy classes. The HTTP projection is an allowlist and does not query or return private spatial payloads, coordinates, resident identity, phone numbers or access instructions.\n\nThis code path is not enabled by the default service startup. Migration 004 remains a DRAFT and the API is not production-ready until migration approval/application, PostgreSQL integration tests, dataset-release governance, credential provisioning and security review are complete.\n\n## 7. Future location-resolution endpoints

These paths are reserved for implementation only after the underlying data and quality gates are met:

- `POST /v1/geocode` — resolve a structured/free-text place description into ranked candidates.
- `POST /v1/reverse-geocode` — return candidate descriptions for supplied coordinates.
- `GET /v1/places/search` — search approved place records.
- `GET /v1/places/{placeId}` — retrieve an approved place record.
- `POST /v1/spatial/point-in-area` — resolve a point against approved, versioned boundary geometry.
- `POST /v1/spatial/distance` — calculate a declared geometric distance where supported.

Geocoding responses must include candidate identity, confidence, verification status, source references and precision limitations. A coordinate result must not be represented as a verified property entrance unless evidence establishes that fact. Routing and ETA are not part of this initial API contract.

## 8. Coordinate and privacy rules

- Coordinates must be finite numeric WGS84 latitude/longitude values and within valid ranges.
- The API must distinguish user-supplied coordinates from coordinates sourced or verified by Anwani.
- Exact farm, homestead, recipient and shipment coordinates require a separately authorised private-location workflow; they are not returned by public place search.
- Reverse-geocoding must not persist submitted coordinates as public place records by default.
- Responses must not infer consent from possession of a stable geographic identifier.
- Logs must avoid storing exact coordinates, personal details or free-text instructions unless a documented protected operational need exists.

## 9. Provenance fields

Where applicable, a geographic response includes:

```json
{
  "id": "stable-anwani-id",
  "name": "published name",
  "classification": "explicit-classification-system",
  "verification_status": "verified",
  "source_refs": ["SRC-001"],
  "effective_from": null,
  "effective_to": null,
  "dataset_release": "release-id"
}
```

Allowed verification values are `verified`, `provisional`, `disputed` and `unresolved`. Omit unsupported fields rather than manufacturing values. A source reference does not imply that every field on a record is verified.

## 10. Query, pagination and caching

List/search endpoints use bounded page sizes and opaque continuation cursors. Responses expose dataset release and freshness. Clients may cache public, versioned reference data according to explicit cache headers. Sensitive/private location responses must use restrictive cache controls and must not be stored in shared caches.

A dataset release must be immutable once published. Corrections create a new release with a documented change record; clients can pin or migrate between releases.

## 11. Availability and error behaviour

Use stable machine-readable error codes, including:

- `INVALID_REQUEST`
- `INVALID_COORDINATES`
- `NOT_FOUND`
- `NOT_VERIFIED`
- `UNSUPPORTED_CLASSIFICATION`
- `DATASET_UNAVAILABLE`
- `ACCESS_DENIED`
- `RATE_LIMITED`

A missing or unavailable source must not be converted into a guessed result. During an outage, Logistics may continue using a previously cached reference with its original release and freshness metadata, or fall back to customer-confirmed pin/landmark instructions marked unverified. Existing shipment records must not be silently rewritten.

## 12. Integration boundary with Logistics

Logistics sends a place/reference query and receives Anwani candidates plus provenance. The customer or authorised operator confirms the actual operational pickup/drop-off point. Logistics retains the confirmed operational instructions, access notes, live telemetry, route execution, custody evidence and delivery outcome.

Anwani does not receive shipment tracking responsibility and does not declare a delivery complete.

## 13. Implementation sequence

1. Add API project/runtime and configuration without exposing unverified data.
2. Implement health/readiness and version metadata.
3. Implement county reference endpoints from approved master data.
4. Add contract tests, authentication, scoped access, rate limits and audit controls.
5. Add approved administrative-unit releases only after relationship and source verification.
6. Implement search/geocoding only after eligible place datasets and licensing are approved.
7. Implement spatial endpoints only after authoritative geometry is acquired and validated.
8. Publish OpenAPI specification and client integration examples.

## 14. Future route distance and travel-time contract

Routing and travel-time estimation are future capabilities and are not implemented or available in the current service. The API must not advertise or accept production route requests until licensed road/water network data, route profiles, quality validation, operations and test coverage are in place.

The reserved endpoint is POST /v1/routes/estimate — estimate one or more route legs for an explicitly selected travel profile.

A future request contains origin and destination as either approved Anwani place IDs or authorised operational coordinates, a supported route profile, and optional constraints. Exact operational coordinates are sensitive and require a separately authorised private-location scope; they must not be logged or persisted as public place data.

A successful response includes route geometry or a separately authorised geometry reference; route distance with units and network type (road, waterway or other); estimated travel duration and confidence/range information; selected profile and constraints applied; route engine and network-data release/version; calculation timestamp, freshness and limitations; and explicit indication whether the route is verified, provisional or unavailable.

The versioned JSON projection for the route result uses these required fields: `distance_meters` (positive integer), `duration_seconds` (positive integer), `network_type` (`road`, `waterway` or `mixed`), `profile`, `verification_status` (`verified` or `provisional`), `engine_version`, `network_release` and `calculated_at` (UTC timestamp). Optional fields include `confidence`, `limitations` and an authorised route-geometry reference. Capability discovery advertises a resource with ID `route_estimation` and a `supported_profiles` list only after each profile passes its release gate.

Supported profiles must be explicit and data-backed. Candidate profiles include pedestrian, motorcycle, light vehicle, heavy truck, refrigerated transport, livestock transport and water vessel. A profile must not be enabled merely because it is named in the API contract. Cargo suitability and vehicle legal/operating authority remain Logistics responsibilities; Anwani estimates geographic routes, it does not authorise a vehicle to carry cargo.

Anwani must not substitute straight-line distance, a county/sub-county centroid, or an administrative boundary for a traversable road/water route. If the network is incomplete or a rural entrance cannot be resolved, return a structured ROUTE_UNAVAILABLE or DESTINATION_UNRESOLVED result and allow Logistics to collect a customer-confirmed pin or landmark marked with its provenance. Do not invent an ETA.

For multi-leg journeys, Logistics—not Anwani—combines individual leg durations with scheduled departures, loading/unloading, hub dwell, handovers, service windows and operational buffers. Anwani returns network travel estimates, not a delivery promise. Live driver telemetry, traffic observations where not licensed/available, shipment status and proof of delivery remain outside Anwani's responsibility.

The GET /v1/capabilities endpoint must continue to list route estimation and travel-time estimates as unavailable until implementation and release gates pass. Once released, it must publish exact supported profiles, network coverage, limitations, pricing/entitlement and versioning policy.
